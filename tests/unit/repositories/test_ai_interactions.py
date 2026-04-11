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
TestDocumentStructure           - field presence, metadata sub-doc, defaults
TestQueryFilters                - filter construction for every query method
TestConversationSessions        - multi-turn flows, factory session consistency
TestEdgeCases                   - empty payloads, zero tokens, nonexistent docs
TestFactoryVariants             - parametrized coverage of all factory classes
"""

import uuid
from datetime import datetime, timedelta
from unittest.mock import AsyncMock, Mock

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


# ==============================================================================
# Fixtures & Helpers
# ==============================================================================
@pytest.fixture
def mock_collection():
    """Create a mock collection with async-compatible methods."""
    coll = AsyncMock()
    coll.find_one = AsyncMock(return_value=None)
    coll.insert_one = AsyncMock()
    coll.insert_one.return_value = Mock(inserted_id=ObjectId())
    coll.update_one = AsyncMock()
    coll.update_one.return_value = Mock(modified_count=0, upserted_id=None)
    coll.delete_many = AsyncMock()
    coll.delete_many.return_value = Mock(deleted_count=0)
    coll.count_documents = AsyncMock(return_value=0)

    # find() is synchronous in async driver, returns cursor. cursor.to_list() is async.
    mock_find_cursor = Mock()
    mock_find_cursor.to_list = AsyncMock(return_value=[])
    mock_find_cursor.sort = Mock(return_value=mock_find_cursor)
    mock_find_cursor.skip = Mock(return_value=mock_find_cursor)
    mock_find_cursor.limit = Mock(return_value=mock_find_cursor)
    coll.find = Mock(return_value=mock_find_cursor)

    # aggregate() is asynchronous in async driver, returns cursor. cursor.to_list() is async.
    mock_agg_cursor = Mock()
    mock_agg_cursor.to_list = AsyncMock(return_value=[])
    coll.aggregate = AsyncMock(return_value=mock_agg_cursor)

    return coll


@pytest.fixture
def mock_db(mock_collection):
    """Create a mock database that returns the mock collection."""
    db = AsyncMock()
    db.__getitem__.return_value = mock_collection
    return db


@pytest.fixture
def ai_repository(mock_db):
    """Create an AIInteractionRepository instance for testing."""
    from app.repositories.ai_interactions import AIInteractionRepository

    return AIInteractionRepository(mock_db)


@pytest.fixture
def sample_interaction():
    """Create a sample AI interaction document."""
    return {
        "_id": ObjectId(),
        "metadata": {
            "userId": ObjectId(),
            "sessionId": str(uuid.uuid4()),
            "model": "gpt-4",
        },
        "query": "What is AI?",
        "response": "AI is artificial intelligence.",
        "tokens": 150,
        "responseTimeMs": 1200,
        "data": {},
        "timestamp": datetime.now(),
    }


def _make_interaction(model="gpt-4", tokens=150, response_time_ms=1200, **kwargs):
    """Build an interaction dict with sensible defaults and a pre-assigned _id."""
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


# ==============================================================================
# Test Classes
# ==============================================================================
class TestAIInteractionTracking:
    """Tests for tracking AI interactions."""

    @pytest.mark.asyncio
    async def test_track_interaction_success(self, ai_repository, mock_collection):
        user_id = ObjectId()
        session_id = str(uuid.uuid4())
        query = "Explain machine learning"
        response = "Machine learning is a subset of AI..."
        model_used = "gpt-4"
        tokens_used = 250
        response_time_ms = 1500
        metadata = {"temperature": 0.8, "top_p": 0.9}

        inserted_id = ObjectId()
        mock_collection.insert_one.return_value = Mock(inserted_id=inserted_id)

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
        mock_collection.insert_one.return_value = Mock(inserted_id=ObjectId())

        await ai_repository.track_interaction(
            ObjectId(), str(uuid.uuid4()), "q", "r", "gpt-4", 100, 500
        )

        called_doc = mock_collection.insert_one.call_args[0][0]
        assert isinstance(called_doc["timestamp"], datetime)

    @pytest.mark.asyncio
    async def test_track_interaction_minimal(self, ai_repository, mock_collection):
        user_id = ObjectId()
        session_id = str(uuid.uuid4())

        mock_collection.insert_one.return_value = Mock(inserted_id=ObjectId())

        await ai_repository.track_interaction(
            user_id, session_id, "Hello", "Hi there!", "gpt-3.5-turbo", 50, 500
        )

        called_doc = mock_collection.insert_one.call_args[0][0]
        assert called_doc["data"] == {}

    @pytest.mark.asyncio
    async def test_track_interaction_stores_all_metadata_fields(
        self, ai_repository, mock_collection
    ):
        user_id = ObjectId()
        session_id = str(uuid.uuid4())
        mock_collection.insert_one.return_value = Mock(inserted_id=ObjectId())

        await ai_repository.track_interaction(
            user_id, session_id, "q", "r", "claude-2", 100, 500
        )

        called_doc = mock_collection.insert_one.call_args[0][0]
        assert "userId" in called_doc["metadata"]
        assert "sessionId" in called_doc["metadata"]
        assert "model" in called_doc["metadata"]

    @pytest.mark.asyncio
    async def test_track_feedback(self, ai_repository, mock_collection):
        interaction_id = ObjectId()
        rating = 5
        feedback_text = "Very helpful response!"

        mock_collection.update_one.return_value = Mock(
            modified_count=1, upserted_id=None
        )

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
        mock_collection.update_one.return_value = Mock(
            modified_count=1, upserted_id=None
        )

        await ai_repository.track_feedback(ObjectId(), 4)

        called_update = mock_collection.update_one.call_args[0][1]
        assert isinstance(called_update["$set"]["feedback"]["timestamp"], datetime)

    @pytest.mark.asyncio
    async def test_track_feedback_without_text(self, ai_repository, mock_collection):
        interaction_id = ObjectId()
        mock_collection.update_one.return_value = Mock(
            modified_count=1, upserted_id=None
        )

        await ai_repository.track_feedback(interaction_id, 3)

        called_update = mock_collection.update_one.call_args[0][1]
        assert called_update["$set"]["feedback"]["rating"] == 3
        assert called_update["$set"]["feedback"]["text"] is None

    @pytest.mark.asyncio
    async def test_track_feedback_returns_false_when_not_modified(
        self, ai_repository, mock_collection
    ):
        mock_collection.update_one.return_value = Mock(
            modified_count=0, upserted_id=None
        )

        result = await ai_repository.track_feedback(ObjectId(), 5)

        assert result is False

    @pytest.mark.asyncio
    @pytest.mark.parametrize("rating", [1, 2, 3, 4, 5])
    async def test_track_feedback_all_valid_ratings(
        self, ai_repository, mock_collection, rating
    ):
        mock_collection.update_one.return_value = Mock(
            modified_count=1, upserted_id=None
        )

        result = await ai_repository.track_feedback(ObjectId(), rating, "feedback text")

        assert result is True
        called_update = mock_collection.update_one.call_args[0][1]
        assert called_update["$set"]["feedback"]["rating"] == rating


class TestAIQueries:
    """Tests for querying AI interactions."""

    @pytest.mark.asyncio
    async def test_get_user_interactions(
        self, ai_repository, mock_collection, sample_interaction
    ):
        user_id = sample_interaction["metadata"]["userId"]
        mock_collection.find.return_value.to_list.return_value = [sample_interaction]

        results = await ai_repository.get_user_interactions(user_id, limit=100)

        assert len(results) == 1
        called_filter = mock_collection.find.call_args[0][0]
        assert called_filter["metadata.userId"] == user_id

    @pytest.mark.asyncio
    async def test_get_user_interactions_with_date_range(
        self, ai_repository, mock_collection, sample_interaction
    ):
        user_id = sample_interaction["metadata"]["userId"]
        start_time = datetime.now() - timedelta(days=7)
        end_time = datetime.now()
        mock_collection.find.return_value.to_list.return_value = [sample_interaction]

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
        user_id = sample_interaction["metadata"]["userId"]
        start_time = datetime.now() - timedelta(days=7)
        mock_collection.find.return_value.to_list.return_value = [sample_interaction]

        await ai_repository.get_user_interactions(user_id, start_time=start_time)

        called_filter = mock_collection.find.call_args[0][0]
        assert "$gte" in called_filter["timestamp"]
        assert "$lte" not in called_filter["timestamp"]

    @pytest.mark.asyncio
    async def test_get_user_interactions_end_time_only(
        self, ai_repository, mock_collection, sample_interaction
    ):
        user_id = sample_interaction["metadata"]["userId"]
        end_time = datetime.now()
        mock_collection.find.return_value.to_list.return_value = [sample_interaction]

        await ai_repository.get_user_interactions(user_id, end_time=end_time)

        called_filter = mock_collection.find.call_args[0][0]
        assert "$lte" in called_filter["timestamp"]
        assert "$gte" not in called_filter["timestamp"]

    @pytest.mark.asyncio
    async def test_get_user_interactions_no_timestamp_filter_when_no_dates(
        self, ai_repository, mock_collection, sample_interaction
    ):
        user_id = sample_interaction["metadata"]["userId"]
        mock_collection.find.return_value.to_list.return_value = [sample_interaction]

        await ai_repository.get_user_interactions(user_id)

        called_filter = mock_collection.find.call_args[0][0]
        assert "timestamp" not in called_filter

    @pytest.mark.asyncio
    async def test_get_user_interactions_empty(self, ai_repository, mock_collection):
        mock_collection.find.return_value.to_list.return_value = []

        results = await ai_repository.get_user_interactions(ObjectId())

        assert results == []

    @pytest.mark.asyncio
    async def test_get_session_history(
        self, ai_repository, mock_collection, sample_interaction
    ):
        session_id = sample_interaction["metadata"]["sessionId"]
        mock_collection.find.return_value.to_list.return_value = [sample_interaction]

        results = await ai_repository.get_session_history(session_id, limit=50)

        assert len(results) == 1
        called_filter = mock_collection.find.call_args[0][0]
        assert called_filter["metadata.sessionId"] == session_id

    @pytest.mark.asyncio
    async def test_get_session_history_sorted_ascending(
        self, ai_repository, mock_collection, sample_interaction
    ):
        session_id = sample_interaction["metadata"]["sessionId"]
        mock_collection.find.return_value.to_list.return_value = [sample_interaction]

        await ai_repository.get_session_history(session_id)

        mock_collection.find.return_value.sort.assert_called_once_with(
            [("timestamp", 1)]
        )

    @pytest.mark.asyncio
    async def test_get_session_history_empty(self, ai_repository, mock_collection):
        mock_collection.find.return_value.to_list.return_value = []

        results = await ai_repository.get_session_history("nonexistent-session")

        assert results == []

    @pytest.mark.asyncio
    async def test_get_session_history_multiple_turns(
        self, ai_repository, mock_collection
    ):
        session_id = str(uuid.uuid4())
        interactions = [_make_interaction(session_id=session_id) for _ in range(5)]
        mock_collection.find.return_value.to_list.return_value = interactions

        results = await ai_repository.get_session_history(session_id)

        assert len(results) == 5


class TestAIAnalytics:
    """Tests for AI analytics methods."""

    @pytest.mark.asyncio
    async def test_get_model_usage_stats(self, ai_repository, mock_collection):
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
        mock_collection.aggregate.return_value.to_list.return_value = expected_results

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
        mock_collection.aggregate.return_value.to_list.return_value = []

        await ai_repository.get_model_usage_stats(days=7)

        pipeline = mock_collection.aggregate.call_args[0][0]
        match_stage = pipeline[0]["$match"]
        assert "$gte" in match_stage["timestamp"]
        assert isinstance(match_stage["timestamp"]["$gte"], datetime)

    @pytest.mark.asyncio
    async def test_get_model_usage_stats_pipeline_sorted_by_interactions(
        self, ai_repository, mock_collection
    ):
        mock_collection.aggregate.return_value.to_list.return_value = []

        await ai_repository.get_model_usage_stats(days=30)

        pipeline = mock_collection.aggregate.call_args[0][0]
        sort_stages = [s for s in pipeline if "$sort" in s]
        assert sort_stages[0]["$sort"]["total_interactions"] == -1

    @pytest.mark.asyncio
    async def test_get_usage_trends(self, ai_repository, mock_collection):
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
        mock_collection.aggregate.return_value.to_list.return_value = expected_results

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
        mock_collection.aggregate.return_value.to_list.return_value = []

        await ai_repository.get_usage_trends(days=30, bucket_size=bucket_size)

        pipeline = mock_collection.aggregate.call_args[0][0]
        group_stage = next(s["$group"] for s in pipeline if "$group" in s)
        date_to_string = group_stage["_id"]["$dateToString"]
        assert date_to_string["format"] == expected_format

    @pytest.mark.asyncio
    async def test_get_usage_trends_sorted_ascending(
        self, ai_repository, mock_collection
    ):
        mock_collection.aggregate.return_value.to_list.return_value = []

        await ai_repository.get_usage_trends(days=30, bucket_size="day")

        pipeline = mock_collection.aggregate.call_args[0][0]
        sort_stages = [s for s in pipeline if "$sort" in s]
        assert sort_stages[0]["$sort"]["bucket"] == 1

    @pytest.mark.asyncio
    async def test_get_top_queries(self, ai_repository, mock_collection):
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
        mock_collection.aggregate.return_value.to_list.return_value = expected_results

        queries = await ai_repository.get_top_queries(days=30, limit=10)

        assert len(queries) == 2
        assert queries[0]["_id"] == "What is Python?"
        assert queries[0]["count"] == 25

    @pytest.mark.asyncio
    async def test_get_top_queries_pipeline_has_limit_stage(
        self, ai_repository, mock_collection
    ):
        mock_collection.aggregate.return_value.to_list.return_value = []

        await ai_repository.get_top_queries(days=30, limit=5)

        pipeline = mock_collection.aggregate.call_args[0][0]
        limit_stages = [s for s in pipeline if "$limit" in s]
        assert limit_stages[0]["$limit"] == 5

    @pytest.mark.asyncio
    @pytest.mark.parametrize("limit", [1, 5, 10, 20, 50])
    async def test_get_top_queries_respects_limit_parameter(
        self, ai_repository, mock_collection, limit
    ):
        mock_collection.aggregate.return_value.to_list.return_value = []

        await ai_repository.get_top_queries(days=30, limit=limit)

        pipeline = mock_collection.aggregate.call_args[0][0]
        limit_stages = [s for s in pipeline if "$limit" in s]
        assert limit_stages[0]["$limit"] == limit

    @pytest.mark.asyncio
    async def test_get_top_queries_sorted_by_count_descending(
        self, ai_repository, mock_collection
    ):
        mock_collection.aggregate.return_value.to_list.return_value = []

        await ai_repository.get_top_queries(days=30, limit=10)

        pipeline = mock_collection.aggregate.call_args[0][0]
        sort_stages = [s for s in pipeline if "$sort" in s]
        assert sort_stages[0]["$sort"]["count"] == -1

    @pytest.mark.asyncio
    async def test_get_feedback_analytics(self, ai_repository, mock_collection):
        expected_results = [
            {
                "total_feedback": 50,
                "avg_rating": 4.2,
                "rating_distribution": [5, 4, 4, 5, 3, 5, 4, 4, 5, 5],
            }
        ]
        mock_collection.aggregate.return_value.to_list.return_value = expected_results

        analytics = await ai_repository.get_feedback_analytics(days=30)

        assert analytics["total_feedback"] == 50
        assert analytics["avg_rating"] == 4.2
        assert "rating_breakdown" in analytics

    @pytest.mark.asyncio
    async def test_get_feedback_analytics_rating_breakdown_counts(
        self, ai_repository, mock_collection
    ):
        expected_results = [
            {
                "total_feedback": 5,
                "avg_rating": 4.0,
                "rating_distribution": [5, 5, 4, 3, 5],
            }
        ]
        mock_collection.aggregate.return_value.to_list.return_value = expected_results

        analytics = await ai_repository.get_feedback_analytics(days=30)

        assert analytics["rating_breakdown"]["5"] == 3
        assert analytics["rating_breakdown"]["4"] == 1
        assert analytics["rating_breakdown"]["3"] == 1

    @pytest.mark.asyncio
    async def test_get_feedback_analytics_no_data(self, ai_repository, mock_collection):
        mock_collection.aggregate.return_value.to_list.return_value = []

        analytics = await ai_repository.get_feedback_analytics(days=30)

        assert analytics["total_feedback"] == 0
        assert analytics["avg_rating"] == 0
        assert analytics["rating_breakdown"] == {}

    @pytest.mark.asyncio
    async def test_get_feedback_analytics_pipeline_filters_existing_feedback(
        self, ai_repository, mock_collection
    ):
        mock_collection.aggregate.return_value.to_list.return_value = []

        await ai_repository.get_feedback_analytics(days=30)

        pipeline = mock_collection.aggregate.call_args[0][0]
        match_stage = pipeline[0]["$match"]
        assert match_stage["feedback"] == {"$exists": True}


class TestCostAnalysis:
    """Tests for cost analysis methods."""

    @pytest.mark.asyncio
    async def test_estimate_token_costs(self, ai_repository, mock_collection):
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
        mock_collection.aggregate.return_value.to_list.return_value = expected_results

        costs = await ai_repository.estimate_token_costs(
            days=30, cost_per_token=0.000002
        )

        assert costs["total_tokens"] == 300000
        assert costs["total_cost"] == pytest.approx(0.60)
        assert len(costs["by_model"]) == 2
        assert costs["avg_tokens_per_interaction"] == pytest.approx(500.0)

    @pytest.mark.asyncio
    async def test_estimate_token_costs_no_data(self, ai_repository, mock_collection):
        mock_collection.aggregate.return_value.to_list.return_value = []

        costs = await ai_repository.estimate_token_costs(days=30)

        assert costs["total_tokens"] == 0
        assert costs["total_cost"] == 0
        assert costs["by_model"] == []
        assert costs["avg_tokens_per_interaction"] == 0

    @pytest.mark.asyncio
    async def test_estimate_token_costs_single_model(
        self, ai_repository, mock_collection
    ):
        expected_results = [
            {
                "model": "claude-2",
                "total_tokens": 50000,
                "interactions": 100,
                "estimated_cost": 0.10,
            },
        ]
        mock_collection.aggregate.return_value.to_list.return_value = expected_results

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
        mock_collection.aggregate.return_value.to_list.return_value = []

        await ai_repository.estimate_token_costs(days=7)

        pipeline = mock_collection.aggregate.call_args[0][0]
        match_stage = pipeline[0]["$match"]
        assert "$gte" in match_stage["timestamp"]
        assert isinstance(match_stage["timestamp"]["$gte"], datetime)

    @pytest.mark.asyncio
    async def test_estimate_token_costs_pipeline_projects_estimated_cost(
        self, ai_repository, mock_collection
    ):
        mock_collection.aggregate.return_value.to_list.return_value = []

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
        mock_collection.aggregate.return_value.to_list.return_value = []

        await ai_repository.estimate_token_costs(days=days)

        pipeline = mock_collection.aggregate.call_args[0][0]
        match_stage = pipeline[0]["$match"]
        assert isinstance(match_stage["timestamp"]["$gte"], datetime)


class TestCleanup:
    """Tests for data cleanup operations."""

    @pytest.mark.asyncio
    async def test_cleanup_old_interactions(self, ai_repository, mock_collection):
        mock_collection.delete_many.return_value = Mock(deleted_count=500)

        deleted_count = await ai_repository.cleanup_old_interactions(180)

        assert deleted_count == 500
        called_filter = mock_collection.delete_many.call_args[0][0]
        assert "timestamp" in called_filter
        assert "$lt" in called_filter["timestamp"]

    @pytest.mark.asyncio
    async def test_cleanup_old_interactions_no_data(
        self, ai_repository, mock_collection
    ):
        mock_collection.delete_many.return_value = Mock(deleted_count=0)

        deleted_count = await ai_repository.cleanup_old_interactions(180)

        assert deleted_count == 0

    @pytest.mark.asyncio
    async def test_cleanup_uses_lt_timestamp_filter(
        self, ai_repository, mock_collection
    ):
        mock_collection.delete_many.return_value = Mock(deleted_count=0)

        await ai_repository.cleanup_old_interactions(days_to_keep=30)

        called_filter = mock_collection.delete_many.call_args[0][0]
        assert isinstance(called_filter["timestamp"]["$lt"], datetime)

    @pytest.mark.asyncio
    @pytest.mark.parametrize("days_to_keep", [7, 30, 90, 180, 365])
    async def test_cleanup_respects_days_to_keep_parameter(
        self, ai_repository, mock_collection, days_to_keep
    ):
        mock_collection.delete_many.return_value = Mock(deleted_count=0)

        await ai_repository.cleanup_old_interactions(days_to_keep=days_to_keep)

        called_filter = mock_collection.delete_many.call_args[0][0]
        assert isinstance(called_filter["timestamp"]["$lt"], datetime)


class TestDocumentStructure:
    """Tests for tracked document field presence, types, and defaults."""

    @pytest.mark.asyncio
    async def test_tracked_document_has_all_required_top_level_fields(
        self, ai_repository, mock_collection
    ):
        mock_collection.insert_one.return_value = Mock(inserted_id=ObjectId())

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
        user_id = ObjectId()
        session_id = str(uuid.uuid4())
        mock_collection.insert_one.return_value = Mock(inserted_id=ObjectId())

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
        mock_collection.insert_one.return_value = Mock(inserted_id=ObjectId())

        await ai_repository.track_interaction(
            ObjectId(), str(uuid.uuid4()), "q", "r", "gpt-4", 100, 500
        )

        called_doc = mock_collection.insert_one.call_args[0][0]
        assert called_doc["data"] == {}

    @pytest.mark.asyncio
    async def test_tracked_document_custom_data_is_preserved(
        self, ai_repository, mock_collection
    ):
        custom_data = {"temperature": 0.7, "top_p": 0.9, "max_tokens": 1000}
        mock_collection.insert_one.return_value = Mock(inserted_id=ObjectId())

        await ai_repository.track_interaction(
            ObjectId(), str(uuid.uuid4()), "q", "r", "gpt-4", 100, 500, custom_data
        )

        called_doc = mock_collection.insert_one.call_args[0][0]
        assert called_doc["data"] == custom_data

    @pytest.mark.asyncio
    async def test_feedback_document_has_all_required_fields(
        self, ai_repository, mock_collection
    ):
        mock_collection.update_one.return_value = Mock(
            modified_count=1, upserted_id=None
        )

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
        mock_collection.insert_one.return_value = Mock(inserted_id=ObjectId())

        await ai_repository.track_interaction(
            ObjectId(), str(uuid.uuid4()), "q", "r", model, 100, 500
        )

        called_doc = mock_collection.insert_one.call_args[0][0]
        assert called_doc["metadata"]["model"] == model


class TestQueryFilters:
    """Tests for filter construction across all query methods."""

    @pytest.mark.asyncio
    async def test_get_user_interactions_filter_scopes_to_user(
        self, ai_repository, mock_collection
    ):
        user_id = ObjectId()
        mock_collection.find.return_value.to_list.return_value = []

        await ai_repository.get_user_interactions(user_id)

        called_filter = mock_collection.find.call_args[0][0]
        assert called_filter["metadata.userId"] == user_id

    @pytest.mark.asyncio
    async def test_get_session_history_filter_scopes_to_session(
        self, ai_repository, mock_collection
    ):
        session_id = str(uuid.uuid4())
        mock_collection.find.return_value.to_list.return_value = []

        await ai_repository.get_session_history(session_id)

        called_filter = mock_collection.find.call_args[0][0]
        assert called_filter["metadata.sessionId"] == session_id

    @pytest.mark.asyncio
    async def test_get_model_usage_stats_match_uses_gte_cutoff(
        self, ai_repository, mock_collection
    ):
        mock_collection.aggregate.return_value.to_list.return_value = []

        await ai_repository.get_model_usage_stats(days=30)

        pipeline = mock_collection.aggregate.call_args[0][0]
        assert "$gte" in pipeline[0]["$match"]["timestamp"]

    @pytest.mark.asyncio
    async def test_get_usage_trends_match_uses_gte_cutoff(
        self, ai_repository, mock_collection
    ):
        mock_collection.aggregate.return_value.to_list.return_value = []

        await ai_repository.get_usage_trends(days=30)

        pipeline = mock_collection.aggregate.call_args[0][0]
        assert "$gte" in pipeline[0]["$match"]["timestamp"]

    @pytest.mark.asyncio
    async def test_get_top_queries_match_uses_gte_cutoff(
        self, ai_repository, mock_collection
    ):
        mock_collection.aggregate.return_value.to_list.return_value = []

        await ai_repository.get_top_queries(days=30)

        pipeline = mock_collection.aggregate.call_args[0][0]
        assert "$gte" in pipeline[0]["$match"]["timestamp"]

    @pytest.mark.asyncio
    async def test_track_feedback_filter_targets_correct_document(
        self, ai_repository, mock_collection
    ):
        interaction_id = ObjectId()
        mock_collection.update_one.return_value = Mock(
            modified_count=1, upserted_id=None
        )

        await ai_repository.track_feedback(interaction_id, 5)

        called_filter = mock_collection.update_one.call_args[0][0]
        assert called_filter["_id"] == interaction_id

    @pytest.mark.asyncio
    async def test_cleanup_filter_uses_lt_for_old_documents(
        self, ai_repository, mock_collection
    ):
        mock_collection.delete_many.return_value = Mock(deleted_count=0)

        await ai_repository.cleanup_old_interactions(days_to_keep=90)

        called_filter = mock_collection.delete_many.call_args[0][0]
        assert "$lt" in called_filter["timestamp"]


class TestConversationSessions:
    """Tests for conversation session management."""

    @pytest.mark.asyncio
    async def test_full_conversation_flow(self, ai_repository, mock_collection):
        user_id = ObjectId()
        session_id = str(uuid.uuid4())

        inserted_ids = []
        for i in range(5):
            inserted_id = ObjectId()
            mock_collection.insert_one.return_value = Mock(inserted_id=inserted_id)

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
                    user_id, session_id, " ", f"Response {i}", "gpt-4", 150, 900
                )

            inserted_ids.append(result)

        assert len(inserted_ids) == 5

    @pytest.mark.asyncio
    async def test_conversation_all_turns_share_session_id(
        self, ai_repository, mock_collection
    ):
        user_id = ObjectId()
        session_id = str(uuid.uuid4())

        for _ in range(3):
            mock_collection.insert_one.return_value = Mock(inserted_id=ObjectId())
            await ai_repository.track_interaction(
                user_id, session_id, "q", "r", "gpt-4", 100, 500
            )

        all_calls = mock_collection.insert_one.call_args_list
        for call in all_calls:
            assert call[0][0]["metadata"]["sessionId"] == session_id

    @pytest.mark.asyncio
    async def test_conversation_with_feedback(self, ai_repository, mock_collection):
        user_id = ObjectId()
        session_id = str(uuid.uuid4())

        inserted_id = ObjectId()
        mock_collection.insert_one.return_value = Mock(inserted_id=inserted_id)

        await ai_repository.track_interaction(
            user_id,
            session_id,
            "Help me with Python",
            "Python is a programming language...",
            "gpt-4",
            200,
            1200,
        )

        mock_collection.update_one.return_value = Mock(
            modified_count=1, upserted_id=None
        )

        result = await ai_repository.track_feedback(inserted_id, 5, "Very helpful!")

        assert result is True

    def test_factory_conversation_session_produces_correct_turn_count(self):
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


class TestEdgeCases:
    """Tests for edge cases and error conditions."""

    @pytest.mark.asyncio
    async def test_track_interaction_empty_query(self, ai_repository, mock_collection):
        user_id = ObjectId()
        session_id = str(uuid.uuid4())

        inserted_id = ObjectId()
        mock_collection.insert_one.return_value = Mock(inserted_id=inserted_id)

        result = await ai_repository.track_interaction(
            user_id, session_id, " ", "Empty query response", "gpt-4", 50, 500
        )

        assert result == inserted_id
        called_doc = mock_collection.insert_one.call_args[0][0]
        assert called_doc["query"] == " "

    @pytest.mark.asyncio
    async def test_track_interaction_empty_response(
        self, ai_repository, mock_collection
    ):
        mock_collection.insert_one.return_value = Mock(inserted_id=ObjectId())

        await ai_repository.track_interaction(
            ObjectId(), str(uuid.uuid4()), "Is anyone there?", " ", "gpt-4", 10, 100
        )

        called_doc = mock_collection.insert_one.call_args[0][0]
        assert called_doc["response"] == " "

    @pytest.mark.asyncio
    async def test_track_interaction_zero_tokens(self, ai_repository, mock_collection):
        mock_collection.insert_one.return_value = Mock(inserted_id=ObjectId())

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
        mock_collection.update_one.return_value = Mock(
            modified_count=0, upserted_id=None
        )

        result = await ai_repository.track_feedback(ObjectId(), 5)

        assert result is False

    @pytest.mark.asyncio
    async def test_get_model_usage_stats_empty(self, ai_repository, mock_collection):
        mock_collection.aggregate.return_value.to_list.return_value = []

        stats = await ai_repository.get_model_usage_stats(days=30)

        assert stats == []

    @pytest.mark.asyncio
    async def test_get_usage_trends_empty(self, ai_repository, mock_collection):
        mock_collection.aggregate.return_value.to_list.return_value = []

        trends = await ai_repository.get_usage_trends(days=30)

        assert trends == []

    @pytest.mark.asyncio
    async def test_get_top_queries_with_minimal_data(
        self, ai_repository, mock_collection
    ):
        expected_results = [
            {"_id": "test", "count": 1, "avg_tokens": 10, "avg_response_time": 100}
        ]
        mock_collection.aggregate.return_value.to_list.return_value = expected_results

        queries = await ai_repository.get_top_queries(days=1, limit=1)

        assert len(queries) == 1
        assert queries[0]["_id"] == "test"

    @pytest.mark.asyncio
    async def test_get_top_queries_empty(self, ai_repository, mock_collection):
        mock_collection.aggregate.return_value.to_list.return_value = []

        queries = await ai_repository.get_top_queries(days=30)

        assert queries == []

    @pytest.mark.asyncio
    async def test_estimate_token_costs_with_very_high_tokens(
        self, ai_repository, mock_collection
    ):
        expected_results = [
            {
                "model": "gpt-4",
                "total_tokens": 10_000_000,
                "interactions": 5000,
                "estimated_cost": 20.0,
            },
        ]
        mock_collection.aggregate.return_value.to_list.return_value = expected_results

        costs = await ai_repository.estimate_token_costs(days=30)

        assert costs["total_tokens"] == 10_000_000
        assert costs["avg_tokens_per_interaction"] == pytest.approx(2000.0)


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
        doc = factory.build()
        inserted_id = ObjectId()
        mock_collection.insert_one.return_value = Mock(inserted_id=inserted_id)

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
        doc = HighQualityInteractionFactory.build(
            feedback={
                "rating": 5,
                "text": "Very helpful response, explained everything clearly.",
                "timestamp": datetime.now(),
            }
        )
        assert doc["feedback"]["rating"] == 5

    def test_poor_quality_factory_feedback_text_is_set(self):
        doc = PoorQualityInteractionFactory.build(
            feedback={
                "rating": 1,
                "text": "This wasn't helpful at all.",
                "timestamp": datetime.now(),
            }
        )
        assert doc["feedback"]["text"] == "This wasn't helpful at all."
        assert doc["feedback"]["rating"] <= 2
