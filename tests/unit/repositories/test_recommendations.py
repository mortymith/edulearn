"""
Unit tests for RecommendationRepository.

Tests all recommendation operations including storing recommendations,
scoring, click tracking, and effectiveness analytics.

Test classes
────────────
TestRecommendationStorage      - save_recommendations (new/update/sort)
TestRecommendationRetrieval    - get_for_user, get_recommendation_scores,
                                  get_top_recommendations
TestClickTracking              - record_click
TestRecommendationEffectiveness- get_recommendation_effectiveness
TestCleanup                    - cleanup_expired
TestDocumentStructure          - field presence, score ordering, factory keys
TestQueryFilters               - filter construction for every method
TestAnalyticsPipelines         - pipeline stage assertions
TestEdgeCases                  - empty recs, no data, enrolled filter
TestFactoryVariants            - parametrized coverage of factory classes
"""

from datetime import datetime, timedelta
from unittest.mock import AsyncMock, Mock, patch

import pytest
from app.repositories.recommendations import RecommendationRepository
from bson import ObjectId
from tests.factories.recommendation_factory import RecommendationFactory


# ──────────────────────────────────────────────────────────────────────────────
# Fixtures
# ──────────────────────────────────────────────────────────────────────────────
@pytest.fixture
def recommendation_repository(mock_db, mock_collection):
    """Create a RecommendationRepository instance."""
    repo = RecommendationRepository(mock_db)
    repo.collection = mock_collection
    return repo


@pytest.fixture
def sample_recommendations():
    """
    Create sample recommendations document.

    Uses naive datetimes (no tzinfo) to match the naive datetime.now() /
    datetime.now() calls inside recommendations.py, avoiding offset-aware
    vs offset-naive comparison errors.
    """
    recs = [
        RecommendationFactory.generate_recommendation(
            rec_type="collaborative", min_score=0.5
        )
        for _ in range(5)
    ]
    recs.sort(key=lambda x: x["score"], reverse=True)
    return {
        "_id": ObjectId("507f1f77bcf86cd799439011"),
        "userId": ObjectId("507f1f77bcf86cd799439001"),
        "recommendations": recs,
        "generatedAt": datetime.now(),
        "expiresAt": datetime.now() + timedelta(days=7),
    }


@pytest.fixture
def sample_recs_list():
    """Create a plain list of recommendation dicts for use as input data."""
    return [
        {"courseId": ObjectId(), "score": 0.95, "type": "collaborative"},
        {"courseId": ObjectId(), "score": 0.85, "type": "content_based"},
        {"courseId": ObjectId(), "score": 0.75, "type": "popular"},
    ]


# ──────────────────────────────────────────────────────────────────────────────
# Helpers
# ──────────────────────────────────────────────────────────────────────────────


def _cursor(*docs):
    """
    Return an asynchronous cursor mock.

    The cursor is an AsyncMock so it can be awaited in base.py's aggregate method.
    to_list is defined as an asynchronous function returning the list of docs.
    """
    cursor = AsyncMock()

    # Define to_list as a coroutine function that returns the docs
    async def _to_list(*args, **kwargs):
        return list(docs)

    cursor.to_list = _to_list
    return cursor


def _update_mock(modified_count=1, upserted_id=None):
    """Return a mock pymongo UpdateResult."""
    result = Mock()
    result.modified_count = modified_count
    result.upserted_id = upserted_id
    return result


def _delete_mock(deleted_count=0):
    """Return a mock pymongo DeleteResult."""
    result = Mock()
    result.deleted_count = deleted_count
    return result


# ──────────────────────────────────────────────────────────────────────────────
# TestRecommendationStorage
# ──────────────────────────────────────────────────────────────────────────────


class TestRecommendationStorage:
    """Tests for storing recommendations."""

    @pytest.mark.asyncio
    async def test_save_recommendations_new(
        self, recommendation_repository, mock_collection, sample_recs_list
    ):
        """Test saving new recommendations for a user (upsert path)."""
        user_id = ObjectId()
        upserted_id = ObjectId()

        mock_collection.update_one.return_value = _update_mock(
            modified_count=0, upserted_id=upserted_id
        )

        result = await recommendation_repository.save_recommendations(
            user_id, sample_recs_list, ttl_days=7
        )

        assert result == upserted_id
        called_update = mock_collection.update_one.call_args[0][1]
        assert "$set" in called_update
        assert "recommendations" in called_update["$set"]
        assert len(called_update["$set"]["recommendations"]) == 3

    @pytest.mark.asyncio
    async def test_save_recommendations_update_existing(
        self, recommendation_repository, mock_collection, sample_recommendations
    ):
        """Test updating existing recommendations (update path)."""
        user_id = sample_recommendations["userId"]
        new_recs = [
            {"courseId": ObjectId(), "score": 0.98, "type": "collaborative"},
            {"courseId": ObjectId(), "score": 0.92, "type": "content_based"},
        ]

        mock_collection.update_one.return_value = _update_mock(
            modified_count=1, upserted_id=None
        )
        mock_collection.find_one.return_value = sample_recommendations

        result = await recommendation_repository.save_recommendations(
            user_id, new_recs, ttl_days=7
        )

        assert result == sample_recommendations["_id"]

    @pytest.mark.asyncio
    async def test_save_recommendations_sorts_by_score(
        self, recommendation_repository, mock_collection
    ):
        """Test that recommendations are sorted by score descending before saving."""
        user_id = ObjectId()
        recs = [
            {"courseId": ObjectId(), "score": 0.75, "type": "popular"},
            {"courseId": ObjectId(), "score": 0.95, "type": "collaborative"},
            {"courseId": ObjectId(), "score": 0.85, "type": "content_based"},
        ]

        mock_collection.update_one.return_value = _update_mock(
            modified_count=0, upserted_id=ObjectId()
        )

        await recommendation_repository.save_recommendations(user_id, recs)

        called_update = mock_collection.update_one.call_args[0][1]
        saved_recs = called_update["$set"]["recommendations"]
        scores = [r["score"] for r in saved_recs]
        assert scores == sorted(scores, reverse=True)
        assert saved_recs[0]["score"] == 0.95
        assert saved_recs[1]["score"] == 0.85
        assert saved_recs[2]["score"] == 0.75

    @pytest.mark.asyncio
    async def test_save_recommendations_upsert_flag(
        self, recommendation_repository, mock_collection
    ):
        """Test that save_recommendations calls update_one with upsert=True."""
        mock_collection.update_one.return_value = _update_mock(
            modified_count=0, upserted_id=ObjectId()
        )

        await recommendation_repository.save_recommendations(
            ObjectId(), [{"courseId": ObjectId(), "score": 0.9, "type": "popular"}]
        )

        call_kwargs = mock_collection.update_one.call_args[1]
        assert call_kwargs.get("upsert") is True

    @pytest.mark.asyncio
    async def test_save_recommendations_sets_generated_at(
        self, recommendation_repository, mock_collection
    ):
        """Test that generatedAt and expiresAt are written to the $set block."""
        mock_collection.update_one.return_value = _update_mock(
            modified_count=0, upserted_id=ObjectId()
        )

        await recommendation_repository.save_recommendations(
            ObjectId(),
            [{"courseId": ObjectId(), "score": 0.9, "type": "popular"}],
            ttl_days=14,
        )

        called_update = mock_collection.update_one.call_args[0][1]
        assert "generatedAt" in called_update["$set"]
        assert "expiresAt" in called_update["$set"]

    @pytest.mark.asyncio
    async def test_save_recommendations_each_rec_has_expiry(
        self, recommendation_repository, mock_collection
    ):
        """Test that each saved recommendation has its own expiresAt."""
        mock_collection.update_one.return_value = _update_mock(
            modified_count=0, upserted_id=ObjectId()
        )

        await recommendation_repository.save_recommendations(
            ObjectId(),
            [{"courseId": ObjectId(), "score": 0.9, "type": "collaborative"}],
            ttl_days=7,
        )

        called_update = mock_collection.update_one.call_args[0][1]
        for rec in called_update["$set"]["recommendations"]:
            assert "expiresAt" in rec


# ──────────────────────────────────────────────────────────────────────────────
# TestRecommendationRetrieval
# ──────────────────────────────────────────────────────────────────────────────


class TestRecommendationRetrieval:
    """Tests for retrieving recommendations."""

    @pytest.mark.asyncio
    async def test_get_for_user(
        self, recommendation_repository, mock_collection, sample_recommendations
    ):
        """Test getting recommendations for a user."""
        user_id = sample_recommendations["userId"]
        mock_collection.find_one.return_value = sample_recommendations

        result = await recommendation_repository.get_for_user(user_id)

        assert result is not None
        assert result["userId"] == user_id
        called_filter = mock_collection.find_one.call_args[0][0]
        assert called_filter["userId"] == user_id
        assert "$gt" in called_filter["expiresAt"]

    @pytest.mark.asyncio
    async def test_get_for_user_not_found(
        self, recommendation_repository, mock_collection
    ):
        """Test getting recommendations when none exist."""
        mock_collection.find_one.return_value = None

        result = await recommendation_repository.get_for_user(ObjectId())

        assert result is None

    @pytest.mark.asyncio
    async def test_get_for_user_with_limit(
        self, recommendation_repository, mock_collection, sample_recommendations
    ):
        """Test getting recommendations with limit."""
        user_id = sample_recommendations["userId"]
        mock_collection.find_one.return_value = sample_recommendations

        result = await recommendation_repository.get_for_user(user_id, limit=2)

        assert len(result["recommendations"]) == 2

    @pytest.mark.asyncio
    async def test_get_for_user_with_min_score(
        self, recommendation_repository, mock_collection, sample_recommendations
    ):
        """Test getting recommendations with minimum score filter."""
        user_id = sample_recommendations["userId"]
        mock_collection.find_one.return_value = sample_recommendations

        result = await recommendation_repository.get_for_user(user_id, min_score=0.8)

        for rec in result["recommendations"]:
            assert rec["score"] >= 0.8

    @pytest.mark.asyncio
    async def test_get_for_user_filter_has_expiry_gt(
        self, recommendation_repository, mock_collection, sample_recommendations
    ):
        """Test that get_for_user passes an expiresAt $gt filter to find_one."""
        user_id = sample_recommendations["userId"]
        mock_collection.find_one.return_value = sample_recommendations

        await recommendation_repository.get_for_user(user_id)

        called_filter = mock_collection.find_one.call_args[0][0]
        assert "expiresAt" in called_filter
        assert "$gt" in called_filter["expiresAt"]
        assert isinstance(called_filter["expiresAt"]["$gt"], datetime)

    @pytest.mark.asyncio
    async def test_get_recommendation_scores(
        self, recommendation_repository, mock_collection, sample_recommendations
    ):
        """Test getting scores for specific courses."""
        user_id = sample_recommendations["userId"]
        course_ids = [
            rec["courseId"] for rec in sample_recommendations["recommendations"][:3]
        ]
        mock_collection.find_one.return_value = sample_recommendations

        scores = await recommendation_repository.get_recommendation_scores(
            user_id, course_ids
        )

        assert len(scores) == 3
        for rec in sample_recommendations["recommendations"][:3]:
            assert str(rec["courseId"]) in scores

    @pytest.mark.asyncio
    async def test_get_recommendation_scores_returns_floats(
        self, recommendation_repository, mock_collection, sample_recommendations
    ):
        """Test that returned scores are numeric values."""
        user_id = sample_recommendations["userId"]
        course_ids = [
            rec["courseId"] for rec in sample_recommendations["recommendations"][:2]
        ]
        mock_collection.find_one.return_value = sample_recommendations

        scores = await recommendation_repository.get_recommendation_scores(
            user_id, course_ids
        )

        for score in scores.values():
            assert isinstance(score, (int, float))

    @pytest.mark.asyncio
    async def test_get_top_recommendations(
        self, recommendation_repository, mock_collection, sample_recommendations
    ):
        """Test getting top recommendations with course details."""
        user_id = sample_recommendations["userId"]
        mock_collection.find_one.return_value = sample_recommendations

        with patch(
            "app.repositories.courses.CourseRepository"
        ) as mock_course_repo_class:
            mock_course_repo = AsyncMock()
            mock_course_repo.find_many.return_value = [
                {"_id": rec["courseId"], "title": f"Course {i}", "slug": f"course-{i}"}
                for i, rec in enumerate(sample_recommendations["recommendations"])
            ]
            mock_course_repo_class.return_value = mock_course_repo

            results = await recommendation_repository.get_top_recommendations(
                user_id, limit=5, exclude_enrolled=False
            )

        assert len(results) == 5
        for result in results:
            assert "course" in result
            assert "score" in result

    @pytest.mark.asyncio
    async def test_get_top_recommendations_no_recs(
        self, recommendation_repository, mock_collection
    ):
        """Test getting top recommendations when none exist."""
        mock_collection.find_one.return_value = None

        results = await recommendation_repository.get_top_recommendations(
            ObjectId(), limit=10
        )

        assert results == []


# ──────────────────────────────────────────────────────────────────────────────
# TestClickTracking
# ──────────────────────────────────────────────────────────────────────────────


class TestClickTracking:
    """Tests for click tracking operations."""

    @pytest.mark.asyncio
    async def test_record_click(self, recommendation_repository, mock_collection):
        """Test recording a click on a recommendation."""
        user_id = ObjectId()
        course_id = ObjectId()
        mock_collection.update_one.return_value = _update_mock(modified_count=1)

        result = await recommendation_repository.record_click(user_id, course_id)

        assert result is True
        called_update = mock_collection.update_one.call_args[0][1]
        assert "$inc" in called_update
        assert "$set" in called_update
        assert "recommendations.$.clicks" in called_update["$inc"]

    @pytest.mark.asyncio
    async def test_record_click_increments_by_one(
        self, recommendation_repository, mock_collection
    ):
        """Test that the click increment value is 1."""
        mock_collection.update_one.return_value = _update_mock(modified_count=1)

        await recommendation_repository.record_click(ObjectId(), ObjectId())

        called_update = mock_collection.update_one.call_args[0][1]
        assert called_update["$inc"]["recommendations.$.clicks"] == 1

    @pytest.mark.asyncio
    async def test_record_click_sets_last_clicked(
        self, recommendation_repository, mock_collection
    ):
        """Test that record_click writes a lastClicked timestamp."""
        mock_collection.update_one.return_value = _update_mock(modified_count=1)

        await recommendation_repository.record_click(ObjectId(), ObjectId())

        called_update = mock_collection.update_one.call_args[0][1]
        assert "recommendations.$.lastClicked" in called_update["$set"]
        assert isinstance(
            called_update["$set"]["recommendations.$.lastClicked"], datetime
        )

    @pytest.mark.asyncio
    async def test_record_click_filter_targets_correct_doc(
        self, recommendation_repository, mock_collection
    ):
        """Test that record_click targets the right userId and courseId in the filter."""
        user_id = ObjectId()
        course_id = ObjectId()
        mock_collection.update_one.return_value = _update_mock(modified_count=1)

        await recommendation_repository.record_click(user_id, course_id)

        called_filter = mock_collection.update_one.call_args[0][0]
        assert called_filter["userId"] == user_id
        assert called_filter["recommendations.courseId"] == course_id

    @pytest.mark.asyncio
    async def test_record_click_not_found(
        self, recommendation_repository, mock_collection
    ):
        """Test recording click for non-existent recommendation."""
        mock_collection.update_one.return_value = _update_mock(modified_count=0)

        result = await recommendation_repository.record_click(ObjectId(), ObjectId())

        assert result is False


# ──────────────────────────────────────────────────────────────────────────────
# TestRecommendationEffectiveness
# ──────────────────────────────────────────────────────────────────────────────


class TestRecommendationEffectiveness:
    """Tests for recommendation effectiveness analytics."""

    @pytest.mark.asyncio
    async def test_get_recommendation_effectiveness(
        self, recommendation_repository, mock_collection
    ):
        """Test getting recommendation effectiveness metrics."""
        expected_results = [
            {
                "type": "collaborative",
                "total_recommended": 1000,
                "total_clicks": 150,
                "click_through_rate": 15.0,
                "avg_score": 0.85,
                "unique_users": 200,
            },
            {
                "type": "content_based",
                "total_recommended": 800,
                "total_clicks": 120,
                "click_through_rate": 15.0,
                "avg_score": 0.82,
                "unique_users": 180,
            },
        ]
        mock_collection.aggregate.return_value = _cursor(*expected_results)

        metrics = await recommendation_repository.get_recommendation_effectiveness(
            days=30
        )

        assert metrics["total_recommendations"] == 1800
        assert metrics["total_clicks"] == 270
        assert metrics["overall_ctr"] == pytest.approx(15.0)
        assert len(metrics["by_type"]) == 2

    @pytest.mark.asyncio
    async def test_get_recommendation_effectiveness_no_data(
        self, recommendation_repository, mock_collection
    ):
        """Test effectiveness metrics with no data."""
        mock_collection.aggregate.return_value = _cursor()

        metrics = await recommendation_repository.get_recommendation_effectiveness(
            days=30
        )

        assert metrics["total_recommendations"] == 0
        assert metrics["total_clicks"] == 0
        assert metrics["overall_ctr"] == 0
        assert metrics["by_type"] == []

    @pytest.mark.asyncio
    async def test_get_recommendation_effectiveness_pipeline_has_match_stage(
        self, recommendation_repository, mock_collection
    ):
        """Test that the pipeline includes a timestamp $match stage."""
        mock_collection.aggregate.return_value = _cursor()

        await recommendation_repository.get_recommendation_effectiveness(days=30)

        pipeline = mock_collection.aggregate.call_args[0][0]
        match_stage = pipeline[0]["$match"]
        assert "$gte" in match_stage["generatedAt"]
        assert isinstance(match_stage["generatedAt"]["$gte"], datetime)

    @pytest.mark.asyncio
    async def test_get_recommendation_effectiveness_pipeline_sorted_by_total(
        self, recommendation_repository, mock_collection
    ):
        """Test that the pipeline sorts by total_recommended descending."""
        mock_collection.aggregate.return_value = _cursor()

        await recommendation_repository.get_recommendation_effectiveness(days=30)

        pipeline = mock_collection.aggregate.call_args[0][0]
        sort_stages = [s for s in pipeline if "$sort" in s]
        assert sort_stages[0]["$sort"]["total_recommended"] == -1

    @pytest.mark.asyncio
    @pytest.mark.parametrize("days", [7, 30, 90])
    async def test_get_recommendation_effectiveness_respects_days(
        self, recommendation_repository, mock_collection, days
    ):
        """Test that different day windows produce a valid cutoff datetime."""
        mock_collection.aggregate.return_value = _cursor()

        await recommendation_repository.get_recommendation_effectiveness(days=days)

        pipeline = mock_collection.aggregate.call_args[0][0]
        cutoff = pipeline[0]["$match"]["generatedAt"]["$gte"]
        assert isinstance(cutoff, datetime)

    @pytest.mark.asyncio
    async def test_get_recommendation_effectiveness_unique_users_summed(
        self, recommendation_repository, mock_collection
    ):
        """Test that unique_users_reached sums across all types."""
        expected_results = [
            {
                "type": "collaborative",
                "total_recommended": 10,
                "total_clicks": 1,
                "click_through_rate": 10.0,
                "avg_score": 0.8,
                "unique_users": 50,
            },
            {
                "type": "popular",
                "total_recommended": 5,
                "total_clicks": 0,
                "click_through_rate": 0.0,
                "avg_score": 0.9,
                "unique_users": 30,
            },
        ]
        mock_collection.aggregate.return_value = _cursor(*expected_results)

        metrics = await recommendation_repository.get_recommendation_effectiveness(
            days=30
        )

        assert metrics["unique_users_reached"] == 80


# ──────────────────────────────────────────────────────────────────────────────
# TestCleanup
# ──────────────────────────────────────────────────────────────────────────────


class TestCleanup:
    """Tests for cleanup operations."""

    @pytest.mark.asyncio
    async def test_cleanup_expired(self, recommendation_repository, mock_collection):
        """Test removing expired recommendation documents."""
        mock_collection.delete_many.return_value = _delete_mock(deleted_count=50)

        deleted_count = await recommendation_repository.cleanup_expired()

        assert deleted_count == 50
        called_filter = mock_collection.delete_many.call_args[0][0]
        assert "expiresAt" in called_filter
        assert "$lt" in called_filter["expiresAt"]

    @pytest.mark.asyncio
    async def test_cleanup_expired_uses_lt_datetime(
        self, recommendation_repository, mock_collection
    ):
        """Test that cleanup uses $lt with a datetime cutoff."""
        mock_collection.delete_many.return_value = _delete_mock()

        await recommendation_repository.cleanup_expired()

        called_filter = mock_collection.delete_many.call_args[0][0]
        assert isinstance(called_filter["expiresAt"]["$lt"], datetime)

    @pytest.mark.asyncio
    async def test_cleanup_expired_no_data(
        self, recommendation_repository, mock_collection
    ):
        """Test cleanup with no expired documents."""
        mock_collection.delete_many.return_value = _delete_mock(deleted_count=0)

        deleted_count = await recommendation_repository.cleanup_expired()

        assert deleted_count == 0


# ──────────────────────────────────────────────────────────────────────────────
# TestDocumentStructure
# ──────────────────────────────────────────────────────────────────────────────


class TestDocumentStructure:
    """Tests for saved document field presence and structural correctness."""

    @pytest.mark.asyncio
    async def test_saved_document_set_block_has_required_fields(
        self, recommendation_repository, mock_collection
    ):
        """Test that the $set block contains recommendations, generatedAt, expiresAt."""
        mock_collection.update_one.return_value = _update_mock(
            modified_count=0, upserted_id=ObjectId()
        )

        await recommendation_repository.save_recommendations(
            ObjectId(),
            [{"courseId": ObjectId(), "score": 0.9, "type": "collaborative"}],
        )

        called_update = mock_collection.update_one.call_args[0][1]
        for field in ("recommendations", "generatedAt", "expiresAt"):
            assert field in called_update["$set"], f"Missing $set field: {field}"

    @pytest.mark.asyncio
    async def test_saved_recommendation_has_required_fields(
        self, recommendation_repository, mock_collection
    ):
        """Test that each saved recommendation dict has courseId, type, score, expiresAt."""
        mock_collection.update_one.return_value = _update_mock(
            modified_count=0, upserted_id=ObjectId()
        )

        await recommendation_repository.save_recommendations(
            ObjectId(),
            [{"courseId": ObjectId(), "score": 0.85, "type": "popular"}],
        )

        called_update = mock_collection.update_one.call_args[0][1]
        rec = called_update["$set"]["recommendations"][0]
        for field in ("courseId", "type", "score", "expiresAt"):
            assert field in rec, f"Missing recommendation field: {field}"

    def test_factory_document_has_required_keys(self):
        """Test that RecommendationFactory.build() produces all required keys."""
        doc = RecommendationFactory.build()
        for field in ("userId", "recommendations", "generatedAt", "expiresAt"):
            assert field in doc, f"Missing field: {field}"

    def test_factory_recommendations_are_sorted_by_score(self):
        """Test that factory-generated recommendations are sorted by score descending."""
        doc = RecommendationFactory.build()
        scores = [r["score"] for r in doc["recommendations"]]
        assert scores == sorted(scores, reverse=True)

    def test_factory_each_recommendation_has_required_keys(self):
        """Test that each recommendation item has courseId, type, score, clicks."""
        doc = RecommendationFactory.build()
        for rec in doc["recommendations"]:
            for field in ("courseId", "type", "score", "clicks"):
                assert field in rec, f"Recommendation missing field: {field}"

    def test_factory_generate_recommendation_returns_valid_dict(self):
        """Test that generate_recommendation returns a dict with required keys."""
        rec = RecommendationFactory.generate_recommendation(
            rec_type="collaborative", min_score=0.5
        )
        assert "courseId" in rec
        assert "type" in rec
        assert "score" in rec
        assert rec["score"] >= 0.5
        assert rec["clicks"] == 0


# ──────────────────────────────────────────────────────────────────────────────
# TestQueryFilters
# ──────────────────────────────────────────────────────────────────────────────


class TestQueryFilters:
    """Tests for filter construction across all query and update methods."""

    @pytest.mark.asyncio
    async def test_get_for_user_scopes_to_user(
        self, recommendation_repository, mock_collection, sample_recommendations
    ):
        """Test that get_for_user always scopes the query to the given userId."""
        user_id = sample_recommendations["userId"]
        mock_collection.find_one.return_value = sample_recommendations

        await recommendation_repository.get_for_user(user_id)

        called_filter = mock_collection.find_one.call_args[0][0]
        assert called_filter["userId"] == user_id

    @pytest.mark.asyncio
    async def test_save_recommendations_filter_targets_user(
        self, recommendation_repository, mock_collection
    ):
        """Test that save_recommendations targets the correct userId in the filter."""
        user_id = ObjectId()
        mock_collection.update_one.return_value = _update_mock(
            modified_count=0, upserted_id=ObjectId()
        )

        await recommendation_repository.save_recommendations(
            user_id, [{"courseId": ObjectId(), "score": 0.9, "type": "popular"}]
        )

        called_filter = mock_collection.update_one.call_args[0][0]
        assert called_filter["userId"] == user_id

    @pytest.mark.asyncio
    async def test_record_click_filter_uses_positional_operator(
        self, recommendation_repository, mock_collection
    ):
        """Test that record_click uses the positional $ operator key in $inc."""
        mock_collection.update_one.return_value = _update_mock(modified_count=1)

        await recommendation_repository.record_click(ObjectId(), ObjectId())

        called_update = mock_collection.update_one.call_args[0][1]
        assert "recommendations.$.clicks" in called_update["$inc"]

    @pytest.mark.asyncio
    async def test_cleanup_expired_filter_has_lt_expiry(
        self, recommendation_repository, mock_collection
    ):
        """Test that cleanup_expired uses $lt on expiresAt."""
        mock_collection.delete_many.return_value = _delete_mock()

        await recommendation_repository.cleanup_expired()

        called_filter = mock_collection.delete_many.call_args[0][0]
        assert "$lt" in called_filter["expiresAt"]


# ──────────────────────────────────────────────────────────────────────────────
# TestEdgeCases
# ──────────────────────────────────────────────────────────────────────────────


class TestEdgeCases:
    """Tests for edge cases and error conditions."""

    @pytest.mark.asyncio
    async def test_save_empty_recommendations(
        self, recommendation_repository, mock_collection
    ):
        """Test saving empty recommendations list."""
        upserted_id = ObjectId()
        mock_collection.update_one.return_value = _update_mock(
            modified_count=0, upserted_id=upserted_id
        )

        result = await recommendation_repository.save_recommendations(ObjectId(), [])

        assert result == upserted_id
        called_update = mock_collection.update_one.call_args[0][1]
        assert called_update["$set"]["recommendations"] == []

    @pytest.mark.asyncio
    async def test_get_recommendation_scores_empty(
        self, recommendation_repository, mock_collection
    ):
        """Test getting scores with no recommendations."""
        mock_collection.find_one.return_value = None

        scores = await recommendation_repository.get_recommendation_scores(
            ObjectId(), [ObjectId(), ObjectId()]
        )

        assert scores == {}

    @pytest.mark.asyncio
    async def test_get_for_user_limit_zero_returns_all(
        self, recommendation_repository, mock_collection, sample_recommendations
    ):
        """Test that limit=0 is falsy so no slice is applied — all recs are returned."""
        user_id = sample_recommendations["userId"]
        mock_collection.find_one.return_value = sample_recommendations

        result = await recommendation_repository.get_for_user(user_id, limit=0)

        assert len(result["recommendations"]) == len(
            sample_recommendations["recommendations"]
        )

    @pytest.mark.asyncio
    async def test_get_top_recommendations_with_enrolled_filter(
        self, recommendation_repository, mock_collection, sample_recommendations
    ):
        """Test top recommendations with enrolled course filtering."""
        user_id = sample_recommendations["userId"]
        mock_collection.find_one.return_value = sample_recommendations

        with patch(
            "app.repositories.courses.CourseRepository"
        ) as mock_course_repo_class:
            mock_course_repo = AsyncMock()
            mock_course_repo.find_many.return_value = [
                {"_id": rec["courseId"], "title": f"Course {i}"}
                for i, rec in enumerate(sample_recommendations["recommendations"])
            ]
            mock_course_repo_class.return_value = mock_course_repo

            with patch(
                "app.repositories.enrollments.EnrollmentRepository"
            ) as mock_enr_class:
                mock_enr = AsyncMock()
                mock_enr.find_by_user.return_value = [
                    {
                        "courseId": sample_recommendations["recommendations"][0][
                            "courseId"
                        ]
                    }
                ]
                mock_enr_class.return_value = mock_enr

                results = await recommendation_repository.get_top_recommendations(
                    user_id, limit=5, exclude_enrolled=True
                )

        assert len(results) == 4

    @pytest.mark.asyncio
    async def test_get_recommendation_effectiveness_overall_ctr_zero_when_no_recs(
        self, recommendation_repository, mock_collection
    ):
        """Test that overall_ctr is 0 when total_recommendations is 0."""
        mock_collection.aggregate.return_value = _cursor()

        metrics = await recommendation_repository.get_recommendation_effectiveness(
            days=30
        )

        assert metrics["overall_ctr"] == 0

    @pytest.mark.asyncio
    async def test_save_single_recommendation(
        self, recommendation_repository, mock_collection
    ):
        """Test saving exactly one recommendation."""
        mock_collection.update_one.return_value = _update_mock(
            modified_count=0, upserted_id=ObjectId()
        )

        await recommendation_repository.save_recommendations(
            ObjectId(),
            [{"courseId": ObjectId(), "score": 1.0, "type": "collaborative"}],
        )

        called_update = mock_collection.update_one.call_args[0][1]
        assert len(called_update["$set"]["recommendations"]) == 1


# ──────────────────────────────────────────────────────────────────────────────
# TestFactoryVariants
# ──────────────────────────────────────────────────────────────────────────────


class TestFactoryVariants:
    """
    Parametrized coverage of all specialised factory classes.

    Verifies that each factory produces a document with the correct structure
    and that recommendations can be passed directly to save_recommendations.
    """

    @pytest.mark.parametrize(
        "factory",
        [
            RecommendationFactory,
        ],
    )
    def test_factory_document_has_required_keys(self, factory):
        """Test that every factory produces a document with all required top-level keys."""
        doc = factory.build()
        for field in ("userId", "recommendations", "generatedAt", "expiresAt"):
            assert field in doc, f"{factory.__name__} missing field: {field}"

    @pytest.mark.parametrize(
        "factory",
        [
            RecommendationFactory,
        ],
    )
    def test_factory_recommendations_are_non_empty(self, factory):
        """Test that every factory produces at least one recommendation."""
        doc = factory.build()
        assert len(doc["recommendations"]) > 0

    @pytest.mark.parametrize(
        "factory",
        [
            RecommendationFactory,
        ],
    )
    def test_factory_recommendations_sorted_by_score(self, factory):
        """Test that factory recommendations are sorted by score descending."""
        doc = factory.build()
        scores = [r["score"] for r in doc["recommendations"]]
        assert scores == sorted(scores, reverse=True)

    def test_generate_recommendation_score_is_numeric(self):
        """Test that generate_recommendation returns a numeric score value."""
        for min_score in [0.5, 0.7, 0.9]:
            rec = RecommendationFactory.generate_recommendation(
                rec_type="collaborative", min_score=min_score
            )
            assert isinstance(rec["score"], (int, float))

    @pytest.mark.parametrize(
        "rec_type",
        ["collaborative", "content_based", "popular", "trending", "similar_users"],
    )
    def test_generate_recommendation_stores_type(self, rec_type):
        """Test that generate_recommendation stores the given type."""
        rec = RecommendationFactory.generate_recommendation(
            rec_type=rec_type, min_score=0.5
        )
        assert rec["type"] == rec_type

    @pytest.mark.asyncio
    async def test_factory_recs_can_be_saved_via_repository(
        self, recommendation_repository, mock_collection
    ):
        """Test that factory-generated recs can be passed directly to save_recommendations."""
        doc = RecommendationFactory.build()
        mock_collection.update_one.return_value = _update_mock(
            modified_count=0, upserted_id=ObjectId()
        )

        result = await recommendation_repository.save_recommendations(
            doc["userId"], doc["recommendations"]
        )

        assert result is not None

    def test_generate_recommendation_returns_one_of_valid_types(self):
        """Test that generate_recommendation returns one of the known valid rec types."""
        valid_types = {
            "collaborative",
            "content_based",
            "popular",
            "trending",
            "similar_users",
        }
        for rec_type in valid_types:
            rec = RecommendationFactory.generate_recommendation(
                rec_type=rec_type, min_score=0.5
            )
            assert rec["type"] == rec_type

    def test_factory_build_with_explicit_recommendations(self):
        """Test that passing recommendationsGen= explicitly stores the provided list."""
        recs = [
            RecommendationFactory.generate_recommendation(
                rec_type="collaborative", min_score=0.5
            )
            for _ in range(3)
        ]
        doc = RecommendationFactory.build(recommendationsGen=recs)
        assert len(doc["recommendations"]) == 3
