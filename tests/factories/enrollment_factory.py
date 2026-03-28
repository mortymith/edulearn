"""
Enrollment factory for generating test enrollment documents.

Matches the enrollments collection schema with purchase information,
progress tracking, and certificate management.
"""

from datetime import UTC, datetime, timedelta
from decimal import Decimal

import factory
from bson import ObjectId
from factory import Faker

from tests.factories.base import BaseFactory, object_id_generator
from tests.factories.mixins import ProgressMixin


class EnrollmentFactory(BaseFactory, ProgressMixin):
    """
    Factory for creating enrollment documents.

    Example:
        enrollment = EnrollmentFactory.build()
        enrollment = EnrollmentFactory.completed()
        enrollment = EnrollmentFactory.with_purchase(type='subscription')
    """

    class Meta:
        model = dict

    # Core fields
    _id = factory.LazyFunction(object_id_generator)
    userId = factory.LazyFunction(object_id_generator)
    courseId = factory.LazyFunction(object_id_generator)

    # Purchase information
    purchase = factory.SubFactory(
        "tests.factories.base.BaseFactory",
        purchaseId=factory.LazyFunction(object_id_generator),
        type=Faker("random_element", elements=["one_time", "subscription", "rental"]),
        amount=Decimal(
            str(
                Faker(
                    "pydecimal", left_digits=2, right_digits=2, positive=True
                ).evaluate(None, None, {"locale": None})
            )
        ),
        currency="USD",
        status=Faker(
            "random_element", elements=["pending", "completed", "failed", "refunded"]
        ),
        expiresAt=None,
    )

    # Progress (from ProgressMixin)
    progress = factory.LazyFunction(
        lambda: ProgressMixin.generate_progress(
            total_resources=Faker("random_int", min=10, max=50).evaluate(
                None, None, {"locale": None}
            )
        )
    )

    # Certificate
    certificate = factory.SubFactory(
        "tests.factories.base.BaseFactory", generated=False, url=None
    )

    # Notes
    notes = Faker("paragraph") if Faker("boolean", probability=0.3) else None

    # Timestamps
    timestamps = factory.SubFactory(
        "tests.factories.base.BaseFactory",
        enrolled=Faker("date_time_between", start_date="-90d", end_date="-30d"),
        lastAccessed=Faker("date_time_between", start_date="-30d", end_date="now"),
        completed=None,
    )

    @factory.post_generation
    def set_completed_timestamp(self, create, extracted, **kwargs):
        """Set completed timestamp if progress is completed."""
        if self["progress"].get("isCompleted"):
            self["timestamps"]["completed"] = datetime.now(UTC)
        return self["timestamps"]

    @classmethod
    def with_user_and_course(cls, user_id: ObjectId, course_id: ObjectId, **kwargs):
        """Create an enrollment with specific user and course."""
        kwargs["userId"] = user_id
        kwargs["courseId"] = course_id
        return cls(**kwargs)

    @classmethod
    def with_purchase(
        cls, purchase_type: str = "one_time", status: str = "completed", **kwargs
    ):
        """Create an enrollment with specific purchase details."""
        purchase = {
            "type": purchase_type,
            "status": status,
            "amount": Decimal(
                str(Faker("pydecimal", left_digits=2, right_digits=2, positive=True))
            ),
            "currency": "USD",
        }

        if purchase_type == "subscription":
            purchase["expiresAt"] = datetime.now(UTC) + timedelta(days=30)
        elif purchase_type == "rental":
            purchase["expiresAt"] = datetime.now(UTC) + timedelta(days=7)

        kwargs["purchase"] = purchase
        return cls(**kwargs)

    @classmethod
    def completed(cls, total_resources: int = 20, **kwargs):
        """Create a completed enrollment."""
        enrollment = cls(
            progress=cls.generate_progress(total_resources, 100.0),
            timestamps={
                "enrolled": Faker(
                    "date_time_between", start_date="-90d", end_date="-60d"
                ),
                "completed": Faker(
                    "date_time_between", start_date="-30d", end_date="-1d"
                ),
            },
            **kwargs,
        )
        enrollment.certificate = {"generated": True, "url": Faker("url")}
        return enrollment

    @classmethod
    def in_progress(cls, percentage: float = 50.0, total_resources: int = 20, **kwargs):
        """Create an in-progress enrollment."""
        return cls(
            progress=cls.generate_progress(total_resources, percentage),
            timestamps={
                "enrolled": Faker(
                    "date_time_between", start_date="-60d", end_date="-30d"
                ),
                "lastAccessed": Faker(
                    "date_time_between", start_date="-7d", end_date="now"
                ),
            },
            **kwargs,
        )

    @classmethod
    def just_started(cls, **kwargs):
        """Create an enrollment that was just started (0% progress)."""
        return cls.in_progress(percentage=0.0, **kwargs)

    @classmethod
    def expired(cls, **kwargs):
        """Create an expired enrollment (for subscriptions/rentals)."""
        enrollment = cls.with_purchase(purchase_type="subscription", **kwargs)
        enrollment.purchase["expiresAt"] = datetime.now(UTC) - timedelta(days=1)
        enrollment.purchase["status"] = "expired"
        return enrollment

    @classmethod
    def expiring_soon(cls, days: int = 3, **kwargs):
        """Create an enrollment that expires soon."""
        enrollment = cls.with_purchase(purchase_type="subscription", **kwargs)
        enrollment.purchase["expiresAt"] = datetime.now(UTC) + timedelta(days=days)
        return enrollment

    @classmethod
    def with_certificate(cls, **kwargs):
        """Create a completed enrollment with certificate."""
        enrollment = cls.completed(**kwargs)
        enrollment.certificate = {"generated": True, "url": Faker("url")}
        return enrollment

    @classmethod
    def with_notes(cls, **kwargs):
        """Create an enrollment with notes."""
        kwargs["notes"] = Faker("paragraph", nb_sentences=5)
        return cls(**kwargs)

    @classmethod
    def recent_activity(cls, **kwargs):
        """Create an enrollment with recent activity."""
        enrollment = cls.in_progress(**kwargs)
        enrollment.timestamps["lastAccessed"] = Faker("date_time_this_hour")
        enrollment.progress["lastAccessed"] = enrollment.timestamps["lastAccessed"]
        return enrollment


class OneTimeEnrollmentFactory(EnrollmentFactory):
    """Factory for one-time payment enrollments."""

    purchase__type = "one_time"
    purchase__status = "completed"
    purchase__expiresAt = None


class SubscriptionEnrollmentFactory(EnrollmentFactory):
    """Factory for subscription enrollments."""

    purchase__type = "subscription"
    purchase__status = "completed"
    purchase__expiresAt = factory.LazyFunction(
        lambda: datetime.now(UTC) + timedelta(days=30)
    )


class RentalEnrollmentFactory(EnrollmentFactory):
    """Factory for rental enrollments."""

    purchase__type = "rental"
    purchase__status = "completed"
    purchase__expiresAt = factory.LazyFunction(
        lambda: datetime.now(UTC) + timedelta(days=7)
    )


class FailedEnrollmentFactory(EnrollmentFactory):
    """Factory for failed payment enrollments."""

    purchase__status = "failed"
    purchase__type = "one_time"


class PendingEnrollmentFactory(EnrollmentFactory):
    """Factory for pending enrollments."""

    purchase__status = "pending"
    purchase__type = "one_time"


__all__ = [
    "EnrollmentFactory",
    "FailedEnrollmentFactory",
    "OneTimeEnrollmentFactory",
    "PendingEnrollmentFactory",
    "RentalEnrollmentFactory",
    "SubscriptionEnrollmentFactory",
]
