"""
Progress buckets repository for time-series progress tracking.
"""

from datetime import datetime, timedelta
from typing import Any

from bson import ObjectId

from .base import Repository


class ProgressBucketRepository(Repository):
    """
    Repository for progress_buckets time-series collection.

    This collection tracks granular progress events over time for analytics.
    """

    def __init__(self, db):
        super().__init__(db, "progress_buckets", enable_audit=False)

    # ==================== Insert Methods ====================

    async def track_progress(
        self,
        user_id: ObjectId,
        enrollment_id: ObjectId,
        course_id: ObjectId,
        resource_id: ObjectId | None,
        event_type: str,
        value: float,
        metadata: dict | None = None,
    ) -> ObjectId:
        """
        Track a progress event.

        Args:
            user_id: User ID
            enrollment_id: Enrollment ID
            course_id: Course ID
            resource_id: Resource ID (optional)
            event_type: Type of event (view, completion, quiz_score, etc.)
            value: Numeric value for the event
            metadata: Additional metadata

        Returns:
            Inserted document ID
        """
        document = {
            "timestamp": datetime.now(),
            "metadata": {
                "userId": user_id,
                "enrollmentId": enrollment_id,
                "courseId": course_id,
                "resourceId": resource_id,
                "eventType": event_type,
            },
            "value": value,
            "data": metadata or {},
        }

        return await self.insert_one(document)

    async def track_batch_progress(
        self, events: list[dict[str, Any]]
    ) -> list[ObjectId]:
        """
        Track multiple progress events in batch.

        Args:
            events: List of event dictionaries with required fields:
                   user_id, enrollment_id, course_id, event_type, value
                   Optional: resource_id, metadata
        """
        documents = []
        for event in events:
            doc = {
                "timestamp": datetime.now(),
                "metadata": {
                    "userId": event["user_id"],
                    "enrollmentId": event["enrollment_id"],
                    "courseId": event["course_id"],
                    "resourceId": event.get("resource_id"),
                    "eventType": event["event_type"],
                },
                "value": event["value"],
                "data": event.get("metadata", {}),
            }
            documents.append(doc)

        if documents:
            return await self.insert_many(documents)
        return []

    # ==================== Query Methods ====================

    async def get_user_progress_over_time(
        self,
        user_id: ObjectId,
        course_id: ObjectId | None = None,
        start_time: datetime | None = None,
        end_time: datetime | None = None,
        event_types: list[str] | None = None,
    ) -> list[dict]:
        """Get user progress events over time."""
        filter = {"metadata.userId": user_id}

        if course_id:
            filter["metadata.courseId"] = course_id

        time_filter = {}
        if start_time:
            time_filter["$gte"] = start_time
        if end_time:
            time_filter["$lte"] = end_time
        if time_filter:
            filter["timestamp"] = time_filter

        if event_types:
            filter["metadata.eventType"] = {"$in": event_types}

        return await self.find_many(filter, sort=[("timestamp", 1)])

    async def get_course_engagement(
        self,
        course_id: ObjectId,
        start_time: datetime,
        end_time: datetime,
        bucket_size: str = "day",  # 'hour', 'day', 'week'
    ) -> list[dict]:
        """Get course engagement metrics over time."""
        # Determine date format based on bucket size
        date_format = {
            "hour": "%Y-%m-%d %H:00",
            "day": "%Y-%m-%d",
            "week": "%Y-%U",
        }.get(bucket_size, "%Y-%m-%d")

        pipeline = [
            {
                "$match": {
                    "metadata.courseId": course_id,
                    "timestamp": {"$gte": start_time, "$lte": end_time},
                }
            },
            {
                "$group": {
                    "_id": {
                        "$dateToString": {"format": date_format, "date": "$timestamp"}
                    },
                    "total_events": {"$sum": 1},
                    "unique_users": {"$addToSet": "$metadata.userId"},
                    "avg_value": {"$avg": "$value"},
                    "by_type": {
                        "$push": {"type": "$metadata.eventType", "value": "$value"}
                    },
                }
            },
            {
                "$project": {
                    "bucket": "$_id",
                    "total_events": 1,
                    "unique_users": {"$size": "$unique_users"},
                    "avg_value": 1,
                    "event_breakdown": "$by_type",
                }
            },
            {"$sort": {"bucket": 1}},
        ]

        return await self.aggregate(pipeline)

    async def get_resource_analytics(
        self,
        resource_id: ObjectId,
        start_time: datetime | None = None,
        end_time: datetime | None = None,
    ) -> dict[str, Any]:
        """Get analytics for a specific resource."""
        filter = {"metadata.resourceId": resource_id}

        if start_time or end_time:
            filter["timestamp"] = {}
            if start_time:
                filter["timestamp"]["$gte"] = start_time
            if end_time:
                filter["timestamp"]["$lte"] = end_time

        pipeline = [
            {"$match": filter},
            {
                "$group": {
                    "_id": None,
                    "total_views": {
                        "$sum": {
                            "$cond": [{"$eq": ["$metadata.eventType", "view"]}, 1, 0]
                        }
                    },
                    "total_completions": {
                        "$sum": {
                            "$cond": [
                                {"$eq": ["$metadata.eventType", "completion"]},
                                1,
                                0,
                            ]
                        }
                    },
                    "unique_users": {"$addToSet": "$metadata.userId"},
                    "avg_time_spent": {
                        "$avg": {
                            "$cond": [
                                {"$eq": ["$metadata.eventType", "time_spent"]},
                                "$value",
                                None,
                            ]
                        }
                    },
                }
            },
        ]

        results = await self.aggregate(pipeline)
        if not results:
            return {
                "total_views": 0,
                "total_completions": 0,
                "unique_users": 0,
                "avg_time_spent": 0,
            }

        r = results[0]
        return {
            "total_views": r.get("total_views", 0),
            "total_completions": r.get("total_completions", 0),
            "unique_users": len(r.get("unique_users", [])),
            "avg_time_spent": r.get("avg_time_spent", 0) or 0,
        }

    async def get_user_learning_streak(
        self, user_id: ObjectId, days: int = 30
    ) -> dict[str, Any]:
        """Calculate user's learning streak."""
        end_time = datetime.now()
        start_time = end_time - timedelta(days=days)

        pipeline = [
            {
                "$match": {
                    "metadata.userId": user_id,
                    "timestamp": {"$gte": start_time, "$lte": end_time},
                }
            },
            {
                "$group": {
                    "_id": {
                        "$dateToString": {"format": "%Y-%m-%d", "date": "$timestamp"}
                    },
                    "events": {"$sum": 1},
                }
            },
            {"$sort": {"_id": 1}},
        ]

        daily_activity = await self.aggregate(pipeline)

        # Calculate current streak
        current_streak = 0
        longest_streak = 0
        streak = 0

        dates = [day["_id"] for day in daily_activity]

        if dates:
            # Convert to datetime objects
            date_objs = [datetime.strptime(d, "%Y-%m-%d") for d in dates]

            # Calculate streaks
            for i, date in enumerate(date_objs):
                if i == 0:
                    streak = 1
                else:
                    expected = date_objs[i - 1] + timedelta(days=1)
                    if date.date() == expected.date():
                        streak += 1
                    else:
                        streak = 1

                longest_streak = max(longest_streak, streak)

            # Check if current streak is ongoing
            today = datetime.now().date()
            last_active = date_objs[-1].date()

            if last_active == today or last_active == today - timedelta(days=1):
                current_streak = streak
            else:
                current_streak = 0

        return {
            "current_streak": current_streak,
            "longest_streak": longest_streak,
            "total_active_days": len(dates),
            "daily_breakdown": daily_activity,
        }

    async def get_average_completion_time(
        self, course_id: ObjectId, resource_type: str | None = None
    ) -> float:
        """Get average time to complete resources."""
        filter = {"metadata.courseId": course_id, "metadata.eventType": "time_spent"}

        if resource_type:
            filter["metadata.resourceType"] = resource_type

        pipeline = [
            {"$match": filter},
            {"$group": {"_id": None, "avg_seconds": {"$avg": "$value"}}},
        ]

        results = await self.aggregate(pipeline)
        return results[0]["avg_seconds"] if results else 0

    async def get_engagement_heatmap(
        self, user_id: ObjectId, weeks: int = 12
    ) -> list[dict]:
        """Get engagement heatmap data for GitHub-style calendar."""
        end_time = datetime.now()
        start_time = end_time - timedelta(weeks=weeks)

        pipeline = [
            {
                "$match": {
                    "metadata.userId": user_id,
                    "timestamp": {"$gte": start_time, "$lte": end_time},
                }
            },
            {
                "$group": {
                    "_id": {
                        "$dateToString": {"format": "%Y-%m-%d", "date": "$timestamp"}
                    },
                    "count": {"$sum": 1},
                }
            },
            {"$sort": {"_id": 1}},
        ]

        return await self.aggregate(pipeline)

    # ==================== Cleanup Methods ====================

    async def cleanup_old_data(self, days_to_keep: int = 90) -> int:
        """Delete progress data older than specified days."""
        cutoff = datetime.now() - timedelta(days=days_to_keep)
        return await self.delete_many({"timestamp": {"$lt": cutoff}})
