"""
Comprehensive Unit Test Suite for UserService
Tests profile retrieval, atomic partial updates, device management, and internal mappings.
Uses AAA pattern and mocks all external dependencies (Repository).
"""

import logging
from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock

import pytest
import pytest_asyncio
from app.repositories.errors import DuplicateKeyError
from app.schemas.common import SuccessResponse
from app.schemas.users import (
    UserDevicesResponse,
    UserPreferencesUpdate,
    UserProfile,
    UserProfileUpdate,
)
from app.services.user_service import (
    DeviceNotFoundError,
    EmailConflictError,
    UserNotFoundError,
    UserService,
)
from bson import ObjectId
from tests.factories.user_factory import UserFactory

# ========================================================================
# Fixtures & Setup
# ========================================================================


@pytest_asyncio.fixture
def user_repo_mock():
    """Creates a deep mock of UserRepository."""
    mock = AsyncMock()
    return mock


@pytest_asyncio.fixture
def user_service(user_repo_mock):
    """Instantiates UserService with all dependencies mocked."""
    return UserService(user_repo=user_repo_mock)


@pytest.fixture
def valid_user_doc() -> dict:
    """Helper to generate a raw user document with VALID E.164 phone number."""
    user = UserFactory.build(status="active", phoneVerified=True)
    user["_id"] = ObjectId()
    user["phoneNumber"] = "+1234567890"  # Always valid for tests
    user["name"] = {"first": "Jane", "last": "Doe", "display": "Jane Doe"}
    user["timestamps"] = {"created": datetime.now(UTC)}
    user["loginStats"] = {"count": 5, "lastLogin": datetime.now(UTC)}
    user["profile"] = {
        "preferredLanguage": "en",
        "notifications": True,
        "offlineDownloads": False,
        "studyReminders": True,
        "dailyGoalMinutes": 45,
    }
    return user


# ========================================================================
# 1. Profile Retrieval Tests
# ========================================================================


class TestUserServiceGetProfile:
    async def test_get_profile_success(
        self, user_service, user_repo_mock, valid_user_doc
    ):
        """Test successful retrieval of full profile with stats."""
        # Arrange
        user_id = valid_user_doc["_id"]
        user_repo_mock.find_by_id.return_value = valid_user_doc
        user_repo_mock.get_user_stats.return_value = {
            "loginCount": 12,
            "totalStudyTime": 5000,
            "currentStreak": 10,
            "totalPoints": 2500,
            "level": 4,
            "activeDevices": 2,
        }

        # Act
        profile = await user_service.get_profile(user_id)

        # Assert
        user_repo_mock.find_by_id.assert_awaited_once_with(user_id)
        user_repo_mock.get_user_stats.assert_awaited_once_with(user_id)

        assert isinstance(profile, UserProfile)
        assert profile.user_id == f"usr_{user_id}"
        assert profile.stats is not None
        assert profile.stats.total_points == 2500
        assert profile.stats.level == 4
        assert profile.first_name == "Jane"

    async def test_get_profile_user_not_found(self, user_service, user_repo_mock):
        """Test 404 when user does not exist."""
        # Arrange
        user_repo_mock.find_by_id.return_value = None

        # Act & Assert
        with pytest.raises(UserNotFoundError) as exc_info:
            await user_service.get_profile(ObjectId())
        assert exc_info.value.status_code == 404

    async def test_get_profile_missing_stats_returns_none(
        self, user_service, user_repo_mock, valid_user_doc
    ):
        """Test profile returned with stats=None if repo returns None."""
        # Arrange
        user_repo_mock.find_by_id.return_value = valid_user_doc
        user_repo_mock.get_user_stats.return_value = None

        # Act
        profile = await user_service.get_profile(valid_user_doc["_id"])

        # Assert
        assert profile.stats is None


# ========================================================================
# 2. Profile Update (PATCH) Tests
# ========================================================================


class TestUserServiceUpdateProfile:
    async def test_update_profile_partial_success(
        self, user_service, user_repo_mock, valid_user_doc
    ):
        """Test partial update of first name and display name."""
        # Arrange
        user_id = valid_user_doc["_id"]
        user_repo_mock.find_by_id.return_value = valid_user_doc
        user_repo_mock.get_user_stats.return_value = {}

        # Request: Update first name (service logic handles display name recomputation)
        update_request = UserProfileUpdate(firstName="Janez", lastName="Doe")

        # Act
        await user_service.update_profile(user_id, update_request)

        # Assert
        user_repo_mock.update_one.assert_awaited_once()
        call_args = user_repo_mock.update_one.await_args

        # Verify filter
        assert call_args[0][0] == {"_id": user_id}

        # Verify $set payload
        set_payload = call_args[0][1]["$set"]
        assert set_payload["name.first"] == "Janez"
        # Logic: f"{first_name} {last_name or ''}"
        assert set_payload["name.display"] == "Janez Doe"

    async def test_update_profile_email_reset_verification(
        self, user_service, user_repo_mock, valid_user_doc
    ):
        """Test email update forces emailVerified to False."""
        # Arrange
        user_id = valid_user_doc["_id"]
        user_repo_mock.find_by_id.return_value = valid_user_doc
        user_repo_mock.get_user_stats.return_value = {}

        update_request = UserProfileUpdate(email="new@example.com")

        # Act
        await user_service.update_profile(user_id, update_request)

        # Assert
        set_payload = user_repo_mock.update_one.await_args[0][1]["$set"]
        assert set_payload["email"] == "new@example.com"
        assert set_payload["emailVerified"] is False

    async def test_update_profile_no_op_returns_current(
        self, user_service, user_repo_mock, valid_user_doc
    ):
        """Test empty update object (all Nones) returns current profile without DB hit."""
        # Arrange
        user_id = valid_user_doc["_id"]
        user_repo_mock.find_by_id.return_value = valid_user_doc
        user_repo_mock.get_user_stats.return_value = {}

        # We use a Mock to bypass Pydantic's 'minProperties' validator for this specific test
        # simulating an edge case where validation passed (perhaps schema changed) or testing robustness.
        empty_update = MagicMock()
        empty_update.first_name = None
        empty_update.last_name = None
        empty_update.display_name = None
        empty_update.email = None
        empty_update.education_level = None
        empty_update.exam_type = None
        empty_update.profile_image_url = None
        empty_update.bio = None
        empty_update.preferences = None

        # Act
        profile = await user_service.update_profile(user_id, empty_update)

        # Assert
        user_repo_mock.update_one.assert_not_awaited()
        user_repo_mock.find_by_id.assert_awaited_once_with(user_id)
        user_repo_mock.get_user_stats.assert_awaited_once_with(user_id)
        assert profile.user_id == f"usr_{user_id}"

    async def test_update_profile_email_conflict_raises_409(
        self, user_service, user_repo_mock, valid_user_doc
    ):
        """Test DuplicateKeyError from repo maps to EmailConflictError."""
        # Arrange
        user_id = valid_user_doc["_id"]
        user_repo_mock.find_by_id.return_value = valid_user_doc

        update_request = UserProfileUpdate(email="taken@example.com")

        # Force repository to raise DuplicateKeyError
        user_repo_mock.update_one.side_effect = DuplicateKeyError(
            message="Duplicate key"
        )

        # Act & Assert
        with pytest.raises(EmailConflictError) as exc_info:
            await user_service.update_profile(user_id, update_request)
        assert exc_info.value.status_code == 409
        assert "taken@example.com" in exc_info.value.detail["value"]

    async def test_update_profile_preferences_nested_update(
        self, user_service, user_repo_mock, valid_user_doc
    ):
        """Test updating nested preferences."""
        # Arrange
        user_id = valid_user_doc["_id"]
        user_repo_mock.find_by_id.return_value = valid_user_doc
        user_repo_mock.get_user_stats.return_value = {}

        update_request = UserProfileUpdate(
            preferences=UserPreferencesUpdate(daily_goal_minutes=120, language="es")
        )

        # Act
        await user_service.update_profile(user_id, update_request)

        # Assert
        set_payload = user_repo_mock.update_one.await_args[0][1]["$set"]
        assert set_payload["profile.dailyGoalMinutes"] == 120
        assert set_payload["profile.preferredLanguage"] == "es"


# ========================================================================
# 3. Device Management Tests
# ========================================================================


class TestUserServiceListDevices:
    async def test_list_devices_success(
        self, user_service, user_repo_mock, valid_user_doc
    ):
        """Test mapping of device array to UserDevicesResponse."""
        # Arrange
        user_id = valid_user_doc["_id"]
        valid_user_doc["activeDevices"] = [
            {
                "deviceId": "dev_001",
                "type": "ios",
                "model": "iPhone14",
                "lastActive": datetime.now(UTC),
            }
        ]
        user_repo_mock.find_by_id.return_value = valid_user_doc

        # Act
        response = await user_service.list_devices(user_id)

        # Assert
        assert isinstance(response, UserDevicesResponse)
        assert response.success is True
        assert response.total_devices == 1
        assert response.devices[0].device_id == "dev_001"
        assert response.devices[0].platform == "ios"

    async def test_list_devices_user_not_found(self, user_service, user_repo_mock):
        """Test 404 if user not found during device listing."""
        user_repo_mock.find_by_id.return_value = None
        with pytest.raises(UserNotFoundError):
            await user_service.list_devices(ObjectId())

    async def test_list_devices_empty_list(
        self, user_service, user_repo_mock, valid_user_doc
    ):
        """Test handling of user with no active devices."""
        # Arrange
        valid_user_doc["activeDevices"] = []
        user_repo_mock.find_by_id.return_value = valid_user_doc

        # Act
        response = await user_service.list_devices(valid_user_doc["_id"])

        # Assert
        assert response.devices == []
        assert response.total_devices == 0


class TestUserServiceRemoveDevice:
    async def test_remove_device_success(self, user_service, user_repo_mock):
        """Test successful device removal."""
        # Arrange
        user_repo_mock.remove_device.return_value = True
        user_id = ObjectId()
        device_id = "dev_001"

        # Act
        response = await user_service.remove_device(user_id, device_id)

        # Assert
        user_repo_mock.remove_device.assert_awaited_once_with(user_id, device_id)
        assert isinstance(response, SuccessResponse)
        assert response.success is True

    async def test_remove_device_failure_raises_404(self, user_service, user_repo_mock):
        """Test error if device not found or repo returns False."""
        # Arrange
        user_repo_mock.remove_device.return_value = False
        device_id = "dev_missing"

        # Act & Assert
        with pytest.raises(DeviceNotFoundError) as exc_info:
            await user_service.remove_device(ObjectId(), device_id)
        assert exc_info.value.status_code == 404
        # FIX: Check detail dict instead of string repr
        assert exc_info.value.detail["deviceId"] == device_id


# ========================================================================
# 4. Internal Mapping Tests (_map_to_profile)
# ========================================================================


class TestUserServiceMapper:
    """Tests for the private _map_to_profile method to ensure schema validation and fallbacks."""

    def test_map_to_profile_complete(self, user_service, valid_user_doc):
        """Test full mapping of all fields."""
        valid_user_doc["classification"] = {
            "educationLevel": "college",
            "examType": "TOEFL",
        }

        profile = user_service._map_to_profile(
            valid_user_doc,
            stats_data={
                "loginCount": 10,
                "totalStudyTime": 100,
                "currentStreak": 1,
                "totalPoints": 50,
                "level": 1,
            },
        )

        assert profile.user_id.startswith("usr_")
        assert profile.education_level == "college"
        assert profile.exam_type == "TOEFL"
        assert profile.preferences.language == "en"  # From valid_user_doc

    def test_map_to_profile_fallback_timestamps(self, user_service, caplog):
        """Test fallback for missing created_at timestamp."""
        # Arrange
        user_doc = {
            "_id": ObjectId(),
            "phoneNumber": "+1234567890",
            "phoneVerified": False,
            "timestamps": {},
        }

        # Act
        with caplog.at_level(logging.WARNING):
            profile = user_service._map_to_profile(user_doc, stats_data=None)

        # Assert
        assert profile.created_at is not None
        assert "missing created_at" in caplog.text
        assert profile.stats is None

    def test_map_to_profile_display_name_fallback(self, user_service):
        """Test fallback to 'displayName' if 'name.display' is missing."""
        user_doc = {
            "_id": ObjectId(),
            "phoneNumber": "+1234567890",  # ✅ Add valid E.164 phone
            "phoneVerified": False,
            "name": {"first": "John", "last": "Doe"},
            "displayName": "JD_Official",
            "timestamps": {"created": datetime.now(UTC)},
            "loginStats": {},
        }
        # Remove nested display to force fallback
        if "display" in user_doc["name"]:
            del user_doc["name"]["display"]

        profile = user_service._map_to_profile(user_doc)
        assert profile.display_name == "JD_Official"
