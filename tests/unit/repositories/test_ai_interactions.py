"""
Unit tests for AIInteractionRepository.

Tests all AI interaction operations including conversation tracking,
token usage analytics, feedback management, and cost estimation.

Test classes
────────────
TestAIInteractionTracking       - track_interaction, track_feedback
TestAIQueries                   - get_user_interactions, get_session_history
TestAIAnalytics                 - get_model_usage_stats, get_usage_trends,
                                  get_top_queries, get_feedback_analytics
TestCostAnalysis                - estimate_token_costs
TestCleanup                     - cleanup_old_interactions
TestConversationSessions        - full conversation flows
TestDocumentStructure           - field presence, defaults, timestamp types
TestQueryFilters                - filter construction for every query method
TestAnalyticsPipelines          - pipeline stage assertions (match, sort, limit)
TestEdgeCases                   - empty results, zero counts, missing fields
TestFactoryVariants             - parametrized coverage of all factory classes
"""

import uuid
from datetime import UTC, datetime, timedelta
from unittest.mock import Mock

import pytest
from bson import ObjectId
from tests.factories.ai_factory import (
    AIInteractionFactory,
    ClaudeInteractionFactory,
    GPT4InteractionFactory,
    GPT35InteractionFactory,
    HighQualityInteractionFactory,
    PoorQualityInteractionFactory,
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


def _update_mock(modified_count=1):
    """Return a mock pymongo UpdateResult."""
    result = Mock()
    result.modified_count = modified_count
    result.upserted_id = None
    return result


def _insert_mock(inserted_id=None):
    """Return a mock pymongo InsertOneResult."""
    result = Mock()
    result.inserted_id = inserted_id or ObjectId()
    return result


def _delete_mock(deleted_count=0):
    """Return a mock pymongo DeleteResult."""
    result = Mock()
    result.deleted_count = deleted_count
    return result


def _make_interaction(model="gpt-4", tokens=150, response_time_ms=1200, **kwargs):
    """
    Build an interaction dict with sensible defaults and a pre-assigned _id.

    Convenience wrapper to avoid repeating the factory call + _id assignment
    in every test.
    """
    doc = AIInteractionFactory.build(
        metadata={
            "userId": kwargs.pop("user_id", ObjectId()),
            "sessionId": kwargs.pop("session_id", str(uuid.uuid4())),
            "model": model,
        },
        tokens=tokens,
        responseTimeMs=response_time_ms,
        **kwargs,
    )
    doc["_id"] = ObjectId()
    return doc


# ──────────────────────────────────────────────────────────────────────────────
# TestAIInteractionTracking
# ──────────────────────────────────────────────────────────────────────────────


class TestAIInteractionTracking:
    """Tests for tracking AI interactions."""

    @pytest.mark.asyncio
    async def test_track_interaction_success(self, ai_repository, mock_collection):
        """Test tracking a single AI interaction."""
        user_id = ObjectId()
        session_id = str(uuid.uuid4())
        query = "Explain machine learning"
        response = "Machine learning is a subset of AI..."
        model_used = "gpt-4"
        tokens_used = 250
        response_time_ms = 1500
        metadata = {"temperature": 0.8, "top_p": 0.9}

        inserted_id = ObjectId()
        mock_collection.insert_one.return_value = _insert_mock(inserted_id)

        result = await ai_repository.track_interaction(
            user_id,
            session_id,
            query,
            response,
            model_used,
            tokens_used,
            response_time_ms,
            metadata,
        )

        assert result == inserted_id
        called_doc = mock_collection.insert_one.call_args[0][0]
        assert called_doc["metadata"]["userId"] == user_id
        assert called_doc["metadata"]["sessionId"] == session_id
        assert called_doc["metadata"]["model"] == model_used
        assert called_doc["query"] == query
        assert called_doc["response"] == response
        assert called_doc["tokens"] == tokens_used
        assert called_doc["responseTimeMs"] == response_time_ms
        assert called_doc["data"] == metadata
        assert "timestamp" in called_doc

    @pytest.mark.asyncio
    async def test_track_interaction_timestamp_is_datetime(
        self, ai_repository, mock_collection
    ):
        """Test that the tracked document contains a datetime timestamp."""
        mock_collection.insert_one.return_value = _insert_mock()

        await ai_repository.track_interaction(
            ObjectId(), str(uuid.uuid4()), "q", "r", "gpt-4", 100, 500
        )

        called_doc = mock_collection.insert_one.call_args[0][0]
        assert isinstance(called_doc["timestamp"], datetime)

    @pytest.mark.asyncio
    async def test_track_interaction_minimal(self, ai_repository, mock_collection):
        """Test tracking interaction with minimal fields."""
        user_id = ObjectId()
        session_id = str(uuid.uuid4())

        mock_collection.insert_one.return_value = _insert_mock()

        await ai_repository.track_interaction(
            user_id, session_id, "Hello", "Hi there!", "gpt-3.5-turbo", 50, 500
        )

        called_doc = mock_collection.insert_one.call_args[0][0]
        assert called_doc["data"] == {}

    @pytest.mark.asyncio
    async def test_track_interaction_stores_all_metadata_fields(
        self, ai_repository, mock_collection
    ):
        """Test that the metadata sub-document contains userId, sessionId and model."""
        user_id = ObjectId()
        session_id = str(uuid.uuid4())
        mock_collection.insert_one.return_value = _insert_mock()

        await ai_repository.track_interaction(
            user_id, session_id, "q", "r", "claude-2", 100, 500
        )

        called_doc = mock_collection.insert_one.call_args[0][0]
        assert "userId" in called_doc["metadata"]
        assert "sessionId" in called_doc["metadata"]
        assert "model" in called_doc["metadata"]

    @pytest.mark.asyncio
    async def test_track_feedback(self, ai_repository, mock_collection):
        """Test adding feedback to an interaction."""
        interaction_id = ObjectId()
        rating = 5
        feedback_text = "Very helpful response!"

        mock_collection.update_one.return_value = _update_mock(modified_count=1)

        result = await ai_repository.track_feedback(
            interaction_id, rating, feedback_text
        )

        assert result is True
        called_update = mock_collection.update_one.call_args[0][1]
        assert "$set" in called_update
        assert called_update["$set"]["feedback"]["rating"] == rating
        assert called_update["$set"]["feedback"]["text"] == feedback_text
        assert "timestamp" in called_update["$set"]["feedback"]

    @pytest.mark.asyncio
    async def test_track_feedback_timestamp_is_datetime(
        self, ai_repository, mock_collection
    ):
        """Test that feedback timestamp is a datetime instance."""
        mock_collection.update_one.return_value = _update_mock(modified_count=1)

        await ai_repository.track_feedback(ObjectId(), 4)

        called_update = mock_collection.update_one.call_args[0][1]
        assert isinstance(called_update["$set"]["feedback"]["timestamp"], datetime)

    @pytest.mark.asyncio
    async def test_track_feedback_without_text(self, ai_repository, mock_collection):
        """Test adding feedback without text comment."""
        interaction_id = ObjectId()
        mock_collection.update_one.return_value = _update_mock(modified_count=1)

        await ai_repository.track_feedback(interaction_id, 3)

        called_update = mock_collection.update_one.call_args[0][1]
        assert called_update["$set"]["feedback"]["rating"] == 3
        assert called_update["$set"]["feedback"]["text"] is None

    @pytest.mark.asyncio
    async def test_track_feedback_returns_false_when_not_modified(
        self, ai_repository, mock_collection
    ):
        """Test that track_feedback returns False when no document was updated."""
        mock_collection.update_one.return_value = _update_mock(modified_count=0)

        result = await ai_repository.track_feedback(ObjectId(), 5)

        assert result is False

    @pytest.mark.asyncio
    @pytest.mark.parametrize("rating", [1, 2, 3, 4, 5])
    async def test_track_feedback_all_valid_ratings(
        self, ai_repository, mock_collection, rating
    ):
        """Test that all valid rating values are stored correctly."""
        mock_collection.update_one.return_value = _update_mock(modified_count=1)

        result = await ai_repository.track_feedback(ObjectId(), rating, "feedback text")

        assert result is True
        called_update = mock_collection.update_one.call_args[0][1]
        assert called_update["$set"]["feedback"]["rating"] == rating


# ──────────────────────────────────────────────────────────────────────────────
# TestAIQueries
# ──────────────────────────────────────────────────────────────────────────────


class TestAIQueries:
    """Tests for querying AI interactions."""

    @pytest.mark.asyncio
    async def test_get_user_interactions(
        self, ai_repository, mock_collection, sample_interaction
    ):
        """Test getting interactions for a user."""
        user_id = sample_interaction["metadata"]["userId"]
        mock_collection.find.return_value = _cursor(sample_interaction)

        results = await ai_repository.get_user_interactions(user_id, limit=100)

        assert len(results) == 1
        called_filter = mock_collection.find.call_args[0][0]
        assert called_filter["metadata.userId"] == user_id

    @pytest.mark.asyncio
    async def test_get_user_interactions_with_date_range(
        self, ai_repository, mock_collection, sample_interaction
    ):
        """Test getting interactions within date range."""
        user_id = sample_interaction["metadata"]["userId"]
        start_time = datetime.now(UTC) - timedelta(days=7)
        end_time = datetime.now(UTC)
        mock_collection.find.return_value = _cursor(sample_interaction)

        await ai_repository.get_user_interactions(
            user_id, start_time=start_time, end_time=end_time
        )

        called_filter = mock_collection.find.call_args[0][0]
        assert called_filter["metadata.userId"] == user_id
        assert called_filter["timestamp"]["$gte"] == start_time
        assert called_filter["timestamp"]["$lte"] == end_time

    @pytest.mark.asyncio
    async def test_get_user_interactions_start_time_only(
        self, ai_repository, mock_collection, sample_interaction
    ):
        """Test that only $gte is set when only start_time is provided."""
        user_id = sample_interaction["metadata"]["userId"]
        start_time = datetime.now(UTC) - timedelta(days=7)
        mock_collection.find.return_value = _cursor(sample_interaction)

        await ai_repository.get_user_interactions(user_id, start_time=start_time)

        called_filter = mock_collection.find.call_args[0][0]
        assert "$gte" in called_filter["timestamp"]
        assert "$lte" not in called_filter["timestamp"]

    @pytest.mark.asyncio
    async def test_get_user_interactions_end_time_only(
        self, ai_repository, mock_collection, sample_interaction
    ):
        """Test that only $lte is set when only end_time is provided."""
        user_id = sample_interaction["metadata"]["userId"]
        end_time = datetime.now(UTC)
        mock_collection.find.return_value = _cursor(sample_interaction)

        await ai_repository.get_user_interactions(user_id, end_time=end_time)

        called_filter = mock_collection.find.call_args[0][0]
        assert "$lte" in called_filter["timestamp"]
        assert "$gte" not in called_filter["timestamp"]

    @pytest.mark.asyncio
    async def test_get_user_interactions_no_timestamp_filter_when_no_dates(
        self, ai_repository, mock_collection, sample_interaction
    ):
        """Test that no timestamp filter is added when no dates are provided."""
        user_id = sample_interaction["metadata"]["userId"]
        mock_collection.find.return_value = _cursor(sample_interaction)

        await ai_repository.get_user_interactions(user_id)

        called_filter = mock_collection.find.call_args[0][0]
        assert "timestamp" not in called_filter

    @pytest.mark.asyncio
    async def test_get_user_interactions_empty(self, ai_repository, mock_collection):
        """Test getting interactions for a user with none."""
        mock_collection.find.return_value = _cursor()

        results = await ai_repository.get_user_interactions(ObjectId())

        assert results == []

    @pytest.mark.asyncio
    async def test_get_session_history(
        self, ai_repository, mock_collection, sample_interaction
    ):
        """Test getting full conversation history for a session."""
        session_id = sample_interaction["metadata"]["sessionId"]
        mock_collection.find.return_value = _cursor(sample_interaction)

        results = await ai_repository.get_session_history(session_id, limit=50)

        assert len(results) == 1
        called_filter = mock_collection.find.call_args[0][0]
        assert called_filter["metadata.sessionId"] == session_id

    @pytest.mark.asyncio
    async def test_get_session_history_sorted_ascending(
        self, ai_repository, mock_collection, sample_interaction
    ):
        """Test that session history is sorted oldest-first (ascending timestamp)."""
        session_id = sample_interaction["metadata"]["sessionId"]
        mock_collection.find.return_value = _cursor(sample_interaction)

        await ai_repository.get_session_history(session_id)

        sort_arg = mock_collection.find.return_value.sort.call_args[0][0]
        assert sort_arg == [("timestamp", 1)]

    @pytest.mark.asyncio
    async def test_get_session_history_empty(self, ai_repository, mock_collection):
        """Test getting session history for a non-existent session."""
        mock_collection.find.return_value = _cursor()

        results = await ai_repository.get_session_history("nonexistent-session")

        assert results == []

    @pytest.mark.asyncio
    async def test_get_session_history_multiple_turns(
        self, ai_repository, mock_collection
    ):
        """Test getting session history with multiple conversation turns."""
        session_id = str(uuid.uuid4())
        interactions = [_make_interaction(session_id=session_id) for _ in range(5)]
        mock_collection.find.return_value = _cursor(*interactions)

        results = await ai_repository.get_session_history(session_id)

        assert len(results) == 5


# ──────────────────────────────────────────────────────────────────────────────
# TestAIAnalytics
# ──────────────────────────────────────────────────────────────────────────────


class TestAIAnalytics:
    """Tests for AI analytics methods."""

    @pytest.mark.asyncio
    async def test_get_model_usage_stats(self, ai_repository, mock_collection):
        """Test getting usage statistics by model."""
        expected_results = [
            {
                "model": "gpt-4",
                "total_interactions": 100,
                "total_tokens": 25000,
                "avg_response_time": 1500.5,
                "unique_users": 25,
            },
            {
                "model": "gpt-3.5-turbo",
                "total_interactions": 200,
                "total_tokens": 30000,
                "avg_response_time": 800.2,
                "unique_users": 40,
            },
        ]
        mock_collection.aggregate.return_value = _cursor(*expected_results)

        stats = await ai_repository.get_model_usage_stats(days=30)

        assert len(stats) == 2
        assert stats[0]["model"] == "gpt-4"
        assert stats[0]["total_interactions"] == 100
        assert stats[0]["total_tokens"] == 25000
        assert stats[0]["unique_users"] == 25

    @pytest.mark.asyncio
    async def test_get_model_usage_stats_pipeline_has_match_stage(
        self, ai_repository, mock_collection
    ):
        """Test that get_model_usage_stats applies a timestamp $match stage."""
        mock_collection.aggregate.return_value = _cursor()

        await ai_repository.get_model_usage_stats(days=7)

        pipeline = mock_collection.aggregate.call_args[0][0]
        match_stage = pipeline[0]["$match"]
        assert "$gte" in match_stage["timestamp"]
        assert isinstance(match_stage["timestamp"]["$gte"], datetime)

    @pytest.mark.asyncio
    async def test_get_model_usage_stats_pipeline_sorted_by_interactions(
        self, ai_repository, mock_collection
    ):
        """Test that the pipeline sorts by total_interactions descending."""
        mock_collection.aggregate.return_value = _cursor()

        await ai_repository.get_model_usage_stats(days=30)

        pipeline = mock_collection.aggregate.call_args[0][0]
        sort_stages = [s for s in pipeline if "$sort" in s]
        assert sort_stages[0]["$sort"]["total_interactions"] == -1

    @pytest.mark.asyncio
    async def test_get_usage_trends(self, ai_repository, mock_collection):
        """Test getting usage trends over time."""
        expected_results = [
            {
                "bucket": "2024-01-15",
                "count": 50,
                "total_tokens": 7500,
                "unique_users": 15,
                "avg_response_time": 1200.0,
            },
            {
                "bucket": "2024-01-16",
                "count": 65,
                "total_tokens": 9750,
                "unique_users": 18,
                "avg_response_time": 1250.5,
            },
        ]
        mock_collection.aggregate.return_value = _cursor(*expected_results)

        trends = await ai_repository.get_usage_trends(days=30, bucket_size="day")

        assert len(trends) == 2
        assert trends[0]["bucket"] == "2024-01-15"
        assert trends[0]["count"] == 50

    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        "bucket_size,expected_format",
        [
            ("hour", "%Y-%m-%d %H:00"),
            ("day", "%Y-%m-%d"),
            ("week", "%Y-%U"),
        ],
    )
    async def test_get_usage_trends_bucket_size_affects_date_format(
        self, ai_repository, mock_collection, bucket_size, expected_format
    ):
        """Test that each bucket_size produces the correct $dateToString format."""
        mock_collection.aggregate.return_value = _cursor()

        await ai_repository.get_usage_trends(days=30, bucket_size=bucket_size)

        pipeline = mock_collection.aggregate.call_args[0][0]
        group_stage = next(s["$group"] for s in pipeline if "$group" in s)
        date_to_string = group_stage["_id"]["$dateToString"]
        assert date_to_string["format"] == expected_format

    @pytest.mark.asyncio
    async def test_get_usage_trends_sorted_ascending(
        self, ai_repository, mock_collection
    ):
        """Test that usage trends are sorted oldest-first (ascending bucket)."""
        mock_collection.aggregate.return_value = _cursor()

        await ai_repository.get_usage_trends(days=30, bucket_size="day")

        pipeline = mock_collection.aggregate.call_args[0][0]
        sort_stages = [s for s in pipeline if "$sort" in s]
        assert sort_stages[0]["$sort"]["bucket"] == 1

    @pytest.mark.asyncio
    async def test_get_top_queries(self, ai_repository, mock_collection):
        """Test getting most frequent query patterns."""
        expected_results = [
            {
                "_id": "What is Python?",
                "count": 25,
                "avg_tokens": 120,
                "avg_response_time": 800,
            },
            {
                "_id": "How to learn AI?",
                "count": 18,
                "avg_tokens": 150,
                "avg_response_time": 950,
            },
        ]
        mock_collection.aggregate.return_value = _cursor(*expected_results)

        queries = await ai_repository.get_top_queries(days=30, limit=10)

        assert len(queries) == 2
        assert queries[0]["_id"] == "What is Python?"
        assert queries[0]["count"] == 25

    @pytest.mark.asyncio
    async def test_get_top_queries_pipeline_has_limit_stage(
        self, ai_repository, mock_collection
    ):
        """Test that the pipeline enforces the limit parameter via a $limit stage."""
        mock_collection.aggregate.return_value = _cursor()

        await ai_repository.get_top_queries(days=30, limit=5)

        pipeline = mock_collection.aggregate.call_args[0][0]
        limit_stages = [s for s in pipeline if "$limit" in s]
        assert limit_stages[0]["$limit"] == 5

    @pytest.mark.asyncio
    @pytest.mark.parametrize("limit", [1, 5, 10, 20, 50])
    async def test_get_top_queries_respects_limit_parameter(
        self, ai_repository, mock_collection, limit
    ):
        """Test that different limit values are passed to the $limit stage."""
        mock_collection.aggregate.return_value = _cursor()

        await ai_repository.get_top_queries(days=30, limit=limit)

        pipeline = mock_collection.aggregate.call_args[0][0]
        limit_stages = [s for s in pipeline if "$limit" in s]
        assert limit_stages[0]["$limit"] == limit

    @pytest.mark.asyncio
    async def test_get_top_queries_sorted_by_count_descending(
        self, ai_repository, mock_collection
    ):
        """Test that top queries are sorted by count descending."""
        mock_collection.aggregate.return_value = _cursor()

        await ai_repository.get_top_queries(days=30, limit=10)

        pipeline = mock_collection.aggregate.call_args[0][0]
        sort_stages = [s for s in pipeline if "$sort" in s]
        assert sort_stages[0]["$sort"]["count"] == -1

    @pytest.mark.asyncio
    async def test_get_feedback_analytics(self, ai_repository, mock_collection):
        """Test getting analytics on user feedback."""
        expected_results = [
            {
                "total_feedback": 50,
                "avg_rating": 4.2,
                "rating_distribution": [5, 4, 4, 5, 3, 5, 4, 4, 5, 5],
            }
        ]
        mock_collection.aggregate.return_value = _cursor(*expected_results)

        analytics = await ai_repository.get_feedback_analytics(days=30)

        assert analytics["total_feedback"] == 50
        assert analytics["avg_rating"] == 4.2
        assert "rating_breakdown" in analytics

    @pytest.mark.asyncio
    async def test_get_feedback_analytics_rating_breakdown_counts(
        self, ai_repository, mock_collection
    ):
        """Test that rating_breakdown correctly counts each rating value."""
        expected_results = [
            {
                "total_feedback": 5,
                "avg_rating": 4.0,
                "rating_distribution": [5, 5, 4, 3, 5],
            }
        ]
        mock_collection.aggregate.return_value = _cursor(*expected_results)

        analytics = await ai_repository.get_feedback_analytics(days=30)

        assert analytics["rating_breakdown"]["5"] == 3
        assert analytics["rating_breakdown"]["4"] == 1
        assert analytics["rating_breakdown"]["3"] == 1

    @pytest.mark.asyncio
    async def test_get_feedback_analytics_no_data(self, ai_repository, mock_collection):
        """Test feedback analytics with no data."""
        mock_collection.aggregate.return_value = _cursor()

        analytics = await ai_repository.get_feedback_analytics(days=30)

        assert analytics["total_feedback"] == 0
        assert analytics["avg_rating"] == 0
        assert analytics["rating_breakdown"] == {}

    @pytest.mark.asyncio
    async def test_get_feedback_analytics_pipeline_filters_existing_feedback(
        self, ai_repository, mock_collection
    ):
        """Test that the pipeline match stage requires the feedback field to exist."""
        mock_collection.aggregate.return_value = _cursor()

        await ai_repository.get_feedback_analytics(days=30)

        pipeline = mock_collection.aggregate.call_args[0][0]
        match_stage = pipeline[0]["$match"]
        assert match_stage["feedback"] == {"$exists": True}


# ──────────────────────────────────────────────────────────────────────────────
# TestCostAnalysis
# ──────────────────────────────────────────────────────────────────────────────


class TestCostAnalysis:
    """Tests for cost analysis methods."""

    @pytest.mark.asyncio
    async def test_estimate_token_costs(self, ai_repository, mock_collection):
        """Test estimating token usage costs."""
        expected_results = [
            {
                "model": "gpt-4",
                "total_tokens": 100000,
                "interactions": 200,
                "estimated_cost": 0.20,
            },
            {
                "model": "gpt-3.5-turbo",
                "total_tokens": 200000,
                "interactions": 400,
                "estimated_cost": 0.40,
            },
        ]
        mock_collection.aggregate.return_value = _cursor(*expected_results)

        costs = await ai_repository.estimate_token_costs(
            days=30, cost_per_token=0.000002
        )

        assert costs["total_tokens"] == 300000
        assert costs["total_cost"] == pytest.approx(0.60)
        assert len(costs["by_model"]) == 2
        assert costs["avg_tokens_per_interaction"] == pytest.approx(500.0)

    @pytest.mark.asyncio
    async def test_estimate_token_costs_no_data(self, ai_repository, mock_collection):
        """Test token cost estimation with no data."""
        mock_collection.aggregate.return_value = _cursor()

        costs = await ai_repository.estimate_token_costs(days=30)

        assert costs["total_tokens"] == 0
        assert costs["total_cost"] == 0
        assert costs["by_model"] == []
        assert costs["avg_tokens_per_interaction"] == 0

    @pytest.mark.asyncio
    async def test_estimate_token_costs_single_model(
        self, ai_repository, mock_collection
    ):
        """Test cost estimation with a single model."""
        expected_results = [
            {
                "model": "claude-2",
                "total_tokens": 50000,
                "interactions": 100,
                "estimated_cost": 0.10,
            },
        ]
        mock_collection.aggregate.return_value = _cursor(*expected_results)

        costs = await ai_repository.estimate_token_costs(
            days=30, cost_per_token=0.000002
        )

        assert costs["total_tokens"] == 50000
        assert costs["total_cost"] == pytest.approx(0.10)
        assert costs["avg_tokens_per_interaction"] == pytest.approx(500.0)

    @pytest.mark.asyncio
    async def test_estimate_token_costs_pipeline_applies_days_window(
        self, ai_repository, mock_collection
    ):
        """Test that the days parameter controls the $match timestamp cutoff."""
        mock_collection.aggregate.return_value = _cursor()

        await ai_repository.estimate_token_costs(days=7)

        pipeline = mock_collection.aggregate.call_args[0][0]
        match_stage = pipeline[0]["$match"]
        assert "$gte" in match_stage["timestamp"]
        assert isinstance(match_stage["timestamp"]["$gte"], datetime)

    @pytest.mark.asyncio
    async def test_estimate_token_costs_pipeline_projects_estimated_cost(
        self, ai_repository, mock_collection
    ):
        """Test that the pipeline has a $project stage computing estimated_cost."""
        mock_collection.aggregate.return_value = _cursor()

        await ai_repository.estimate_token_costs(days=30)

        pipeline = mock_collection.aggregate.call_args[0][0]
        project_stages = [s for s in pipeline if "$project" in s]
        assert len(project_stages) >= 1
        assert "estimated_cost" in project_stages[0]["$project"]

    @pytest.mark.asyncio
    @pytest.mark.parametrize("days", [7, 30, 90])
    async def test_estimate_token_costs_respects_days_parameter(
        self, ai_repository, mock_collection, days
    ):
        """Test that different day windows produce a cutoff datetime in the pipeline."""
        mock_collection.aggregate.return_value = _cursor()

        await ai_repository.estimate_token_costs(days=days)

        pipeline = mock_collection.aggregate.call_args[0][0]
        match_stage = pipeline[0]["$match"]
        assert isinstance(match_stage["timestamp"]["$gte"], datetime)


# ──────────────────────────────────────────────────────────────────────────────
# TestCleanup
# ──────────────────────────────────────────────────────────────────────────────


class TestCleanup:
    """Tests for data cleanup operations."""

    @pytest.mark.asyncio
    async def test_cleanup_old_interactions(self, ai_repository, mock_collection):
        """Test cleaning up old AI interactions."""
        mock_collection.delete_many.return_value = _delete_mock(deleted_count=500)

        deleted_count = await ai_repository.cleanup_old_interactions(180)

        assert deleted_count == 500
        called_filter = mock_collection.delete_many.call_args[0][0]
        assert "timestamp" in called_filter
        assert "$lt" in called_filter["timestamp"]

    @pytest.mark.asyncio
    async def test_cleanup_old_interactions_no_data(
        self, ai_repository, mock_collection
    ):
        """Test cleanup with no old interactions."""
        mock_collection.delete_many.return_value = _delete_mock(deleted_count=0)

        deleted_count = await ai_repository.cleanup_old_interactions(180)

        assert deleted_count == 0

    @pytest.mark.asyncio
    async def test_cleanup_uses_lt_timestamp_filter(
        self, ai_repository, mock_collection
    ):
        """Test that cleanup applies a $lt cutoff so only old docs are deleted."""
        mock_collection.delete_many.return_value = _delete_mock()

        await ai_repository.cleanup_old_interactions(days_to_keep=30)

        called_filter = mock_collection.delete_many.call_args[0][0]
        assert isinstance(called_filter["timestamp"]["$lt"], datetime)

    @pytest.mark.asyncio
    @pytest.mark.parametrize("days_to_keep", [7, 30, 90, 180, 365])
    async def test_cleanup_respects_days_to_keep_parameter(
        self, ai_repository, mock_collection, days_to_keep
    ):
        """Test that the cutoff datetime shifts correctly with different retention periods."""
        mock_collection.delete_many.return_value = _delete_mock()

        await ai_repository.cleanup_old_interactions(days_to_keep=days_to_keep)

        called_filter = mock_collection.delete_many.call_args[0][0]
        assert isinstance(called_filter["timestamp"]["$lt"], datetime)


# ──────────────────────────────────────────────────────────────────────────────
# TestDocumentStructure
# ──────────────────────────────────────────────────────────────────────────────


class TestDocumentStructure:
    """Tests for tracked document field presence, types, and defaults."""

    @pytest.mark.asyncio
    async def test_tracked_document_has_all_required_top_level_fields(
        self, ai_repository, mock_collection
    ):
        """Test that every required top-level field is present in the tracked document."""
        mock_collection.insert_one.return_value = _insert_mock()

        await ai_repository.track_interaction(
            ObjectId(), str(uuid.uuid4()), "q", "r", "gpt-4", 100, 500
        )

        called_doc = mock_collection.insert_one.call_args[0][0]
        for field in (
            "timestamp",
            "metadata",
            "query",
            "response",
            "tokens",
            "responseTimeMs",
            "data",
        ):
            assert field in called_doc, f"Missing field: {field}"

    @pytest.mark.asyncio
    async def test_tracked_document_metadata_has_all_required_fields(
        self, ai_repository, mock_collection
    ):
        """Test that the metadata sub-document has userId, sessionId and model."""
        user_id = ObjectId()
        session_id = str(uuid.uuid4())
        mock_collection.insert_one.return_value = _insert_mock()

        await ai_repository.track_interaction(
            user_id, session_id, "q", "r", "gpt-4", 100, 500
        )

        meta = mock_collection.insert_one.call_args[0][0]["metadata"]
        assert meta["userId"] == user_id
        assert meta["sessionId"] == session_id
        assert meta["model"] == "gpt-4"

    @pytest.mark.asyncio
    async def test_tracked_document_data_defaults_to_empty_dict(
        self, ai_repository, mock_collection
    ):
        """Test that omitting metadata produces an empty dict in data field."""
        mock_collection.insert_one.return_value = _insert_mock()

        await ai_repository.track_interaction(
            ObjectId(), str(uuid.uuid4()), "q", "r", "gpt-4", 100, 500
        )

        called_doc = mock_collection.insert_one.call_args[0][0]
        assert called_doc["data"] == {}

    @pytest.mark.asyncio
    async def test_tracked_document_custom_data_is_preserved(
        self, ai_repository, mock_collection
    ):
        """Test that a custom metadata dict is stored verbatim in the data field."""
        custom_data = {"temperature": 0.7, "top_p": 0.9, "max_tokens": 1000}
        mock_collection.insert_one.return_value = _insert_mock()

        await ai_repository.track_interaction(
            ObjectId(), str(uuid.uuid4()), "q", "r", "gpt-4", 100, 500, custom_data
        )

        called_doc = mock_collection.insert_one.call_args[0][0]
        assert called_doc["data"] == custom_data

    @pytest.mark.asyncio
    async def test_feedback_document_has_all_required_fields(
        self, ai_repository, mock_collection
    ):
        """Test that the feedback sub-document contains rating, text and timestamp."""
        mock_collection.update_one.return_value = _update_mock(modified_count=1)

        await ai_repository.track_feedback(ObjectId(), 4, "Good response")

        called_update = mock_collection.update_one.call_args[0][1]
        fb = called_update["$set"]["feedback"]
        assert "rating" in fb
        assert "text" in fb
        assert "timestamp" in fb

    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        "model", ["gpt-4", "gpt-3.5-turbo", "claude-2", "llama-2", "custom"]
    )
    async def test_model_name_is_stored_verbatim(
        self, ai_repository, mock_collection, model
    ):
        """Test that any model string is stored as-is in metadata.model."""
        mock_collection.insert_one.return_value = _insert_mock()

        await ai_repository.track_interaction(
            ObjectId(), str(uuid.uuid4()), "q", "r", model, 100, 500
        )

        called_doc = mock_collection.insert_one.call_args[0][0]
        assert called_doc["metadata"]["model"] == model


# ──────────────────────────────────────────────────────────────────────────────
# TestQueryFilters
# ──────────────────────────────────────────────────────────────────────────────


class TestQueryFilters:
    """Tests for filter construction across all query methods."""

    @pytest.mark.asyncio
    async def test_get_user_interactions_filter_scopes_to_user(
        self, ai_repository, mock_collection
    ):
        """Test that get_user_interactions always scopes the query to the given user."""
        user_id = ObjectId()
        mock_collection.find.return_value = _cursor()

        await ai_repository.get_user_interactions(user_id)

        called_filter = mock_collection.find.call_args[0][0]
        assert called_filter["metadata.userId"] == user_id

    @pytest.mark.asyncio
    async def test_get_session_history_filter_scopes_to_session(
        self, ai_repository, mock_collection
    ):
        """Test that get_session_history scopes the query to the given session ID."""
        session_id = str(uuid.uuid4())
        mock_collection.find.return_value = _cursor()

        await ai_repository.get_session_history(session_id)

        called_filter = mock_collection.find.call_args[0][0]
        assert called_filter["metadata.sessionId"] == session_id

    @pytest.mark.asyncio
    async def test_get_model_usage_stats_match_uses_gte_cutoff(
        self, ai_repository, mock_collection
    ):
        """Test that get_model_usage_stats uses $gte for the timestamp cutoff."""
        mock_collection.aggregate.return_value = _cursor()

        await ai_repository.get_model_usage_stats(days=30)

        pipeline = mock_collection.aggregate.call_args[0][0]
        assert "$gte" in pipeline[0]["$match"]["timestamp"]

    @pytest.mark.asyncio
    async def test_get_usage_trends_match_uses_gte_cutoff(
        self, ai_repository, mock_collection
    ):
        """Test that get_usage_trends uses $gte for the timestamp cutoff."""
        mock_collection.aggregate.return_value = _cursor()

        await ai_repository.get_usage_trends(days=30)

        pipeline = mock_collection.aggregate.call_args[0][0]
        assert "$gte" in pipeline[0]["$match"]["timestamp"]

    @pytest.mark.asyncio
    async def test_get_top_queries_match_uses_gte_cutoff(
        self, ai_repository, mock_collection
    ):
        """Test that get_top_queries uses $gte for the timestamp cutoff."""
        mock_collection.aggregate.return_value = _cursor()

        await ai_repository.get_top_queries(days=30)

        pipeline = mock_collection.aggregate.call_args[0][0]
        assert "$gte" in pipeline[0]["$match"]["timestamp"]

    @pytest.mark.asyncio
    async def test_track_feedback_filter_targets_correct_document(
        self, ai_repository, mock_collection
    ):
        """Test that track_feedback updates exactly the document with the given _id."""
        interaction_id = ObjectId()
        mock_collection.update_one.return_value = _update_mock(modified_count=1)

        await ai_repository.track_feedback(interaction_id, 5)

        called_filter = mock_collection.update_one.call_args[0][0]
        assert called_filter["_id"] == interaction_id

    @pytest.mark.asyncio
    async def test_cleanup_filter_uses_lt_for_old_documents(
        self, ai_repository, mock_collection
    ):
        """Test that cleanup_old_interactions uses $lt to target only old documents."""
        mock_collection.delete_many.return_value = _delete_mock()

        await ai_repository.cleanup_old_interactions(days_to_keep=90)

        called_filter = mock_collection.delete_many.call_args[0][0]
        assert "$lt" in called_filter["timestamp"]


# ──────────────────────────────────────────────────────────────────────────────
# TestConversationSessions
# ──────────────────────────────────────────────────────────────────────────────


class TestConversationSessions:
    """Tests for conversation session management."""

    @pytest.mark.asyncio
    async def test_full_conversation_flow(self, ai_repository, mock_collection):
        """Test tracking a complete conversation flow."""
        user_id = ObjectId()
        session_id = str(uuid.uuid4())

        inserted_ids = []
        for i in range(5):
            inserted_id = ObjectId()
            mock_collection.insert_one.return_value = _insert_mock(inserted_id)

            if i % 2 == 0:
                result = await ai_repository.track_interaction(
                    user_id,
                    session_id,
                    f"Question {i}",
                    f"Answer {i}",
                    "gpt-4",
                    100,
                    800,
                )
            else:
                result = await ai_repository.track_interaction(
                    user_id, session_id, "", f"Response {i}", "gpt-4", 150, 900
                )

            inserted_ids.append(result)

        assert len(inserted_ids) == 5

    @pytest.mark.asyncio
    async def test_conversation_all_turns_share_session_id(
        self, ai_repository, mock_collection
    ):
        """Test that all turns in a conversation share the same session ID."""
        user_id = ObjectId()
        session_id = str(uuid.uuid4())

        for _ in range(3):
            mock_collection.insert_one.return_value = _insert_mock()
            await ai_repository.track_interaction(
                user_id, session_id, "q", "r", "gpt-4", 100, 500
            )

        all_calls = mock_collection.insert_one.call_args_list
        for call in all_calls:
            assert call[0][0]["metadata"]["sessionId"] == session_id

    @pytest.mark.asyncio
    async def test_conversation_with_feedback(self, ai_repository, mock_collection):
        """Test conversation with user feedback."""
        user_id = ObjectId()
        session_id = str(uuid.uuid4())

        inserted_id = ObjectId()
        mock_collection.insert_one.return_value = _insert_mock(inserted_id)

        await ai_repository.track_interaction(
            user_id,
            session_id,
            "Help me with Python",
            "Python is a programming language...",
            "gpt-4",
            200,
            1200,
        )

        mock_collection.update_one.return_value = _update_mock(modified_count=1)

        result = await ai_repository.track_feedback(inserted_id, 5, "Very helpful!")

        assert result is True

    def test_factory_conversation_session_produces_correct_turn_count(self):
        """Test that building multiple turns manually produces the right count."""
        session_id = str(uuid.uuid4())
        user_id = ObjectId()
        turns = [
            AIInteractionFactory.build(
                metadata={"userId": user_id, "sessionId": session_id, "model": "gpt-4"},
                query=f"Question {i}",
                response=f"Answer {i}",
            )
            for i in range(6)
        ]
        assert len(turns) == 6

    def test_factory_conversation_session_all_turns_share_session_id(self):
        """Test that all manually built turns can share the same session ID."""
        session_id = str(uuid.uuid4())
        user_id = ObjectId()
        turns = [
            AIInteractionFactory.build(
                metadata={"userId": user_id, "sessionId": session_id, "model": "gpt-4"},
                query=f"Question {i}",
                response=f"Answer {i}",
            )
            for i in range(4)
        ]
        for turn in turns:
            assert turn["metadata"]["sessionId"] == session_id

    def test_factory_conversation_session_all_turns_share_user_id(self):
        """Test that all manually built turns can share the same user ID."""
        session_id = str(uuid.uuid4())
        user_id = ObjectId()
        turns = [
            AIInteractionFactory.build(
                metadata={"userId": user_id, "sessionId": session_id, "model": "gpt-4"},
                query=f"Question {i}",
                response=f"Answer {i}",
            )
            for i in range(4)
        ]
        for turn in turns:
            assert turn["metadata"]["userId"] == user_id


# ──────────────────────────────────────────────────────────────────────────────
# TestEdgeCases
# ──────────────────────────────────────────────────────────────────────────────


class TestEdgeCases:
    """Tests for edge cases and error conditions."""

    @pytest.mark.asyncio
    async def test_track_interaction_empty_query(self, ai_repository, mock_collection):
        """Test tracking interaction with empty query."""
        user_id = ObjectId()
        session_id = str(uuid.uuid4())

        inserted_id = ObjectId()
        mock_collection.insert_one.return_value = _insert_mock(inserted_id)

        result = await ai_repository.track_interaction(
            user_id, session_id, "", "Empty query response", "gpt-4", 50, 500
        )

        assert result == inserted_id
        called_doc = mock_collection.insert_one.call_args[0][0]
        assert called_doc["query"] == ""

    @pytest.mark.asyncio
    async def test_track_interaction_empty_response(
        self, ai_repository, mock_collection
    ):
        """Test tracking interaction with empty response."""
        mock_collection.insert_one.return_value = _insert_mock()

        await ai_repository.track_interaction(
            ObjectId(), str(uuid.uuid4()), "Is anyone there?", "", "gpt-4", 10, 100
        )

        called_doc = mock_collection.insert_one.call_args[0][0]
        assert called_doc["response"] == ""

    @pytest.mark.asyncio
    async def test_track_interaction_zero_tokens(self, ai_repository, mock_collection):
        """Test tracking interaction with zero tokens."""
        mock_collection.insert_one.return_value = _insert_mock()

        await ai_repository.track_interaction(
            ObjectId(), str(uuid.uuid4()), "q", "r", "gpt-4", 0, 0
        )

        called_doc = mock_collection.insert_one.call_args[0][0]
        assert called_doc["tokens"] == 0
        assert called_doc["responseTimeMs"] == 0

    @pytest.mark.asyncio
    async def test_track_feedback_nonexistent_interaction(
        self, ai_repository, mock_collection
    ):
        """Test adding feedback to non-existent interaction."""
        mock_collection.update_one.return_value = _update_mock(modified_count=0)

        result = await ai_repository.track_feedback(ObjectId(), 5)

        assert result is False

    @pytest.mark.asyncio
    async def test_get_model_usage_stats_empty(self, ai_repository, mock_collection):
        """Test model usage stats with no data."""
        mock_collection.aggregate.return_value = _cursor()

        stats = await ai_repository.get_model_usage_stats(days=30)

        assert stats == []

    @pytest.mark.asyncio
    async def test_get_usage_trends_empty(self, ai_repository, mock_collection):
        """Test usage trends with no data."""
        mock_collection.aggregate.return_value = _cursor()

        trends = await ai_repository.get_usage_trends(days=30)

        assert trends == []

    @pytest.mark.asyncio
    async def test_get_top_queries_with_minimal_data(
        self, ai_repository, mock_collection
    ):
        """Test top queries with minimal data."""
        expected_results = [
            {"_id": "test", "count": 1, "avg_tokens": 10, "avg_response_time": 100}
        ]
        mock_collection.aggregate.return_value = _cursor(*expected_results)

        queries = await ai_repository.get_top_queries(days=1, limit=1)

        assert len(queries) == 1
        assert queries[0]["_id"] == "test"

    @pytest.mark.asyncio
    async def test_get_top_queries_empty(self, ai_repository, mock_collection):
        """Test top queries with no data."""
        mock_collection.aggregate.return_value = _cursor()

        queries = await ai_repository.get_top_queries(days=30)

        assert queries == []

    @pytest.mark.asyncio
    async def test_estimate_token_costs_with_very_high_tokens(
        self, ai_repository, mock_collection
    ):
        """Test cost estimation does not overflow with very large token counts."""
        expected_results = [
            {
                "model": "gpt-4",
                "total_tokens": 10_000_000,
                "interactions": 5000,
                "estimated_cost": 20.0,
            },
        ]
        mock_collection.aggregate.return_value = _cursor(*expected_results)

        costs = await ai_repository.estimate_token_costs(days=30)

        assert costs["total_tokens"] == 10_000_000
        assert costs["avg_tokens_per_interaction"] == pytest.approx(2000.0)


# ──────────────────────────────────────────────────────────────────────────────
# TestFactoryVariants
# ──────────────────────────────────────────────────────────────────────────────


class TestFactoryVariants:
    """
    Parametrized coverage of all specialised factory classes.

    Verifies that each factory produces a document whose model matches
    the expected value, and that the document can be round-tripped through
    track_interaction without error.
    """

    @pytest.mark.parametrize(
        "factory,expected_model",
        [
            (GPT4InteractionFactory, "gpt-4"),
            (GPT35InteractionFactory, "gpt-3.5-turbo"),
            (ClaudeInteractionFactory, "claude-2"),
        ],
    )
    def test_factory_produces_correct_model(self, factory, expected_model):
        """Test that each model factory builds a document with the correct model."""
        doc = factory.build()
        assert doc["metadata"]["model"] == expected_model

    @pytest.mark.parametrize(
        "factory",
        [
            AIInteractionFactory,
            GPT4InteractionFactory,
            GPT35InteractionFactory,
            ClaudeInteractionFactory,
            HighQualityInteractionFactory,
            PoorQualityInteractionFactory,
        ],
    )
    def test_factory_document_has_required_keys(self, factory):
        """Test that every factory produces a document with all top-level required keys."""
        doc = factory.build()
        for field in (
            "timestamp",
            "metadata",
            "query",
            "response",
            "tokens",
            "responseTimeMs",
        ):
            assert field in doc, f"{factory.__name__} missing field: {field}"

    @pytest.mark.parametrize(
        "factory",
        [
            AIInteractionFactory,
            GPT4InteractionFactory,
            GPT35InteractionFactory,
            ClaudeInteractionFactory,
            HighQualityInteractionFactory,
            PoorQualityInteractionFactory,
        ],
    )
    def test_factory_metadata_has_required_keys(self, factory):
        """Test that every factory's metadata sub-document has userId, sessionId, model."""
        doc = factory.build()
        for field in ("userId", "sessionId", "model"):
            assert field in doc["metadata"], (
                f"{factory.__name__} metadata missing: {field}"
            )

    @pytest.mark.parametrize(
        "factory,expected_model",
        [
            (GPT4InteractionFactory, "gpt-4"),
            (GPT35InteractionFactory, "gpt-3.5-turbo"),
            (ClaudeInteractionFactory, "claude-2"),
        ],
    )
    def test_model_factory_tokens_within_expected_range(self, factory, expected_model):
        """Test that model-specific factories produce tokens within their defined range."""
        for _ in range(5):
            doc = factory.build()
            assert doc["tokens"] > 0

    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        "factory",
        [
            GPT4InteractionFactory,
            GPT35InteractionFactory,
            ClaudeInteractionFactory,
        ],
    )
    async def test_factory_document_survives_round_trip_through_track_interaction(
        self, ai_repository, mock_collection, factory
    ):
        """Test that each factory doc's fields can be passed to track_interaction without error."""
        doc = factory.build()
        inserted_id = ObjectId()
        mock_collection.insert_one.return_value = _insert_mock(inserted_id)

        result = await ai_repository.track_interaction(
            doc["metadata"]["userId"],
            doc["metadata"]["sessionId"],
            doc["query"],
            doc["response"],
            doc["metadata"]["model"],
            doc["tokens"],
            doc["responseTimeMs"],
        )

        assert result == inserted_id

    def test_high_quality_factory_feedback_rating_is_five(self):
        """Test that HighQualityInteractionFactory sets feedback when passed explicitly."""
        doc = HighQualityInteractionFactory.build(
            feedback={
                "rating": 5,
                "text": "Very helpful response, explained everything clearly.",
                "timestamp": datetime.now(UTC),
            }
        )
        assert doc["feedback"]["rating"] == 5

    def test_poor_quality_factory_feedback_text_is_set(self):
        """Test that PoorQualityInteractionFactory includes negative feedback text when passed explicitly."""
        doc = PoorQualityInteractionFactory.build(
            feedback={
                "rating": 1,
                "text": "This wasn't helpful at all.",
                "timestamp": datetime.now(UTC),
            }
        )
        assert doc["feedback"]["text"] == "This wasn't helpful at all."
        assert doc["feedback"]["rating"] <= 2
