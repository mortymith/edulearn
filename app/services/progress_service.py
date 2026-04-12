"""
Progress Service Layer
Orchestrates user learning progress tracking, aggregation, and analytics.
Follows Clean Architecture: aggregates data from time-series buckets, enrollments,
and resource/course repositories to build comprehensive progress summaries.
"""

from __future__ import annotations

import logging
from collections import defaultdict
from datetime import UTC, datetime, timedelta
from typing import Any

from bson import ObjectId

from app.repositories.courses import CourseRepository
from app.repositories.enrollments import EnrollmentRepository
from app.repositories.progress import ProgressBucketRepository
from app.repositories.resources import ResourceRepository
from app.schemas.progress import (
    ActivityItem,
    CourseProgress,
    OverallProgress,
    ProgressDataPoint,
    ProgressQueryParams,
    TimeSeriesProgress,
    UserProgressSummary,
)

logger = logging.getLogger(__name__)


# ==============================================================================
# Domain Exceptions
# ==============================================================================
class ProgressServiceError(Exception):
    """Base exception for progress service errors."""

    def __init__(
        self, message: str, status_code: int = 400, detail: dict[str, Any] | None = None
    ):
        self.message = message
        self.status_code = status_code
        self.detail = detail or {}
        super().__init__(self.message)


class UserNotFoundError(ProgressServiceError):
    def __init__(self, user_id: str):
        super().__init__(message=f"User not found: {user_id}", status_code=404)


# ==============================================================================
# Service Implementation
# ==============================================================================
class ProgressService:
    """
    Orchestrates progress flows:
    - Aggregates time-series data from progress_buckets
    - Calculates enrollment-based stats (completion, streaks)
    - Enriches data with course/resource titles
    - Handles date-range and granularity filtering
    """

    def __init__(
        self,
        enrollment_repo: EnrollmentRepository,
        progress_repo: ProgressBucketRepository,
        course_repo: CourseRepository,
        resource_repo: ResourceRepository,
    ) -> None:
        self.enrollment_repo = enrollment_repo
        self.progress_repo = progress_repo
        self.course_repo = course_repo
        self.resource_repo = resource_repo

    async def get_progress_summary(
        self, user_id: ObjectId, params: ProgressQueryParams
    ) -> UserProgressSummary:
        """
        Main entry point for GET /users/progress.
        Returns a complete UserProgressSummary including overall, by_course,
        recent_activity, and time_series data.
        """

        # 1. Overall Stats Calculation (Lifetime scope)
        # 'Overall' stats like enrollments usually represent lifetime data.
        enrollments = await self.enrollment_repo.find_by_user(
            user_id, status="completed"
        )
        streak_data = await self.progress_repo.get_user_learning_streak(user_id)

        # Calculate lifetime study time (stored as seconds in DB)
        total_study_time_secs = sum(
            e.get("progress", {}).get("totalStudyTime", 0) for e in enrollments
        )
        total_study_time_mins = total_study_time_secs // 60

        completed_courses = [
            e for e in enrollments if e.get("progress", {}).get("isCompleted")
        ]

        # Gamification calculation (Deterministic formula based on study time & completions)
        # Formula: 1 point per minute studied + 100 points per completed course
        total_points = total_study_time_mins + (len(completed_courses) * 100)
        level = 1 + (total_points // 1000)

        overall = OverallProgress(
            courses_enrolled=len(enrollments),
            courses_completed=len(completed_courses),
            completion_rate=(
                len(completed_courses) / len(enrollments) if enrollments else 0.0
            ),
            total_study_time=total_study_time_mins,
            average_quiz_score=None,  # Placeholder - requires specific quiz aggregation
            streak=streak_data.get("current_streak", 0),
            total_points=total_points,
            level=level,
        )

        # 2. By Course Stats
        # Fetch courses for title mapping to avoid N+1 queries
        course_ids = [ObjectId(e["courseId"]) for e in enrollments if e.get("courseId")]
        courses_map = {}
        if course_ids:
            courses = await self.course_repo.find_many({"_id": {"$in": course_ids}})
            courses_map = {
                str(c["_id"]): c.get("title", "Unknown Course") for c in courses
            }

        by_course = []
        for enrollment in enrollments:
            cid_str = str(enrollment["courseId"])
            progress = enrollment.get("progress", {})
            time_spent_secs = progress.get("totalStudyTime", 0)

            # Map ObjectId to schema-compliant ID (crs_<id>)
            by_course.append(
                CourseProgress(
                    course_id=f"crs_{cid_str}",
                    course_title=courses_map.get(cid_str, "Unknown Course"),
                    enrollment_date=enrollment.get("timestamps", {}).get(
                        "enrolled", datetime.now(UTC)
                    ),
                    completion_percentage=int(progress.get("percentage", 0)),
                    time_spent=time_spent_secs // 60,  # Convert seconds to minutes
                    quiz_scores=None,
                    last_accessed=progress.get("lastAccessed"),
                    is_completed=progress.get("isCompleted", False),
                )
            )

        # 3. Recent Activity & Time Series (Filtered scope)
        # Date filtering applies to activity and time series, not overall lifetime stats
        end_time = params.to_date or datetime.now(UTC)
        start_time = params.from_date or (end_time - timedelta(days=30))

        filter_course_id = None
        if params.course_id:
            raw_cid = params.course_id.removeprefix("crs_")
            try:
                filter_course_id = ObjectId(raw_cid)
            except Exception:
                pass

        # Fetch raw events for the period
        raw_events = await self.progress_repo.get_user_progress_over_time(
            user_id=user_id,
            course_id=filter_course_id,
            start_time=start_time,
            end_time=end_time,
        )

        # Enrich with Resource Titles & Types
        resource_ids = {
            ev.get("metadata", {}).get("resourceId")
            for ev in raw_events
            if ev.get("metadata", {}).get("resourceId")
        }

        resource_map = {}
        if resource_ids:
            resources = await self.resource_repo.find_many(
                {"_id": {"$in": list(resource_ids)}},
                projection={"baseMetadata.title": 1, "resourceType": 1},
            )
            resource_map = {
                str(r["_id"]): {
                    "title": r.get("baseMetadata", {}).get("title", "General Activity"),
                    "type": r.get("resourceType", "view"),
                }
                for r in resources
            }

        # Map Events to ActivityItems
        recent_activity = []
        # Sort descending by timestamp and limit to 50 (per schema constraint)
        raw_events.sort(key=lambda x: x.get("timestamp", datetime.min), reverse=True)

        for ev in raw_events[:50]:
            meta = ev.get("metadata", {})
            rid = meta.get("resourceId")
            event_type = meta.get("eventType")

            # Determine activity type
            activity_type = "view"
            res_info = resource_map.get(str(rid), {}) if rid else {}

            if event_type == "quiz_score":
                activity_type = "quiz"
            elif res_info.get("type"):
                r_type = res_info["type"]
                if r_type in ["video", "pdf", "exercise", "interactive", "audio"]:
                    activity_type = r_type
                else:
                    activity_type = (
                        "interactive"  # ✅ Fallback for "view" or unknown types
                    )
            else:
                activity_type = "interactive"  # ✅ Default fallbac

            # Determine score/time
            score = None
            time_spent = 0
            value = ev.get("value", 0)

            if event_type == "quiz_score":
                score = int(value)
            elif event_type == "time_spent":
                time_spent = int(value / 60)  # Seconds to minutes

            recent_activity.append(
                ActivityItem(
                    date=ev.get("timestamp"),
                    activity_type=activity_type,
                    resource_id=f"res_{rid!s}" if rid else None,
                    resource_title=res_info.get("title", "General Activity")
                    if rid
                    else "General Activity",
                    score=score,
                    time_spent=time_spent,
                )
            )

        # 4. Time Series Aggregation
        # Aggregate from the fetched raw events to ensure consistency with activity filters
        ts_data = self._aggregate_time_series(
            raw_events, params.granularity or "weekly"
        )

        return UserProgressSummary(
            overall=overall,
            by_course=by_course,
            recent_activity=recent_activity,
            time_series=TimeSeriesProgress(
                data=ts_data, granularity=params.granularity or "weekly"
            ),
        )

    # ==============================================================================
    # Internal Helpers
    # ==============================================================================
    def _aggregate_time_series(
        self, events: list[dict], granularity: str
    ) -> list[ProgressDataPoint]:
        """
        Groups raw events into ProgressDataPoint based on granularity.
        """
        buckets: dict[str, dict[str, Any]] = defaultdict(
            lambda: {
                "studyTime": 0,
                "quizzesCompleted": 0,
                "scores": [],
                "resourcesAccessed": set(),
            }
        )

        for ev in events:
            ts = ev.get("timestamp", datetime.now(UTC))
            meta = ev.get("metadata", {})
            event_type = meta.get("eventType")
            value = ev.get("value", 0)
            rid = meta.get("resourceId")

            # Determine period string
            if granularity == "daily":
                period = ts.strftime("%Y-%m-%d")
            elif granularity == "weekly":
                # ISO Week date format: YYYY-Www
                iso_year, iso_week, _ = ts.isocalendar()
                period = f"{iso_year}-W{iso_week:02d}"
            else:  # monthly
                period = ts.strftime("%Y-%m")

            bucket = buckets[period]

            # Accumulate stats
            if event_type == "time_spent":
                bucket["studyTime"] += value / 60
            elif event_type in ("completion", "view"):
                bucket["resourcesAccessed"].add(str(rid))
            elif event_type == "quiz_score":
                bucket["quizzesCompleted"] += 1
                bucket["scores"].append(value)

        result = []
        # Sort by period string (lexicographical sort works for these date formats)
        for period in sorted(buckets.keys()):
            data = buckets[period]
            avg_score = (
                (sum(data["scores"]) / len(data["scores"])) if data["scores"] else None
            )

            result.append(
                ProgressDataPoint(
                    period=period,
                    studyTime=int(data["studyTime"]),
                    quizzesCompleted=data["quizzesCompleted"],
                    averageScore=avg_score,
                    resourcesAccessed=len(data["resourcesAccessed"]),
                )
            )
        return result
