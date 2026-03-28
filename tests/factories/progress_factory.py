"""
Progress bucket factory for generating time-series progress tracking data.

Matches the progress_buckets time-series collection schema with
granular progress events for analytics.
"""

from datetime import UTC, datetime, timedelta

import factory
from bson import ObjectId
from factory import Faker

from tests.factories.base import BaseFactory, object_id_generator


class ProgressBucketFactory(BaseFactory):
    """
    Factory for creating time-series progress bucket documents.

    These track granular progress events over time for analytics.
    Example:
        event = ProgressBucketFactory.build()
        batch = ProgressBucketFactory.create_batch(100)
    """

    class Meta:
        model = dict

    # Time-series fields
    timestamp = Faker("date_time_this_month")

    # Metadata (metaField in time-series)
    metadata = factory.SubFactory(
        "tests.factories.base.BaseFactory",
        userId=factory.LazyFunction(object_id_generator),
        enrollmentId=factory.LazyFunction(object_id_generator),
        courseId=factory.LazyFunction(object_id_generator),
        resourceId=(
            factory.LazyFunction(object_id_generator) if Faker("boolean") else None
        ),
        eventType=Faker(
            "random_element",
            elements=[
                "view",
                "completion",
                "time_spent",
                "quiz_score",
                "exercise_attempt",
                "interaction",
                "pause",
                "resume",
            ],
        ),
    )

    # Value (numeric measurement)
    value = Faker("pyfloat", min_value=0, max_value=100, right_digits=2)

    # Additional data
    data = factory.SubFactory(
        "tests.factories.base.BaseFactory",
        **{
            "details": Faker("paragraph"),
            "context": Faker("random_element", elements=["preview", "full", "review"]),
            "userAgent": Faker("user_agent"),
        },
    )

    @classmethod
    def view_event(cls, **kwargs):
        """Create a view event."""
        kwargs["metadata"] = {"eventType": "view"}
        kwargs["value"] = 1
        return cls(**kwargs)

    @classmethod
    def completion_event(cls, **kwargs):
        """Create a completion event."""
        kwargs["metadata"] = {"eventType": "completion"}
        kwargs["value"] = 100
        return cls(**kwargs)

    @classmethod
    def time_spent_event(cls, seconds: int | None = None, **kwargs):
        """Create a time spent event."""
        kwargs["metadata"] = {"eventType": "time_spent"}
        kwargs["value"] = seconds or Faker("random_int", min=5, max=600)
        return cls(**kwargs)

    @classmethod
    def quiz_score_event(cls, score: float | None = None, **kwargs):
        """Create a quiz score event."""
        kwargs["metadata"] = {"eventType": "quiz_score"}
        kwargs["value"] = score or Faker(
            "pyfloat", min_value=0, max_value=100, right_digits=2
        )
        return cls(**kwargs)

    @classmethod
    def for_user(cls, user_id: ObjectId, **kwargs):
        """Create events for a specific user."""
        if "metadata" not in kwargs:
            kwargs["metadata"] = {}
        kwargs["metadata"]["userId"] = user_id
        return cls(**kwargs)

    @classmethod
    def for_course(cls, course_id: ObjectId, **kwargs):
        """Create events for a specific course."""
        if "metadata" not in kwargs:
            kwargs["metadata"] = {}
        kwargs["metadata"]["courseId"] = course_id
        return cls(**kwargs)

    @classmethod
    def for_enrollment(cls, enrollment_id: ObjectId, **kwargs):
        """Create events for a specific enrollment."""
        if "metadata" not in kwargs:
            kwargs["metadata"] = {}
        kwargs["metadata"]["enrollmentId"] = enrollment_id
        return cls(**kwargs)

    @classmethod
    def for_resource(cls, resource_id: ObjectId, **kwargs):
        """Create events for a specific resource."""
        if "metadata" not in kwargs:
            kwargs["metadata"] = {}
        kwargs["metadata"]["resourceId"] = resource_id
        return cls(**kwargs)

    @classmethod
    def in_time_range(cls, start: datetime, end: datetime, **kwargs):
        """Create events within a specific time range."""
        kwargs["timestamp"] = Faker("date_time_between", start_date=start, end_date=end)
        return cls(**kwargs)

    @classmethod
    def recent(cls, days: int = 7, **kwargs):
        """Create recent events (within last X days)."""
        start = datetime.now(UTC) - timedelta(days=days)
        return cls.in_time_range(start, datetime.now(UTC), **kwargs)

    @classmethod
    def batch_for_learning_session(
        cls,
        user_id: ObjectId,
        course_id: ObjectId,
        enrollment_id: ObjectId,
        resource_id: ObjectId,
        duration_minutes: int = 30,
        **kwargs,
    ):
        """
        Create a batch of events representing a complete learning session.

        Returns a list of events: start, multiple time_spent events, and completion.
        """
        events = []
        now = datetime.now(UTC)

        # Start event
        events.append(
            cls.build(
                timestamp=now - timedelta(minutes=duration_minutes),
                metadata={
                    "userId": user_id,
                    "courseId": course_id,
                    "enrollmentId": enrollment_id,
                    "resourceId": resource_id,
                    "eventType": "view",
                },
                value=1,
                data={"action": "start"},
            )
        )

        # Time spent events (every 5 minutes)
        for minute in range(5, duration_minutes, 5):
            events.append(
                cls.build(
                    timestamp=now - timedelta(minutes=duration_minutes - minute),
                    metadata={
                        "userId": user_id,
                        "courseId": course_id,
                        "enrollmentId": enrollment_id,
                        "resourceId": resource_id,
                        "eventType": "time_spent",
                    },
                    value=300,  # 5 minutes in seconds
                    data={"interval": "5min"},
                )
            )

        # Completion event
        events.append(
            cls.build(
                timestamp=now,
                metadata={
                    "userId": user_id,
                    "courseId": course_id,
                    "enrollmentId": enrollment_id,
                    "resourceId": resource_id,
                    "eventType": "completion",
                },
                value=100,
                data={"completed": True},
            )
        )

        return events


class ViewEventFactory(ProgressBucketFactory):
    """Factory for view events."""

    metadata__eventType = "view"
    value = 1


class CompletionEventFactory(ProgressBucketFactory):
    """Factory for completion events."""

    metadata__eventType = "completion"
    value = 100


class TimeSpentEventFactory(ProgressBucketFactory):
    """Factory for time spent events."""

    metadata__eventType = "time_spent"
    value = Faker("random_int", min=10, max=600)


class QuizScoreEventFactory(ProgressBucketFactory):
    """Factory for quiz score events."""

    metadata__eventType = "quiz_score"
    value = Faker("pyfloat", min_value=0, max_value=100, right_digits=2)


__all__ = [
    "CompletionEventFactory",
    "ProgressBucketFactory",
    "QuizScoreEventFactory",
    "TimeSpentEventFactory",
    "ViewEventFactory",
]
