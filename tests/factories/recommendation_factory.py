"""
Recommendation factory for generating personalized course recommendations.

Matches the recommendations collection schema with scored recommendations,
expiry tracking, and click analytics.
"""

from datetime import UTC, datetime, timedelta
from random import randint
from typing import Any

import factory
from bson import ObjectId
from factory import Faker

from tests.factories.base import BaseFactory, object_id_generator


class RecommendationFactory(BaseFactory):
    """
    Factory for creating recommendation documents.

    Stores personalized course recommendations for users.
    Example:
        recs = RecommendationFactory.build()
        recs = RecommendationFactory.with_recommendations(count=10)
    """

    class Meta:
        model = dict

    # Core fields
    _id = factory.LazyFunction(object_id_generator)
    userId = factory.LazyFunction(object_id_generator)

    # List of recommendations
    recommendations = []

    # Timestamps
    generatedAt = Faker("date_time_this_month")
    expiresAt = factory.LazyAttribute(lambda o: o.generatedAt + timedelta(days=7))

    @factory.post_generation
    def recommendationsGen(self, create, extracted, **kwargs):
        """Generate recommendation items."""
        if extracted is not None:
            self["recommendations"] = extracted
        elif "count" in kwargs:
            count = kwargs["count"]
            self["recommendations"] = [
                RecommendationFactory.generate_recommendation(
                    rec_type=kwargs.get("rec_type", "collaborative"),
                    min_score=kwargs.get("min_score", 0.5),
                )
                for _ in range(count)
            ]
        else:
            # Default: 5-15 recommendations
            count = randint(5, 15)
            self["recommendations"] = [
                RecommendationFactory.generate_recommendation() for _ in range(count)
            ]

        # Sort by score descending
        self["recommendations"].sort(key=lambda x: x["score"], reverse=True)
        return self["recommendations"]

    @classmethod
    def generate_recommendation(
        self, rec_type: str | None = None, min_score: float = 0.5
    ) -> dict[str, Any]:
        """Generate a single recommendation item."""
        if rec_type is None:
            rec_type = Faker(
                "random_element",
                elements=[
                    "collaborative",
                    "content_based",
                    "popular",
                    "trending",
                    "similar_users",
                ],
            )

        score = Faker(
            "pyfloat", min_value=min_score, max_value=1.0, right_digits=2
        ).evaluate(None, None, {"locale": None})

        recommendation = {
            "courseId": object_id_generator(),
            "type": rec_type,
            "score": min_score or score,
            "expiresAt": datetime.now(UTC) + timedelta(days=7),
        }

        # Add reason and explanation for higher scores
        if score > 0.7:
            recommendation["reason"] = Faker(
                "random_element",
                elements=[
                    "Based on your previous courses",
                    "Popular among similar learners",
                    "New and trending",
                    "Matches your interests",
                ],
            )
            recommendation["explanation"] = Faker("paragraph", nb_sentences=2)

        # Add click tracking (initially 0)
        recommendation["clicks"] = 0
        recommendation["lastClicked"] = None

        return recommendation

    @classmethod
    def for_user(cls, user_id: ObjectId, **kwargs):
        """Create recommendations for a specific user."""
        kwargs["userId"] = user_id
        return cls(**kwargs)

    @classmethod
    def with_recommendations(cls, count: int = 10, **kwargs):
        """Create recommendations with specific count."""
        kwargs["count"] = count
        return cls(**kwargs)

    @classmethod
    def collaborative_filtering(cls, **kwargs):
        """Create recommendations using collaborative filtering."""
        kwargs["rec_type"] = "collaborative"
        kwargs["min_score"] = 0.6
        return cls(**kwargs)

    @classmethod
    def content_based(cls, **kwargs):
        """Create content-based recommendations."""
        kwargs["rec_type"] = "content_based"
        kwargs["min_score"] = 0.5
        return cls(**kwargs)

    @classmethod
    def popular(cls, **kwargs):
        """Create popular recommendations."""
        kwargs["rec_type"] = "popular"
        kwargs["min_score"] = 0.8
        return cls(**kwargs)

    @classmethod
    def high_confidence(cls, min_score: float = 0.9, **kwargs):
        """Create high-confidence recommendations."""
        kwargs["min_score"] = min_score
        return cls(**kwargs)

    @classmethod
    def expiring_soon(cls, days: int = 2, **kwargs):
        """Create recommendations that expire soon."""
        factory = cls(**kwargs)
        factory.expiresAt = datetime.now(UTC) + timedelta(days=days)

        # Update expiry on individual recommendations
        for rec in factory.recommendations:
            rec["expiresAt"] = factory.expiresAt

        return factory

    @classmethod
    def with_clicks(cls, click_count: int = 5, **kwargs):
        """Create recommendations with click tracking."""
        factory = cls(**kwargs)

        for i, rec in enumerate(factory.recommendations):
            if i < click_count:
                rec["clicks"] = randint(1, 10)
                rec["lastClicked"] = Faker("date_time_this_week")

        return factory

    @classmethod
    def with_course_ids(cls, course_ids: list[ObjectId], **kwargs):
        """Create recommendations for specific courses."""
        factory = cls(count=len(course_ids), **kwargs)

        for i, rec in enumerate(factory.recommendations):
            rec["courseId"] = course_ids[i]

        return factory


class CollaborativeRecommendationFactory(RecommendationFactory):
    """Factory for collaborative filtering recommendations."""

    rec_type = "collaborative"
    min_score = 0.6

    @factory.post_generation
    def recommendations(self, create, extracted, **kwargs):
        """Generate collaborative filtering recommendations."""
        super().recommendations(
            create, extracted, rec_type="collaborative", min_score=0.6
        )


class ContentBasedRecommendationFactory(RecommendationFactory):
    """Factory for content-based recommendations."""

    rec_type = "content_based"
    min_score = 0.5

    @factory.post_generation
    def recommendations(self, create, extracted, **kwargs):
        """Generate content-based recommendations."""
        super().recommendations(
            create, extracted, rec_type="content_based", min_score=0.5
        )


class PopularRecommendationFactory(RecommendationFactory):
    """Factory for popular recommendations."""

    rec_type = "popular"
    min_score = 0.8

    @factory.post_generation
    def recommendations(self, create, extracted, **kwargs):
        """Generate popular recommendations."""
        super().recommendations(create, extracted, rec_type="popular", min_score=0.8)


class TrendingRecommendationFactory(RecommendationFactory):
    """Factory for trending recommendations."""

    rec_type = "trending"
    min_score = 0.7

    @factory.post_generation
    def recommendations(self, create, extracted, **kwargs):
        """Generate trending recommendations."""
        super().recommendations(create, extracted, rec_type="trending", min_score=0.7)


class ColdStartRecommendationFactory(RecommendationFactory):
    """Factory for cold-start recommendations (new users)."""

    @factory.post_generation
    def recommendations(self, create, extracted, **kwargs):
        """Generate diverse recommendations for cold start."""
        self.recommendations = []

        # Mix of different recommendation types
        types = ["popular", "trending", "content_based"]
        for i in range(10):
            rec_type = types[i % len(types)]
            self.recommendations.append(
                self.generate_recommendation(rec_type=rec_type, min_score=0.5)
            )

        self.recommendations.sort(key=lambda x: x["score"], reverse=True)
        return self.recommendations


__all__ = [
    "ColdStartRecommendationFactory",
    "CollaborativeRecommendationFactory",
    "ContentBasedRecommendationFactory",
    "PopularRecommendationFactory",
    "RecommendationFactory",
    "TrendingRecommendationFactory",
]
