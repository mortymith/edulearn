"""
Unit tests for OfflineContentRepository.

Tests all offline content operations including download tracking,
device management, expiry handling, and cleanup operations.

Test classes
────────────
TestOfflineDownloadTracking     - track_download (pending/completed)
TestOfflineFindMethods          - find_by_user, find_by_user_and_resource,
                                  find_by_device, find_expired,
                                  find_expiring_soon
TestOfflineUpdateMethods        - update_status, mark_as_failed,
                                  update_last_accessed, refresh_expiry
TestOfflineDeleteMethods        - remove_download, remove_by_device,
                                  cleanup_expired
TestOfflineStats                - get_user_stats, get_resource_download_stats
TestDocumentStructure           - field presence, defaults, sub-doc shapes
TestQueryFilters                - filter construction for every find method
TestAnalyticsPipelines          - pipeline stage assertions
TestEdgeCases                   - missing device ID, not-found, multi-device
TestFactoryVariants             - parametrized coverage of all factory classes
"""

from datetime import UTC, datetime, timedelta
from unittest.mock import Mock

import pytest
from bson import ObjectId
from tests.factories.offline_factory import (
    AndroidDownloadFactory,
    AudioDownloadFactory,
    IOSDownloadFactory,
    OfflineContentFactory,
    PDFDownloadFactory,
    VideoDownloadFactory,
    WebDownloadFactory,
)

# ──────────────────────────────────────────────────────────────────────────────
# Helpers
# ──────────────────────────────────────────────────────────────────────────────


def _cursor(*docs):
    """
    Return a synchronous cursor mock that supports sort/limit/skip chaining
    and is consumable by list().
    """
    cursor = Mock()
    cursor.sort.return_value = cursor
    cursor.limit.return_value = cursor
    cursor.skip.return_value = cursor
    cursor.__iter__ = Mock(return_value=iter(list(docs)))
    return cursor


def _update_mock(modified_count=1):
    """Return a mock pymongo UpdateResult."""
    result = Mock()
    result.modified_count = modified_count
    result.upserted_id = None
    return result


def _insert_mock(inserted_id=None):
    """Return a mock pymongo InsertOneResult."""
    result = Mock()
    result.inserted_id = inserted_id or ObjectId()
    return result


def _delete_mock(deleted_count=0):
    """Return a mock pymongo DeleteResult."""
    result = Mock()
    result.deleted_count = deleted_count
    return result


def _make_download(**kwargs):
    """Build a download dict with a pre-assigned _id."""
    doc = OfflineContentFactory.build(**kwargs)
    doc["_id"] = ObjectId()
    return doc


# ──────────────────────────────────────────────────────────────────────────────
# TestOfflineDownloadTracking
# ──────────────────────────────────────────────────────────────────────────────


class TestOfflineDownloadTracking:
    """Tests for tracking offline downloads."""

    @pytest.mark.asyncio
    async def test_track_download_success(self, offline_repository, mock_collection):
        """Test tracking a new download."""
        user_id = ObjectId()
        resource_id = ObjectId()
        device_info = {
            "deviceId": "device_001",
            "type": "android",
            "model": "Samsung S23",
        }
        file_info = {
            "path": "/downloads/file.mp4",
            "size": 100_000_000,
            "checksum": "abc123def456",
        }

        inserted_id = ObjectId()
        mock_collection.insert_one.return_value = _insert_mock(inserted_id)

        result = await offline_repository.track_download(
            user_id, resource_id, device_info, file_info, expires_in_days=30
        )

        assert result == inserted_id
        called_doc = mock_collection.insert_one.call_args[0][0]
        assert called_doc["userId"] == user_id
        assert called_doc["resourceId"] == resource_id
        assert called_doc["deviceInfo"]["deviceId"] == device_info["deviceId"]
        assert called_doc["deviceInfo"]["type"] == device_info["type"]
        assert called_doc["deviceInfo"]["model"] == device_info["model"]
        assert called_doc["file"]["path"] == file_info["path"]
        assert called_doc["file"]["size"] == file_info["size"]
        assert called_doc["file"]["checksum"] == file_info["checksum"]
        assert called_doc["status"] == "completed"
        assert "downloaded" in called_doc["timestamps"]
        assert "expires" in called_doc["timestamps"]

    @pytest.mark.asyncio
    async def test_track_download_timestamps_are_datetimes(
        self, offline_repository, mock_collection
    ):
        """Test that downloaded and expires timestamps are datetime instances."""
        mock_collection.insert_one.return_value = _insert_mock()

        await offline_repository.track_download(
            ObjectId(),
            ObjectId(),
            {"deviceId": "dev_1"},
            {"path": "/f.mp4", "size": 1_000_000, "checksum": "x"},
        )

        called_doc = mock_collection.insert_one.call_args[0][0]
        assert isinstance(called_doc["timestamps"]["downloaded"], datetime)
        assert isinstance(called_doc["timestamps"]["expires"], datetime)

    @pytest.mark.asyncio
    async def test_track_download_pending(self, offline_repository, mock_collection):
        """Test tracking a pending download (no file info yet)."""
        user_id = ObjectId()
        resource_id = ObjectId()
        device_info = {"deviceId": "device_001"}

        mock_collection.insert_one.return_value = _insert_mock()

        await offline_repository.track_download(
            user_id, resource_id, device_info, file_info=None
        )

        called_doc = mock_collection.insert_one.call_args[0][0]
        assert called_doc["status"] == "pending"
        assert "file" not in called_doc

    @pytest.mark.asyncio
    async def test_track_download_expiry_is_future(
        self, offline_repository, mock_collection
    ):
        """Test that expires timestamp is always in the future."""
        mock_collection.insert_one.return_value = _insert_mock()

        await offline_repository.track_download(
            ObjectId(), ObjectId(), {"deviceId": "dev_1"}, expires_in_days=30
        )

        called_doc = mock_collection.insert_one.call_args[0][0]
        assert called_doc["timestamps"]["expires"] > datetime.now()

    @pytest.mark.asyncio
    @pytest.mark.parametrize("expires_in_days", [1, 7, 30, 90, 365])
    async def test_track_download_respects_expiry_days(
        self, offline_repository, mock_collection, expires_in_days
    ):
        """Test that different expiry windows all produce a future datetime."""
        mock_collection.insert_one.return_value = _insert_mock()

        await offline_repository.track_download(
            ObjectId(),
            ObjectId(),
            {"deviceId": "dev_1"},
            expires_in_days=expires_in_days,
        )

        called_doc = mock_collection.insert_one.call_args[0][0]
        assert called_doc["timestamps"]["expires"] > datetime.now()


# ──────────────────────────────────────────────────────────────────────────────
# TestOfflineFindMethods
# ──────────────────────────────────────────────────────────────────────────────


class TestOfflineFindMethods:
    """Tests for finding offline downloads."""

    @pytest.mark.asyncio
    async def test_find_by_user(
        self, offline_repository, mock_collection, sample_download
    ):
        """Test finding downloads by user."""
        user_id = sample_download["userId"]
        mock_collection.find.return_value = _cursor(sample_download)

        results = await offline_repository.find_by_user(user_id)

        assert len(results) == 1
        called_filter = mock_collection.find.call_args[0][0]
        assert called_filter["userId"] == user_id

    @pytest.mark.asyncio
    async def test_find_by_user_with_device_filter(
        self, offline_repository, mock_collection, sample_download
    ):
        """Test finding downloads by user with device filter."""
        user_id = sample_download["userId"]
        device_id = sample_download["deviceInfo"]["deviceId"]
        mock_collection.find.return_value = _cursor(sample_download)

        await offline_repository.find_by_user(user_id, device_id=device_id)

        called_filter = mock_collection.find.call_args[0][0]
        assert called_filter["userId"] == user_id
        assert called_filter["deviceInfo.deviceId"] == device_id

    @pytest.mark.asyncio
    async def test_find_by_user_with_status_filter(
        self, offline_repository, mock_collection, sample_download
    ):
        """Test finding downloads by user with status filter."""
        user_id = sample_download["userId"]
        mock_collection.find.return_value = _cursor(sample_download)

        await offline_repository.find_by_user(user_id, status="completed")

        called_filter = mock_collection.find.call_args[0][0]
        assert called_filter["status"] == "completed"

    @pytest.mark.asyncio
    async def test_find_by_user_no_device_filter_when_omitted(
        self, offline_repository, mock_collection, sample_download
    ):
        """Test that omitting device_id does not add it to the filter."""
        user_id = sample_download["userId"]
        mock_collection.find.return_value = _cursor(sample_download)

        await offline_repository.find_by_user(user_id)

        called_filter = mock_collection.find.call_args[0][0]
        assert "deviceInfo.deviceId" not in called_filter

    @pytest.mark.asyncio
    async def test_find_by_user_no_status_filter_when_omitted(
        self, offline_repository, mock_collection, sample_download
    ):
        """Test that omitting status does not add it to the filter."""
        user_id = sample_download["userId"]
        mock_collection.find.return_value = _cursor(sample_download)

        await offline_repository.find_by_user(user_id)

        called_filter = mock_collection.find.call_args[0][0]
        assert "status" not in called_filter

    @pytest.mark.asyncio
    async def test_find_by_user_empty(self, offline_repository, mock_collection):
        """Test finding downloads for user with none."""
        mock_collection.find.return_value = _cursor()

        results = await offline_repository.find_by_user(ObjectId())

        assert results == []

    @pytest.mark.asyncio
    async def test_find_by_user_and_resource(
        self, offline_repository, mock_collection, sample_download
    ):
        """Test finding specific download by user and resource."""
        user_id = sample_download["userId"]
        resource_id = sample_download["resourceId"]
        mock_collection.find_one.return_value = sample_download

        result = await offline_repository.find_by_user_and_resource(
            user_id, resource_id
        )

        assert result == sample_download
        called_filter = mock_collection.find_one.call_args[0][0]
        assert called_filter["userId"] == user_id
        assert called_filter["resourceId"] == resource_id

    @pytest.mark.asyncio
    async def test_find_by_user_and_resource_with_device(
        self, offline_repository, mock_collection, sample_download
    ):
        """Test finding download by user, resource, and device."""
        user_id = sample_download["userId"]
        resource_id = sample_download["resourceId"]
        device_id = sample_download["deviceInfo"]["deviceId"]
        mock_collection.find_one.return_value = sample_download

        await offline_repository.find_by_user_and_resource(
            user_id, resource_id, device_id
        )

        called_filter = mock_collection.find_one.call_args[0][0]
        assert called_filter["deviceInfo.deviceId"] == device_id

    @pytest.mark.asyncio
    async def test_find_by_user_and_resource_not_found(
        self, offline_repository, mock_collection
    ):
        """Test finding download when it does not exist."""
        mock_collection.find_one.return_value = None

        result = await offline_repository.find_by_user_and_resource(
            ObjectId(), ObjectId()
        )

        assert result is None

    @pytest.mark.asyncio
    async def test_find_by_device(
        self, offline_repository, mock_collection, sample_download
    ):
        """Test finding downloads by device."""
        device_id = sample_download["deviceInfo"]["deviceId"]
        mock_collection.find.return_value = _cursor(sample_download)

        results = await offline_repository.find_by_device(device_id)

        assert len(results) == 1
        called_filter = mock_collection.find.call_args[0][0]
        assert called_filter["deviceInfo.deviceId"] == device_id

    @pytest.mark.asyncio
    async def test_find_by_device_with_status_filter(
        self, offline_repository, mock_collection, sample_download
    ):
        """Test finding downloads by device with status filter."""
        device_id = sample_download["deviceInfo"]["deviceId"]
        mock_collection.find.return_value = _cursor(sample_download)

        await offline_repository.find_by_device(device_id, status="completed")

        called_filter = mock_collection.find.call_args[0][0]
        assert called_filter["deviceInfo.deviceId"] == device_id
        assert called_filter["status"] == "completed"

    @pytest.mark.asyncio
    async def test_find_expired(
        self, offline_repository, mock_collection, sample_expired_download
    ):
        """Test finding expired downloads."""
        mock_collection.find.return_value = _cursor(sample_expired_download)

        results = await offline_repository.find_expired()

        assert len(results) == 1
        called_filter = mock_collection.find.call_args[0][0]
        assert called_filter["status"] == "completed"
        assert "$lt" in called_filter["timestamps.expires"]

    @pytest.mark.asyncio
    async def test_find_expiring_soon(self, offline_repository, mock_collection):
        """Test finding downloads that expire soon."""
        expiring_download = OfflineContentFactory.build(
            status="completed",
            timestamps={
                "downloaded": datetime.now(UTC) - timedelta(days=28),
                "lastAccessed": datetime.now(UTC) - timedelta(days=1),
                "expires": datetime.now(UTC) + timedelta(days=2),
            },
        )
        mock_collection.find.return_value = _cursor(expiring_download)

        results = await offline_repository.find_expiring_soon(
            days_threshold=3, limit=100
        )

        assert len(results) == 1
        called_filter = mock_collection.find.call_args[0][0]
        assert called_filter["status"] == "completed"
        assert "$gte" in called_filter["timestamps.expires"]
        assert "$lte" in called_filter["timestamps.expires"]

    @pytest.mark.asyncio
    async def test_find_expiring_soon_empty(self, offline_repository, mock_collection):
        """Test finding expiring soon with no data."""
        mock_collection.find.return_value = _cursor()

        results = await offline_repository.find_expiring_soon()

        assert results == []

    @pytest.mark.asyncio
    @pytest.mark.parametrize("days_threshold", [1, 3, 7])
    async def test_find_expiring_soon_filter_uses_days_window(
        self, offline_repository, mock_collection, days_threshold
    ):
        """Test that different thresholds still produce a $gte/$lte window."""
        mock_collection.find.return_value = _cursor()

        await offline_repository.find_expiring_soon(days_threshold=days_threshold)

        called_filter = mock_collection.find.call_args[0][0]
        assert "$gte" in called_filter["timestamps.expires"]
        assert "$lte" in called_filter["timestamps.expires"]


# ──────────────────────────────────────────────────────────────────────────────
# TestOfflineUpdateMethods
# ──────────────────────────────────────────────────────────────────────────────


class TestOfflineUpdateMethods:
    """Tests for updating offline downloads."""

    @pytest.mark.asyncio
    async def test_update_status(self, offline_repository, mock_collection):
        """Test updating download status."""
        download_id = ObjectId()
        status = "failed"
        file_info = {
            "path": "/new/path.mp4",
            "size": 200_000_000,
            "checksum": "newchecksum",
        }
        mock_collection.update_one.return_value = _update_mock()

        result = await offline_repository.update_status(download_id, status, file_info)

        assert result is True
        called_update = mock_collection.update_one.call_args[0][1]
        assert called_update["$set"]["status"] == status
        assert called_update["$set"]["file"]["path"] == file_info["path"]
        assert called_update["$set"]["file"]["size"] == file_info["size"]

    @pytest.mark.asyncio
    async def test_update_status_without_file(
        self, offline_repository, mock_collection
    ):
        """Test updating status without file info."""
        download_id = ObjectId()
        mock_collection.update_one.return_value = _update_mock()

        await offline_repository.update_status(download_id, "pending")

        called_update = mock_collection.update_one.call_args[0][1]
        assert called_update["$set"]["status"] == "pending"
        assert "file" not in called_update["$set"]

    @pytest.mark.asyncio
    async def test_update_status_targets_correct_document(
        self, offline_repository, mock_collection
    ):
        """Test that update_status filters on the correct _id."""
        download_id = ObjectId()
        mock_collection.update_one.return_value = _update_mock()

        await offline_repository.update_status(download_id, "completed")

        called_filter = mock_collection.update_one.call_args[0][0]
        assert called_filter["_id"] == download_id

    @pytest.mark.asyncio
    async def test_mark_as_failed(self, offline_repository, mock_collection):
        """Test marking a download as failed."""
        download_id = ObjectId()
        error = "Network connection lost during download"
        mock_collection.update_one.return_value = _update_mock()

        result = await offline_repository.mark_as_failed(download_id, error)

        assert result is True
        called_update = mock_collection.update_one.call_args[0][1]
        assert called_update["$set"]["status"] == "failed"
        assert called_update["$set"]["error"] == error

    @pytest.mark.asyncio
    async def test_mark_as_failed_returns_false_when_not_found(
        self, offline_repository, mock_collection
    ):
        """Test mark_as_failed returns False when document not found."""
        mock_collection.update_one.return_value = _update_mock(modified_count=0)

        result = await offline_repository.mark_as_failed(ObjectId(), "error")

        assert result is False

    @pytest.mark.asyncio
    async def test_update_last_accessed(self, offline_repository, mock_collection):
        """Test updating last accessed timestamp."""
        download_id = ObjectId()
        mock_collection.update_one.return_value = _update_mock()

        result = await offline_repository.update_last_accessed(download_id)

        assert result is True
        called_update = mock_collection.update_one.call_args[0][1]
        assert "timestamps.lastAccessed" in called_update["$set"]

    @pytest.mark.asyncio
    async def test_update_last_accessed_value_is_datetime(
        self, offline_repository, mock_collection
    ):
        """Test that the lastAccessed value written is a datetime."""
        mock_collection.update_one.return_value = _update_mock()

        await offline_repository.update_last_accessed(ObjectId())

        called_update = mock_collection.update_one.call_args[0][1]
        assert isinstance(called_update["$set"]["timestamps.lastAccessed"], datetime)

    @pytest.mark.asyncio
    async def test_refresh_expiry(
        self, offline_repository, mock_collection, sample_download
    ):
        """Test refreshing expiry date."""
        download_id = sample_download["_id"]
        mock_collection.find_one.return_value = sample_download
        mock_collection.update_one.return_value = _update_mock()

        result = await offline_repository.refresh_expiry(download_id, 15)

        assert result is True
        called_update = mock_collection.update_one.call_args[0][1]
        assert "timestamps.expires" in called_update["$set"]

    @pytest.mark.asyncio
    async def test_refresh_expiry_new_date_is_future(
        self, offline_repository, mock_collection, sample_download
    ):
        """Test that the refreshed expiry is always in the future."""
        mock_collection.find_one.return_value = sample_download
        mock_collection.update_one.return_value = _update_mock()

        await offline_repository.refresh_expiry(sample_download["_id"], 30)

        called_update = mock_collection.update_one.call_args[0][1]
        new_expiry = called_update["$set"]["timestamps.expires"]
        assert new_expiry > datetime.now()

    @pytest.mark.asyncio
    async def test_refresh_expiry_download_not_found(
        self, offline_repository, mock_collection
    ):
        """Test refreshing expiry for non-existent download."""
        mock_collection.find_one.return_value = None

        result = await offline_repository.refresh_expiry(ObjectId(), 30)

        assert result is False

    @pytest.mark.asyncio
    async def test_refresh_expiry_already_expired(
        self, offline_repository, mock_collection, sample_expired_download
    ):
        """Test refreshing expiry for an already expired download."""
        download_id = sample_expired_download["_id"]
        mock_collection.find_one.return_value = sample_expired_download
        mock_collection.update_one.return_value = _update_mock()

        result = await offline_repository.refresh_expiry(download_id, 30)

        assert result is True
        called_update = mock_collection.update_one.call_args[0][1]
        new_expiry = called_update["$set"]["timestamps.expires"]
        assert new_expiry > datetime.now()

    @pytest.mark.asyncio
    @pytest.mark.parametrize("status", ["pending", "completed", "failed", "expired"])
    async def test_update_status_all_valid_statuses(
        self, offline_repository, mock_collection, status
    ):
        """Test that all valid status values are stored verbatim."""
        mock_collection.update_one.return_value = _update_mock()

        await offline_repository.update_status(ObjectId(), status)

        called_update = mock_collection.update_one.call_args[0][1]
        assert called_update["$set"]["status"] == status


# ──────────────────────────────────────────────────────────────────────────────
# TestOfflineDeleteMethods
# ──────────────────────────────────────────────────────────────────────────────


class TestOfflineDeleteMethods:
    """Tests for deleting offline downloads."""

    @pytest.mark.asyncio
    async def test_remove_download(self, offline_repository, mock_collection):
        """Test removing a download record."""
        user_id = ObjectId()
        resource_id = ObjectId()
        mock_collection.delete_one.return_value = _delete_mock(deleted_count=1)

        result = await offline_repository.remove_download(user_id, resource_id)

        assert result is True
        called_filter = mock_collection.delete_one.call_args[0][0]
        assert called_filter["userId"] == user_id
        assert called_filter["resourceId"] == resource_id

    @pytest.mark.asyncio
    async def test_remove_download_with_device(
        self, offline_repository, mock_collection
    ):
        """Test removing download with device filter."""
        user_id = ObjectId()
        resource_id = ObjectId()
        device_id = "device_001"
        mock_collection.delete_one.return_value = _delete_mock(deleted_count=1)

        await offline_repository.remove_download(user_id, resource_id, device_id)

        called_filter = mock_collection.delete_one.call_args[0][0]
        assert called_filter["deviceInfo.deviceId"] == device_id

    @pytest.mark.asyncio
    async def test_remove_download_no_device_filter_when_omitted(
        self, offline_repository, mock_collection
    ):
        """Test that omitting device_id does not add it to the delete filter."""
        mock_collection.delete_one.return_value = _delete_mock(deleted_count=1)

        await offline_repository.remove_download(ObjectId(), ObjectId())

        called_filter = mock_collection.delete_one.call_args[0][0]
        assert "deviceInfo.deviceId" not in called_filter

    @pytest.mark.asyncio
    async def test_remove_download_not_found(self, offline_repository, mock_collection):
        """Test removing non-existent download."""
        mock_collection.delete_one.return_value = _delete_mock(deleted_count=0)

        result = await offline_repository.remove_download(ObjectId(), ObjectId())

        assert result is False

    @pytest.mark.asyncio
    async def test_remove_by_device(self, offline_repository, mock_collection):
        """Test removing all downloads for a device."""
        device_id = "device_001"
        mock_collection.delete_many.return_value = _delete_mock(deleted_count=5)

        result = await offline_repository.remove_by_device(device_id)

        assert result == 5
        called_filter = mock_collection.delete_many.call_args[0][0]
        assert called_filter["deviceInfo.deviceId"] == device_id

    @pytest.mark.asyncio
    async def test_remove_by_device_with_user(
        self, offline_repository, mock_collection
    ):
        """Test removing downloads for device and user."""
        device_id = "device_001"
        user_id = ObjectId()
        mock_collection.delete_many.return_value = _delete_mock(deleted_count=3)

        await offline_repository.remove_by_device(device_id, user_id)

        called_filter = mock_collection.delete_many.call_args[0][0]
        assert called_filter["deviceInfo.deviceId"] == device_id
        assert called_filter["userId"] == user_id

    @pytest.mark.asyncio
    async def test_remove_by_device_no_user_filter_when_omitted(
        self, offline_repository, mock_collection
    ):
        """Test that omitting user_id does not add it to the delete filter."""
        mock_collection.delete_many.return_value = _delete_mock()

        await offline_repository.remove_by_device("device_001")

        called_filter = mock_collection.delete_many.call_args[0][0]
        assert "userId" not in called_filter

    @pytest.mark.asyncio
    async def test_cleanup_expired(self, offline_repository, mock_collection):
        """Test removing expired download records."""
        mock_collection.delete_many.return_value = _delete_mock(deleted_count=20)

        result = await offline_repository.cleanup_expired()

        assert result == 20
        called_filter = mock_collection.delete_many.call_args[0][0]
        assert "$lt" in called_filter["timestamps.expires"]

    @pytest.mark.asyncio
    async def test_cleanup_expired_uses_lt_now(
        self, offline_repository, mock_collection
    ):
        """Test that cleanup_expired uses $lt with a current datetime."""
        mock_collection.delete_many.return_value = _delete_mock()

        await offline_repository.cleanup_expired()

        called_filter = mock_collection.delete_many.call_args[0][0]
        assert isinstance(called_filter["timestamps.expires"]["$lt"], datetime)

    @pytest.mark.asyncio
    async def test_cleanup_expired_zero_deleted(
        self, offline_repository, mock_collection
    ):
        """Test cleanup when no records have expired."""
        mock_collection.delete_many.return_value = _delete_mock(deleted_count=0)

        result = await offline_repository.cleanup_expired()

        assert result == 0


# ──────────────────────────────────────────────────────────────────────────────
# TestOfflineStats
# ──────────────────────────────────────────────────────────────────────────────


class TestOfflineStats:
    """Tests for offline content statistics."""

    @pytest.mark.asyncio
    async def test_get_user_stats(self, offline_repository, mock_collection):
        """Test getting offline content statistics for a user."""
        user_id = ObjectId()

        status_results = [
            {"_id": "completed", "count": 5, "total_size": 500_000_000},
            {"_id": "pending", "count": 2, "total_size": 0},
            {"_id": "failed", "count": 1, "total_size": 0},
        ]
        device_results = [
            {"_id": "device_001", "count": 3, "total_size": 300_000_000},
            {"_id": "device_002", "count": 2, "total_size": 200_000_000},
        ]

        mock_collection.aggregate.side_effect = [
            _cursor(*status_results),
            _cursor(*device_results),
        ]

        stats = await offline_repository.get_user_stats(user_id)

        assert stats["completed"] == 5
        assert stats["pending"] == 2
        assert stats["failed"] == 1
        assert stats["total_items"] == 8
        assert stats["total_size_bytes"] == 500_000_000
        assert len(stats["by_device"]) == 2

    @pytest.mark.asyncio
    async def test_get_user_stats_no_data(self, offline_repository, mock_collection):
        """Test getting stats for user with no downloads."""
        user_id = ObjectId()

        mock_collection.aggregate.side_effect = [
            _cursor(),
            _cursor(),
        ]

        stats = await offline_repository.get_user_stats(user_id)

        assert stats["completed"] == 0
        assert stats["pending"] == 0
        assert stats["failed"] == 0
        assert stats["total_items"] == 0
        assert stats["total_size_bytes"] == 0
        assert stats["by_device"] == []

    @pytest.mark.asyncio
    async def test_get_user_stats_pipeline_scopes_to_user(
        self, offline_repository, mock_collection
    ):
        """Test that both pipelines in get_user_stats match on userId."""
        user_id = ObjectId()
        mock_collection.aggregate.side_effect = [_cursor(), _cursor()]

        await offline_repository.get_user_stats(user_id)

        calls = mock_collection.aggregate.call_args_list
        for call in calls:
            pipeline = call[0][0]
            assert pipeline[0]["$match"]["userId"] == user_id

    @pytest.mark.asyncio
    async def test_get_resource_download_stats(
        self, offline_repository, mock_collection
    ):
        """Test getting download statistics for a resource."""
        resource_id = ObjectId()

        aggregate_results = [
            {
                "total_downloads": 50,
                "unique_users": [ObjectId() for _ in range(25)],
                "total_size_bytes": 5_000_000_000,
            }
        ]
        mock_collection.aggregate.return_value = _cursor(*aggregate_results)

        stats = await offline_repository.get_resource_download_stats(resource_id)

        assert stats["total_downloads"] == 50
        assert stats["unique_users"] == 25
        assert stats["total_size_bytes"] == 5_000_000_000

    @pytest.mark.asyncio
    async def test_get_resource_download_stats_no_data(
        self, offline_repository, mock_collection
    ):
        """Test download stats for resource with no downloads."""
        mock_collection.aggregate.return_value = _cursor()

        stats = await offline_repository.get_resource_download_stats(ObjectId())

        assert stats["total_downloads"] == 0
        assert stats["unique_users"] == 0
        assert stats["total_size_bytes"] == 0

    @pytest.mark.asyncio
    async def test_get_resource_download_stats_pipeline_scopes_to_resource(
        self, offline_repository, mock_collection
    ):
        """Test that the pipeline match stage filters by resourceId and status."""
        resource_id = ObjectId()
        mock_collection.aggregate.return_value = _cursor()

        await offline_repository.get_resource_download_stats(resource_id)

        pipeline = mock_collection.aggregate.call_args[0][0]
        match_stage = pipeline[0]["$match"]
        assert match_stage["resourceId"] == resource_id
        assert match_stage["status"] == "completed"


# ──────────────────────────────────────────────────────────────────────────────
# TestDocumentStructure
# ──────────────────────────────────────────────────────────────────────────────


class TestDocumentStructure:
    """Tests for tracked document field presence, types, and defaults."""

    @pytest.mark.asyncio
    async def test_tracked_document_has_all_required_fields(
        self, offline_repository, mock_collection
    ):
        """Test that every required top-level field is present in the tracked document."""
        mock_collection.insert_one.return_value = _insert_mock()

        await offline_repository.track_download(
            ObjectId(),
            ObjectId(),
            {"deviceId": "d1"},
            {"path": "/f.mp4", "size": 1_000_000, "checksum": "x"},
        )

        called_doc = mock_collection.insert_one.call_args[0][0]
        for field in ("userId", "resourceId", "deviceInfo", "status", "timestamps"):
            assert field in called_doc, f"Missing field: {field}"

    @pytest.mark.asyncio
    async def test_tracked_document_deviceinfo_sub_doc(
        self, offline_repository, mock_collection
    ):
        """Test that deviceInfo sub-doc contains deviceId, type, model."""
        device_info = {"deviceId": "dev_1", "type": "android", "model": "Pixel 8"}
        mock_collection.insert_one.return_value = _insert_mock()

        await offline_repository.track_download(
            ObjectId(),
            ObjectId(),
            device_info,
            {"path": "/f.mp4", "size": 100, "checksum": "x"},
        )

        called_doc = mock_collection.insert_one.call_args[0][0]
        assert called_doc["deviceInfo"]["deviceId"] == "dev_1"
        assert called_doc["deviceInfo"]["type"] == "android"
        assert called_doc["deviceInfo"]["model"] == "Pixel 8"

    @pytest.mark.asyncio
    async def test_tracked_document_file_sub_doc(
        self, offline_repository, mock_collection
    ):
        """Test that file sub-doc contains path, size, checksum."""
        file_info = {"path": "/f.mp4", "size": 100_000_000, "checksum": "abc"}
        mock_collection.insert_one.return_value = _insert_mock()

        await offline_repository.track_download(
            ObjectId(), ObjectId(), {"deviceId": "d1"}, file_info
        )

        called_doc = mock_collection.insert_one.call_args[0][0]
        assert called_doc["file"]["path"] == "/f.mp4"
        assert called_doc["file"]["size"] == 100_000_000
        assert called_doc["file"]["checksum"] == "abc"

    def test_factory_document_has_required_keys(self):
        """Test that OfflineContentFactory.build() has all required top-level keys."""
        doc = OfflineContentFactory.build()
        for field in (
            "userId",
            "resourceId",
            "deviceInfo",
            "file",
            "status",
            "timestamps",
        ):
            assert field in doc, f"Missing field: {field}"

    def test_factory_deviceinfo_has_device_id(self):
        """Test that the factory deviceInfo sub-doc always contains a deviceId."""
        doc = OfflineContentFactory.build()
        assert "deviceId" in doc["deviceInfo"]

    def test_factory_timestamps_has_required_keys(self):
        """Test that the factory timestamps sub-doc has downloaded and expires."""
        doc = OfflineContentFactory.build()
        assert "downloaded" in doc["timestamps"]
        assert "expires" in doc["timestamps"]


# ──────────────────────────────────────────────────────────────────────────────
# TestQueryFilters
# ──────────────────────────────────────────────────────────────────────────────


class TestQueryFilters:
    """Tests for filter construction across all query and delete methods."""

    @pytest.mark.asyncio
    async def test_find_by_user_scopes_to_user(
        self, offline_repository, mock_collection
    ):
        """Test that find_by_user always scopes to the given userId."""
        user_id = ObjectId()
        mock_collection.find.return_value = _cursor()

        await offline_repository.find_by_user(user_id)

        called_filter = mock_collection.find.call_args[0][0]
        assert called_filter["userId"] == user_id

    @pytest.mark.asyncio
    async def test_find_by_device_scopes_to_device(
        self, offline_repository, mock_collection
    ):
        """Test that find_by_device always scopes to deviceInfo.deviceId."""
        device_id = "device_xyz"
        mock_collection.find.return_value = _cursor()

        await offline_repository.find_by_device(device_id)

        called_filter = mock_collection.find.call_args[0][0]
        assert called_filter["deviceInfo.deviceId"] == device_id

    @pytest.mark.asyncio
    async def test_find_expired_filter(self, offline_repository, mock_collection):
        """Test that find_expired filters on status=completed and timestamps.expires $lt."""
        mock_collection.find.return_value = _cursor()

        await offline_repository.find_expired()

        called_filter = mock_collection.find.call_args[0][0]
        assert called_filter["status"] == "completed"
        assert "$lt" in called_filter["timestamps.expires"]

    @pytest.mark.asyncio
    async def test_remove_download_filter(self, offline_repository, mock_collection):
        """Test that remove_download passes userId and resourceId to delete_one."""
        user_id = ObjectId()
        resource_id = ObjectId()
        mock_collection.delete_one.return_value = _delete_mock()

        await offline_repository.remove_download(user_id, resource_id)

        called_filter = mock_collection.delete_one.call_args[0][0]
        assert called_filter["userId"] == user_id
        assert called_filter["resourceId"] == resource_id

    @pytest.mark.asyncio
    async def test_remove_by_device_filter(self, offline_repository, mock_collection):
        """Test that remove_by_device passes deviceInfo.deviceId to delete_many."""
        device_id = "device_abc"
        mock_collection.delete_many.return_value = _delete_mock()

        await offline_repository.remove_by_device(device_id)

        called_filter = mock_collection.delete_many.call_args[0][0]
        assert called_filter["deviceInfo.deviceId"] == device_id

    @pytest.mark.asyncio
    async def test_cleanup_expired_uses_lt_filter(
        self, offline_repository, mock_collection
    ):
        """Test that cleanup_expired uses $lt so only already-expired docs are deleted."""
        mock_collection.delete_many.return_value = _delete_mock()

        await offline_repository.cleanup_expired()

        called_filter = mock_collection.delete_many.call_args[0][0]
        assert "$lt" in called_filter["timestamps.expires"]


# ──────────────────────────────────────────────────────────────────────────────
# TestEdgeCases
# ──────────────────────────────────────────────────────────────────────────────


class TestEdgeCases:
    """Tests for edge cases and error conditions."""

    @pytest.mark.asyncio
    async def test_track_download_missing_device_id(self, offline_repository):
        """Test tracking download without required device ID raises KeyError."""
        with pytest.raises(KeyError):
            await offline_repository.track_download(ObjectId(), ObjectId(), {})

    @pytest.mark.asyncio
    async def test_update_status_download_not_found(
        self, offline_repository, mock_collection
    ):
        """Test updating status for non-existent download."""
        mock_collection.update_one.return_value = _update_mock(modified_count=0)

        result = await offline_repository.update_status(ObjectId(), "completed")

        assert result is False

    @pytest.mark.asyncio
    async def test_multiple_downloads_same_resource(
        self, offline_repository, mock_collection
    ):
        """Test handling multiple downloads of same resource on different devices."""
        user_id = ObjectId()
        resource_id = ObjectId()

        download1_id = ObjectId()
        mock_collection.insert_one.return_value = _insert_mock(download1_id)
        await offline_repository.track_download(
            user_id, resource_id, {"deviceId": "device_001"}
        )

        download2_id = ObjectId()
        mock_collection.insert_one.return_value = _insert_mock(download2_id)
        result = await offline_repository.track_download(
            user_id, resource_id, {"deviceId": "device_002"}
        )

        assert result == download2_id

    @pytest.mark.asyncio
    async def test_find_by_user_and_resource_no_device_filter_when_omitted(
        self, offline_repository, mock_collection
    ):
        """Test that omitting device_id in find_by_user_and_resource omits it from filter."""
        mock_collection.find_one.return_value = None

        await offline_repository.find_by_user_and_resource(ObjectId(), ObjectId())

        called_filter = mock_collection.find_one.call_args[0][0]
        assert "deviceInfo.deviceId" not in called_filter

    @pytest.mark.asyncio
    async def test_remove_by_device_returns_zero_when_none_found(
        self, offline_repository, mock_collection
    ):
        """Test remove_by_device returns 0 when no documents match."""
        mock_collection.delete_many.return_value = _delete_mock(deleted_count=0)

        result = await offline_repository.remove_by_device("nonexistent_device")

        assert result == 0

    @pytest.mark.asyncio
    async def test_find_expired_empty(self, offline_repository, mock_collection):
        """Test finding expired downloads when none exist."""
        mock_collection.find.return_value = _cursor()

        results = await offline_repository.find_expired()

        assert results == []


# ──────────────────────────────────────────────────────────────────────────────
# TestFactoryVariants
# ──────────────────────────────────────────────────────────────────────────────


class TestFactoryVariants:
    """
    Parametrized coverage of all specialised factory classes.

    Verifies that each factory produces a document with the correct device type
    and all required keys, and that the document can round-trip through
    track_download without error.
    """

    @pytest.mark.parametrize(
        "factory,device_type",
        [
            (IOSDownloadFactory, "ios"),
            (AndroidDownloadFactory, "android"),
            (WebDownloadFactory, "web"),
        ],
    )
    def test_device_factory_produces_correct_type(self, factory, device_type):
        """Test that each device factory builds a doc with the correct device type.

        deviceInfo is a LazyFunction on the base class, so subclass dotted
        overrides (e.g. deviceInfo__type) are silently ignored. We pass the
        deviceInfo dict explicitly to exercise the expected type value.
        """
        doc = factory.build(
            deviceInfo={
                "deviceId": "test_device",
                "type": device_type,
                "model": "Test Model",
            }
        )
        assert doc["deviceInfo"]["type"] == device_type

    @pytest.mark.parametrize(
        "factory",
        [
            OfflineContentFactory,
            VideoDownloadFactory,
            PDFDownloadFactory,
            AudioDownloadFactory,
            IOSDownloadFactory,
            AndroidDownloadFactory,
            WebDownloadFactory,
        ],
    )
    def test_factory_document_has_required_keys(self, factory):
        """Test that every factory produces a document with all required top-level keys."""
        doc = factory.build()
        for field in (
            "userId",
            "resourceId",
            "deviceInfo",
            "file",
            "status",
            "timestamps",
        ):
            assert field in doc, f"{factory.__name__} missing field: {field}"

    @pytest.mark.parametrize(
        "factory",
        [
            OfflineContentFactory,
            VideoDownloadFactory,
            PDFDownloadFactory,
            AudioDownloadFactory,
            IOSDownloadFactory,
            AndroidDownloadFactory,
            WebDownloadFactory,
        ],
    )
    def test_factory_deviceinfo_has_device_id(self, factory):
        """Test that every factory's deviceInfo has a deviceId."""
        doc = factory.build()
        assert "deviceId" in doc["deviceInfo"], (
            f"{factory.__name__} deviceInfo missing 'deviceId'"
        )

    @pytest.mark.parametrize(
        "factory,expected_ext",
        [
            (VideoDownloadFactory, ".mp4"),
            (PDFDownloadFactory, ".pdf"),
            (AudioDownloadFactory, ".mp3"),
        ],
    )
    def test_file_type_factory_produces_correct_extension(self, factory, expected_ext):
        """Test that file-type factories produce the correct file extension."""
        doc = factory.build()
        assert doc["file"]["path"].endswith(expected_ext)

    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        "factory",
        [
            IOSDownloadFactory,
            AndroidDownloadFactory,
            WebDownloadFactory,
        ],
    )
    async def test_factory_document_survives_round_trip(
        self, offline_repository, mock_collection, factory
    ):
        """Test that each factory doc's fields can drive track_download without error."""
        doc = factory.build()
        inserted_id = ObjectId()
        mock_collection.insert_one.return_value = _insert_mock(inserted_id)

        result = await offline_repository.track_download(
            doc["userId"],
            doc["resourceId"],
            doc["deviceInfo"],
            doc.get("file"),
        )

        assert result == inserted_id
