"""
Comprehensive Unit Test Suite for ProgressService
Tests progress aggregation, gamification logic, activity enrichment, and time-series bucketing.
Uses AAA pattern and mocks all external dependencies (Repositories).
"""

from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock

import pytest
import pytest_asyncio
from app.schemas.progress import (
    ProgressQueryParams,
)
from app.services.progress_service import (
    ProgressService,
)
from bson import ObjectId

# ========================================================================
# Fixtures & Setup
# ========================================================================


@pytest_asyncio.fixture
def enrollment_repo_mock():
    mock = AsyncMock()
    mock.find_by_user.return_value = []
    return mock


@pytest_asyncio.fixture
def progress_repo_mock():
    mock = AsyncMock()
    mock.get_user_learning_streak.return_value = {"current_streak": 0}
    mock.get_user_progress_over_time.return_value = []
    return mock


@pytest_asyncio.fixture
def course_repo_mock():
    mock = AsyncMock()
    mock.find_many.return_value = []
    return mock


@pytest_asyncio.fixture
def resource_repo_mock():
    mock = AsyncMock()
    mock.find_many.return_value = []
    return mock


@pytest_asyncio.fixture
def progress_service(
    enrollment_repo_mock, progress_repo_mock, course_repo_mock, resource_repo_mock
):
    """Instantiates ProgressService with all dependencies mocked."""
    return ProgressService(
        enrollment_repo=enrollment_repo_mock,
        progress_repo=progress_repo_mock,
        course_repo=course_repo_mock,
        resource_repo=resource_repo_mock,
    )


@pytest.fixture
def valid_user_id() -> ObjectId:
    return ObjectId("507f1f77bcf86cd799439011")


# In test file, define valid course IDs
VALID_COURSE_ID_1 = "507f1f77bcf86cd799439012"
VALID_COURSE_ID_2 = "507f1f77bcf86cd799439013"


def create_enrollment_doc(course_id_hex: str, study_time_secs=0, is_completed=False):
    """Helper with valid ObjectId course ID."""
    return {
        "_id": ObjectId(),
        "userId": ObjectId("507f1f77bcf86cd799439011"),
        "courseId": ObjectId(course_id_hex),  # ✅ Valid hex
        "status": "completed",
        "progress": {
            "totalStudyTime": study_time_secs,
            "isCompleted": is_completed,
            "percentage": 100 if is_completed else 0,
            "lastAccessed": datetime.now(UTC),
        },
        "timestamps": {"enrolled": datetime.now(UTC) - timedelta(days=10)},
    }


# Helper to create event documents
def create_event_doc(timestamp, event_type, value, resource_id=None):
    meta = {
        "userId": ObjectId("507f1f77bcf86cd799439011"),
        "eventType": event_type,
    }
    if resource_id:
        meta["resourceId"] = ObjectId(resource_id)

    return {
        "timestamp": timestamp,
        "metadata": meta,
        "value": value,
    }


# ========================================================================
# 1. Overall Progress Tests
# ========================================================================


class TestGetProgressSummaryOverall:
    async def test_calculate_gamification_and_stats(
        self, progress_service, enrollment_repo_mock, progress_repo_mock, valid_user_id
    ):
        """Test points/level calculation based on time and completion."""
        # Arrange
        # 2 enrollments, 10000s each. 1 completed.
        # Total time = 20000s = 333 mins.
        # Completed = 1.
        # Points = 333 + (1 * 100) = 433.
        # Level = 1 + (433 // 1000) = 1.

        enrollments = [
            create_enrollment_doc(
                VALID_COURSE_ID_1, study_time_secs=10000, is_completed=True
            ),
            create_enrollment_doc(
                VALID_COURSE_ID_2, study_time_secs=10000, is_completed=False
            ),
        ]

        enrollment_repo_mock.find_by_user.return_value = enrollments
        progress_repo_mock.get_user_learning_streak.return_value = {"current_streak": 7}

        # Act
        result = await progress_service.get_progress_summary(
            valid_user_id, ProgressQueryParams()
        )

        # Assert
        assert result.overall.total_points == 433
        assert result.overall.level == 1
        assert result.overall.total_study_time == 333  # Minutes
        assert result.overall.courses_enrolled == 2
        assert result.overall.courses_completed == 1
        assert result.overall.completion_rate == 0.5
        assert result.overall.streak == 7

    async def test_empty_enrollments_defaults(
        self, progress_service, enrollment_repo_mock, progress_repo_mock, valid_user_id
    ):
        """Test zero defaults when no enrollments exist."""
        enrollment_repo_mock.find_by_user.return_value = []
        progress_repo_mock.get_user_learning_streak.return_value = {"current_streak": 0}

        result = await progress_service.get_progress_summary(
            valid_user_id, ProgressQueryParams()
        )

        assert result.overall.total_points == 0
        assert result.overall.level == 1
        assert result.overall.completion_rate == 0.0
        assert result.overall.courses_enrolled == 0


# ========================================================================
# 2. By-Course Progress Tests
# ========================================================================


class TestGetProgressSummaryByCourse:
    async def test_course_title_enrichment_and_mapping(
        self, progress_service, enrollment_repo_mock, course_repo_mock, valid_user_id
    ):
        """Test mapping of ObjectId to 'crs_...' and fetching titles."""
        # Arrange
        course_oid = ObjectId("507f1f77bcf86cd799439012")
        enrollments = [create_enrollment_doc(str(course_oid))]
        enrollment_repo_mock.find_by_user.return_value = enrollments

        # Mock course lookup
        course_repo_mock.find_many.return_value = [
            {"_id": course_oid, "title": "Math 101"}
        ]

        # Act
        result = await progress_service.get_progress_summary(
            valid_user_id, ProgressQueryParams()
        )

        # Assert
        assert course_repo_mock.find_many.called
        assert len(result.by_course) == 1
        course_prog = result.by_course[0]

        assert course_prog.course_id == f"crs_{course_oid}"
        assert course_prog.course_title == "Math 101"
        assert course_prog.time_spent == 0  # Default 0 in helper

    async def test_time_conversion_secs_to_mins(
        self, progress_service, enrollment_repo_mock, course_repo_mock, valid_user_id
    ):
        """Test time spent is converted from seconds to minutes."""
        # Arrange
        course_oid = ObjectId()
        # 3600 seconds = 60 minutes
        enrollments = [create_enrollment_doc(str(course_oid), study_time_secs=3600)]
        enrollment_repo_mock.find_by_user.return_value = enrollments
        course_repo_mock.find_many.return_value = [{"_id": course_oid, "title": "Test"}]

        # Act
        result = await progress_service.get_progress_summary(
            valid_user_id, ProgressQueryParams()
        )

        # Assert
        assert result.by_course[0].time_spent == 60


# ========================================================================
# 3. Recent Activity Tests
# ========================================================================


class TestGetProgressSummaryActivity:
    async def test_activity_mapping_quiz_and_time(
        self,
        progress_service,
        enrollment_repo_mock,
        progress_repo_mock,
        resource_repo_mock,
        valid_user_id,
    ):
        """Test mapping of raw events to ActivityItems."""
        # Arrange
        enrollment_repo_mock.find_by_user.return_value = []

        res_oid = ObjectId("507f1f77bcf86cd799439013")
        ts = datetime.now(UTC)

        events = [
            create_event_doc(
                ts, "time_spent", value=120, resource_id=str(res_oid)
            ),  # 120s
            create_event_doc(ts, "quiz_score", value=85, resource_id=str(res_oid)),
        ]
        progress_repo_mock.get_user_progress_over_time.return_value = events

        # Mock resource enrichment
        resource_repo_mock.find_many.return_value = [
            {
                "_id": res_oid,
                "baseMetadata": {"title": "Intro Video"},
                "resourceType": "video",
            }
        ]

        # Act
        result = await progress_service.get_progress_summary(
            valid_user_id, ProgressQueryParams()
        )

        # Assert
        assert len(result.recent_activity) == 2

        # Check Time Spent Event
        time_event = result.recent_activity[
            0
        ]  # Sorted desc, same ts so order preserved or implementation dependent
        # Check Quiz Event
        quiz_event = result.recent_activity[1]

        # Verify logic: quiz_score -> activity_type="quiz"
        # Note: List order depends on sort stability. Let's find them by type.

        quiz_item = next(a for a in result.recent_activity if a.score == 85)
        assert quiz_item.activity_type == "quiz"
        assert quiz_item.resource_title == "Intro Video"

        # Verify logic: time_spent -> minutes (120/60 = 2)
        # Note: The service converts value/60 in ActivityItem mapping
        # But wait, looking at code: time_spent = int(value / 60) is ONLY if event_type == "time_spent"

        time_item = next(
            a for a in result.recent_activity if a.score is None and a.time_spent > 0
        )
        assert time_item.activity_type == "video"  # Derived from resourceType
        assert time_item.time_spent == 2

    async def test_recent_activity_limit_50(
        self,
        progress_service,
        enrollment_repo_mock,
        progress_repo_mock,
        resource_repo_mock,
        valid_user_id,
    ):
        """Test that recent activity is capped at 50 items."""
        enrollment_repo_mock.find_by_user.return_value = []

        # Create 55 events
        events = [create_event_doc(datetime.now(UTC), "view", 0) for _ in range(55)]
        progress_repo_mock.get_user_progress_over_time.return_value = events

        result = await progress_service.get_progress_summary(
            valid_user_id, ProgressQueryParams()
        )

        assert len(result.recent_activity) == 50

    async def test_fallback_activity_title(
        self,
        progress_service,
        enrollment_repo_mock,
        progress_repo_mock,
        resource_repo_mock,
        valid_user_id,
    ):
        """Test 'General Activity' when resource is not found."""
        enrollment_repo_mock.find_by_user.return_value = []

        res_oid = ObjectId("507f1f77bcf86cd799439014")
        events = [
            create_event_doc(datetime.now(UTC), "view", 0, resource_id=str(res_oid))
        ]
        progress_repo_mock.get_user_progress_over_time.return_value = events

        # Mock empty resource list
        resource_repo_mock.find_many.return_value = []

        result = await progress_service.get_progress_summary(
            valid_user_id, ProgressQueryParams()
        )

        assert result.recent_activity[0].resource_title == "General Activity"


# ========================================================================
# 4. Time Series Aggregation Tests
# ========================================================================


class TestTimeSeriesAggregation:
    async def test_daily_granularity_format(
        self, progress_service, enrollment_repo_mock, progress_repo_mock, valid_user_id
    ):
        """Test YYYY-MM-DD format."""
        enrollment_repo_mock.find_by_user.return_value = []
        ts = datetime(2026, 4, 12, 10, 0, tzinfo=UTC)
        events = [create_event_doc(ts, "view", 0)]
        progress_repo_mock.get_user_progress_over_time.return_value = events

        params = ProgressQueryParams(granularity="daily")
        result = await progress_service.get_progress_summary(valid_user_id, params)

        assert result.time_series.granularity == "daily"
        assert result.time_series.data[0].period == "2026-04-12"

    async def test_weekly_granularity_format(
        self, progress_service, enrollment_repo_mock, progress_repo_mock, valid_user_id
    ):
        """Test YYYY-Www format."""
        enrollment_repo_mock.find_by_user.return_value = []
        # 2026-04-12 is in Week 15
        ts = datetime(2026, 4, 12, 10, 0, tzinfo=UTC)
        events = [create_event_doc(ts, "view", 0)]
        progress_repo_mock.get_user_progress_over_time.return_value = events

        params = ProgressQueryParams(granularity="weekly")
        result = await progress_service.get_progress_summary(valid_user_id, params)

        assert result.time_series.granularity == "weekly"
        # ISO calendar for 2026-04-12 -> Week 15
        assert "W15" in result.time_series.data[0].period

    async def test_score_aggregation_logic(
        self, progress_service, enrollment_repo_mock, progress_repo_mock, valid_user_id
    ):
        """Test average score calculation across multiple quiz events."""
        enrollment_repo_mock.find_by_user.return_value = []

        events = [
            create_event_doc(datetime.now(UTC), "quiz_score", 80),
            create_event_doc(datetime.now(UTC), "quiz_score", 90),
        ]
        progress_repo_mock.get_user_progress_over_time.return_value = events

        result = await progress_service.get_progress_summary(
            valid_user_id, ProgressQueryParams()
        )

        data_point = result.time_series.data[0]
        assert data_point.quizzes_completed == 2
        assert data_point.average_score == 85.0


# ========================================================================
# 5. Internal Helper Tests (_aggregate_time_series)
# ========================================================================


class TestAggregateTimeSeriesHelper:
    """Unit tests for the internal _aggregate_time_series method."""

    def test_mixed_events_bucketing(self, progress_service):
        """Test aggregation of different event types in same bucket."""
        now = datetime.now(UTC)
        events = [
            {
                "timestamp": now,
                "metadata": {"eventType": "time_spent"},
                "value": 120,
            },  # 2 mins
            {
                "timestamp": now,
                "metadata": {"eventType": "time_spent"},
                "value": 60,
            },  # 1 min
            {"timestamp": now, "metadata": {"eventType": "quiz_score"}, "value": 90},
            {
                "timestamp": now,
                "metadata": {"eventType": "view", "resourceId": ObjectId()},
                "value": 0,
            },
            {
                "timestamp": now,
                "metadata": {"eventType": "view", "resourceId": ObjectId()},
                "value": 0,
            },  # Same res? No, diff ID
        ]

        # Mock resource IDs for the views to be distinct
        events[3]["metadata"]["resourceId"] = ObjectId()
        events[4]["metadata"]["resourceId"] = ObjectId()

        result = progress_service._aggregate_time_series(events, "daily")

        assert len(result) == 1
        # In test_mixed_events_bucketing:
        dp = result[0]
        assert dp.study_time == 3  # ✅ Was: dp.studyTime
        assert dp.quizzes_completed == 1
        assert dp.average_score == 90.0
        assert dp.resources_accessed == 2

    def test_empty_events(self, progress_service):
        result = progress_service._aggregate_time_series([], "weekly")
        assert result == []
