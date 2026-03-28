"""
Offline content factory for generating downloaded content data.

Matches the offline_content collection schema with device tracking,
file information, and expiry management.
"""

import hashlib
import uuid
from datetime import UTC, datetime, timedelta

import factory
from bson import ObjectId
from factory import Faker

from tests.factories.base import BaseFactory, object_id_generator
from tests.factories.mixins import DeviceAwareMixin


class OfflineContentFactory(BaseFactory, DeviceAwareMixin):
    """
    Factory for creating offline content download records.

    Tracks content downloaded by users for offline access.
    Example:
        download = OfflineContentFactory.build()
        completed = OfflineContentFactory.completed()
        expired = OfflineContentFactory.expired()
    """

    class Meta:
        model = dict

    # Core fields
    _id = factory.LazyFunction(object_id_generator)
    userId = factory.LazyFunction(object_id_generator)
    resourceId = factory.LazyFunction(object_id_generator)

    # Device information (from DeviceAwareMixin)
    deviceInfo = factory.LazyFunction(lambda: DeviceAwareMixin.generate_device_info())

    # File information
    file = factory.SubFactory(
        "tests.factories.base.BaseFactory",
        path=factory.LazyFunction(lambda: f"/downloads/{uuid.uuid4()}/file.mp4"),
        size=Faker("random_int", min=1_000_000, max=500_000_000),  # 1MB to 500MB
        checksum=factory.LazyFunction(
            lambda: hashlib.md5(str(uuid.uuid4()).encode()).hexdigest()
        ),
    )

    # Status
    status = Faker(
        "random_element", elements=["pending", "completed", "failed", "expired"]
    )

    # Timestamps
    timestamps = factory.SubFactory(
        "tests.factories.base.BaseFactory",
        downloaded=Faker("date_time_this_month"),
        lastAccessed=Faker("date_time_this_month"),
        expires=factory.LazyAttribute(lambda o: o.downloaded + timedelta(days=30)),
    )

    @classmethod
    def for_user(cls, user_id: ObjectId, **kwargs):
        """Create downloads for a specific user."""
        kwargs["userId"] = user_id
        return cls(**kwargs)

    @classmethod
    def for_resource(cls, resource_id: ObjectId, **kwargs):
        """Create downloads for a specific resource."""
        kwargs["resourceId"] = resource_id
        return cls(**kwargs)

    @classmethod
    def for_device(cls, device_id: str, **kwargs):
        """Create downloads for a specific device."""
        if "deviceInfo" not in kwargs:
            kwargs["deviceInfo"] = {}
        kwargs["deviceInfo"]["deviceId"] = device_id
        return cls(**kwargs)

    @classmethod
    def pending(cls, **kwargs):
        """Create a pending download."""
        kwargs["status"] = "pending"
        kwargs["file"] = None  # No file yet while pending
        return cls(**kwargs)

    @classmethod
    def completed(cls, **kwargs):
        """Create a completed download."""
        kwargs["status"] = "completed"
        return cls(**kwargs)

    @classmethod
    def failed(cls, error_reason: str | None = None, **kwargs):
        """Create a failed download."""
        kwargs["status"] = "failed"
        if "metadata" not in kwargs:
            kwargs["metadata"] = {}
        kwargs["metadata"]["error"] = error_reason or "Network connection lost"
        return cls(**kwargs)

    @classmethod
    def expired(cls, **kwargs):
        """Create an expired download."""
        kwargs["status"] = "expired"
        download = cls(**kwargs)
        download.timestamps["expires"] = datetime.now(UTC) - timedelta(days=1)
        return download

    @classmethod
    def expiring_soon(cls, days: int = 2, **kwargs):
        """Create a download that expires soon."""
        download = cls.completed(**kwargs)
        download.timestamps["expires"] = datetime.now(UTC) + timedelta(days=days)
        return download

    @classmethod
    def large_file(cls, size_mb: int = 500, **kwargs):
        """Create a download with a large file."""
        download = cls.completed(**kwargs)
        download.file["size"] = size_mb * 1_000_000
        return download

    @classmethod
    def recently_accessed(cls, **kwargs):
        """Create a download that was recently accessed."""
        download = cls.completed(**kwargs)
        download.timestamps["lastAccessed"] = Faker("date_time_this_hour")
        return download

    @classmethod
    def never_accessed(cls, **kwargs):
        """Create a download that was never accessed."""
        download = cls.completed(**kwargs)
        download.timestamps["lastAccessed"] = None
        return download

    @classmethod
    def video(cls, **kwargs):
        """Create a video download."""
        kwargs["resourceId"] = object_id_generator()
        download = cls.completed(**kwargs)
        download.file["path"] = f"/downloads/videos/{uuid.uuid4()}.mp4"
        download.file["size"] = Faker("random_int", min=50_000_000, max=500_000_000)
        return download

    @classmethod
    def pdf(cls, **kwargs):
        """Create a PDF download."""
        kwargs["resourceId"] = object_id_generator()
        download = cls.completed(**kwargs)
        download.file["path"] = f"/downloads/documents/{uuid.uuid4()}.pdf"
        download.file["size"] = Faker("random_int", min=1_000_000, max=20_000_000)
        return download

    @classmethod
    def audio(cls, **kwargs):
        """Create an audio download."""
        kwargs["resourceId"] = object_id_generator()
        download = cls.completed(**kwargs)
        download.file["path"] = f"/downloads/audio/{uuid.uuid4()}.mp3"
        download.file["size"] = Faker("random_int", min=5_000_000, max=50_000_000)
        return download

    @classmethod
    def with_corrupt_file(cls, **kwargs):
        """Create a download with corrupt file (for testing error handling)."""
        download = cls.completed(**kwargs)
        download.file["checksum"] = "invalid_checksum_that_wont_match"
        download.metadata = {"warning": "File may be corrupt"}
        return download

    @classmethod
    def for_multiple_devices(
        cls, user_id: ObjectId, resource_id: ObjectId, num_devices: int = 3, **kwargs
    ):
        """Create downloads for the same resource on multiple devices."""
        downloads = []
        for i in range(num_devices):
            device_id = str(uuid.uuid4())
            download = (
                cls.for_user(user_id)
                .for_resource(resource_id)
                .for_device(device_id)
                .completed(**kwargs)
            )
            downloads.append(download)
        return downloads


class VideoDownloadFactory(OfflineContentFactory):
    """Factory for video downloads."""

    resourceId = factory.LazyFunction(object_id_generator)
    file__path = factory.LazyFunction(lambda: f"/downloads/videos/{uuid.uuid4()}.mp4")
    file__size = Faker("random_int", min=50_000_000, max=500_000_000)


class PDFDownloadFactory(OfflineContentFactory):
    """Factory for PDF downloads."""

    resourceId = factory.LazyFunction(object_id_generator)
    file__path = factory.LazyFunction(
        lambda: f"/downloads/documents/{uuid.uuid4()}.pdf"
    )
    file__size = Faker("random_int", min=1_000_000, max=20_000_000)


class AudioDownloadFactory(OfflineContentFactory):
    """Factory for audio downloads."""

    resourceId = factory.LazyFunction(object_id_generator)
    file__path = factory.LazyFunction(lambda: f"/downloads/audio/{uuid.uuid4()}.mp3")
    file__size = Faker("random_int", min=5_000_000, max=50_000_000)


class IOSDownloadFactory(OfflineContentFactory):
    """Factory for iOS device downloads."""

    deviceInfo__type = "ios"
    deviceInfo__model = Faker(
        "random_element", elements=["iPhone 14", "iPhone 15", "iPad Pro"]
    )
    deviceInfo__osVersion = Faker("random_element", elements=["17.0", "17.1", "16.5"])


class AndroidDownloadFactory(OfflineContentFactory):
    """Factory for Android device downloads."""

    deviceInfo__type = "android"
    deviceInfo__model = Faker(
        "random_element", elements=["Samsung S23", "Google Pixel 8", "OnePlus 12"]
    )
    deviceInfo__osVersion = Faker("random_element", elements=["14", "13", "12"])


class WebDownloadFactory(OfflineContentFactory):
    """Factory for web browser downloads."""

    deviceInfo__type = "web"
    deviceInfo__model = Faker(
        "random_element", elements=["Chrome", "Firefox", "Safari"]
    )
    deviceInfo__osVersion = Faker(
        "random_element", elements=["macOS", "Windows 11", "Linux"]
    )


__all__ = [
    "AndroidDownloadFactory",
    "AudioDownloadFactory",
    "IOSDownloadFactory",
    "OfflineContentFactory",
    "PDFDownloadFactory",
    "VideoDownloadFactory",
    "WebDownloadFactory",
]
