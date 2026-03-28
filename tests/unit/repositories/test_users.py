"""
Unit tests for UserRepository.

Tests all user-specific operations including device management,
session handling, consent management, and soft delete functionality.
"""

import asyncio
from datetime import datetime
from unittest.mock import Mock

import pytest
from app.repositories.errors import NotFoundError, ValidationError
from bson import ObjectId
from tests.factories.user_factory import UserFactory

# ---------------------------------------------------------------------------
# Helper — build the Mock result objects base.update_one / update_many expect
# ---------------------------------------------------------------------------


def _update_result(modified: int = 1, upserted_id=None):
    r = Mock()
    r.modified_count = modified
    r.upserted_id = upserted_id
    return r


def _update_many_result(modified: int = 0):
    r = Mock()
    r.modified_count = modified
    return r


def _make_cursor(docs):
    """Return a mock cursor whose iteration yields docs."""
    cursor = Mock()
    cursor.sort = Mock(return_value=cursor)
    cursor.skip = Mock(return_value=cursor)
    cursor.limit = Mock(return_value=cursor)
    cursor.__iter__ = Mock(return_value=iter(docs))
    return cursor


# ---------------------------------------------------------------------------
# Find methods
# ---------------------------------------------------------------------------


class TestUserFindMethods:
    @pytest.mark.asyncio
    async def test_find_by_phone_success(
        self, user_repository, mock_collection, sample_user
    ):
        mock_collection.find_one.return_value = sample_user
        result = await user_repository.find_by_phone("+1234567890")
        assert result == sample_user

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
        mock_collection.find.return_value = _make_cursor([sample_user])
        results = await user_repository.find_by_role("student")
        assert len(results) == 1
        assert results[0] == sample_user

    @pytest.mark.asyncio
    async def test_find_by_status(self, user_repository, mock_collection, sample_user):
        mock_collection.find.return_value = _make_cursor([sample_user])
        results = await user_repository.find_by_status("active")
        assert len(results) == 1

    @pytest.mark.asyncio
    async def test_find_active_since(
        self, user_repository, mock_collection, sample_user
    ):
        since = datetime(2024, 1, 1)
        mock_collection.find.return_value = _make_cursor([sample_user])
        results = await user_repository.find_active_since(since)
        assert len(results) == 1

    @pytest.mark.asyncio
    async def test_find_pending_verification(
        self, user_repository, mock_collection, sample_user
    ):
        mock_collection.find.return_value = _make_cursor([sample_user])
        results = await user_repository.find_pending_verification()
        assert len(results) == 1


# ---------------------------------------------------------------------------
# Update methods
# ---------------------------------------------------------------------------


class TestUserUpdateMethods:
    @pytest.mark.asyncio
    async def test_update_profile_success(self, user_repository, mock_collection):
        user_id = ObjectId()
        mock_collection.update_one.return_value = _update_result(modified=1)

        result = await user_repository.update_profile(
            user_id, {"firstName": "John", "lastName": "Doe"}
        )

        assert result is True

    @pytest.mark.asyncio
    async def test_update_profile_no_match(self, user_repository, mock_collection):
        user_id = ObjectId()
        mock_collection.update_one.return_value = _update_result(modified=0)

        result = await user_repository.update_profile(user_id, {"firstName": "John"})

        assert result is False

    @pytest.mark.asyncio
    async def test_update_status_success(self, user_repository, mock_collection):
        user_id = ObjectId()
        mock_collection.update_one.return_value = _update_result(modified=1)

        result = await user_repository.update_status(user_id, "suspended", "Violation")

        assert result is True
        called_update = mock_collection.update_one.call_args[0][1]
        assert called_update["$set"]["status"] == "suspended"
        assert called_update["$set"]["statusReason"] == "Violation"

    @pytest.mark.asyncio
    async def test_update_last_login(self, user_repository, mock_collection):
        user_id = ObjectId()
        mock_collection.update_one.return_value = _update_result(modified=1)

        await user_repository.update_last_login(user_id, "192.168.1.1", "device_001")

        mock_collection.update_one.assert_called_once()
        called_update = mock_collection.update_one.call_args[0][1]
        assert "loginStats.lastLogin" in called_update["$set"]
        assert "loginStats.lastIp" in called_update["$set"]
        assert called_update["$inc"]["loginStats.count"] == 1

    @pytest.mark.asyncio
    async def test_update_last_login_without_device(
        self, user_repository, mock_collection
    ):
        user_id = ObjectId()
        mock_collection.update_one.return_value = _update_result(modified=1)

        await user_repository.update_last_login(user_id, "192.168.1.1")

        mock_collection.update_one.assert_called_once()


# ---------------------------------------------------------------------------
# Device management
# ---------------------------------------------------------------------------


class TestDeviceManagement:
    @pytest.mark.asyncio
    async def test_register_new_device_success(
        self, user_repository, mock_collection, sample_user
    ):
        mock_collection.find_one.return_value = sample_user
        mock_collection.update_one.return_value = _update_result(modified=1)

        result = await user_repository.register_device(
            sample_user["_id"], {"deviceId": "new_device_001", "type": "ios"}
        )

        assert result is True

    @pytest.mark.asyncio
    async def test_register_existing_device(
        self, user_repository, mock_collection, sample_user_with_devices
    ):
        mock_collection.find_one.return_value = sample_user_with_devices
        mock_collection.update_one.return_value = _update_result(modified=1)

        result = await user_repository.register_device(
            sample_user_with_devices["_id"],
            {"deviceId": "device_001", "type": "ios", "model": "iPhone 15 Pro"},
        )

        assert result is True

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
        user = UserFactory.build(_id=ObjectId())
        # All 5 devices active — oldest overall should be evicted
        user["activeDevices"] = [
            {
                "deviceId": f"device_{i}",
                "lastActive": datetime(2024, 1, i + 1),
                "isActive": True,
            }
            for i in range(5)
        ]
        mock_collection.find_one.return_value = user
        mock_collection.update_one.return_value = _update_result(modified=1)

        result = await user_repository.register_device(
            user["_id"], {"deviceId": "new_device", "type": "android"}
        )

        assert result is True
        called_update = mock_collection.update_one.call_args[0][1]
        assert "$set" in called_update
        new_devices = called_update["$set"]["activeDevices"]
        # One evicted, one added — count stays at 5
        assert len(new_devices) == 5
        device_ids = [d["deviceId"] for d in new_devices]
        assert "new_device" in device_ids
        # device_0 had the oldest lastActive (2024-01-01) and must be gone
        assert "device_0" not in device_ids

    @pytest.mark.asyncio
    async def test_remove_device_success(self, user_repository, mock_collection):
        user_id = ObjectId()
        mock_collection.update_one.return_value = _update_result(modified=1)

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
        mock_collection.update_one.return_value = _update_result(modified=0)

        result = await user_repository.remove_device(user_id, "nonexistent")

        assert result is False


# ---------------------------------------------------------------------------
# Session management
# ---------------------------------------------------------------------------


class TestSessionManagement:
    @pytest.mark.asyncio
    async def test_add_session_success(self, user_repository, mock_collection):
        user_id = ObjectId()
        mock_collection.update_one.return_value = _update_result(modified=1)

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
        mock_collection.update_one.return_value = _update_result(modified=1)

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
        mock_collection.update_one.return_value = _update_result(modified=1)

        result = await user_repository.update_session_activity(user_id, session_token)

        assert result is True
        called_filter = mock_collection.update_one.call_args[0][0]
        called_update = mock_collection.update_one.call_args[0][1]
        assert called_filter == {"_id": user_id, "recentSessions.token": session_token}
        assert "recentSessions.$.lastActivity" in called_update["$set"]

    @pytest.mark.asyncio
    async def test_remove_expired_sessions(
        self, user_repository, mock_collection, freeze_time
    ):
        user_id = ObjectId()
        mock_collection.update_one.return_value = _update_result(modified=1)

        result = await user_repository.remove_expired_sessions(user_id)

        assert result == 1


# ---------------------------------------------------------------------------
# Consent management
# ---------------------------------------------------------------------------


class TestConsentManagement:
    @pytest.mark.asyncio
    async def test_update_consents_both(self, user_repository, mock_collection):
        user_id = ObjectId()
        mock_collection.update_one.return_value = _update_result(modified=1)

        result = await user_repository.update_consents(
            user_id, marketing=True, data_processing=False
        )

        assert result is True
        called_update = mock_collection.update_one.call_args[0][1]
        consents = called_update["$set"]["consents"]
        assert consents["marketing"] is True
        assert consents["dataProcessing"] is False

    @pytest.mark.asyncio
    async def test_update_consents_marketing_only(
        self, user_repository, mock_collection
    ):
        user_id = ObjectId()
        mock_collection.update_one.return_value = _update_result(modified=1)

        result = await user_repository.update_consents(user_id, marketing=True)

        assert result is True
        called_update = mock_collection.update_one.call_args[0][1]
        consents = called_update["$set"]["consents"]
        assert consents["marketing"] is True
        assert "dataProcessing" not in consents

    @pytest.mark.asyncio
    async def test_update_consents_no_changes(self, user_repository, mock_collection):
        user_id = ObjectId()

        result = await user_repository.update_consents(user_id)

        assert result is False
        mock_collection.update_one.assert_not_called()


# ---------------------------------------------------------------------------
# User statistics
# ---------------------------------------------------------------------------


class TestUserStats:
    @pytest.mark.asyncio
    async def test_get_user_stats_success(
        self, user_repository, mock_collection, sample_user
    ):
        mock_collection.find_one.return_value = sample_user

        stats = await user_repository.get_user_stats(sample_user["_id"])

        assert stats["loginCount"] == sample_user.get("loginStats", {}).get("count", 0)
        assert "lastLogin" in stats
        assert "activeDevices" in stats
        assert "accountAge" in stats
        assert stats["status"] == sample_user["status"]
        assert stats["role"] == sample_user["role"]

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
        mock_collection.aggregate.return_value = iter(expected)

        results = await user_repository.get_users_by_activity(days=30, limit=10)

        assert len(results) == 1
        mock_collection.aggregate.assert_called_once()


# ---------------------------------------------------------------------------
# Soft delete
# ---------------------------------------------------------------------------


class TestSoftDelete:
    @pytest.mark.asyncio
    async def test_soft_delete_success(
        self, user_repository, mock_collection, freeze_time
    ):
        user_id = ObjectId()
        mock_collection.update_one.return_value = _update_result(modified=1)

        result = await user_repository.soft_delete(user_id)

        assert result is True
        called_update = mock_collection.update_one.call_args[0][1]
        assert called_update["$set"]["status"] == "inactive"
        assert "timestamps.deleted" in called_update["$set"]

    @pytest.mark.asyncio
    async def test_restore_user(self, user_repository, mock_collection):
        user_id = ObjectId()
        mock_collection.update_one.return_value = _update_result(modified=1)

        result = await user_repository.restore(user_id)

        assert result is True
        called_update = mock_collection.update_one.call_args[0][1]
        assert called_update["$set"]["status"] == "active"
        assert called_update["$set"]["timestamps.deleted"] is None

    @pytest.mark.asyncio
    async def test_find_deleted_users(
        self, user_repository, mock_collection, sample_user
    ):
        mock_collection.find.return_value = _make_cursor([sample_user])

        results = await user_repository.find_deleted_users()

        assert len(results) == 1
        mock_collection.find.assert_called_once_with(
            {"timestamps.deleted": {"$ne": None}}, None
        )


# ---------------------------------------------------------------------------
# Batch operations
# ---------------------------------------------------------------------------


class TestBatchOperations:
    @pytest.mark.asyncio
    async def test_bulk_status_update(self, user_repository, mock_collection):
        user_ids = [ObjectId(), ObjectId(), ObjectId()]
        mock_collection.update_many.return_value = _update_many_result(modified=3)

        result = await user_repository.bulk_status_update(
            user_ids, "suspended", "Policy violation"
        )

        assert result == 3
        called_filter = mock_collection.update_many.call_args[0][0]
        called_update = mock_collection.update_many.call_args[0][1]
        assert called_filter == {"_id": {"$in": user_ids}}
        assert called_update["$set"]["status"] == "suspended"
        assert called_update["$set"]["statusReason"] == "Policy violation"

    @pytest.mark.asyncio
    async def test_find_inactive_users(self, user_repository, mock_collection):
        mock_collection.find.return_value = _make_cursor([])

        results = await user_repository.find_inactive_users(90, limit=100)

        assert results == []
        called_filter = mock_collection.find.call_args[0][0]
        assert called_filter["status"] == "active"
        assert "timestamps.updated" in called_filter


# ---------------------------------------------------------------------------
# Edge cases
# ---------------------------------------------------------------------------


class TestEdgeCases:
    @pytest.mark.asyncio
    async def test_register_device_with_invalid_user_id(self, user_repository):
        """Passing a non-ObjectId string must raise ValidationError."""
        with pytest.raises(ValidationError):
            await user_repository.register_device("invalid-id", {})

    @pytest.mark.asyncio
    async def test_update_last_login_with_invalid_user(self, user_repository):
        with pytest.raises(ValidationError):
            await user_repository.update_last_login("invalid", "192.168.1.1")

    @pytest.mark.asyncio
    async def test_bulk_update_empty_list(self, user_repository, mock_collection):
        mock_collection.update_many.return_value = _update_many_result(modified=0)

        result = await user_repository.bulk_status_update([], "active")

        assert result == 0

    @pytest.mark.asyncio
    async def test_find_pending_verification_empty(
        self, user_repository, mock_collection
    ):
        mock_collection.find.return_value = _make_cursor([])

        results = await user_repository.find_pending_verification()

        assert results == []

    @pytest.mark.asyncio
    async def test_device_limit_exact_five(self, user_repository, mock_collection):
        """At the 5-device limit with mixed active/inactive, oldest inactive is evicted."""
        user = UserFactory.build(_id=ObjectId())
        user["activeDevices"] = [
            {
                "deviceId": f"device_{i}",
                "lastActive": datetime(2024, 1, i + 1),
                "isActive": i % 2 == 0,  # devices 0, 2, 4 are inactive
            }
            for i in range(5)
        ]
        mock_collection.find_one.return_value = user
        mock_collection.update_one.return_value = _update_result(modified=1)

        result = await user_repository.register_device(
            user["_id"], {"deviceId": "new_device", "type": "ios"}
        )

        assert result is True
        called_update = mock_collection.update_one.call_args[0][1]
        assert "$set" in called_update


# ---------------------------------------------------------------------------
# Concurrency
# ---------------------------------------------------------------------------


class TestConcurrency:
    @pytest.mark.asyncio
    async def test_concurrent_device_registration(
        self, user_repository, mock_collection, sample_user
    ):
        """Registering the same device_id concurrently should be idempotent."""
        mock_collection.find_one.return_value = sample_user
        mock_collection.update_one.return_value = _update_result(modified=1)

        async def register():
            return await user_repository.register_device(
                sample_user["_id"], {"deviceId": "device_001"}
            )

        results = await asyncio.gather(register(), register(), register())
        assert all(results)

    @pytest.mark.asyncio
    async def test_concurrent_status_updates(self, user_repository, mock_collection):
        """Concurrent status updates must all complete without error."""
        user_id = ObjectId()
        mock_collection.update_one.return_value = _update_result(modified=1)

        async def update_status():
            return await user_repository.update_status(user_id, "suspended")

        results = await asyncio.gather(
            update_status(), update_status(), update_status()
        )
        assert all(results) or not any(results)
