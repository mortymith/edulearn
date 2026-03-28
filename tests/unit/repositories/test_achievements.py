"""
Unit tests for AchievementRepository.

Tests all achievement operations including progress tracking,
earned achievements, leaderboards, and gamification features.

Test classes
────────────
TestAchievementFindMethods      - find_by_user, find_in_progress, find_by_type,
                                  find_recent_earned
TestAchievementProgress         - track_progress, mark_earned, create_achievement
TestProgressCalculations        - percentComplete math, overshoot clamping,
                                  zero-target guard, large increment
TestAchievementValidation       - document field structure, defaults, optional fields
TestAchievementStats            - get_user_stats, get_leaderboard,
                                  get_achievement_stats
TestLeaderboardBehaviour        - ranking order, type filter, limit enforcement
TestEdgeCases                   - negative increment, all tiers, empty results,
                                  custom metadata
TestConcurrentProgress          - mixed earned/unearned state in one call,
                                  multiple completions in one call
TestAchievementTypes            - course_completion, streak_achiever end-to-end
TestFactoryVariants             - parametrized coverage of all factory specialisations
"""

from datetime import UTC, datetime
from unittest.mock import Mock

import pytest
from bson import ObjectId
from tests.factories.achievement_factory import (
    AchievementFactory,
    CourseCompletionAchievementFactory,
    EarlyBirdAchievementFactory,
    NightOwlAchievementFactory,
    PerfectScoreAchievementFactory,
    QuizMasterAchievementFactory,
    StreakAchieverAchievementFactory,
)

# ──────────────────────────────────────────────────────────────────────────────
# Helpers
# ──────────────────────────────────────────────────────────────────────────────


def _cursor(*docs):
    """
    Return a synchronous cursor mock that supports sort/limit/skip chaining
    and is consumable by list().

    base.Repository.find_many does:
        cursor = collection.find(filter, projection)
        cursor = cursor.sort(sort)
        cursor = cursor.limit(limit)
        documents = list(cursor)

    Each chained method must return the cursor itself so the chain works,
    and __iter__ must be set so list() can consume it.
    """
    cursor = Mock()
    cursor.sort.return_value = cursor
    cursor.limit.return_value = cursor
    cursor.skip.return_value = cursor
    cursor.__iter__ = Mock(return_value=iter(list(docs)))
    return cursor


def _update_mock(modified_count=1):
    """
    Return a mock pymongo UpdateResult.

    Eliminates the three-line mock_result boilerplate repeated throughout
    update_one tests.  Both modified_count and upserted_id must be present
    because base.Repository.update_one reads both attributes.
    """
    result = Mock()
    result.modified_count = modified_count
    result.upserted_id = None
    return result


def _insert_mock(inserted_id=None):
    """
    Return a mock pymongo InsertOneResult.

    Eliminates the two-line mock_result boilerplate repeated throughout
    insert_one tests.
    """
    result = Mock()
    result.inserted_id = inserted_id or ObjectId()
    return result


def _make_achievement(current, target, earned_at=None):
    """
    Build an in-progress or earned achievement dict with a pre-assigned _id.

    Convenience wrapper so individual tests do not have to repeat the
    AchievementFactory.build + _id assignment pattern every time.
    """
    ach = AchievementFactory.build(
        progress={
            "current": current,
            "target": target,
            "percentComplete": (current / target * 100) if target else 0,
        },
        earnedAt=earned_at,
    )
    ach["_id"] = ObjectId()
    return ach


# ──────────────────────────────────────────────────────────────────────────────
# TestAchievementFindMethods
# ──────────────────────────────────────────────────────────────────────────────


class TestAchievementFindMethods:
    """Tests for specialized find methods."""

    @pytest.mark.asyncio
    async def test_find_by_user(
        self, achievement_repository, mock_collection, sample_achievement
    ):
        """Test finding achievements for a user."""
        user_id = sample_achievement["userId"]
        mock_collection.find.return_value = _cursor(sample_achievement)

        results = await achievement_repository.find_by_user(user_id)

        assert len(results) == 1
        called_filter = mock_collection.find.call_args[0][0]
        assert called_filter["userId"] == user_id
        assert called_filter["earnedAt"] == {"$ne": None}

    @pytest.mark.asyncio
    async def test_find_by_user_applies_earned_sort(
        self, achievement_repository, mock_collection, sample_achievement
    ):
        """Test that find_by_user requests a descending earnedAt sort."""
        user_id = sample_achievement["userId"]
        mock_collection.find.return_value = _cursor(sample_achievement)

        await achievement_repository.find_by_user(user_id, earned_only=True)

        # find_many passes sort=[("earnedAt", -1)] to the cursor
        assert mock_collection.find.return_value.sort.called
        sort_arg = mock_collection.find.return_value.sort.call_args[0][0]
        assert sort_arg == [("earnedAt", -1)]

    @pytest.mark.asyncio
    async def test_find_by_user_all_achievements(
        self, achievement_repository, mock_collection, sample_achievement
    ):
        """Test finding all achievements for a user (including in-progress)."""
        user_id = sample_achievement["userId"]
        mock_collection.find.return_value = _cursor(sample_achievement)

        await achievement_repository.find_by_user(user_id, earned_only=False)

        called_filter = mock_collection.find.call_args[0][0]
        assert "earnedAt" not in called_filter

    @pytest.mark.asyncio
    async def test_find_in_progress(
        self, achievement_repository, mock_collection, sample_achievement
    ):
        """Test finding in-progress achievements."""
        user_id = sample_achievement["userId"]
        mock_collection.find.return_value = _cursor(sample_achievement)

        results = await achievement_repository.find_in_progress(user_id)

        assert len(results) == 1
        called_filter = mock_collection.find.call_args[0][0]
        assert called_filter["userId"] == user_id
        assert called_filter["earnedAt"] is None
        assert "$lt" in called_filter["progress.current"]

    @pytest.mark.asyncio
    async def test_find_in_progress_empty(
        self, achievement_repository, mock_collection
    ):
        """Test finding in-progress achievements returns empty list when none exist."""
        user_id = ObjectId()
        mock_collection.find.return_value = _cursor()

        results = await achievement_repository.find_in_progress(user_id)

        assert results == []

    @pytest.mark.asyncio
    async def test_find_by_type(
        self, achievement_repository, mock_collection, sample_achievement
    ):
        """Test finding achievements by type."""
        user_id = sample_achievement["userId"]
        achievement_type = "course_completion"
        mock_collection.find.return_value = _cursor(sample_achievement)

        await achievement_repository.find_by_type(user_id, achievement_type)

        called_filter = mock_collection.find.call_args[0][0]
        assert called_filter["userId"] == user_id
        assert called_filter["achievement.type"] == achievement_type

    @pytest.mark.asyncio
    async def test_find_by_type_empty(self, achievement_repository, mock_collection):
        """Test finding achievements by type returns empty list when none match."""
        user_id = ObjectId()
        mock_collection.find.return_value = _cursor()

        results = await achievement_repository.find_by_type(user_id, "quiz_master")

        assert results == []
        called_filter = mock_collection.find.call_args[0][0]
        assert called_filter["achievement.type"] == "quiz_master"

    @pytest.mark.asyncio
    async def test_find_by_type_multiple_results(
        self, achievement_repository, mock_collection
    ):
        """Test finding multiple achievements of the same type for a user."""
        user_id = ObjectId()
        achievement_type = "course_completion"

        achievements = [
            AchievementFactory.build(
                userId=user_id,
                achievement={
                    "type": achievement_type,
                    "name": f"Course {i}",
                    "tier": "bronze",
                },
                progress={"current": i, "target": 5, "percentComplete": i / 5 * 100},
                earnedAt=None,
            )
            for i in range(3)
        ]
        mock_collection.find.return_value = _cursor(*achievements)

        results = await achievement_repository.find_by_type(user_id, achievement_type)

        assert len(results) == 3

    @pytest.mark.asyncio
    async def test_find_recent_earned(
        self, achievement_repository, mock_collection, sample_earned_achievement
    ):
        """Test finding recently earned achievements."""
        mock_collection.find.return_value = _cursor(sample_earned_achievement)

        results = await achievement_repository.find_recent_earned(limit=10)

        assert len(results) == 1
        called_filter = mock_collection.find.call_args[0][0]
        assert called_filter["earnedAt"] == {"$ne": None}

    @pytest.mark.asyncio
    async def test_find_recent_earned_for_user(
        self, achievement_repository, mock_collection, sample_earned_achievement
    ):
        """Test finding recent earned achievements for specific user."""
        user_id = sample_earned_achievement["userId"]
        mock_collection.find.return_value = _cursor(sample_earned_achievement)

        await achievement_repository.find_recent_earned(user_id=user_id, limit=5)

        called_filter = mock_collection.find.call_args[0][0]
        assert called_filter["userId"] == user_id
        assert called_filter["earnedAt"] == {"$ne": None}

    @pytest.mark.asyncio
    async def test_find_recent_earned_no_user_filter_when_omitted(
        self, achievement_repository, mock_collection, sample_earned_achievement
    ):
        """Test that omitting user_id returns global recent achievements."""
        mock_collection.find.return_value = _cursor(sample_earned_achievement)

        await achievement_repository.find_recent_earned(limit=10)

        called_filter = mock_collection.find.call_args[0][0]
        assert "userId" not in called_filter


# ──────────────────────────────────────────────────────────────────────────────
# TestAchievementProgress
# ──────────────────────────────────────────────────────────────────────────────


class TestAchievementProgress:
    """Tests for progress tracking operations."""

    @pytest.mark.asyncio
    async def test_track_progress_increment(
        self, achievement_repository, mock_collection
    ):
        """Test incrementing progress for an achievement."""
        user_id = ObjectId()
        achievement_type = "course_completion"
        achievement = _make_achievement(current=2, target=5)

        mock_collection.find.return_value = _cursor(achievement)
        mock_collection.update_one.return_value = _update_mock()

        result = await achievement_repository.track_progress(
            user_id, achievement_type, 1
        )

        assert result["updated_count"] == 1
        assert result["earned_count"] == 0

    @pytest.mark.asyncio
    async def test_track_progress_complete_achievement(
        self, achievement_repository, mock_collection
    ):
        """Test tracking progress that completes an achievement."""
        user_id = ObjectId()
        achievement_type = "course_completion"
        achievement = _make_achievement(current=2, target=5)

        mock_collection.find.return_value = _cursor(achievement)
        mock_collection.update_one.return_value = _update_mock()

        result = await achievement_repository.track_progress(
            user_id, achievement_type, 3
        )

        assert result["updated_count"] == 1
        assert result["earned_count"] == 1
        assert result["results"][0]["earned"] is True

    @pytest.mark.asyncio
    async def test_track_progress_multiple_achievements(
        self, achievement_repository, mock_collection
    ):
        """Test incrementing progress for multiple achievements."""
        user_id = ObjectId()
        achievement_type = "course_completion"

        achievements = [
            _make_achievement(current=1, target=5),  # → 2/5
            _make_achievement(current=3, target=10),  # → 4/10
            _make_achievement(current=8, target=10),  # → 9/10
        ]

        mock_collection.find.return_value = _cursor(*achievements)
        mock_collection.update_one.return_value = _update_mock()

        result = await achievement_repository.track_progress(
            user_id, achievement_type, 1
        )

        assert result["updated_count"] == 3
        assert result["earned_count"] == 0

    @pytest.mark.asyncio
    async def test_track_progress_no_achievements(
        self, achievement_repository, mock_collection
    ):
        """Test tracking progress when no achievements exist."""
        user_id = ObjectId()
        mock_collection.find.return_value = _cursor()

        result = await achievement_repository.track_progress(
            user_id, "course_completion", 1
        )

        assert result["updated_count"] == 0
        assert result["earned_count"] == 0
        assert result["results"] == []

    @pytest.mark.asyncio
    async def test_mark_earned(self, achievement_repository, mock_collection):
        """Test marking an achievement as earned."""
        achievement_id = ObjectId()
        metadata = {"courseId": ObjectId(), "score": 100}

        mock_collection.update_one.return_value = _update_mock(modified_count=1)

        result = await achievement_repository.mark_earned(achievement_id, metadata)

        assert result is True
        called_update = mock_collection.update_one.call_args[0][1]
        assert "$set" in called_update
        assert "earnedAt" in called_update["$set"]
        assert called_update["$set"]["metadata"] == metadata

    @pytest.mark.asyncio
    async def test_mark_earned_sets_datetime(
        self, achievement_repository, mock_collection
    ):
        """Test that mark_earned writes a datetime value to earnedAt."""
        achievement_id = ObjectId()
        mock_collection.update_one.return_value = _update_mock(modified_count=1)

        await achievement_repository.mark_earned(achievement_id)

        called_update = mock_collection.update_one.call_args[0][1]
        earned_at = called_update["$set"]["earnedAt"]
        assert isinstance(earned_at, datetime)

    @pytest.mark.asyncio
    async def test_mark_earned_default_metadata_is_empty_dict(
        self, achievement_repository, mock_collection
    ):
        """Test that omitting metadata defaults to an empty dict, not None."""
        achievement_id = ObjectId()
        mock_collection.update_one.return_value = _update_mock(modified_count=1)

        await achievement_repository.mark_earned(achievement_id)

        called_update = mock_collection.update_one.call_args[0][1]
        assert called_update["$set"]["metadata"] == {}

    @pytest.mark.asyncio
    async def test_mark_earned_already_earned(
        self, achievement_repository, mock_collection
    ):
        """Test marking already earned achievement."""
        achievement_id = ObjectId()
        mock_collection.update_one.return_value = _update_mock(modified_count=0)

        result = await achievement_repository.mark_earned(achievement_id)

        assert result is False

    @pytest.mark.asyncio
    async def test_create_achievement(self, achievement_repository, mock_collection):
        """Test creating a new achievement."""
        user_id = ObjectId()
        achievement_data = {
            "type": "streak_achiever",
            "name": "7-Day Streak",
            "description": "Learn for 7 days in a row",
            "tier": "bronze",
        }
        target = 7

        inserted_id = ObjectId()
        mock_collection.insert_one.return_value = _insert_mock(inserted_id)

        result = await achievement_repository.create_achievement(
            user_id, achievement_data, target
        )

        assert result == inserted_id
        called_doc = mock_collection.insert_one.call_args[0][0]
        assert called_doc["userId"] == user_id
        assert called_doc["achievement"]["type"] == "streak_achiever"
        assert called_doc["progress"]["current"] == 0
        assert called_doc["progress"]["target"] == target

    @pytest.mark.asyncio
    async def test_create_achievement_without_target(
        self, achievement_repository, mock_collection
    ):
        """Test creating an achievement without progress target."""
        user_id = ObjectId()
        achievement_data = {
            "type": "special_badge",
            "name": "Special Badge",
            "description": "Awarded for special achievement",
        }

        mock_collection.insert_one.return_value = _insert_mock()

        await achievement_repository.create_achievement(user_id, achievement_data)

        called_doc = mock_collection.insert_one.call_args[0][0]
        assert "progress" not in called_doc


# ──────────────────────────────────────────────────────────────────────────────
# TestProgressCalculations
# ──────────────────────────────────────────────────────────────────────────────


class TestProgressCalculations:
    """Tests for progress math: percentComplete, clamping, and edge values."""

    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        "current,target,increment,expected_current,expected_pct",
        [
            (0, 10, 1, 1, 10.0),
            (5, 10, 3, 8, 80.0),
            (9, 10, 1, 10, 100.0),
            (0, 1, 1, 1, 100.0),
            (3, 4, 2, 4, 100.0),  # overshoot clamps to target
        ],
    )
    async def test_percentComplete_is_calculated_correctly(
        self,
        achievement_repository,
        mock_collection,
        current,
        target,
        increment,
        expected_current,
        expected_pct,
    ):
        """Test that percentComplete written to the DB is always current/target*100."""
        user_id = ObjectId()
        achievement = _make_achievement(current=current, target=target)

        mock_collection.find.return_value = _cursor(achievement)
        mock_collection.update_one.return_value = _update_mock()

        await achievement_repository.track_progress(
            user_id, "course_completion", increment
        )

        # call_args_list[0] is always the progress $set update.
        # When the achievement completes, track_progress issues a second update_one
        # for mark_earned (earnedAt), so call_args (the last call) would be wrong.
        progress_update = mock_collection.update_one.call_args_list[0][0][1]
        assert progress_update["$set"]["progress.current"] == expected_current
        assert progress_update["$set"]["progress.percentComplete"] == pytest.approx(
            expected_pct
        )

    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        "current,target,big_increment",
        [
            (2, 5, 99),
            (0, 10, 100),
            (1, 1, 50),
        ],
    )
    async def test_overshoot_clamps_to_target(
        self, achievement_repository, mock_collection, current, target, big_increment
    ):
        """Test that an increment larger than remaining progress clamps to target."""
        user_id = ObjectId()
        achievement = _make_achievement(current=current, target=target)

        mock_collection.find.return_value = _cursor(achievement)
        mock_collection.update_one.return_value = _update_mock()

        await achievement_repository.track_progress(
            user_id, "course_completion", big_increment
        )

        # Overshoot always completes the achievement, so mark_earned fires a second
        # update_one. Use call_args_list[0] to inspect the progress update specifically.
        progress_update = mock_collection.update_one.call_args_list[0][0][1]
        assert progress_update["$set"]["progress.current"] == target

    @pytest.mark.asyncio
    async def test_progress_written_when_exactly_at_target(
        self, achievement_repository, mock_collection
    ):
        """Test that hitting target exactly marks the achievement as earned."""
        user_id = ObjectId()
        achievement = _make_achievement(current=4, target=5)

        mock_collection.find.return_value = _cursor(achievement)
        mock_collection.update_one.return_value = _update_mock()

        result = await achievement_repository.track_progress(
            user_id, "course_completion", 1
        )

        assert result["earned_count"] == 1

    @pytest.mark.asyncio
    async def test_zero_target_does_not_divide_by_zero(
        self, achievement_repository, mock_collection
    ):
        """Test that a zero target does not cause a ZeroDivisionError."""
        user_id = ObjectId()
        achievement = AchievementFactory.build(
            progress={"current": 0, "target": 0, "percentComplete": 0},
            earnedAt=None,
        )
        achievement["_id"] = ObjectId()

        mock_collection.find.return_value = _cursor(achievement)
        mock_collection.update_one.return_value = _update_mock()

        await achievement_repository.track_progress(user_id, "course_completion", 1)

        # target=0 means current >= target immediately, so mark_earned fires a second
        # update_one. Use call_args_list[0] to read the progress update specifically.
        progress_update = mock_collection.update_one.call_args_list[0][0][1]
        assert progress_update["$set"]["progress.percentComplete"] == 0

    @pytest.mark.asyncio
    async def test_large_increment_earns_achievement(
        self, achievement_repository, mock_collection
    ):
        """Test that a single large increment that overshoots still earns the achievement."""
        user_id = ObjectId()
        achievement = _make_achievement(current=0, target=5)

        mock_collection.find.return_value = _cursor(achievement)
        mock_collection.update_one.return_value = _update_mock()

        result = await achievement_repository.track_progress(
            user_id, "course_completion", 100
        )

        assert result["earned_count"] == 1
        # Large increment completes the achievement, so mark_earned fires a second
        # update_one. Use call_args_list[0] to read the progress update specifically.
        progress_update = mock_collection.update_one.call_args_list[0][0][1]
        assert progress_update["$set"]["progress.current"] == 5


# ──────────────────────────────────────────────────────────────────────────────
# TestAchievementValidation
# ──────────────────────────────────────────────────────────────────────────────


class TestAchievementValidation:
    """Tests for document field structure, defaults, and optional fields."""

    @pytest.mark.asyncio
    async def test_created_document_has_required_top_level_fields(
        self, achievement_repository, mock_collection
    ):
        """Test that create_achievement writes all required top-level fields."""
        user_id = ObjectId()
        mock_collection.insert_one.return_value = _insert_mock()

        await achievement_repository.create_achievement(
            user_id, {"type": "quiz_master", "name": "Quiz Master", "tier": "silver"}
        )

        called_doc = mock_collection.insert_one.call_args[0][0]
        assert "userId" in called_doc
        assert "achievement" in called_doc
        assert "earnedAt" in called_doc

    @pytest.mark.asyncio
    async def test_created_document_earnedAt_is_none_initially(
        self, achievement_repository, mock_collection
    ):
        """Test that earnedAt is None on a freshly created achievement."""
        user_id = ObjectId()
        mock_collection.insert_one.return_value = _insert_mock()

        await achievement_repository.create_achievement(
            user_id, {"type": "quiz_master", "name": "Quiz Master", "tier": "silver"}
        )

        called_doc = mock_collection.insert_one.call_args[0][0]
        assert called_doc["earnedAt"] is None

    @pytest.mark.asyncio
    async def test_created_document_nested_achievement_fields(
        self, achievement_repository, mock_collection
    ):
        """Test that the nested achievement sub-document contains all required fields."""
        user_id = ObjectId()
        achievement_data = {
            "type": "perfect_score",
            "name": "Perfect Score",
            "description": "Got 100% on a quiz",
            "iconUrl": "https://example.com/icon.png",
            "tier": "gold",
        }
        mock_collection.insert_one.return_value = _insert_mock()

        await achievement_repository.create_achievement(user_id, achievement_data)

        called_doc = mock_collection.insert_one.call_args[0][0]
        nested = called_doc["achievement"]
        assert nested["type"] == "perfect_score"
        assert nested["name"] == "Perfect Score"
        assert nested["description"] == "Got 100% on a quiz"
        assert nested["iconUrl"] == "https://example.com/icon.png"
        assert nested["tier"] == "gold"

    @pytest.mark.asyncio
    async def test_created_document_optional_icon_defaults_to_none(
        self, achievement_repository, mock_collection
    ):
        """Test that iconUrl defaults to None when not provided."""
        user_id = ObjectId()
        mock_collection.insert_one.return_value = _insert_mock()

        await achievement_repository.create_achievement(
            user_id, {"type": "quiz_master", "name": "Quiz Master", "tier": "silver"}
        )

        called_doc = mock_collection.insert_one.call_args[0][0]
        assert called_doc["achievement"]["iconUrl"] is None

    @pytest.mark.asyncio
    async def test_created_document_description_defaults_to_empty_string(
        self, achievement_repository, mock_collection
    ):
        """Test that description defaults to empty string when not provided."""
        user_id = ObjectId()
        mock_collection.insert_one.return_value = _insert_mock()

        await achievement_repository.create_achievement(
            user_id, {"type": "quiz_master", "name": "Quiz Master", "tier": "silver"}
        )

        called_doc = mock_collection.insert_one.call_args[0][0]
        assert called_doc["achievement"]["description"] == ""

    @pytest.mark.asyncio
    async def test_created_document_with_target_has_progress_block(
        self, achievement_repository, mock_collection
    ):
        """Test that a target produces a fully structured progress sub-document."""
        user_id = ObjectId()
        mock_collection.insert_one.return_value = _insert_mock()

        await achievement_repository.create_achievement(
            user_id,
            {"type": "streak_achiever", "name": "Streak", "tier": "bronze"},
            target=30,
        )

        called_doc = mock_collection.insert_one.call_args[0][0]
        progress = called_doc["progress"]
        assert progress["current"] == 0
        assert progress["target"] == 30
        assert progress["percentComplete"] == 0

    @pytest.mark.asyncio
    @pytest.mark.parametrize("tier", ["bronze", "silver", "gold", "platinum"])
    async def test_tier_is_stored_correctly(
        self, achievement_repository, mock_collection, tier
    ):
        """Test that each valid tier value is stored verbatim in the document."""
        user_id = ObjectId()
        mock_collection.insert_one.return_value = _insert_mock()

        await achievement_repository.create_achievement(
            user_id, {"type": "test", "name": f"{tier} badge", "tier": tier}
        )

        called_doc = mock_collection.insert_one.call_args[0][0]
        assert called_doc["achievement"]["tier"] == tier


# ──────────────────────────────────────────────────────────────────────────────
# TestAchievementStats
# ──────────────────────────────────────────────────────────────────────────────


class TestAchievementStats:
    """Tests for achievement statistics methods."""

    @pytest.mark.asyncio
    async def test_get_user_stats(self, achievement_repository, mock_collection):
        """Test getting achievement statistics for a user."""
        user_id = ObjectId()

        aggregate_results = [
            {
                "total_earned": 5,
                "total_in_progress": 3,
                "by_tier": [
                    {"tier": "bronze", "earned": True},
                    {"tier": "bronze", "earned": False},
                    {"tier": "silver", "earned": True},
                ],
                "by_type": [
                    {"type": "course_completion", "earned": True},
                    {"type": "course_completion", "earned": False},
                    {"type": "quiz_master", "earned": True},
                ],
            }
        ]
        mock_collection.aggregate.return_value = _cursor(*aggregate_results)
        mock_collection.find.return_value = _cursor()

        stats = await achievement_repository.get_user_stats(user_id)

        assert stats["total_earned"] == 5
        assert stats["total_in_progress"] == 3
        assert "tier_breakdown" in stats
        assert "type_breakdown" in stats

    @pytest.mark.asyncio
    async def test_get_user_stats_tier_breakdown_structure(
        self, achievement_repository, mock_collection
    ):
        """Test that tier_breakdown counts earned and total per tier correctly."""
        user_id = ObjectId()

        aggregate_results = [
            {
                "total_earned": 2,
                "total_in_progress": 1,
                "by_tier": [
                    {"tier": "bronze", "earned": True},
                    {"tier": "bronze", "earned": False},
                    {"tier": "silver", "earned": True},
                ],
                "by_type": [],
            }
        ]
        mock_collection.aggregate.return_value = _cursor(*aggregate_results)
        mock_collection.find.return_value = _cursor()

        stats = await achievement_repository.get_user_stats(user_id)

        bronze = stats["tier_breakdown"]["bronze"]
        assert bronze["total"] == 2
        assert bronze["earned"] == 1

        silver = stats["tier_breakdown"]["silver"]
        assert silver["total"] == 1
        assert silver["earned"] == 1

    @pytest.mark.asyncio
    async def test_get_user_stats_type_breakdown_structure(
        self, achievement_repository, mock_collection
    ):
        """Test that type_breakdown counts earned and total per type correctly."""
        user_id = ObjectId()

        aggregate_results = [
            {
                "total_earned": 2,
                "total_in_progress": 1,
                "by_tier": [],
                "by_type": [
                    {"type": "course_completion", "earned": True},
                    {"type": "course_completion", "earned": False},
                    {"type": "quiz_master", "earned": True},
                ],
            }
        ]
        mock_collection.aggregate.return_value = _cursor(*aggregate_results)
        mock_collection.find.return_value = _cursor()

        stats = await achievement_repository.get_user_stats(user_id)

        cc = stats["type_breakdown"]["course_completion"]
        assert cc["total"] == 2
        assert cc["earned"] == 1

        qm = stats["type_breakdown"]["quiz_master"]
        assert qm["total"] == 1
        assert qm["earned"] == 1

    @pytest.mark.asyncio
    async def test_get_user_stats_includes_recent_earned(
        self, achievement_repository, mock_collection, sample_earned_achievement
    ):
        """Test that get_user_stats includes the recent_earned list."""
        user_id = ObjectId()

        mock_collection.aggregate.return_value = _cursor(
            {"total_earned": 1, "total_in_progress": 0, "by_tier": [], "by_type": []}
        )
        mock_collection.find.return_value = _cursor(sample_earned_achievement)

        stats = await achievement_repository.get_user_stats(user_id)

        assert "recent_earned" in stats
        assert len(stats["recent_earned"]) == 1

    @pytest.mark.asyncio
    async def test_get_user_stats_no_achievements(
        self, achievement_repository, mock_collection
    ):
        """Test getting stats for user with no achievements."""
        user_id = ObjectId()
        mock_collection.aggregate.return_value = _cursor()
        mock_collection.find.return_value = _cursor()

        stats = await achievement_repository.get_user_stats(user_id)

        assert stats["total_earned"] == 0
        assert stats["total_in_progress"] == 0
        assert stats["tier_breakdown"] == {}
        assert stats["type_breakdown"] == {}

    @pytest.mark.asyncio
    async def test_get_leaderboard(self, achievement_repository, mock_collection):
        """Test getting achievement leaderboard."""
        expected_results = [
            {
                "user_id": ObjectId(),
                "user_name": "John Doe",
                "user_image": "https://example.com/avatar.jpg",
                "achievement_count": 25,
                "latest_achievement": datetime.now(UTC),
            },
            {
                "user_id": ObjectId(),
                "user_name": "Jane Smith",
                "user_image": None,
                "achievement_count": 20,
                "latest_achievement": datetime.now(UTC),
            },
        ]
        mock_collection.aggregate.return_value = _cursor(*expected_results)

        leaderboard = await achievement_repository.get_leaderboard(limit=10)

        assert len(leaderboard) == 2
        assert leaderboard[0]["achievement_count"] == 25
        assert leaderboard[0]["user_name"] == "John Doe"

    @pytest.mark.asyncio
    async def test_get_leaderboard_by_type(
        self, achievement_repository, mock_collection
    ):
        """Test getting leaderboard filtered by achievement type."""
        achievement_type = "course_completion"

        expected_results = [
            {
                "user_id": ObjectId(),
                "user_name": "John Doe",
                "achievement_count": 15,
                "latest_achievement": datetime.now(UTC),
            }
        ]
        mock_collection.aggregate.return_value = _cursor(*expected_results)

        leaderboard = await achievement_repository.get_leaderboard(
            achievement_type=achievement_type, limit=10
        )

        assert len(leaderboard) == 1

    @pytest.mark.asyncio
    async def test_get_achievement_stats_global(
        self, achievement_repository, mock_collection
    ):
        """Test getting global achievement statistics."""
        expected_results = [
            {
                "_id": "course_completion",
                "count": 100,
                "unique_users": [ObjectId(), ObjectId()],
                "by_tier": [
                    {"tier": "bronze", "count": 50},
                    {"tier": "silver", "count": 30},
                    {"tier": "gold", "count": 20},
                ],
            },
            {
                "_id": "quiz_master",
                "count": 75,
                "unique_users": [ObjectId()],
                "by_tier": [
                    {"tier": "bronze", "count": 40},
                    {"tier": "silver", "count": 25},
                    {"tier": "gold", "count": 10},
                ],
            },
        ]
        mock_collection.aggregate.return_value = _cursor(*expected_results)

        stats = await achievement_repository.get_achievement_stats(days=30)

        assert stats["total_earned"] == 175
        assert stats["unique_users"] > 0
        assert len(stats["by_type"]) == 2

    @pytest.mark.asyncio
    async def test_get_achievement_stats_zero_results(
        self, achievement_repository, mock_collection
    ):
        """Test global stats returns safe zero values when no data exists."""
        mock_collection.aggregate.return_value = _cursor()

        stats = await achievement_repository.get_achievement_stats(days=30)

        assert stats["total_earned"] == 0
        assert stats["unique_users"] == 0
        assert stats["by_type"] == []

    @pytest.mark.asyncio
    @pytest.mark.parametrize("days", [7, 30, 90])
    async def test_get_achievement_stats_passes_days_window(
        self, achievement_repository, mock_collection, days
    ):
        """Test that the days parameter is reflected in the pipeline match stage."""
        mock_collection.aggregate.return_value = _cursor()

        await achievement_repository.get_achievement_stats(days=days)

        pipeline = mock_collection.aggregate.call_args[0][0]
        match_stage = pipeline[0]["$match"]
        cutoff = match_stage["earnedAt"]["$gte"]
        assert isinstance(cutoff, datetime)


# ──────────────────────────────────────────────────────────────────────────────
# TestLeaderboardBehaviour
# ──────────────────────────────────────────────────────────────────────────────


class TestLeaderboardBehaviour:
    """Tests for leaderboard ordering, type filtering, and limit enforcement."""

    @pytest.mark.asyncio
    async def test_leaderboard_is_ordered_by_achievement_count_descending(
        self, achievement_repository, mock_collection
    ):
        """Test that the leaderboard is returned in descending achievement count order."""
        results = [
            {
                "user_id": ObjectId(),
                "user_name": "Top",
                "achievement_count": 50,
                "latest_achievement": datetime.now(UTC),
            },
            {
                "user_id": ObjectId(),
                "user_name": "Middle",
                "achievement_count": 30,
                "latest_achievement": datetime.now(UTC),
            },
            {
                "user_id": ObjectId(),
                "user_name": "Bottom",
                "achievement_count": 10,
                "latest_achievement": datetime.now(UTC),
            },
        ]
        mock_collection.aggregate.return_value = _cursor(*results)

        leaderboard = await achievement_repository.get_leaderboard(limit=10)

        counts = [entry["achievement_count"] for entry in leaderboard]
        assert counts == sorted(counts, reverse=True)

    @pytest.mark.asyncio
    async def test_leaderboard_pipeline_contains_sort_stage(
        self, achievement_repository, mock_collection
    ):
        """Test that the aggregate pipeline includes a sort on achievement_count descending."""
        mock_collection.aggregate.return_value = _cursor()

        await achievement_repository.get_leaderboard(limit=5)

        pipeline = mock_collection.aggregate.call_args[0][0]
        sort_stages = [s for s in pipeline if "$sort" in s]
        assert len(sort_stages) >= 1
        assert sort_stages[0]["$sort"].get("achievement_count") == -1

    @pytest.mark.asyncio
    async def test_leaderboard_pipeline_contains_limit_stage(
        self, achievement_repository, mock_collection
    ):
        """Test that the pipeline enforces the limit parameter via a $limit stage."""
        mock_collection.aggregate.return_value = _cursor()

        await achievement_repository.get_leaderboard(limit=5)

        pipeline = mock_collection.aggregate.call_args[0][0]
        limit_stages = [s for s in pipeline if "$limit" in s]
        assert len(limit_stages) >= 1
        assert limit_stages[0]["$limit"] == 5

    @pytest.mark.asyncio
    async def test_leaderboard_type_filter_added_to_match_stage(
        self, achievement_repository, mock_collection
    ):
        """Test that achievement_type is included in the pipeline match stage."""
        mock_collection.aggregate.return_value = _cursor()

        await achievement_repository.get_leaderboard(
            achievement_type="quiz_master", limit=10
        )

        pipeline = mock_collection.aggregate.call_args[0][0]
        match_stage = pipeline[0]["$match"]
        assert match_stage.get("achievement.type") == "quiz_master"

    @pytest.mark.asyncio
    async def test_leaderboard_no_type_filter_omits_type_from_match(
        self, achievement_repository, mock_collection
    ):
        """Test that omitting achievement_type does not add a type filter to the match."""
        mock_collection.aggregate.return_value = _cursor()

        await achievement_repository.get_leaderboard(limit=10)

        pipeline = mock_collection.aggregate.call_args[0][0]
        match_stage = pipeline[0]["$match"]
        assert "achievement.type" not in match_stage

    @pytest.mark.asyncio
    async def test_leaderboard_empty_returns_empty_list(
        self, achievement_repository, mock_collection
    ):
        """Test that an empty leaderboard is returned as an empty list."""
        mock_collection.aggregate.return_value = _cursor()

        leaderboard = await achievement_repository.get_leaderboard(limit=10)

        assert leaderboard == []

    @pytest.mark.asyncio
    @pytest.mark.parametrize("limit", [1, 5, 10, 50])
    async def test_leaderboard_respects_limit_parameter(
        self, achievement_repository, mock_collection, limit
    ):
        """Test that the $limit stage value matches the limit argument."""
        mock_collection.aggregate.return_value = _cursor()

        await achievement_repository.get_leaderboard(limit=limit)

        pipeline = mock_collection.aggregate.call_args[0][0]
        limit_stages = [s for s in pipeline if "$limit" in s]
        assert limit_stages[0]["$limit"] == limit


# ──────────────────────────────────────────────────────────────────────────────
# TestEdgeCases
# ──────────────────────────────────────────────────────────────────────────────


class TestEdgeCases:
    """Tests for edge cases and error conditions."""

    @pytest.mark.asyncio
    async def test_track_progress_with_negative_increment(
        self, achievement_repository, mock_collection
    ):
        """Test tracking progress with negative increment."""
        user_id = ObjectId()
        achievement_type = "streak_achiever"
        achievement = _make_achievement(current=3, target=10)

        mock_collection.find.return_value = _cursor(achievement)
        mock_collection.update_one.return_value = _update_mock()

        await achievement_repository.track_progress(user_id, achievement_type, -1)

        called_update = mock_collection.update_one.call_args[0][1]
        assert "$set" in called_update
        assert called_update["$set"]["progress.current"] >= 0

    @pytest.mark.asyncio
    async def test_create_achievement_with_all_tiers(
        self, achievement_repository, mock_collection
    ):
        """Test creating achievements for all tier levels."""
        tiers = ["bronze", "silver", "gold", "platinum"]

        for tier in tiers:
            inserted_id = ObjectId()
            mock_collection.insert_one.return_value = _insert_mock(inserted_id)

            result = await achievement_repository.create_achievement(
                ObjectId(),
                {"type": "test", "name": f"{tier} Achievement", "tier": tier},
                10,
            )

            assert result == inserted_id

    @pytest.mark.asyncio
    async def test_find_by_user_empty(self, achievement_repository, mock_collection):
        """Test finding achievements for user with none."""
        user_id = ObjectId()
        mock_collection.find.return_value = _cursor()

        results = await achievement_repository.find_by_user(user_id)

        assert results == []

    @pytest.mark.asyncio
    async def test_mark_earned_with_custom_metadata(
        self, achievement_repository, mock_collection
    ):
        """Test marking earned with custom metadata."""
        achievement_id = ObjectId()
        metadata = {
            "courseId": ObjectId(),
            "score": 95,
            "timeSpent": 3600,
            "attempts": 2,
        }

        mock_collection.update_one.return_value = _update_mock(modified_count=1)

        result = await achievement_repository.mark_earned(achievement_id, metadata)

        assert result is True
        called_update = mock_collection.update_one.call_args[0][1]
        assert called_update["$set"]["metadata"] == metadata

    @pytest.mark.asyncio
    async def test_track_progress_filter_excludes_already_earned(
        self, achievement_repository, mock_collection
    ):
        """Test that track_progress queries only unearned achievements."""
        user_id = ObjectId()
        mock_collection.find.return_value = _cursor()

        await achievement_repository.track_progress(user_id, "course_completion", 1)

        called_filter = mock_collection.find.call_args[0][0]
        assert called_filter["earnedAt"] is None

    @pytest.mark.asyncio
    async def test_track_progress_filter_scopes_to_correct_type(
        self, achievement_repository, mock_collection
    ):
        """Test that track_progress queries only the requested achievement type."""
        user_id = ObjectId()
        mock_collection.find.return_value = _cursor()

        await achievement_repository.track_progress(user_id, "quiz_master", 1)

        called_filter = mock_collection.find.call_args[0][0]
        assert called_filter["achievement.type"] == "quiz_master"

    @pytest.mark.asyncio
    async def test_mark_earned_filter_targets_correct_document(
        self, achievement_repository, mock_collection
    ):
        """Test that mark_earned only updates the specific document and guards against re-earning."""
        achievement_id = ObjectId()
        mock_collection.update_one.return_value = _update_mock(modified_count=1)

        await achievement_repository.mark_earned(achievement_id)

        called_filter = mock_collection.update_one.call_args[0][0]
        assert called_filter["_id"] == achievement_id
        assert called_filter["earnedAt"] is None


# ──────────────────────────────────────────────────────────────────────────────
# TestConcurrentProgress
# ──────────────────────────────────────────────────────────────────────────────


class TestConcurrentProgress:
    """Tests for mixed earned/unearned state across multiple achievements in one call."""

    @pytest.mark.asyncio
    async def test_multiple_completions_in_one_call(
        self, achievement_repository, mock_collection
    ):
        """Test that a large increment can complete multiple achievements at once."""
        user_id = ObjectId()

        achievements = [
            _make_achievement(current=4, target=5),  # → 5/5  earned
            _make_achievement(current=9, target=10),  # → 10/10 earned
            _make_achievement(current=1, target=10),  # → 2/10  not earned
        ]

        mock_collection.find.return_value = _cursor(*achievements)
        mock_collection.update_one.return_value = _update_mock()

        result = await achievement_repository.track_progress(
            user_id, "course_completion", 1
        )

        assert result["updated_count"] == 3
        assert result["earned_count"] == 2

    @pytest.mark.asyncio
    async def test_mixed_earned_unearned_results_structure(
        self, achievement_repository, mock_collection
    ):
        """Test that results list correctly records earned vs not-earned per achievement."""
        user_id = ObjectId()

        achievements = [
            _make_achievement(current=4, target=5),  # completes
            _make_achievement(current=1, target=5),  # does not complete
        ]

        mock_collection.find.return_value = _cursor(*achievements)
        mock_collection.update_one.return_value = _update_mock()

        result = await achievement_repository.track_progress(
            user_id, "course_completion", 1
        )

        earned_results = [r for r in result["results"] if r.get("earned")]
        not_earned_results = [r for r in result["results"] if not r.get("earned")]
        assert len(earned_results) == 1
        assert len(not_earned_results) == 1

    @pytest.mark.asyncio
    async def test_not_earned_result_includes_progress_percentage(
        self, achievement_repository, mock_collection
    ):
        """Test that non-earned results include the progress percentage."""
        user_id = ObjectId()
        achievement = _make_achievement(current=3, target=10)

        mock_collection.find.return_value = _cursor(achievement)
        mock_collection.update_one.return_value = _update_mock()

        result = await achievement_repository.track_progress(
            user_id, "course_completion", 1
        )

        not_earned = result["results"][0]
        assert not_earned["earned"] is False
        assert "progress" in not_earned
        assert not_earned["progress"] == pytest.approx(40.0)

    @pytest.mark.asyncio
    async def test_earned_result_includes_achievement_data(
        self, achievement_repository, mock_collection
    ):
        """Test that earned results include the achievement definition."""
        user_id = ObjectId()
        achievement = _make_achievement(current=4, target=5)

        mock_collection.find.return_value = _cursor(achievement)
        mock_collection.update_one.return_value = _update_mock()

        result = await achievement_repository.track_progress(
            user_id, "course_completion", 1
        )

        earned = result["results"][0]
        assert earned["earned"] is True
        assert "achievement" in earned
        assert "achievement_id" in earned

    @pytest.mark.asyncio
    async def test_no_achievements_returns_all_zero_counts(
        self, achievement_repository, mock_collection
    ):
        """Test that zero achievements yields all-zero summary counts."""
        user_id = ObjectId()
        mock_collection.find.return_value = _cursor()

        result = await achievement_repository.track_progress(
            user_id, "course_completion", 5
        )

        assert result["updated_count"] == 0
        assert result["earned_count"] == 0
        assert result["results"] == []


# ──────────────────────────────────────────────────────────────────────────────
# TestAchievementTypes
# ──────────────────────────────────────────────────────────────────────────────


class TestAchievementTypes:
    """Tests for specific achievement types."""

    @pytest.mark.asyncio
    async def test_course_completion_achievement(
        self, achievement_repository, mock_collection
    ):
        """Test course completion achievement tracking."""
        user_id = ObjectId()
        achievement_type = "course_completion"

        inserted_id = ObjectId()
        mock_collection.insert_one.return_value = _insert_mock(inserted_id)

        await achievement_repository.create_achievement(
            user_id,
            {
                "type": "course_completion",
                "name": "Course Conqueror",
                "description": "Complete 5 courses",
                "tier": "bronze",
            },
            target=5,
        )

        for i in range(5):
            achievement = CourseCompletionAchievementFactory.build(
                progress={"current": i, "target": 5, "percentComplete": i / 5 * 100},
                earnedAt=None,
            )
            achievement["_id"] = inserted_id

            mock_collection.find.return_value = _cursor(achievement)
            mock_collection.update_one.return_value = _update_mock()

            result = await achievement_repository.track_progress(
                user_id, achievement_type, 1
            )

            if i == 4:
                assert result["earned_count"] == 1
            else:
                assert result["earned_count"] == 0

    @pytest.mark.asyncio
    async def test_streak_achievement_progress(
        self, achievement_repository, mock_collection
    ):
        """Test streak achievement progress tracking."""
        user_id = ObjectId()
        achievement_type = "streak_achiever"

        inserted_id = ObjectId()
        mock_collection.insert_one.return_value = _insert_mock(inserted_id)

        await achievement_repository.create_achievement(
            user_id,
            {
                "type": "streak_achiever",
                "name": "Streak Master",
                "description": "Maintain a 7-day streak",
                "tier": "silver",
            },
            target=7,
        )

        for day in range(7):
            achievement = StreakAchieverAchievementFactory.build(
                progress={
                    "current": day,
                    "target": 7,
                    "percentComplete": day / 7 * 100,
                },
                earnedAt=None,
            )
            achievement["_id"] = inserted_id

            mock_collection.find.return_value = _cursor(achievement)
            mock_collection.update_one.return_value = _update_mock()

            result = await achievement_repository.track_progress(
                user_id, achievement_type, 1
            )

            if day == 6:
                assert result["earned_count"] == 1
            else:
                assert result["earned_count"] == 0


# ──────────────────────────────────────────────────────────────────────────────
# TestFactoryVariants
# ──────────────────────────────────────────────────────────────────────────────


class TestFactoryVariants:
    """
    Parametrized coverage of all specialised factory classes.

    Verifies that each factory produces a document whose type, tier, and
    progress target match the expected schema for that achievement category,
    and that the document can be round-tripped through track_progress without
    error.
    """

    @pytest.mark.parametrize(
        "factory,expected_type,expected_tier,expected_target",
        [
            (CourseCompletionAchievementFactory, "course_completion", "bronze", 1),
            (QuizMasterAchievementFactory, "quiz_master", "silver", 5),
            (StreakAchieverAchievementFactory, "streak_achiever", "gold", 30),
            (PerfectScoreAchievementFactory, "perfect_score", "silver", 1),
            (EarlyBirdAchievementFactory, "early_bird", "bronze", 10),
            (NightOwlAchievementFactory, "night_owl", "bronze", 10),
        ],
    )
    def test_factory_produces_correct_type_and_tier(
        self, factory, expected_type, expected_tier, expected_target
    ):
        """Test that each factory builds a document with the correct type and tier."""
        doc = factory.build()
        assert doc["achievement"]["type"] == expected_type
        assert doc["achievement"]["tier"] == expected_tier

    @pytest.mark.parametrize(
        "factory,expected_type,expected_tier,expected_target",
        [
            (CourseCompletionAchievementFactory, "course_completion", "bronze", 100),
            (QuizMasterAchievementFactory, "quiz_master", "silver", 5),
            (StreakAchieverAchievementFactory, "streak_achiever", "gold", 30),
            (PerfectScoreAchievementFactory, "perfect_score", "silver", 1),
            (EarlyBirdAchievementFactory, "early_bird", "bronze", 10),
            (NightOwlAchievementFactory, "night_owl", "bronze", 10),
        ],
    )
    def test_factory_produces_correct_progress_target(
        self, factory, expected_type, expected_tier, expected_target
    ):
        """Test that each factory sets the canonical progress target for that type."""
        doc = factory.build()
        assert doc["progress"]["target"] == expected_target

    @pytest.mark.parametrize(
        "factory",
        [
            CourseCompletionAchievementFactory,
            QuizMasterAchievementFactory,
            StreakAchieverAchievementFactory,
            PerfectScoreAchievementFactory,
            EarlyBirdAchievementFactory,
            NightOwlAchievementFactory,
        ],
    )
    def test_factory_document_has_required_keys(self, factory):
        """Test that every factory produces a document with all top-level required keys."""
        doc = factory.build()
        assert "userId" in doc
        assert "achievement" in doc
        assert "progress" in doc
        assert "earnedAt" in doc

    @pytest.mark.parametrize(
        "factory",
        [
            CourseCompletionAchievementFactory,
            QuizMasterAchievementFactory,
            StreakAchieverAchievementFactory,
            EarlyBirdAchievementFactory,
            NightOwlAchievementFactory,
        ],
    )
    def test_factory_in_progress_build_is_not_earned(self, factory):
        """Test that non-perfect-score factories default to unearnned (earnedAt=None)."""
        doc = factory.build(earnedAt=None)
        assert doc["earnedAt"] is None

    def test_perfect_score_factory_is_earned_by_default(self):
        """Test that PerfectScoreAchievementFactory defaults to an already-earned state."""
        doc = PerfectScoreAchievementFactory.build()
        assert doc["earnedAt"] is not None
        assert doc["progress"]["current"] == doc["progress"]["target"]

    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        "factory,achievement_type",
        [
            (CourseCompletionAchievementFactory, "course_completion"),
            (QuizMasterAchievementFactory, "quiz_master"),
            (EarlyBirdAchievementFactory, "early_bird"),
            (NightOwlAchievementFactory, "night_owl"),
        ],
    )
    async def test_factory_document_survives_track_progress(
        self, achievement_repository, mock_collection, factory, achievement_type
    ):
        """Test that each factory's document can be passed through track_progress without error."""
        user_id = ObjectId()
        doc = factory.build(earnedAt=None)
        doc["_id"] = ObjectId()

        mock_collection.find.return_value = _cursor(doc)
        mock_collection.update_one.return_value = _update_mock()

        result = await achievement_repository.track_progress(
            user_id, achievement_type, 1
        )

        assert result["updated_count"] == 1
