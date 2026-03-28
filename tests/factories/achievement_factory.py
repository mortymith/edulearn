"""
Achievement factory for generating user achievement data.

Matches the user_achievements collection schema with progress tracking,
tiers, and earning conditions.
"""

from datetime import UTC, datetime, timedelta

import factory
from bson import ObjectId
from factory import Faker

from tests.factories.base import BaseFactory, object_id_generator
from tests.factories.mixins import ProgressMixin


class AchievementFactory(BaseFactory, ProgressMixin):
    """
    Factory for creating user achievement documents.

    Example:
        achievement = AchievementFactory.build()
        earned = AchievementFactory.earned()
        in_progress = AchievementFactory.in_progress(progress=75)
    """

    class Meta:
        model = dict

    # Core fields
    _id = factory.LazyFunction(object_id_generator)
    userId = factory.LazyFunction(object_id_generator)

    # Achievement definition
    achievement = factory.SubFactory(
        "tests.factories.base.BaseFactory",
        type=Faker(
            "random_element",
            elements=[
                "course_completion",
                "quiz_master",
                "streak_achiever",
                "early_bird",
                "night_owl",
                "social_butterfly",
                "resource_collector",
                "perfect_score",
                "fast_learner",
            ],
        ),
        name=Faker("catch_phrase"),
        description=Faker("paragraph", nb_sentences=2),
        iconUrl=Faker("image_url") if Faker("boolean") else None,
        tier=Faker("random_element", elements=["bronze", "silver", "gold", "platinum"]),
    )

    # Progress tracking
    progress = factory.SubFactory(
        "tests.factories.base.BaseFactory",
        current=Faker("random_int", min=0, max=100),
        target=100,
        percentComplete=factory.LazyAttribute(
            lambda p: (p.current / p.target * 100) if p.target else 0
        ),
    )

    # Earning status
    earnedAt = None

    # Additional metadata
    metadata = factory.SubFactory(
        "tests.factories.base.BaseFactory",
        **{
            "courseId": (
                factory.LazyFunction(object_id_generator) if Faker("boolean") else None
            ),
            "quizId": (
                factory.LazyFunction(object_id_generator) if Faker("boolean") else None
            ),
            "streakDays": (
                Faker("random_int", min=1, max=30) if Faker("boolean") else None
            ),
        },
    )

    @classmethod
    def earned(cls, **kwargs):
        """Create an earned achievement."""
        kwargs["earnedAt"] = Faker("date_time_this_month")
        kwargs["progress"] = {"current": 100, "target": 100, "percentComplete": 100.0}
        return cls(**kwargs)

    @classmethod
    def in_progress(cls, current: int = 50, target: int = 100, **kwargs):
        """Create an in-progress achievement."""
        kwargs["earnedAt"] = None
        kwargs["progress"] = {
            "current": current,
            "target": target,
            "percentComplete": (current / target * 100) if target else 0,
        }
        return cls(**kwargs)

    @classmethod
    def for_user(cls, user_id: ObjectId, **kwargs):
        """Create achievements for a specific user."""
        kwargs["userId"] = user_id
        return cls(**kwargs)

    @classmethod
    def of_type(cls, achievement_type: str, **kwargs):
        """Create an achievement of a specific type."""
        if "achievement" not in kwargs:
            kwargs["achievement"] = {}
        kwargs["achievement"]["type"] = achievement_type
        return cls(**kwargs)

    @classmethod
    def with_tier(cls, tier: str, **kwargs):
        """Create an achievement with a specific tier."""
        if "achievement" not in kwargs:
            kwargs["achievement"] = {}
        kwargs["achievement"]["tier"] = tier
        return cls(**kwargs)

    @classmethod
    def bronze(cls, **kwargs):
        """Create a bronze tier achievement."""
        return cls.with_tier("bronze", **kwargs)

    @classmethod
    def silver(cls, **kwargs):
        """Create a silver tier achievement."""
        return cls.with_tier("silver", **kwargs)

    @classmethod
    def gold(cls, **kwargs):
        """Create a gold tier achievement."""
        return cls.with_tier("gold", **kwargs)

    @classmethod
    def platinum(cls, **kwargs):
        """Create a platinum tier achievement."""
        return cls.with_tier("platinum", **kwargs)

    @classmethod
    def recent(cls, days: int = 7, **kwargs):
        """Create recently earned achievements."""
        kwargs["earnedAt"] = Faker(
            "date_time_between",
            start_date=datetime.now(UTC) - timedelta(days=days),
            end_date="now",
        )
        return cls(**kwargs)


# Specialized achievement factories for common achievement types


class CourseCompletionAchievementFactory(AchievementFactory):
    """Factory for course completion achievements."""

    achievement__type = "course_completion"
    achievement__name = "Course Conqueror"
    achievement__description = "Successfully completed a full course"
    achievement__tier = "bronze"
    metadata__courseId = factory.LazyFunction(object_id_generator)


class QuizMasterAchievementFactory(AchievementFactory):
    """Factory for quiz mastery achievements."""

    achievement__type = "quiz_master"
    achievement__name = "Quiz Master"
    achievement__description = "Achieved perfect score on 5 quizzes"
    achievement__tier = "silver"
    progress__target = 5
    metadata__quizzes = factory.LazyFunction(
        lambda: [object_id_generator() for _ in range(5)]
    )


class StreakAchieverAchievementFactory(AchievementFactory):
    """Factory for streak achievements."""

    achievement__type = "streak_achiever"
    achievement__name = "Streak Master"
    achievement__description = "Maintained a learning streak for 30 days"
    achievement__tier = "gold"
    progress__target = 30
    metadata__streakDays = 30


class PerfectScoreAchievementFactory(AchievementFactory):
    """Factory for perfect score achievements."""

    achievement__type = "perfect_score"
    achievement__name = "Perfect Score"
    achievement__description = "Achieved 100% on a quiz"
    achievement__tier = "silver"
    progress__current = 1
    progress__target = 1
    progress__percentComplete = 100.0
    earnedAt = factory.LazyFunction(lambda: datetime.now(UTC))


class EarlyBirdAchievementFactory(AchievementFactory):
    """Factory for early bird achievements."""

    achievement__type = "early_bird"
    achievement__name = "Early Bird"
    achievement__description = "Completed learning before 8 AM"
    achievement__tier = "bronze"
    progress__target = 10
    metadata__times = factory.LazyFunction(
        lambda: [{"hour": Faker("random_int", min=5, max=7)} for _ in range(5)]
    )


class NightOwlAchievementFactory(AchievementFactory):
    """Factory for night owl achievements."""

    achievement__type = "night_owl"
    achievement__name = "Night Owl"
    achievement__description = "Completed learning after 10 PM"
    achievement__tier = "bronze"
    progress__target = 10
    metadata__times = factory.LazyFunction(
        lambda: [{"hour": Faker("random_int", min=22, max=23)} for _ in range(5)]
    )


__all__ = [
    "AchievementFactory",
    "CourseCompletionAchievementFactory",
    "EarlyBirdAchievementFactory",
    "NightOwlAchievementFactory",
    "PerfectScoreAchievementFactory",
    "QuizMasterAchievementFactory",
    "StreakAchieverAchievementFactory",
]
