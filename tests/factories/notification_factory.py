"""
Notification factory for generating user notification data.

Matches the notifications collection schema with read status,
expiry tracking, and various notification types.
"""

from datetime import UTC, datetime, timedelta

import factory
from bson import ObjectId
from factory import Faker

from tests.factories.base import BaseFactory, object_id_generator


class NotificationFactory(BaseFactory):
    """
    Factory for creating notification documents.

    Example:
        notification = NotificationFactory.build()
        unread = NotificationFactory.unread()
        batch = NotificationFactory.bulk_create(count=10)
    """

    class Meta:
        model = dict

    # Core fields
    _id = factory.LazyFunction(object_id_generator)
    userId = factory.LazyFunction(object_id_generator)

    # Notification content
    type = Faker(
        "random_element",
        elements=[
            "course_update",
            "achievement_unlocked",
            "recommendation",
            "purchase_confirmation",
            "system_alert",
            "reminder",
        ],
    )
    title = Faker("sentence", nb_words=4)
    body = Faker("paragraph", nb_sentences=2)

    # Additional data payload
    data = factory.SubFactory(
        "tests.factories.base.BaseFactory",
        **{
            "courseId": (
                factory.LazyFunction(object_id_generator) if Faker("boolean") else None
            ),
            "achievementId": (
                factory.LazyFunction(object_id_generator) if Faker("boolean") else None
            ),
            "url": Faker("url") if Faker("boolean") else None,
            "action": Faker("word") if Faker("boolean") else None,
        },
    )

    # Status tracking
    status = factory.SubFactory(
        "tests.factories.base.BaseFactory",
        read=False,
        readAt=None,
        sent=False,
        sentAt=None,
    )

    # Timestamps
    createdAt = Faker("date_time_this_month")
    expiresAt = factory.LazyAttribute(
        lambda o: o.createdAt + timedelta(days=30) if Faker("boolean") else None
    )

    @classmethod
    def unread(cls, **kwargs):
        """Create an unread notification."""
        kwargs["status"] = {
            "read": False,
            "readAt": None,
            "sent": True,
            "sentAt": Faker("date_time_this_week"),
        }
        return cls(**kwargs)

    @classmethod
    def read(cls, **kwargs):
        """Create a read notification."""
        now = datetime.now(UTC)
        kwargs["status"] = {
            "read": True,
            "readAt": now,
            "sent": True,
            "sentAt": now - timedelta(days=Faker("random_int", min=1, max=5)),
        }
        return cls(**kwargs)

    @classmethod
    def unsent(cls, **kwargs):
        """Create an unsent notification."""
        kwargs["status"] = {
            "read": False,
            "readAt": None,
            "sent": False,
            "sentAt": None,
        }
        return cls(**kwargs)

    @classmethod
    def for_user(cls, user_id: ObjectId, **kwargs):
        """Create notifications for a specific user."""
        kwargs["userId"] = user_id
        return cls(**kwargs)

    @classmethod
    def of_type(cls, notification_type: str, **kwargs):
        """Create a notification of a specific type."""
        kwargs["type"] = notification_type
        return cls(**kwargs)

    @classmethod
    def course_update(cls, course_id: ObjectId | None = None, **kwargs):
        """Create a course update notification."""
        if course_id is None:
            course_id = object_id_generator()

        kwargs["type"] = "course_update"
        kwargs["title"] = "Course Content Updated"
        kwargs["body"] = "New modules have been added to one of your courses."
        kwargs["data"] = {"courseId": course_id}
        return cls(**kwargs)

    @classmethod
    def achievement_unlocked(cls, achievement_name: str | None = None, **kwargs):
        """Create an achievement unlocked notification."""
        if achievement_name is None:
            achievement_name = Faker("catch_phrase")

        kwargs["type"] = "achievement_unlocked"
        kwargs["title"] = "Achievement Unlocked!"
        kwargs["body"] = (
            f"Congratulations! You've earned the '{achievement_name}' achievement."
        )
        kwargs["data"] = {"achievementName": achievement_name}
        return cls(**kwargs)

    @classmethod
    def purchase_confirmation(
        cls, course_title: str | None = None, amount: float | None = None, **kwargs
    ):
        """Create a purchase confirmation notification."""
        if course_title is None:
            course_title = Faker("sentence", nb_words=4)

        kwargs["type"] = "purchase_confirmation"
        kwargs["title"] = "Purchase Confirmed"
        kwargs["body"] = f"Your enrollment in '{course_title}' has been confirmed."
        kwargs["data"] = {
            "courseTitle": course_title,
            "amount": amount
            or Faker("pydecimal", left_digits=2, right_digits=2, positive=True),
            "receiptUrl": Faker("url"),
        }
        return cls(**kwargs)

    @classmethod
    def reminder(cls, **kwargs):
        """Create a reminder notification."""
        kwargs["type"] = "reminder"
        kwargs["title"] = "Don't Forget to Learn!"
        kwargs["body"] = "You haven't studied in a while. Keep up your streak!"
        return cls(**kwargs)

    @classmethod
    def system_alert(cls, severity: str = "info", **kwargs):
        """Create a system alert notification."""
        kwargs["type"] = "system_alert"
        kwargs["title"] = f"System {severity.title()}"
        kwargs["body"] = Faker("paragraph", nb_sentences=2)
        kwargs["data"] = {"severity": severity}
        return cls(**kwargs)

    @classmethod
    def expiring_soon(cls, days: int = 2, **kwargs):
        """Create a notification that expires soon."""
        notification = cls(**kwargs)
        notification.expiresAt = datetime.now(UTC) + timedelta(days=days)
        return notification

    @classmethod
    def expired(cls, **kwargs):
        """Create an expired notification."""
        notification = cls(**kwargs)
        notification.expiresAt = datetime.now(UTC) - timedelta(days=1)
        return notification

    @classmethod
    def bulk_create(cls, count: int = 10, user_id: ObjectId | None = None, **kwargs):
        """Create multiple notifications for a user."""
        if user_id is None:
            user_id = object_id_generator()

        return [cls.for_user(user_id, **kwargs) for _ in range(count)]


# Specialized notification factories


class CourseUpdateNotificationFactory(NotificationFactory):
    """Factory for course update notifications."""

    type = "course_update"
    title = "Course Content Updated"
    data__courseId = factory.LazyFunction(object_id_generator)


class AchievementNotificationFactory(NotificationFactory):
    """Factory for achievement unlocked notifications."""

    type = "achievement_unlocked"
    title = "Achievement Unlocked!"
    data__achievementName = Faker("catch_phrase")


class PurchaseNotificationFactory(NotificationFactory):
    """Factory for purchase confirmation notifications."""

    type = "purchase_confirmation"
    title = "Purchase Confirmed"
    data__courseTitle = Faker("sentence", nb_words=4)
    data__amount = Faker("pydecimal", left_digits=2, right_digits=2, positive=True)


class ReminderNotificationFactory(NotificationFactory):
    """Factory for reminder notifications."""

    type = "reminder"
    title = "Learning Reminder"
    body = "Time to continue your learning journey!"


class SystemAlertNotificationFactory(NotificationFactory):
    """Factory for system alert notifications."""

    type = "system_alert"

    @classmethod
    def info(cls, **kwargs):
        """Create an info-level alert."""
        kwargs["title"] = "System Info"
        kwargs["data"] = {"severity": "info"}
        return cls(**kwargs)

    @classmethod
    def warning(cls, **kwargs):
        """Create a warning-level alert."""
        kwargs["title"] = "System Warning"
        kwargs["body"] = "Some features may be temporarily unavailable."
        kwargs["data"] = {"severity": "warning"}
        return cls(**kwargs)

    @classmethod
    def error(cls, **kwargs):
        """Create an error-level alert."""
        kwargs["title"] = "System Error"
        kwargs["body"] = (
            "We're experiencing technical difficulties. Please try again later."
        )
        kwargs["data"] = {"severity": "error"}
        return cls(**kwargs)


class UnreadNotificationFactory(NotificationFactory):
    """Factory for unread notifications."""

    status__read = False
    status__readAt = None
    status__sent = True
    status__sentAt = factory.LazyFunction(
        lambda: datetime.now(UTC) - timedelta(hours=1)
    )


class ReadNotificationFactory(NotificationFactory):
    """Factory for read notifications."""

    status__read = True
    status__readAt = factory.LazyFunction(lambda: datetime.now(UTC))
    status__sent = True
    status__sentAt = factory.LazyFunction(lambda: datetime.now(UTC) - timedelta(days=2))


__all__ = [
    "AchievementNotificationFactory",
    "CourseUpdateNotificationFactory",
    "NotificationFactory",
    "PurchaseNotificationFactory",
    "ReadNotificationFactory",
    "ReminderNotificationFactory",
    "SystemAlertNotificationFactory",
    "UnreadNotificationFactory",
]
