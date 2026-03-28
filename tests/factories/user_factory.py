"""
User factory for generating test user documents.

Matches the users collection schema with all required fields,
devices, sessions, and consent management.
"""

import random
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import factory
from factory import Faker, LazyAttribute

from tests.factories.base import BaseFactory, object_id_generator, uuid_generator
from tests.factories.mixins import DeviceAwareMixin, TimestampMixin


class UserFactory(BaseFactory, TimestampMixin, DeviceAwareMixin):
    """
    Factory for creating user documents.

    Example:
        user = UserFactory.build()
        user = UserFactory.with_devices(num_devices=3)
        user = UserFactory.with_sessions(num_sessions=5)
    """

    class Meta:
        model = dict

    # Core fields
    _id = factory.LazyFunction(object_id_generator)
    uuid = factory.LazyFunction(uuid_generator)
    phoneNumber = Faker("phone_number")
    phoneCountryCode = "+1"
    phoneVerified = Faker("boolean")

    email = factory.LazyAttribute(
        lambda o: f"{o.name['first']}.{o.name['last']}@example.com"
    )
    passwordHash = Faker("sha256")

    # Name object
    name = factory.SubFactory(
        BaseFactory,
        first=Faker("first_name"),
        last=Faker("last_name"),
        display=LazyAttribute(lambda n: f"{n.first} {n.last}"),
    )

    # Profile object
    profile = factory.SubFactory(
        BaseFactory,
        imageUrl=Faker("image_url"),
        preferredLanguage=Faker(
            "random_element", elements=["en", "es", "fr", "de", "zh"]
        ),
        timezone=Faker("timezone"),
        profileCompleted=Faker("boolean"),
    )

    # Role and status
    role = Faker(
        "random_element", elements=["student", "admin", "content_manager", "moderator"]
    )
    status = Faker(
        "random_element",
        elements=["active", "inactive", "suspended", "pending_verification"],
    )

    # Consents
    consents = factory.SubFactory(
        BaseFactory,
        marketing=Faker("boolean"),
        dataProcessing=Faker("boolean"),
        grantedAt=Faker("date_time_this_year"),
    )

    # Arrays that will be populated by post-generation
    active_devices = []
    recent_sessions = []

    # Login statistics
    loginStats = factory.SubFactory(
        BaseFactory,
        count=Faker("random_int", min=0, max=100),
        lastLogin=Faker("date_time_this_month"),
        lastIp=Faker("ipv4"),
    )

    @factory.post_generation
    def activeDevices(self, create, extracted, **kwargs):
        """Generate active devices."""

        if extracted is not None:
            self["active_devices"] = extracted
        elif "num_devices" in kwargs:
            num = kwargs.get("num_devices", 1)
            self["active_devices"] = [
                DeviceAwareMixin.generate_device_info() for _ in range(num)
            ]
        else:
            # Default: 0-3 devices
            num = random.randint(0, 3)
            self["active_devices"] = [
                DeviceAwareMixin.generate_device_info() for _ in range(num)
            ]
            return self["active_devices"]

        return self["active_devices"]

    @factory.post_generation
    def recentSessions(self, create, extracted, **kwargs):
        """Generate recent sessions."""
        if extracted is not None:
            self["recent_sessions"] = extracted
        elif "num_sessions" in kwargs:
            num = kwargs["num_sessions"]
            self["recent_sessions"] = [
                UserFactory.generate_session() for _ in range(num)
            ]
        else:
            # Default: 0-5 sessions
            num = random.randint(0, 5)
            self["recent_sessions"] = [
                UserFactory.generate_session() for _ in range(num)
            ]
        return self["recent_sessions"]

    @classmethod
    def generate_session(self) -> dict[str, Any]:
        """Generate a single session object."""
        # 1. Get the actual faker engine
        fake = factory.Faker._get_faker()

        # 2. Call the date_time_between method to get a datetime object
        started = fake.date_time_between(start_date="-30d", end_date="now")

        # 3. Now 'started' is a datetime, and math will work
        expires = started + timedelta(days=random.randint(0, 5))

        return {
            "token": str(uuid.uuid4()),
            "deviceId": str(uuid.uuid4()),
            "ipAddress": fake.ipv4_public(),
            "startedAt": started,
            "lastActivity": fake.date_time_between(start_date=started, end_date="now"),
            "expiresAt": expires,
        }

    @classmethod
    def with_devices(cls, num_devices: int = 3, **kwargs):
        """Create a user with specific number of devices."""
        return cls(activeDevices__num_devices=num_devices, **kwargs)

    @classmethod
    def with_sessions(cls, num_sessions: int = 5, **kwargs):
        """Create a user with specific number of sessions."""
        return cls(recentSessions__num_sessions=num_sessions, **kwargs)

    @classmethod
    def admin(cls, **kwargs):
        """Create an admin user."""
        kwargs["role"] = "admin"
        return cls(**kwargs)

    @classmethod
    def content_manager(cls, **kwargs):
        """Create a content manager."""
        kwargs["role"] = "content_manager"
        return cls(**kwargs)

    @classmethod
    def student(cls, **kwargs):
        """Create a student user."""
        kwargs["role"] = "student"
        return cls(**kwargs)

    @classmethod
    def active(cls, **kwargs):
        """Create an active user."""
        kwargs["status"] = "active"
        return cls(**kwargs)

    @classmethod
    def inactive(cls, **kwargs):
        """Create an inactive user."""
        kwargs["status"] = "inactive"
        return cls(**kwargs)

    @classmethod
    def pending_verification(cls, **kwargs):
        """Create a user pending verification."""
        kwargs["status"] = "pending_verification"
        kwargs["phoneVerified"] = False
        return cls(**kwargs)

    @classmethod
    def with_consents(
        cls, marketing: bool = True, data_processing: bool = True, **kwargs
    ):
        """Create a user with specific consent settings."""
        kwargs["consents"] = {
            "marketing": marketing,
            "dataProcessing": data_processing,
            "grantedAt": datetime.now(UTC),
        }
        return cls(**kwargs)

    @classmethod
    def max_devices(cls, **kwargs):
        """Create a user with maximum allowed devices (5)."""
        return cls.with_devices(num_devices=5, **kwargs)

    @classmethod
    def with_login_stats(cls, login_count: int = 10, **kwargs):
        """Create a user with specific login statistics."""
        kwargs["loginStats"] = {
            "count": login_count,
            "lastLogin": Faker("date_time_this_week"),
            "lastIp": Faker("ipv4"),
        }
        return cls(**kwargs)


# Specialized factories for different user types


class StudentFactory(UserFactory):
    """Factory for student users."""

    role = "student"
    status = "active"


class AdminFactory(UserFactory):
    """Factory for admin users."""

    role = "admin"
    status = "active"

    # Admins typically have fewer devices
    active_devices__num_devices = Faker("random_int", min=1, max=2)


class ContentManagerFactory(UserFactory):
    """Factory for content manager users."""

    role = "content_manager"
    status = "active"


class ModeratorFactory(UserFactory):
    """Factory for moderator users."""

    role = "moderator"
    status = "active"


# Export all factories
__all__ = [
    "AdminFactory",
    "ContentManagerFactory",
    "ModeratorFactory",
    "StudentFactory",
    "UserFactory",
]
