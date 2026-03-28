"""
Review factory for generating course reviews and ratings.

Matches course reviews with ratings, comments, and moderation status.
"""

import random
from datetime import UTC, datetime, timedelta

import factory
from bson import ObjectId
from factory import Faker

from tests.factories.base import BaseFactory, object_id_generator

fake = Faker._get_faker()


class ReviewFactory(BaseFactory):
    """
    Factory for creating course review documents.

    Example:
        review = ReviewFactory.build()
        positive = ReviewFactory.positive()
        moderated = ReviewFactory.moderated()
    """

    class Meta:
        model = dict

    # Core fields
    _id = factory.LazyFunction(object_id_generator)
    userId = factory.LazyFunction(object_id_generator)
    courseId = factory.LazyFunction(object_id_generator)
    enrollmentId = factory.LazyFunction(object_id_generator)

    # Review content
    rating = Faker("random_int", min=1, max=5)
    title = Faker("sentence", nb_words=4)
    content = Faker("paragraph", nb_sentences=3)

    # Pros and cons
    pros = [fake.sentence(nb_words=3) for _ in range(random.randint(0, 3))]
    cons = [fake.sentence(nb_words=3) for _ in range(random.randint(0, 3))]

    # Helpfulness tracking
    helpful = factory.SubFactory(
        BaseFactory,
        count=Faker("random_int", min=0, max=50),
        users=factory.LazyFunction(
            lambda: [object_id_generator() for _ in range(random.randint(0, 3))]
        ),
    )

    # Moderation
    moderation = factory.SubFactory(
        BaseFactory,
        status=Faker(
            "random_element", elements=["pending", "approved", "rejected", "flagged"]
        ),
        reviewedBy=None,
        reviewedAt=None,
        flags=[],
        rejectionReason=None,
    )

    # Timestamps
    createdAt = Faker("date_time_this_month")
    updatedAt = Faker("date_time_this_month")

    # Metadata
    metadata = factory.SubFactory(
        BaseFactory,
        ipAddress=Faker("ipv4"),
        userAgent=Faker("user_agent"),
        verifiedPurchase=True,
        timeSpentMinutes=Faker("random_int", min=1, max=30),
    )

    @factory.post_generation
    def flags(self, create, extracted, **kwargs):
        """Add flags to the review."""
        if extracted is not None:
            self["moderation"]["flags"] = extracted
        elif kwargs.get("with_flags", False):
            self["moderation"]["flags"] = [
                {
                    "reason": Faker(
                        "random_element", elements=["spam", "offensive", "off-topic"]
                    ),
                    "flaggedBy": object_id_generator(),
                    "flaggedAt": Faker("date_time_this_week"),
                }
                for _ in range(Faker("random_int", min=1, max=3))
            ]
            self["moderation"]["status"] = "flagged"
        return self["moderation"]["flags"]

    @classmethod
    def for_user(cls, user_id: ObjectId, **kwargs):
        """Create reviews for a specific user."""
        kwargs["userId"] = user_id
        return cls(**kwargs)

    @classmethod
    def for_course(cls, course_id: ObjectId, **kwargs):
        """Create reviews for a specific course."""
        kwargs["courseId"] = course_id
        return cls(**kwargs)

    @classmethod
    def for_enrollment(cls, enrollment_id: ObjectId, **kwargs):
        """Create a review for a specific enrollment."""
        kwargs["enrollmentId"] = enrollment_id
        return cls(**kwargs)

    @classmethod
    def positive(cls, **kwargs):
        """Create a positive review (4-5 stars)."""
        kwargs["rating"] = Faker("random_int", min=4, max=5)
        kwargs["title"] = Faker(
            "random_element",
            elements=[
                "Excellent course!",
                "Best course ever!",
                "Highly recommended!",
                "Great content and instruction",
                "Loved every minute",
            ],
        )
        return cls(**kwargs)

    @classmethod
    def negative(cls, **kwargs):
        """Create a negative review (1-2 stars)."""
        kwargs["rating"] = Faker("random_int", min=1, max=2)
        kwargs["title"] = Faker(
            "random_element",
            elements=[
                "Disappointing",
                "Not worth the money",
                "Poor instruction",
                "Outdated content",
                "Difficult to follow",
            ],
        )
        return cls(**kwargs)

    @classmethod
    def neutral(cls, **kwargs):
        """Create a neutral review (3 stars)."""
        kwargs["rating"] = 3
        kwargs["title"] = Faker(
            "random_element",
            elements=[
                "Decent course",
                "Average content",
                "Could be better",
                "Mixed feelings",
                "Okay but not great",
            ],
        )
        return cls(**kwargs)

    @classmethod
    def with_pros_cons(cls, **kwargs):
        """Create a review with pros and cons."""
        kwargs["pros"] = [Faker("sentence", nb_words=3) for _ in range(3)]
        kwargs["cons"] = [Faker("sentence", nb_words=3) for _ in range(2)]
        return cls(**kwargs)

    @classmethod
    def detailed(cls, **kwargs):
        """Create a detailed review with all fields."""
        kwargs["content"] = Faker("paragraph", nb_sentences=10)
        kwargs["pros"] = [Faker("sentence", nb_words=4) for _ in range(5)]
        kwargs["cons"] = [Faker("sentence", nb_words=4) for _ in range(3)]
        return cls.with_pros_cons(**kwargs)

    @classmethod
    def helpfulness(cls, helpful_count: int = 20, **kwargs):
        """Create a review marked as helpful."""
        review = cls(**kwargs)
        review.helpful["count"] = helpful_count
        review.helpful["users"] = [
            object_id_generator() for _ in range(min(helpful_count, 50))
        ]
        return review

    @classmethod
    def pending_moderation(cls, **kwargs):
        """Create a review pending moderation."""
        review = cls(**kwargs)
        review.moderation["status"] = "pending"
        review.moderation["reviewedBy"] = None
        review.moderation["reviewedAt"] = None
        return review

    @classmethod
    def approved(cls, **kwargs):
        """Create an approved review."""
        review = cls(**kwargs)
        review.moderation["status"] = "approved"
        review.moderation["reviewedBy"] = object_id_generator()
        review.moderation["reviewedAt"] = Faker("date_time_this_week")
        return review

    @classmethod
    def rejected(cls, reason: str | None = None, **kwargs):
        """Create a rejected review."""
        review = cls(**kwargs)
        review.moderation["status"] = "rejected"
        review.moderation["reviewedBy"] = object_id_generator()
        review.moderation["reviewedAt"] = Faker("date_time_this_week")
        review.moderation["rejectionReason"] = reason or Faker(
            "random_element",
            elements=[
                "Contains inappropriate language",
                "Spam content",
                "Not relevant to course",
                "Violates community guidelines",
                "Duplicate review",
            ],
        )
        return review

    @classmethod
    def flagged(cls, flag_count: int = 2, **kwargs):
        """Create a flagged review."""
        review = cls(**kwargs)
        review.moderation["status"] = "flagged"
        review.moderation["flags"] = [
            {
                "reason": Faker(
                    "random_element", elements=["spam", "offensive", "off-topic"]
                ),
                "flaggedBy": object_id_generator(),
                "flaggedAt": Faker("date_time_this_week"),
            }
            for _ in range(flag_count)
        ]
        return review

    @classmethod
    def verified_purchase(cls, **kwargs):
        """Create a review from a verified purchaser."""
        review = cls(**kwargs)
        review.metadata["verifiedPurchase"] = True
        return review

    @classmethod
    def unverified_purchase(cls, **kwargs):
        """Create a review from an unverified purchaser."""
        review = cls(**kwargs)
        review.metadata["verifiedPurchase"] = False
        return review

    @classmethod
    def recent(cls, days: int = 3, **kwargs):
        """Create a recent review."""
        review = cls(**kwargs)
        review.createdAt = Faker(
            "date_time_between",
            start_date=datetime.now(UTC) - timedelta(days=days),
            end_date="now",
        )
        return review


class PositiveReviewFactory(ReviewFactory):
    """Factory for positive reviews."""

    rating = Faker("random_int", min=4, max=5)
    title = Faker(
        "random_element",
        elements=["Excellent course!", "Best course ever!", "Highly recommended!"],
    )


class NegativeReviewFactory(ReviewFactory):
    """Factory for negative reviews."""

    rating = Faker("random_int", min=1, max=2)
    title = Faker(
        "random_element",
        elements=["Disappointing", "Not worth the money", "Poor instruction"],
    )


class VerifiedReviewFactory(ReviewFactory):
    """Factory for verified purchase reviews."""

    metadata__verifiedPurchase = True


class DetailedReviewFactory(ReviewFactory):
    """Factory for detailed reviews."""

    content = Faker("paragraph", nb_sentences=10)
    pros = factory.LazyFunction(lambda: [Faker("sentence") for _ in range(5)])
    cons = factory.LazyFunction(lambda: [Faker("sentence") for _ in range(3)])


__all__ = [
    "DetailedReviewFactory",
    "NegativeReviewFactory",
    "PositiveReviewFactory",
    "ReviewFactory",
    "VerifiedReviewFactory",
]
