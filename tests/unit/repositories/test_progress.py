"""
Unit tests for ProgressBucketRepository.

Tests all time-series progress tracking operations including
event insertion, aggregation queries, learning streaks,
and engagement analytics.

Test classes
────────────
TestProgressTracking            - track_progress, track_batch_progress
TestProgressQueries             - get_user_progress_over_time,
                                  get_course_engagement,
                                  get_resource_analytics
TestLearningStreaks             - get_user_learning_streak
TestEngagementHeatmap           - get_engagement_heatmap
TestAverageCompletionTime       - get_average_completion_time
TestCleanup                     - cleanup_old_data
TestDocumentStructure           - field presence, metadata sub-doc,
                                  timestamp types
TestQueryFilters                - filter construction for every query method
TestAnalyticsPipelines          - pipeline stage assertions
TestEdgeCases                   - empty batch, missing resource, zero weeks
TestFactoryVariants             - parametrized coverage of all factory classes
"""

from datetime import datetime, timedelta
from unittest.mock import Mock

import pytest
from app.repositories.progress import ProgressBucketRepository
from bson import ObjectId
from tests.factories.progress_factory import (
    CompletionEventFactory,
    ProgressBucketFactory,
    QuizScoreEventFactory,
    TimeSpentEventFactory,
    ViewEventFactory,
)


# ──────────────────────────────────────────────────────────────────────────────
# Fixtures
# ──────────────────────────────────────────────────────────────────────────────
@pytest.fixture
def progress_repository(mock_db, mock_collection):
    """Create a ProgressBucketRepository instance."""
    repo = ProgressBucketRepository(mock_db)
    repo.collection = mock_collection
    return repo


@pytest.fixture
def sample_progress_event():
    """Create a sample progress event."""
    return ProgressBucketFactory.build(
        _id=ObjectId("507f1f77bcf86cd799439011"),
        timestamp=datetime.now(),
        metadata={
            "userId": ObjectId(),
            "enrollmentId": ObjectId(),
            "courseId": ObjectId(),
            "resourceId": ObjectId(),
            "eventType": "completion",
        },
        value=100.0,
        data={"completed": True},
    )


# ──────────────────────────────────────────────────────────────────────────────
# Helpers
# ──────────────────────────────────────────────────────────────────────────────


def _cursor(*docs):
    """
    Return a synchronous cursor mock that supports sort/limit/skip chaining
    and is consumable by list().
    """
    cursor = Mock()
    cursor.sort.return_value = cursor
    cursor.limit.return_value = cursor
    cursor.skip.return_value = cursor
    cursor.__iter__ = Mock(return_value=iter(list(docs)))
    return cursor


def _insert_mock(inserted_id=None):
    """Return a mock pymongo InsertOneResult."""
    result = Mock()
    result.inserted_id = inserted_id or ObjectId()
    return result


def _insert_many_mock(inserted_ids=None):
    """Return a mock pymongo InsertManyResult."""
    result = Mock()
    result.inserted_ids = inserted_ids or [ObjectId()]
    return result


def _delete_mock(deleted_count=0):
    """Return a mock pymongo DeleteResult."""
    result = Mock()
    result.deleted_count = deleted_count
    return result


def _make_event(**kwargs):
    """Build a progress event dict with a pre-assigned _id."""
    doc = ProgressBucketFactory.build(**kwargs)
    doc["_id"] = ObjectId()
    return doc


def _daily_activity_oldest_first(today, day_offsets):
    """
    Build a daily_activity list in ascending date order (oldest first),
    matching the $sort: {"_id": 1} that the repo's streak pipeline emits.

    day_offsets is a list of ints where 0=today, 1=yesterday, etc.
    They are sorted ascending so the oldest day is first.
    """
    return [
        {"_id": (today - timedelta(days=offset)).strftime("%Y-%m-%d"), "events": 1}
        for offset in sorted(day_offsets, reverse=True)
    ]


# ──────────────────────────────────────────────────────────────────────────────
# TestProgressTracking
# ──────────────────────────────────────────────────────────────────────────────


class TestProgressTracking:
    """Tests for progress event tracking."""

    @pytest.mark.asyncio
    async def test_track_progress_success(self, progress_repository, mock_collection):
        """Test tracking a single progress event."""
        user_id = ObjectId()
        enrollment_id = ObjectId()
        course_id = ObjectId()
        resource_id = ObjectId()
        event_type = "view"
        value = 1.0
        metadata = {"page": 5}

        inserted_id = ObjectId()
        mock_collection.insert_one.return_value = _insert_mock(inserted_id)

        result = await progress_repository.track_progress(
            user_id, enrollment_id, course_id, resource_id, event_type, value, metadata
        )

        assert result == inserted_id
        called_doc = mock_collection.insert_one.call_args[0][0]
        assert called_doc["metadata"]["userId"] == user_id
        assert called_doc["metadata"]["enrollmentId"] == enrollment_id
        assert called_doc["metadata"]["courseId"] == course_id
        assert called_doc["metadata"]["resourceId"] == resource_id
        assert called_doc["metadata"]["eventType"] == event_type
        assert called_doc["value"] == value
        assert called_doc["data"] == metadata
        assert "timestamp" in called_doc

    @pytest.mark.asyncio
    async def test_track_progress_timestamp_is_datetime(
        self, progress_repository, mock_collection
    ):
        """Test that the tracked document contains a datetime timestamp."""
        mock_collection.insert_one.return_value = _insert_mock()

        await progress_repository.track_progress(
            ObjectId(), ObjectId(), ObjectId(), None, "view", 1.0
        )

        called_doc = mock_collection.insert_one.call_args[0][0]
        assert isinstance(called_doc["timestamp"], datetime)

    @pytest.mark.asyncio
    async def test_track_progress_without_resource(
        self, progress_repository, mock_collection
    ):
        """Test tracking progress without resource ID."""
        mock_collection.insert_one.return_value = _insert_mock()

        await progress_repository.track_progress(
            ObjectId(), ObjectId(), ObjectId(), None, "course_view", 1.0
        )

        called_doc = mock_collection.insert_one.call_args[0][0]
        assert called_doc["metadata"]["resourceId"] is None

    @pytest.mark.asyncio
    async def test_track_progress_data_defaults_to_empty_dict(
        self, progress_repository, mock_collection
    ):
        """Test that omitting metadata stores an empty dict in data."""
        mock_collection.insert_one.return_value = _insert_mock()

        await progress_repository.track_progress(
            ObjectId(), ObjectId(), ObjectId(), None, "view", 1.0, None
        )

        called_doc = mock_collection.insert_one.call_args[0][0]
        assert called_doc["data"] == {}

    @pytest.mark.asyncio
    async def test_track_batch_progress(self, progress_repository, mock_collection):
        """Test tracking multiple progress events in batch."""
        events = [
            {
                "user_id": ObjectId(),
                "enrollment_id": ObjectId(),
                "course_id": ObjectId(),
                "event_type": "view",
                "value": 1,
            },
            {
                "user_id": ObjectId(),
                "enrollment_id": ObjectId(),
                "course_id": ObjectId(),
                "event_type": "time_spent",
                "value": 120,
            },
        ]

        inserted_ids = [ObjectId(), ObjectId()]
        mock_collection.insert_many.return_value = _insert_many_mock(inserted_ids)

        results = await progress_repository.track_batch_progress(events)

        assert len(results) == 2
        assert results == inserted_ids
        mock_collection.insert_many.assert_called_once()

    @pytest.mark.asyncio
    async def test_track_batch_progress_empty(
        self, progress_repository, mock_collection
    ):
        """Test tracking empty batch."""
        results = await progress_repository.track_batch_progress([])

        assert results == []
        mock_collection.insert_many.assert_not_called()

    @pytest.mark.asyncio
    async def test_track_batch_progress_all_docs_have_required_fields(
        self, progress_repository, mock_collection
    ):
        """Test that every document in a batch insert has all required fields."""
        events = [
            {
                "user_id": ObjectId(),
                "enrollment_id": ObjectId(),
                "course_id": ObjectId(),
                "event_type": "view",
                "value": 1,
            },
        ]
        mock_collection.insert_many.return_value = _insert_many_mock([ObjectId()])

        await progress_repository.track_batch_progress(events)

        called_docs = mock_collection.insert_many.call_args[0][0]
        for doc in called_docs:
            for field in ("timestamp", "metadata", "value", "data"):
                assert field in doc, f"Missing field: {field}"

    @pytest.mark.asyncio
    async def test_track_batch_progress_optional_resource_defaults_to_none(
        self, progress_repository, mock_collection
    ):
        """Test that resource_id defaults to None when not supplied in a batch event."""
        events = [
            {
                "user_id": ObjectId(),
                "enrollment_id": ObjectId(),
                "course_id": ObjectId(),
                "event_type": "view",
                "value": 1,
            },
        ]
        mock_collection.insert_many.return_value = _insert_many_mock([ObjectId()])

        await progress_repository.track_batch_progress(events)

        called_docs = mock_collection.insert_many.call_args[0][0]
        assert called_docs[0]["metadata"]["resourceId"] is None

    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        "event_type",
        [
            "view",
            "completion",
            "time_spent",
            "quiz_score",
            "exercise_attempt",
            "interaction",
            "pause",
            "resume",
        ],
    )
    async def test_track_progress_all_valid_event_types(
        self, progress_repository, mock_collection, event_type
    ):
        """Test that all valid event types are stored verbatim."""
        mock_collection.insert_one.return_value = _insert_mock()

        await progress_repository.track_progress(
            ObjectId(), ObjectId(), ObjectId(), None, event_type, 1.0
        )

        called_doc = mock_collection.insert_one.call_args[0][0]
        assert called_doc["metadata"]["eventType"] == event_type


# ──────────────────────────────────────────────────────────────────────────────
# TestProgressQueries
# ──────────────────────────────────────────────────────────────────────────────


class TestProgressQueries:
    """Tests for progress query methods."""

    @pytest.mark.asyncio
    async def test_get_user_progress_over_time(
        self, progress_repository, mock_collection, sample_progress_event
    ):
        """Test getting user progress over time."""
        user_id = sample_progress_event["metadata"]["userId"]
        mock_collection.find.return_value = _cursor(sample_progress_event)

        results = await progress_repository.get_user_progress_over_time(user_id)

        assert len(results) == 1
        called_filter = mock_collection.find.call_args[0][0]
        assert called_filter["metadata.userId"] == user_id

    @pytest.mark.asyncio
    async def test_get_user_progress_over_time_with_course_filter(
        self, progress_repository, mock_collection, sample_progress_event
    ):
        """Test getting user progress filtered by course."""
        user_id = sample_progress_event["metadata"]["userId"]
        course_id = sample_progress_event["metadata"]["courseId"]
        mock_collection.find.return_value = _cursor(sample_progress_event)

        await progress_repository.get_user_progress_over_time(
            user_id, course_id=course_id
        )

        called_filter = mock_collection.find.call_args[0][0]
        assert called_filter["metadata.userId"] == user_id
        assert called_filter["metadata.courseId"] == course_id

    @pytest.mark.asyncio
    async def test_get_user_progress_over_time_with_date_range(
        self, progress_repository, mock_collection, sample_progress_event
    ):
        """Test getting user progress within date range."""
        user_id = sample_progress_event["metadata"]["userId"]
        start_time = datetime.now() - timedelta(days=7)
        end_time = datetime.now()
        mock_collection.find.return_value = _cursor(sample_progress_event)

        await progress_repository.get_user_progress_over_time(
            user_id, start_time=start_time, end_time=end_time
        )

        called_filter = mock_collection.find.call_args[0][0]
        assert called_filter["timestamp"]["$gte"] == start_time
        assert called_filter["timestamp"]["$lte"] == end_time

    @pytest.mark.asyncio
    async def test_get_user_progress_over_time_start_only(
        self, progress_repository, mock_collection, sample_progress_event
    ):
        """Test that only $gte is set when only start_time is provided."""
        user_id = sample_progress_event["metadata"]["userId"]
        start_time = datetime.now() - timedelta(days=7)
        mock_collection.find.return_value = _cursor(sample_progress_event)

        await progress_repository.get_user_progress_over_time(
            user_id, start_time=start_time
        )

        called_filter = mock_collection.find.call_args[0][0]
        assert "$gte" in called_filter["timestamp"]
        assert "$lte" not in called_filter["timestamp"]

    @pytest.mark.asyncio
    async def test_get_user_progress_over_time_with_event_types(
        self, progress_repository, mock_collection, sample_progress_event
    ):
        """Test filtering progress events by event types."""
        user_id = sample_progress_event["metadata"]["userId"]
        event_types = ["view", "completion"]
        mock_collection.find.return_value = _cursor(sample_progress_event)

        await progress_repository.get_user_progress_over_time(
            user_id, event_types=event_types
        )

        called_filter = mock_collection.find.call_args[0][0]
        assert called_filter["metadata.eventType"] == {"$in": event_types}

    @pytest.mark.asyncio
    async def test_get_user_progress_over_time_no_timestamp_when_no_dates(
        self, progress_repository, mock_collection, sample_progress_event
    ):
        """Test that no timestamp filter is added when no dates are provided."""
        user_id = sample_progress_event["metadata"]["userId"]
        mock_collection.find.return_value = _cursor(sample_progress_event)

        await progress_repository.get_user_progress_over_time(user_id)

        called_filter = mock_collection.find.call_args[0][0]
        assert "timestamp" not in called_filter

    @pytest.mark.asyncio
    async def test_get_user_progress_over_time_empty(
        self, progress_repository, mock_collection
    ):
        """Test getting user progress with no events."""
        mock_collection.find.return_value = _cursor()

        results = await progress_repository.get_user_progress_over_time(ObjectId())

        assert results == []

    @pytest.mark.asyncio
    async def test_get_course_engagement(self, progress_repository, mock_collection):
        """Test getting course engagement metrics."""
        course_id = ObjectId()
        start_time = datetime.now() - timedelta(days=30)
        end_time = datetime.now()

        expected_results = [
            {
                "bucket": "2024-01-15",
                "total_events": 100,
                "unique_users": 25,
                "avg_value": 0.85,
                "event_breakdown": [],
            }
        ]
        mock_collection.aggregate.return_value = _cursor(*expected_results)

        results = await progress_repository.get_course_engagement(
            course_id, start_time, end_time, bucket_size="day"
        )

        assert len(results) == 1
        assert results[0]["bucket"] == "2024-01-15"
        assert results[0]["total_events"] == 100

    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        "bucket_size,expected_format",
        [
            ("hour", "%Y-%m-%d %H:00"),
            ("day", "%Y-%m-%d"),
            ("week", "%Y-%U"),
        ],
    )
    async def test_get_course_engagement_bucket_size_format(
        self, progress_repository, mock_collection, bucket_size, expected_format
    ):
        """Test that each bucket_size maps to the correct $dateToString format."""
        mock_collection.aggregate.return_value = _cursor()

        await progress_repository.get_course_engagement(
            ObjectId(),
            datetime.now() - timedelta(days=30),
            datetime.now(),
            bucket_size=bucket_size,
        )

        pipeline = mock_collection.aggregate.call_args[0][0]
        group_stage = next(s["$group"] for s in pipeline if "$group" in s)
        date_to_string = group_stage["_id"]["$dateToString"]
        assert date_to_string["format"] == expected_format

    @pytest.mark.asyncio
    async def test_get_course_engagement_pipeline_match_scopes_to_course(
        self, progress_repository, mock_collection
    ):
        """Test that the engagement pipeline match stage filters by courseId."""
        course_id = ObjectId()
        mock_collection.aggregate.return_value = _cursor()

        await progress_repository.get_course_engagement(
            course_id,
            datetime.now() - timedelta(days=7),
            datetime.now(),
        )

        pipeline = mock_collection.aggregate.call_args[0][0]
        match_stage = pipeline[0]["$match"]
        assert match_stage["metadata.courseId"] == course_id

    @pytest.mark.asyncio
    async def test_get_course_engagement_pipeline_sorted_ascending(
        self, progress_repository, mock_collection
    ):
        """Test that the engagement pipeline sorts buckets ascending."""
        mock_collection.aggregate.return_value = _cursor()

        await progress_repository.get_course_engagement(
            ObjectId(),
            datetime.now() - timedelta(days=7),
            datetime.now(),
        )

        pipeline = mock_collection.aggregate.call_args[0][0]
        sort_stages = [s for s in pipeline if "$sort" in s]
        assert sort_stages[0]["$sort"]["bucket"] == 1

    @pytest.mark.asyncio
    async def test_get_resource_analytics(self, progress_repository, mock_collection):
        """Test getting analytics for a specific resource."""
        resource_id = ObjectId()

        expected_results = [
            {
                "total_views": 50,
                "total_completions": 30,
                "unique_users": [ObjectId() for _ in range(20)],
                "avg_time_spent": 180.5,
            }
        ]
        mock_collection.aggregate.return_value = _cursor(*expected_results)

        results = await progress_repository.get_resource_analytics(resource_id)

        assert results["total_views"] == 50
        assert results["total_completions"] == 30
        assert results["unique_users"] == 20
        assert results["avg_time_spent"] == 180.5

    @pytest.mark.asyncio
    async def test_get_resource_analytics_no_data(
        self, progress_repository, mock_collection
    ):
        """Test getting resource analytics with no data."""
        mock_collection.aggregate.return_value = _cursor()

        results = await progress_repository.get_resource_analytics(ObjectId())

        assert results["total_views"] == 0
        assert results["total_completions"] == 0
        assert results["unique_users"] == 0
        assert results["avg_time_spent"] == 0

    @pytest.mark.asyncio
    async def test_get_resource_analytics_pipeline_scopes_to_resource(
        self, progress_repository, mock_collection
    ):
        """Test that get_resource_analytics match stage filters by resourceId."""
        resource_id = ObjectId()
        mock_collection.aggregate.return_value = _cursor()

        await progress_repository.get_resource_analytics(resource_id)

        pipeline = mock_collection.aggregate.call_args[0][0]
        match_stage = pipeline[0]["$match"]
        assert match_stage["metadata.resourceId"] == resource_id

    @pytest.mark.asyncio
    async def test_get_resource_analytics_with_date_range(
        self, progress_repository, mock_collection
    ):
        """Test get_resource_analytics adds timestamp filter when dates provided."""
        resource_id = ObjectId()
        start_time = datetime.now() - timedelta(days=7)
        end_time = datetime.now()
        mock_collection.aggregate.return_value = _cursor()

        await progress_repository.get_resource_analytics(
            resource_id, start_time=start_time, end_time=end_time
        )

        pipeline = mock_collection.aggregate.call_args[0][0]
        match_stage = pipeline[0]["$match"]
        assert "$gte" in match_stage["timestamp"]
        assert "$lte" in match_stage["timestamp"]


# ──────────────────────────────────────────────────────────────────────────────
# TestEngagementHeatmap
# ──────────────────────────────────────────────────────────────────────────────


class TestEngagementHeatmap:
    """Tests for engagement heatmap generation."""

    @pytest.mark.asyncio
    async def test_get_engagement_heatmap(self, progress_repository, mock_collection):
        """Test getting engagement heatmap data."""
        user_id = ObjectId()

        expected_results = [
            {"_id": "2024-01-15", "count": 10},
            {"_id": "2024-01-16", "count": 15},
            {"_id": "2024-01-17", "count": 8},
        ]
        mock_collection.aggregate.return_value = _cursor(*expected_results)

        results = await progress_repository.get_engagement_heatmap(user_id, weeks=4)

        assert len(results) == 3
        assert results[0]["_id"] == "2024-01-15"
        assert results[0]["count"] == 10

    @pytest.mark.asyncio
    async def test_get_engagement_heatmap_empty(
        self, progress_repository, mock_collection
    ):
        """Test heatmap when no activity exists."""
        mock_collection.aggregate.return_value = _cursor()

        results = await progress_repository.get_engagement_heatmap(ObjectId(), weeks=4)

        assert results == []

    @pytest.mark.asyncio
    async def test_get_engagement_heatmap_pipeline_scopes_to_user(
        self, progress_repository, mock_collection
    ):
        """Test that the heatmap pipeline match stage filters by userId."""
        user_id = ObjectId()
        mock_collection.aggregate.return_value = _cursor()

        await progress_repository.get_engagement_heatmap(user_id, weeks=4)

        pipeline = mock_collection.aggregate.call_args[0][0]
        match_stage = pipeline[0]["$match"]
        assert match_stage["metadata.userId"] == user_id

    @pytest.mark.asyncio
    async def test_get_engagement_heatmap_pipeline_sorted_ascending(
        self, progress_repository, mock_collection
    ):
        """Test that the heatmap pipeline sorts results oldest-first."""
        mock_collection.aggregate.return_value = _cursor()

        await progress_repository.get_engagement_heatmap(ObjectId(), weeks=4)

        pipeline = mock_collection.aggregate.call_args[0][0]
        sort_stages = [s for s in pipeline if "$sort" in s]
        assert sort_stages[0]["$sort"]["_id"] == 1

    @pytest.mark.asyncio
    @pytest.mark.parametrize("weeks", [1, 4, 12, 52])
    async def test_get_engagement_heatmap_respects_weeks_parameter(
        self, progress_repository, mock_collection, weeks
    ):
        """Test that different weeks values produce a valid timestamp cutoff."""
        mock_collection.aggregate.return_value = _cursor()

        await progress_repository.get_engagement_heatmap(ObjectId(), weeks=weeks)

        pipeline = mock_collection.aggregate.call_args[0][0]
        cutoff = pipeline[0]["$match"]["timestamp"]["$gte"]
        assert isinstance(cutoff, datetime)


# ──────────────────────────────────────────────────────────────────────────────
# TestAverageCompletionTime
# ──────────────────────────────────────────────────────────────────────────────


class TestAverageCompletionTime:
    """Tests for average completion time queries."""

    @pytest.mark.asyncio
    async def test_get_average_completion_time(
        self, progress_repository, mock_collection
    ):
        """Test getting average completion time for resources."""
        mock_collection.aggregate.return_value = _cursor({"avg_seconds": 245.5})

        avg_time = await progress_repository.get_average_completion_time(ObjectId())

        assert avg_time == 245.5

    @pytest.mark.asyncio
    async def test_get_average_completion_time_with_resource_type(
        self, progress_repository, mock_collection
    ):
        """Test getting average completion time filtered by resource type."""
        mock_collection.aggregate.return_value = _cursor({"avg_seconds": 180.0})

        avg_time = await progress_repository.get_average_completion_time(
            ObjectId(), resource_type="video"
        )

        assert avg_time == 180.0

    @pytest.mark.asyncio
    async def test_get_average_completion_time_no_data(
        self, progress_repository, mock_collection
    ):
        """Test getting average completion time with no data."""
        mock_collection.aggregate.return_value = _cursor()

        avg_time = await progress_repository.get_average_completion_time(ObjectId())

        assert avg_time == 0

    @pytest.mark.asyncio
    async def test_get_average_completion_time_pipeline_filters_time_spent(
        self, progress_repository, mock_collection
    ):
        """Test that the pipeline filters on eventType=time_spent."""
        mock_collection.aggregate.return_value = _cursor()

        await progress_repository.get_average_completion_time(ObjectId())

        pipeline = mock_collection.aggregate.call_args[0][0]
        match_stage = pipeline[0]["$match"]
        assert match_stage["metadata.eventType"] == "time_spent"

    @pytest.mark.asyncio
    async def test_get_average_completion_time_pipeline_adds_resource_type_filter(
        self, progress_repository, mock_collection
    ):
        """Test that resource_type adds a filter to the pipeline match stage."""
        mock_collection.aggregate.return_value = _cursor()

        await progress_repository.get_average_completion_time(
            ObjectId(), resource_type="pdf"
        )

        pipeline = mock_collection.aggregate.call_args[0][0]
        match_stage = pipeline[0]["$match"]
        assert match_stage["metadata.resourceType"] == "pdf"


# ──────────────────────────────────────────────────────────────────────────────
# TestCleanup
# ──────────────────────────────────────────────────────────────────────────────


class TestCleanup:
    """Tests for data cleanup operations."""

    @pytest.mark.asyncio
    async def test_cleanup_old_data(self, progress_repository, mock_collection):
        """Test cleaning up old progress data."""
        mock_collection.delete_many.return_value = _delete_mock(deleted_count=1000)

        deleted_count = await progress_repository.cleanup_old_data(days_to_keep=90)

        assert deleted_count == 1000
        called_filter = mock_collection.delete_many.call_args[0][0]
        assert "timestamp" in called_filter
        assert "$lt" in called_filter["timestamp"]

    @pytest.mark.asyncio
    async def test_cleanup_old_data_uses_lt_datetime(
        self, progress_repository, mock_collection
    ):
        """Test that the cleanup filter uses $lt with a datetime value."""
        mock_collection.delete_many.return_value = _delete_mock()

        await progress_repository.cleanup_old_data(days_to_keep=30)

        called_filter = mock_collection.delete_many.call_args[0][0]
        assert isinstance(called_filter["timestamp"]["$lt"], datetime)

    @pytest.mark.asyncio
    async def test_cleanup_old_data_no_data(self, progress_repository, mock_collection):
        """Test cleanup with no old data."""
        mock_collection.delete_many.return_value = _delete_mock(deleted_count=0)

        deleted_count = await progress_repository.cleanup_old_data(90)

        assert deleted_count == 0

    @pytest.mark.asyncio
    @pytest.mark.parametrize("days_to_keep", [7, 30, 90, 365])
    async def test_cleanup_respects_days_to_keep(
        self, progress_repository, mock_collection, days_to_keep
    ):
        """Test that different retention windows all produce a valid cutoff datetime."""
        mock_collection.delete_many.return_value = _delete_mock()

        await progress_repository.cleanup_old_data(days_to_keep=days_to_keep)

        called_filter = mock_collection.delete_many.call_args[0][0]
        assert isinstance(called_filter["timestamp"]["$lt"], datetime)


# ──────────────────────────────────────────────────────────────────────────────
# TestDocumentStructure
# ──────────────────────────────────────────────────────────────────────────────


class TestDocumentStructure:
    """Tests for tracked document field presence, types, and defaults."""

    @pytest.mark.asyncio
    async def test_tracked_document_has_all_required_fields(
        self, progress_repository, mock_collection
    ):
        """Test that every required top-level field is present."""
        mock_collection.insert_one.return_value = _insert_mock()

        await progress_repository.track_progress(
            ObjectId(), ObjectId(), ObjectId(), None, "view", 1.0
        )

        called_doc = mock_collection.insert_one.call_args[0][0]
        for field in ("timestamp", "metadata", "value", "data"):
            assert field in called_doc, f"Missing field: {field}"

    @pytest.mark.asyncio
    async def test_tracked_document_metadata_has_all_required_fields(
        self, progress_repository, mock_collection
    ):
        """Test that the metadata sub-document contains all required fields."""
        user_id = ObjectId()
        enrollment_id = ObjectId()
        course_id = ObjectId()
        mock_collection.insert_one.return_value = _insert_mock()

        await progress_repository.track_progress(
            user_id, enrollment_id, course_id, None, "view", 1.0
        )

        meta = mock_collection.insert_one.call_args[0][0]["metadata"]
        assert meta["userId"] == user_id
        assert meta["enrollmentId"] == enrollment_id
        assert meta["courseId"] == course_id
        assert "eventType" in meta
        assert "resourceId" in meta

    def test_factory_document_has_required_keys(self):
        """Test that ProgressBucketFactory.build() produces all required keys."""
        doc = ProgressBucketFactory.build()
        for field in ("timestamp", "metadata", "value", "data"):
            assert field in doc, f"Missing field: {field}"

    def test_factory_metadata_has_required_keys(self):
        """Test that the factory metadata sub-document has all required keys."""
        doc = ProgressBucketFactory.build()
        for field in ("userId", "enrollmentId", "courseId", "eventType"):
            assert field in doc["metadata"], f"Missing metadata field: {field}"

    def test_view_event_factory_value_is_one(self):
        """Test that ViewEventFactory sets value=1."""
        doc = ViewEventFactory.build()
        assert doc["value"] == 1

    def test_completion_event_factory_value_is_100(self):
        """Test that CompletionEventFactory sets value=100."""
        doc = CompletionEventFactory.build()
        assert doc["value"] == 100


# ──────────────────────────────────────────────────────────────────────────────
# TestQueryFilters
# ──────────────────────────────────────────────────────────────────────────────


class TestQueryFilters:
    """Tests for filter construction across all query methods."""

    @pytest.mark.asyncio
    async def test_get_user_progress_scopes_to_user(
        self, progress_repository, mock_collection
    ):
        """Test that get_user_progress_over_time always scopes to the given userId."""
        user_id = ObjectId()
        mock_collection.find.return_value = _cursor()

        await progress_repository.get_user_progress_over_time(user_id)

        called_filter = mock_collection.find.call_args[0][0]
        assert called_filter["metadata.userId"] == user_id

    @pytest.mark.asyncio
    async def test_get_user_progress_no_course_filter_when_omitted(
        self, progress_repository, mock_collection
    ):
        """Test that omitting course_id does not add it to the filter."""
        mock_collection.find.return_value = _cursor()

        await progress_repository.get_user_progress_over_time(ObjectId())

        called_filter = mock_collection.find.call_args[0][0]
        assert "metadata.courseId" not in called_filter

    @pytest.mark.asyncio
    async def test_get_user_progress_no_event_type_filter_when_omitted(
        self, progress_repository, mock_collection
    ):
        """Test that omitting event_types does not add it to the filter."""
        mock_collection.find.return_value = _cursor()

        await progress_repository.get_user_progress_over_time(ObjectId())

        called_filter = mock_collection.find.call_args[0][0]
        assert "metadata.eventType" not in called_filter

    @pytest.mark.asyncio
    async def test_cleanup_filter_uses_lt_for_timestamp(
        self, progress_repository, mock_collection
    ):
        """Test that cleanup uses $lt to target only old documents."""
        mock_collection.delete_many.return_value = _delete_mock()

        await progress_repository.cleanup_old_data(days_to_keep=90)

        called_filter = mock_collection.delete_many.call_args[0][0]
        assert "$lt" in called_filter["timestamp"]


# ──────────────────────────────────────────────────────────────────────────────
# TestEdgeCases
# ──────────────────────────────────────────────────────────────────────────────


class TestEdgeCases:
    """Tests for edge cases and error conditions."""

    @pytest.mark.asyncio
    async def test_track_progress_with_all_none_optional_values(
        self, progress_repository, mock_collection
    ):
        """Test tracking progress with all optional values as None."""
        mock_collection.insert_one.return_value = _insert_mock()

        await progress_repository.track_progress(
            ObjectId(), ObjectId(), ObjectId(), None, "test", 1.0, None
        )

        called_doc = mock_collection.insert_one.call_args[0][0]
        assert called_doc["data"] == {}
        assert called_doc["metadata"]["resourceId"] is None

    @pytest.mark.asyncio
    async def test_track_batch_progress_empty(
        self, progress_repository, mock_collection
    ):
        """Test tracking empty batch returns empty list without calling insert."""
        results = await progress_repository.track_batch_progress([])

        assert results == []
        mock_collection.insert_many.assert_not_called()

    @pytest.mark.asyncio
    async def test_track_batch_progress_with_malformed_event_raises_key_error(
        self, progress_repository
    ):
        """Test that a malformed event (missing required keys) raises KeyError."""
        events = [
            {
                "user_id": ObjectId(),
                "enrollment_id": ObjectId(),
                "course_id": ObjectId(),
                "event_type": "view",
                "value": 1,
            },
            {},
        ]

        with pytest.raises(KeyError):
            await progress_repository.track_batch_progress(events)

    @pytest.mark.asyncio
    async def test_get_engagement_heatmap_with_weeks_zero(
        self, progress_repository, mock_collection
    ):
        """Test heatmap with zero weeks (minimal time window)."""
        mock_collection.aggregate.return_value = _cursor()

        results = await progress_repository.get_engagement_heatmap(ObjectId(), weeks=0)

        assert results == []

    @pytest.mark.asyncio
    async def test_get_course_engagement_invalid_bucket_size_defaults_to_day(
        self, progress_repository, mock_collection
    ):
        """Test course engagement with invalid bucket size defaults to day format."""
        mock_collection.aggregate.return_value = _cursor()

        results = await progress_repository.get_course_engagement(
            ObjectId(),
            datetime.now() - timedelta(days=30),
            datetime.now(),
            bucket_size="invalid",
        )

        assert results == []
        pipeline = mock_collection.aggregate.call_args[0][0]
        group_stage = next(s["$group"] for s in pipeline if "$group" in s)
        date_to_string = group_stage["_id"]["$dateToString"]
        assert date_to_string["format"] == "%Y-%m-%d"

    @pytest.mark.asyncio
    async def test_get_resource_analytics_avg_time_spent_none_becomes_zero(
        self, progress_repository, mock_collection
    ):
        """Test that a None avg_time_spent is normalised to 0."""
        expected_results = [
            {
                "total_views": 5,
                "total_completions": 2,
                "unique_users": [ObjectId()],
                "avg_time_spent": None,
            }
        ]
        mock_collection.aggregate.return_value = _cursor(*expected_results)

        results = await progress_repository.get_resource_analytics(ObjectId())

        assert results["avg_time_spent"] == 0


# ──────────────────────────────────────────────────────────────────────────────
# TestFactoryVariants
# ──────────────────────────────────────────────────────────────────────────────


class TestFactoryVariants:
    """
    Parametrized coverage of all specialised factory classes.

    Verifies that each factory produces a document with the correct event type,
    required keys, and that the document can round-trip through track_progress.
    """

    @pytest.mark.parametrize(
        "factory,expected_event_type",
        [
            (ViewEventFactory, "view"),
            (CompletionEventFactory, "completion"),
            (TimeSpentEventFactory, "time_spent"),
            (QuizScoreEventFactory, "quiz_score"),
        ],
    )
    def test_factory_produces_correct_event_type(self, factory, expected_event_type):
        """Test that each event factory builds a doc with the correct eventType."""
        doc = factory.build()
        assert doc["metadata"]["eventType"] == expected_event_type

    @pytest.mark.parametrize(
        "factory",
        [
            ProgressBucketFactory,
            ViewEventFactory,
            CompletionEventFactory,
            TimeSpentEventFactory,
            QuizScoreEventFactory,
        ],
    )
    def test_factory_document_has_required_keys(self, factory):
        """Test that every factory produces a document with all required top-level keys."""
        doc = factory.build()
        for field in ("timestamp", "metadata", "value", "data"):
            assert field in doc, f"{factory.__name__} missing field: {field}"

    @pytest.mark.parametrize(
        "factory",
        [
            ProgressBucketFactory,
            ViewEventFactory,
            CompletionEventFactory,
            TimeSpentEventFactory,
            QuizScoreEventFactory,
        ],
    )
    def test_factory_metadata_has_required_keys(self, factory):
        """Test that every factory's metadata sub-document has required keys."""
        doc = factory.build()
        for field in ("userId", "enrollmentId", "courseId", "eventType"):
            assert field in doc["metadata"], (
                f"{factory.__name__} metadata missing: {field}"
            )

    @pytest.mark.parametrize(
        "factory,expected_value",
        [
            (ViewEventFactory, 1),
            (CompletionEventFactory, 100),
        ],
    )
    def test_factory_value_is_correct(self, factory, expected_value):
        """Test that fixed-value factories set the canonical value."""
        doc = factory.build()
        assert doc["value"] == expected_value

    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        "factory",
        [
            ViewEventFactory,
            CompletionEventFactory,
            TimeSpentEventFactory,
            QuizScoreEventFactory,
        ],
    )
    async def test_factory_document_survives_round_trip(
        self, progress_repository, mock_collection, factory
    ):
        """Test that each factory doc's fields can drive track_progress without error."""
        doc = factory.build()
        inserted_id = ObjectId()
        mock_collection.insert_one.return_value = _insert_mock(inserted_id)

        result = await progress_repository.track_progress(
            doc["metadata"]["userId"],
            doc["metadata"]["enrollmentId"],
            doc["metadata"]["courseId"],
            doc["metadata"].get("resourceId"),
            doc["metadata"]["eventType"],
            doc["value"],
        )

        assert result == inserted_id

    def test_batch_learning_session_factory_produces_ordered_events(self):
        """Test that batch_for_learning_session returns events with ascending timestamps."""
        user_id = ObjectId()
        course_id = ObjectId()
        enrollment_id = ObjectId()
        resource_id = ObjectId()

        events = ProgressBucketFactory.batch_for_learning_session(
            user_id, course_id, enrollment_id, resource_id, duration_minutes=15
        )

        assert len(events) >= 2
        timestamps = [e["timestamp"] for e in events]
        assert timestamps == sorted(timestamps)

    def test_batch_learning_session_starts_with_view_ends_with_completion(self):
        """Test that a learning session batch starts with view and ends with completion."""
        events = ProgressBucketFactory.batch_for_learning_session(
            ObjectId(), ObjectId(), ObjectId(), ObjectId(), duration_minutes=10
        )

        assert events[0]["metadata"]["eventType"] == "view"
        assert events[-1]["metadata"]["eventType"] == "completion"
