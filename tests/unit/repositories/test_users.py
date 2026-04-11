"""
Unit tests for UserRepository.
Tests all user-specific operations including device management,
session handling, consent management, and soft delete functionality.
"""

import asyncio
from datetime import datetime
from unittest.mock import AsyncMock, Mock

import pytest
from app.repositories.errors import NotFoundError, ValidationError
from app.repositories.users import UserRepository
from bson import ObjectId


# ==============================================================================
# Fixtures
# ==============================================================================
@pytest.fixture
def mock_collection():
    """Create a mock collection with async-compatible methods."""
    coll = AsyncMock()

    # Properly async methods
    coll.find_one = AsyncMock(return_value=None)
    coll.insert_one = AsyncMock()
    coll.insert_one.return_value = Mock(inserted_id=ObjectId())
    coll.update_one = AsyncMock()
    coll.update_one.return_value = Mock(modified_count=0, upserted_id=None)
    coll.update_many = AsyncMock()
    coll.update_many.return_value = Mock(modified_count=0)
    coll.delete_one = AsyncMock()
    coll.delete_one.return_value = Mock(deleted_count=0)
    coll.count_documents = AsyncMock(return_value=0)

    # Cursor mock for find, aggregate, list_indexes
    # In PyMongo async driver:
    # - find() & list_indexes() are SYNC and return a cursor immediately
    # - aggregate() is ASYNC and returns a cursor
    # - cursor.sort(), .skip(), .limit() are SYNC
    # - cursor.to_list() is ASYNC
    mock_cursor = Mock()
    mock_cursor.to_list = AsyncMock(return_value=[])
    mock_cursor.sort = Mock(return_value=mock_cursor)
    mock_cursor.skip = Mock(return_value=mock_cursor)
    mock_cursor.limit = Mock(return_value=mock_cursor)

    coll.find = Mock(return_value=mock_cursor)
    coll.aggregate = AsyncMock(return_value=mock_cursor)
    coll.list_indexes = Mock(return_value=mock_cursor)

    return coll


@pytest.fixture
def mock_db(mock_collection):
    """Create a mock database that returns the mock collection."""
    db = AsyncMock()
    db.__getitem__.return_value = mock_collection
    return db


@pytest.fixture
def user_repository(mock_db):
    """Create a UserRepository instance for testing."""
    return UserRepository(mock_db, enable_audit=False)


@pytest.fixture
def sample_user():
    return {
        "_id": ObjectId(),
        "uuid": "test-uuid-123",
        "phoneNumber": "+1234567890",
        "email": "test@example.com",
        "name": "Test User",
        "role": "student",
        "status": "active",
        "loginStats": {"count": 5, "lastLogin": datetime.now()},
        "activeDevices": [],
        "recentSessions": [],
        "timestamps": {"created": datetime.now(), "updated": datetime.now()},
    }


@pytest.fixture
def sample_user_with_devices(sample_user):
    user = sample_user.copy()
    user["activeDevices"] = [
        {
            "deviceId": "device_001",
            "type": "ios",
            "lastActive": datetime(2024, 1, 1),
            "isActive": True,
        },
        {
            "deviceId": "device_002",
            "type": "android",
            "lastActive": datetime(2024, 1, 2),
            "isActive": True,
        },
    ]
    return user


@pytest.fixture
def freeze_time(monkeypatch):
    """Freeze datetime.now() to a fixed value."""
    fixed_time = datetime(2024, 1, 15, 12, 0, 0)
    import app.repositories.base as base_module
    import app.repositories.users as users_module

    original_datetime = users_module.datetime

    class FakeDatetime(original_datetime):
        @classmethod
        def now(cls, tz=None):
            return fixed_time

    monkeypatch.setattr(users_module, "datetime", FakeDatetime)
    monkeypatch.setattr(base_module, "datetime", FakeDatetime)
    return fixed_time


# ==============================================================================
# Test Classes
# ==============================================================================
class TestUserFindMethods:
    """Tests for user-specific find methods."""

    @pytest.mark.asyncio
    async def test_find_by_phone_success(
        self, user_repository, mock_collection, sample_user
    ):
        mock_collection.find_one.return_value = sample_user
        result = await user_repository.find_by_phone("+1234567890")
        assert result == sample_user
        mock_collection.find_one.assert_called_once_with({"phoneNumber": "+1234567890"})

    @pytest.mark.asyncio
    async def test_find_by_phone_not_found(self, user_repository, mock_collection):
        mock_collection.find_one.return_value = None
        result = await user_repository.find_by_phone("+9999999999")
        assert result is None

    @pytest.mark.asyncio
    async def test_find_by_email_success(
        self, user_repository, mock_collection, sample_user
    ):
        mock_collection.find_one.return_value = sample_user
        result = await user_repository.find_by_email("test@example.com")
        assert result == sample_user

    @pytest.mark.asyncio
    async def test_find_by_uuid_success(
        self, user_repository, mock_collection, sample_user
    ):
        mock_collection.find_one.return_value = sample_user
        result = await user_repository.find_by_uuid(sample_user["uuid"])
        assert result == sample_user

    @pytest.mark.asyncio
    async def test_find_by_role(self, user_repository, mock_collection, sample_user):
        mock_collection.find.return_value.to_list.return_value = [sample_user]
        results = await user_repository.find_by_role("student")
        assert len(results) == 1
        assert results[0] == sample_user
        mock_collection.find.assert_called_once_with({"role": "student"}, None)

    @pytest.mark.asyncio
    async def test_find_by_status(self, user_repository, mock_collection, sample_user):
        mock_collection.find.return_value.to_list.return_value = [sample_user]
        results = await user_repository.find_by_status("active")
        assert len(results) == 1

    @pytest.mark.asyncio
    async def test_find_active_since(
        self, user_repository, mock_collection, sample_user
    ):
        since = datetime(2024, 1, 1)
        mock_collection.find.return_value.to_list.return_value = [sample_user]
        results = await user_repository.find_active_since(since)
        assert len(results) == 1
        mock_collection.find.assert_called_once_with(
            {"timestamps.updated": {"$gte": since}}, None
        )

    @pytest.mark.asyncio
    async def test_find_pending_verification(
        self, user_repository, mock_collection, sample_user
    ):
        mock_collection.find.return_value.to_list.return_value = [sample_user]
        results = await user_repository.find_pending_verification()
        assert len(results) == 1
        mock_collection.find.assert_called_once_with(
            {"status": "pending_verification"}, None
        )


class TestUserUpdateMethods:
    """Tests for user-specific update methods."""

    @pytest.mark.asyncio
    async def test_update_profile_success(self, user_repository, mock_collection):
        user_id = ObjectId()
        mock_collection.update_one.return_value = Mock(
            modified_count=1, upserted_id=None
        )
        result = await user_repository.update_profile(
            user_id, {"firstName": "John", "lastName": "Doe"}
        )
        assert result is True

    @pytest.mark.asyncio
    async def test_update_profile_no_match(self, user_repository, mock_collection):
        user_id = ObjectId()
        mock_collection.update_one.return_value = Mock(
            modified_count=0, upserted_id=None
        )
        result = await user_repository.update_profile(user_id, {"firstName": "John"})
        assert result is False

    @pytest.mark.asyncio
    async def test_update_status_success(self, user_repository, mock_collection):
        user_id = ObjectId()
        mock_collection.update_one.return_value = Mock(
            modified_count=1, upserted_id=None
        )
        result = await user_repository.update_status(user_id, "suspended", "Violation")
        assert result is True
        called_update = mock_collection.update_one.call_args[0][1]
        assert called_update["$set"]["status"] == "suspended"
        assert called_update["$set"]["statusReason"] == "Violation"

    @pytest.mark.asyncio
    async def test_update_last_login(self, user_repository, mock_collection):
        user_id = ObjectId()
        mock_collection.update_one.return_value = Mock(
            modified_count=1, upserted_id=None
        )
        await user_repository.update_last_login(user_id, "192.168.1.1", "device_001")
        assert (
            mock_collection.update_one.call_count == 2
        )  # One for stats, one for device
        called_update = mock_collection.update_one.call_args_list[0][0][1]
        print("called:", called_update)
        assert "loginStats.lastLogin" in called_update["$set"]
        assert "loginStats.lastIp" in called_update["$set"]
        assert called_update["$inc"]["loginStats.count"] == 1

    @pytest.mark.asyncio
    async def test_update_last_login_without_device(
        self, user_repository, mock_collection
    ):
        user_id = ObjectId()
        mock_collection.update_one.return_value = Mock(
            modified_count=1, upserted_id=None
        )
        await user_repository.update_last_login(user_id, "192.168.1.1")

        # FIX: The login stats update should still execute even without a device_id
        mock_collection.update_one.assert_called_once()
        called_update = mock_collection.update_one.call_args[0][1]
        assert "loginStats.lastLogin" in called_update["$set"]
        assert "loginStats.lastIp" in called_update["$set"]


class TestDeviceManagement:
    """Tests for device registration and removal."""

    @pytest.mark.asyncio
    async def test_register_new_device_success(
        self, user_repository, mock_collection, sample_user
    ):
        mock_collection.find_one.return_value = sample_user
        mock_collection.update_one.return_value = Mock(
            modified_count=1, upserted_id=None
        )
        result = await user_repository.register_device(
            sample_user["_id"], {"deviceId": "new_device_001", "type": "ios"}
        )
        assert result is True
        called_update = mock_collection.update_one.call_args[0][1]
        assert "$set" in called_update
        assert len(called_update["$set"]["activeDevices"]) == 1

    @pytest.mark.asyncio
    async def test_register_existing_device(
        self, user_repository, mock_collection, sample_user_with_devices
    ):
        mock_collection.find_one.return_value = sample_user_with_devices
        mock_collection.update_one.return_value = Mock(
            modified_count=1, upserted_id=None
        )
        result = await user_repository.register_device(
            sample_user_with_devices["_id"],
            {"deviceId": "device_001", "type": "ios", "model": "iPhone 15 Pro"},
        )
        assert result is True
        # Should update by index, not replace whole list
        called_update = mock_collection.update_one.call_args[0][1]
        assert "$set" in called_update
        assert "activeDevices.0" in called_update["$set"]

    @pytest.mark.asyncio
    async def test_register_device_user_not_found(
        self, user_repository, mock_collection
    ):
        user_id = ObjectId()
        mock_collection.find_one.return_value = None
        with pytest.raises(NotFoundError) as exc_info:
            await user_repository.register_device(user_id, {"deviceId": "device_001"})
        assert str(user_id) in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_register_device_exceeds_limit(
        self, user_repository, mock_collection
    ):
        user_id = ObjectId()
        user = {
            "_id": user_id,
            "activeDevices": [
                {
                    "deviceId": f"device_{i}",
                    "lastActive": datetime(2024, 1, i + 1),
                    "isActive": True,
                }
                for i in range(5)
            ],
        }
        mock_collection.find_one.return_value = user
        mock_collection.update_one.return_value = Mock(
            modified_count=1, upserted_id=None
        )

        result = await user_repository.register_device(
            user_id, {"deviceId": "new_device", "type": "android"}
        )
        assert result is True

        called_update = mock_collection.update_one.call_args[0][1]
        new_devices = called_update["$set"]["activeDevices"]
        assert len(new_devices) == 5  # Limit enforced
        assert "new_device" in [d["deviceId"] for d in new_devices]
        assert "device_0" not in [d["deviceId"] for d in new_devices]  # Oldest evicted

    @pytest.mark.asyncio
    async def test_remove_device_success(self, user_repository, mock_collection):
        user_id = ObjectId()
        mock_collection.update_one.return_value = Mock(
            modified_count=1, upserted_id=None
        )
        result = await user_repository.remove_device(user_id, "device_001")
        assert result is True
        mock_collection.update_one.assert_called_once_with(
            {"_id": user_id},
            {"$pull": {"activeDevices": {"deviceId": "device_001"}}},
            upsert=False,
        )

    @pytest.mark.asyncio
    async def test_remove_device_not_found(self, user_repository, mock_collection):
        user_id = ObjectId()
        mock_collection.update_one.return_value = Mock(
            modified_count=0, upserted_id=None
        )
        result = await user_repository.remove_device(user_id, "nonexistent")
        assert result is False


class TestSessionManagement:
    """Tests for session handling."""

    @pytest.mark.asyncio
    async def test_add_session_success(self, user_repository, mock_collection):
        user_id = ObjectId()
        mock_collection.update_one.return_value = Mock(
            modified_count=1, upserted_id=None
        )
        result = await user_repository.add_session(
            user_id, {"token": "tok_123", "ipAddress": "192.168.1.1"}
        )
        assert result is True
        called_update = mock_collection.update_one.call_args[0][1]
        assert "$push" in called_update
        assert "$each" in called_update["$push"]["recentSessions"]
        assert "$slice" in called_update["$push"]["recentSessions"]

    @pytest.mark.asyncio
    async def test_add_session_with_device(self, user_repository, mock_collection):
        user_id = ObjectId()
        mock_collection.update_one.return_value = Mock(
            modified_count=1, upserted_id=None
        )
        result = await user_repository.add_session(
            user_id, {"token": "tok_123"}, device_id="device_001"
        )
        assert result is True
        session = mock_collection.update_one.call_args[0][1]["$push"]["recentSessions"][
            "$each"
        ][0]
        assert session["deviceId"] == "device_001"

    @pytest.mark.asyncio
    async def test_update_session_activity(self, user_repository, mock_collection):
        user_id = ObjectId()
        session_token = "tok_123"
        mock_collection.update_one.return_value = Mock(
            modified_count=1, upserted_id=None
        )
        result = await user_repository.update_session_activity(user_id, session_token)
        assert result is True
        called_filter = mock_collection.update_one.call_args[0][0]
        assert called_filter == {"_id": user_id, "recentSessions.token": session_token}

    @pytest.mark.asyncio
    async def test_remove_expired_sessions(
        self, user_repository, mock_collection, freeze_time
    ):
        user_id = ObjectId()
        mock_collection.update_one.return_value = Mock(
            modified_count=1, upserted_id=None
        )
        result = await user_repository.remove_expired_sessions(user_id)
        assert result == 1


class TestConsentManagement:
    """Tests for user consent management."""

    @pytest.mark.asyncio
    async def test_update_consents_both(self, user_repository, mock_collection):
        user_id = ObjectId()
        mock_collection.update_one.return_value = Mock(
            modified_count=1, upserted_id=None
        )
        result = await user_repository.update_consents(
            user_id, marketing=True, data_processing=False
        )
        assert result is True
        consents = mock_collection.update_one.call_args[0][1]["$set"]["consents"]
        assert consents["marketing"] is True
        assert consents["dataProcessing"] is False

    @pytest.mark.asyncio
    async def test_update_consents_marketing_only(
        self, user_repository, mock_collection
    ):
        user_id = ObjectId()
        mock_collection.update_one.return_value = Mock(
            modified_count=1, upserted_id=None
        )
        result = await user_repository.update_consents(user_id, marketing=True)
        assert result is True
        consents = mock_collection.update_one.call_args[0][1]["$set"]["consents"]
        assert consents["marketing"] is True
        assert "dataProcessing" not in consents

    @pytest.mark.asyncio
    async def test_update_consents_no_changes(self, user_repository, mock_collection):
        user_id = ObjectId()
        result = await user_repository.update_consents(user_id)
        assert result is False
        mock_collection.update_one.assert_not_called()


class TestUserStats:
    """Tests for user statistics."""

    @pytest.mark.asyncio
    async def test_get_user_stats_success(
        self, user_repository, mock_collection, sample_user
    ):
        mock_collection.find_one.return_value = sample_user
        stats = await user_repository.get_user_stats(sample_user["_id"])
        assert stats["loginCount"] == 5
        assert "lastLogin" in stats
        assert "activeDevices" in stats
        assert "accountAge" in stats
        assert stats["status"] == sample_user["status"]

    @pytest.mark.asyncio
    async def test_get_user_stats_user_not_found(
        self, user_repository, mock_collection
    ):
        user_id = ObjectId()
        mock_collection.find_one.return_value = None
        with pytest.raises(NotFoundError) as exc_info:
            await user_repository.get_user_stats(user_id)
        assert str(user_id) in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_get_users_by_activity(self, user_repository, mock_collection):
        expected = [{"_id": ObjectId(), "phoneNumber": "+1234567890", "loginCount": 10}]
        mock_collection.aggregate.return_value.to_list.return_value = expected
        results = await user_repository.get_users_by_activity(days=30, limit=10)
        assert results == expected
        mock_collection.aggregate.assert_called_once()


class TestSoftDelete:
    """Tests for soft delete functionality."""

    @pytest.mark.asyncio
    async def test_soft_delete_success(
        self, user_repository, mock_collection, freeze_time
    ):
        user_id = ObjectId()
        mock_collection.update_one.return_value = Mock(
            modified_count=1, upserted_id=None
        )
        result = await user_repository.soft_delete(user_id)
        assert result is True
        called_update = mock_collection.update_one.call_args[0][1]
        assert called_update["$set"]["status"] == "inactive"
        assert "timestamps.deleted" in called_update["$set"]

    @pytest.mark.asyncio
    async def test_restore_user(self, user_repository, mock_collection):
        user_id = ObjectId()
        mock_collection.update_one.return_value = Mock(
            modified_count=1, upserted_id=None
        )
        result = await user_repository.restore(user_id)
        assert result is True
        called_update = mock_collection.update_one.call_args[0][1]
        assert called_update["$set"]["status"] == "active"
        assert called_update["$set"]["timestamps.deleted"] is None

    @pytest.mark.asyncio
    async def test_find_deleted_users(
        self, user_repository, mock_collection, sample_user
    ):
        mock_collection.find.return_value.to_list.return_value = [sample_user]
        results = await user_repository.find_deleted_users()
        assert len(results) == 1
        mock_collection.find.assert_called_once_with(
            {"timestamps.deleted": {"$ne": None}}, None
        )


class TestBatchOperations:
    """Tests for batch operations."""

    @pytest.mark.asyncio
    async def test_bulk_status_update(self, user_repository, mock_collection):
        user_ids = [ObjectId(), ObjectId(), ObjectId()]
        mock_collection.update_many.return_value = Mock(modified_count=3)
        result = await user_repository.bulk_status_update(
            user_ids, "suspended", "Policy violation"
        )
        assert result == 3
        called_filter = mock_collection.update_many.call_args[0][0]
        called_update = mock_collection.update_many.call_args[0][1]
        assert called_filter == {"_id": {"$in": user_ids}}
        assert called_update["$set"]["status"] == "suspended"

    @pytest.mark.asyncio
    async def test_find_inactive_users(self, user_repository, mock_collection):
        mock_collection.find.return_value.to_list.return_value = []
        results = await user_repository.find_inactive_users(90, limit=100)
        assert results == []
        called_filter = mock_collection.find.call_args[0][0]
        assert called_filter["status"] == "active"
        assert "timestamps.updated" in called_filter


class TestEdgeCases:
    """Tests for edge cases and validation."""

    @pytest.mark.asyncio
    async def test_register_device_with_invalid_user_id(self, user_repository):
        with pytest.raises(ValidationError):
            await user_repository.register_device("invalid-id", {})

    @pytest.mark.asyncio
    async def test_update_last_login_with_invalid_user(self, user_repository):
        with pytest.raises(ValidationError):
            await user_repository.update_last_login("invalid", "192.168.1.1")

    @pytest.mark.asyncio
    async def test_bulk_update_empty_list(self, user_repository, mock_collection):
        mock_collection.update_many.return_value = Mock(modified_count=0)
        result = await user_repository.bulk_status_update([], "active")
        assert result == 0

    @pytest.mark.asyncio
    async def test_find_pending_verification_empty(
        self, user_repository, mock_collection
    ):
        mock_collection.find.return_value.to_list.return_value = []
        results = await user_repository.find_pending_verification()
        assert results == []


class TestConcurrency:
    """Tests for concurrent operations."""

    @pytest.mark.asyncio
    async def test_concurrent_device_registration(
        self, user_repository, mock_collection, sample_user
    ):
        mock_collection.find_one.return_value = sample_user
        mock_collection.update_one.return_value = Mock(
            modified_count=1, upserted_id=None
        )

        async def register():
            return await user_repository.register_device(
                sample_user["_id"], {"deviceId": "device_001"}
            )

        results = await asyncio.gather(register(), register(), register())
        assert all(results)

    @pytest.mark.asyncio
    async def test_concurrent_status_updates(self, user_repository, mock_collection):
        user_id = ObjectId()
        mock_collection.update_one.return_value = Mock(
            modified_count=1, upserted_id=None
        )

        async def update_status():
            return await user_repository.update_status(user_id, "suspended")

        results = await asyncio.gather(
            update_status(), update_status(), update_status()
        )
        assert all(results) or not any(results)
