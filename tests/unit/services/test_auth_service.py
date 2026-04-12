"""
Comprehensive Unit Test Suite for AuthService
Tests business logic, dependency interactions, and error handling using AAA pattern.
"""

from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import pytest_asyncio
from app.schemas.auth import (
    Consents,
    LoginRequest,
    LogoutRequest,
    PhoneVerificationRequest,
    RefreshTokenRequest,
    RegistrationRequest,
)
from app.schemas.common import SuccessResponse
from app.services.auth_service import (
    AccountStatusError,
    AuthService,
    InvalidCredentialsError,
    TokenError,
    UserAlreadyExistsError,
    UserNotFoundError,
    VerificationCodeError,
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
    # Explicitly mock the underlying collection for pipeline updates
    mock.collection.update_one = AsyncMock()
    return mock


@pytest_asyncio.fixture
def jwt_handler_mock():
    """Mock for JWT handling."""
    mock = MagicMock()
    mock.create_token_pair = MagicMock(
        return_value=MagicMock(
            # Keep simple for test assertions
            access_token="mock_access_token",
            # Must be dot-separated to pass token_pair.refresh_token.split(".")[1] in auth_service.py
            refresh_token="mock_header.mock_refresh_payload.mock_signature",
        )
    )
    mock.decode_token = MagicMock()
    return mock


@pytest_asyncio.fixture
def password_handler_mock():
    """Mock for Password handling."""
    mock = MagicMock()
    mock.hash_password = MagicMock(side_effect=lambda pwd: f"hash_{pwd}")
    mock.verify_password = MagicMock(return_value=True)
    return mock


@pytest_asyncio.fixture
def security_utils_mock():
    """Mock for Security utilities."""
    mock = MagicMock()
    mock.generate_verification_code = MagicMock(return_value="123456")
    mock.generate_secure_hex = MagicMock(return_value="device_hex_123")
    return mock


@pytest_asyncio.fixture
def settings_mock():
    """Mock for Settings."""
    mock = MagicMock()
    mock.ACCESS_TOKEN_EXPIRE_SECONDS = 3600
    return mock


@pytest_asyncio.fixture
def auth_service(
    user_repo_mock,
    jwt_handler_mock,
    password_handler_mock,
    security_utils_mock,
    settings_mock,
):
    """Instantiates AuthService with all dependencies mocked."""
    # Patch imports within the service module
    with (
        patch("app.services.auth_service.jwt_handler", jwt_handler_mock),
        patch("app.services.auth_service.password_handler", password_handler_mock),
        patch("app.services.auth_service.security_utils", security_utils_mock),
        patch("app.services.auth_service.settings", settings_mock),
    ):
        service = AuthService(user_repo=user_repo_mock)
        yield service


# ========================================================================
# Helpers
# ========================================================================


def create_registration_request(**kwargs) -> RegistrationRequest:
    """Helper to create valid RegistrationRequest with defaults."""
    defaults = {
        "phoneNumber": "+1234567890",
        "password": "SecurePass1!",
        "confirmPassword": "SecurePass1!",
        "consents": Consents(termsAccepted=True, dataProcessing=True, marketing=False),
    }
    defaults.update(kwargs)
    return RegistrationRequest(**defaults)


# ========================================================================
# 1. Registration Tests
# ========================================================================


class TestAuthServiceRegister:
    async def test_register_success(
        self, auth_service, user_repo_mock, security_utils_mock, jwt_handler_mock
    ):
        """Test successful user registration."""
        # Arrange
        request = create_registration_request(phoneNumber="+15551234567")
        user_repo_mock.find_by_phone.return_value = None
        user_repo_mock.find_by_email.return_value = None
        user_repo_mock.insert_one.return_value = ObjectId()

        # Act
        response = await auth_service.register(request)

        # Assert
        # 1. Check duplicates checked
        user_repo_mock.find_by_phone.assert_awaited_once_with("+15551234567")
        user_repo_mock.find_by_email.assert_not_awaited()  # No email provided

        # 2. Check document structure passed to insert
        insert_call_args = user_repo_mock.insert_one.await_args[0][0]
        assert insert_call_args["phoneNumber"] == "+15551234567"
        assert insert_call_args["role"] == "student"
        assert insert_call_args["status"] == "pending_verification"
        assert len(insert_call_args["verificationCodes"]) == 1
        assert insert_call_args["verificationCodes"][0]["code"].startswith(
            "hash_123456"
        )
        assert insert_call_args["consents"]["termsAccepted"] is True

        # 3. Check OTP generation
        security_utils_mock.generate_verification_code.assert_called_once()

        # 4. Check JWT creation
        jwt_handler_mock.create_token_pair.assert_called_once()
        jwt_subject = jwt_handler_mock.create_token_pair.call_args[1]["subject"]
        assert jwt_subject.startswith("usr_")

        # 5. Check Response
        assert response.success is True
        assert response.data.access_token == "mock_access_token"

    async def test_register_duplicate_phone(self, auth_service, user_repo_mock):
        """Test registration fails if phone number exists."""
        # Arrange
        request = create_registration_request()
        user_repo_mock.find_by_phone.return_value = UserFactory.build(
            phoneNumber="+1234567890"
        )

        # Act & Assert
        with pytest.raises(UserAlreadyExistsError) as exc_info:
            await auth_service.register(request)

        assert exc_info.value.status_code == 409
        assert exc_info.value.detail["field"] == "phoneNumber"

    async def test_register_duplicate_email(self, auth_service, user_repo_mock):
        """Test registration fails if email exists."""
        # Arrange
        request = create_registration_request(email="test@example.com")
        user_repo_mock.find_by_phone.return_value = None
        user_repo_mock.find_by_email.return_value = UserFactory.build(
            email="test@example.com"
        )

        # Act & Assert
        with pytest.raises(UserAlreadyExistsError) as exc_info:
            await auth_service.register(request)

        assert exc_info.value.detail["field"] == "email"


# ========================================================================
# 2. Phone Verification Tests
# ========================================================================


class TestAuthServiceVerifyPhone:
    async def test_verify_phone_already_verified(self, auth_service, user_repo_mock):
        """Test idempotent success if phone is already verified."""
        # Arrange
        request = PhoneVerificationRequest(
            phoneNumber="+1234567890", verificationCode="123456"
        )
        user_repo_mock.find_by_phone.return_value = UserFactory.build(
            phoneNumber="+1234567890", status="active", phoneVerified=True
        )

        # Act
        response = await auth_service.verify_phone(request)

        # Assert
        assert isinstance(response, SuccessResponse)
        assert response.message == "Phone number already verified"
        user_repo_mock.collection.update_one.assert_not_awaited()

    async def test_verify_phone_user_not_found(self, auth_service, user_repo_mock):
        """Test error if phone number doesn't exist."""
        # Arrange
        request = PhoneVerificationRequest(
            phoneNumber="+1234567890", verificationCode="123456"
        )
        user_repo_mock.find_by_phone.return_value = None

        # Act & Assert
        with pytest.raises(UserNotFoundError):
            await auth_service.verify_phone(request)

    async def test_verify_phone_expired_code(self, auth_service, user_repo_mock):
        """Test error if verification code is expired."""
        # Arrange
        request = PhoneVerificationRequest(
            phoneNumber="+1234567890", verificationCode="123456"
        )
        expired_time = datetime.now(UTC) - timedelta(minutes=10)

        user_data = UserFactory.build(
            phoneNumber="+1234567890",
            status="pending_verification",
            phoneVerified=False,
        )
        # Inject expired code
        user_data["verificationCodes"] = [
            {
                "code": "hash_123456",
                "type": "phone_verification",
                "target": "+1234567890",
                "expiresAt": expired_time,
                "verified": False,
            }
        ]
        user_repo_mock.find_by_phone.return_value = user_data

        # Act & Assert
        with pytest.raises(VerificationCodeError) as exc_info:
            await auth_service.verify_phone(request)
        assert exc_info.value.status_code == 410

    async def test_verify_phone_max_attempts(self, auth_service, user_repo_mock):
        """Test error if max attempts exceeded."""
        # Arrange
        request = PhoneVerificationRequest(
            phoneNumber="+1234567890", verificationCode="123456"
        )
        now = datetime.now(UTC)

        user_data = UserFactory.build(
            phoneNumber="+1234567890", status="pending_verification"
        )
        user_data["verificationCodes"] = [
            {
                "code": "hash_123456",
                "type": "phone_verification",
                "target": "+1234567890",
                "expiresAt": now + timedelta(minutes=5),
                "verified": False,
                "attempts": 5,
            }
        ]
        user_repo_mock.find_by_phone.return_value = user_data

        # Act & Assert
        with pytest.raises(VerificationCodeError) as exc_info:
            await auth_service.verify_phone(request)
        assert exc_info.value.status_code == 429

    async def test_verify_phone_invalid_code(
        self, auth_service, user_repo_mock, password_handler_mock
    ):
        """Test invalid code increments attempts."""
        # Arrange
        request = PhoneVerificationRequest(
            phoneNumber="+1234567890", verificationCode="123456"
        )
        now = datetime.now(UTC)
        user_data = UserFactory.build(
            phoneNumber="+1234567890", status="pending_verification"
        )
        user_data["verificationCodes"] = [
            {
                "code": "hash_123456",
                "type": "phone_verification",
                "target": "+1234567890",
                "expiresAt": now + timedelta(minutes=5),
                "verified": False,
                "attempts": 2,
            }
        ]
        user_repo_mock.find_by_phone.return_value = user_data
        password_handler_mock.verify_password.return_value = False

        # Act & Assert
        with pytest.raises(VerificationCodeError) as exc_info:
            await auth_service.verify_phone(request)
        assert exc_info.value.status_code == 401

        # Verify DB update for attempt increment
        user_repo_mock.collection.update_one.assert_awaited_once_with(
            filter={"_id": user_data["_id"], "verificationCodes.code": "hash_123456"},
            update={"$inc": {"verificationCodes.$.attempts": 1}},
        )

    async def test_verify_phone_success(
        self, auth_service, user_repo_mock, password_handler_mock
    ):
        """Test successful verification with pipeline update."""
        # Arrange
        request = PhoneVerificationRequest(
            phoneNumber="+1234567890", verificationCode="123456"
        )
        now = datetime.now(UTC)
        user_id = ObjectId()
        user_data = UserFactory.build(
            phoneNumber="+1234567890", status="pending_verification", _id=user_id
        )
        user_data["verificationCodes"] = [
            {
                "code": "hash_123456",
                "type": "phone_verification",
                "target": "+1234567890",
                "expiresAt": now + timedelta(minutes=5),
                "verified": False,
                "attempts": 0,
            }
        ]
        user_repo_mock.find_by_phone.return_value = user_data
        password_handler_mock.verify_password.return_value = True
        user_repo_mock.collection.update_one.return_value = MagicMock(modified_count=1)

        # Act
        response = await auth_service.verify_phone(request)

        # Assert
        assert response.success is True

        # Verify pipeline structure was passed (simplified check)
        call_args = user_repo_mock.collection.update_one.await_args
        assert call_args[0][0] == {"_id": user_id}

        pipeline = call_args[0][1]
        assert isinstance(pipeline, list)
        assert len(pipeline) == 4  # 4 stages in the pipeline defined in service

        # Check first stage sets verified
        assert "$set" in pipeline[0]
        assert "verificationCodes" in pipeline[0]["$set"]


# ========================================================================
# 3. Login Tests
# ========================================================================


class TestAuthServiceLogin:
    async def test_login_success(
        self, auth_service, user_repo_mock, password_handler_mock
    ):
        """Test successful login with active user."""
        # Arrange
        request = LoginRequest(
            phoneNumber="+1234567890", password="Pass123!", deviceId="dev_1"
        )
        user_id = ObjectId()
        user_data = UserFactory.build(
            _id=user_id,
            phoneNumber="+1234567890",
            status="active",
            loginStats={"failedAttempts": 2, "lockedUntil": None},
        )
        user_repo_mock.find_by_phone.return_value = user_data
        password_handler_mock.verify_password.return_value = True

        # Act
        response = await auth_service.login(request)

        # Assert
        # 1. Reset attempts
        user_repo_mock.update_one.assert_awaited_with(
            {"_id": user_id},
            {"$set": {"loginStats.failedAttempts": 0, "loginStats.lockedUntil": None}},
        )

        # 2. Device tracking
        user_repo_mock.register_device.assert_awaited_once()

        # 3. Session tracking
        user_repo_mock.add_session.assert_awaited_once()

        # 4. Response
        assert response.data.verification_required is False

    async def test_login_account_locked(self, auth_service, user_repo_mock):
        """Test login fails if account is locked."""
        # Arrange
        request = LoginRequest(phoneNumber="+1234567890", password="Pass123!")
        future_time = datetime.now(UTC) + timedelta(minutes=10)
        user_data = UserFactory.build(
            phoneNumber="+1234567890",
            status="active",
            loginStats={"failedAttempts": 5, "lockedUntil": future_time},
        )
        user_repo_mock.find_by_phone.return_value = user_data

        # Act & Assert
        with pytest.raises(AccountStatusError) as exc_info:
            await auth_service.login(request)
        assert "locked" in exc_info.value.message
        assert exc_info.value.status_code == 401

    async def test_login_invalid_password_increments_failures(
        self, auth_service, user_repo_mock, password_handler_mock
    ):
        """Test failed login increments counters."""
        # Arrange
        request = LoginRequest(phoneNumber="+1234567890", password="WrongPass")
        user_id = ObjectId()
        user_data = UserFactory.build(
            _id=user_id,
            phoneNumber="+1234567890",
            status="active",
            loginStats={"failedAttempts": 2},
        )
        user_repo_mock.find_by_phone.return_value = user_data
        password_handler_mock.verify_password.return_value = False

        # Act & Assert
        with pytest.raises(InvalidCredentialsError):
            await auth_service.login(request)

        # Verify attempts incremented
        user_repo_mock.update_one.assert_awaited_once()
        update_data = user_repo_mock.update_one.await_args[0][1]
        assert update_data["$set"]["loginStats.failedAttempts"] == 3
        assert "loginStats.lockedUntil" not in update_data["$set"]

    async def test_login_triggers_lockout_at_5_fails(
        self, auth_service, user_repo_mock, password_handler_mock
    ):
        """Test account locks after 5th failure."""
        # Arrange
        request = LoginRequest(phoneNumber="+1234567890", password="WrongPass")
        user_data = UserFactory.build(
            phoneNumber="+1234567890", status="active", loginStats={"failedAttempts": 4}
        )
        user_repo_mock.find_by_phone.return_value = user_data
        password_handler_mock.verify_password.return_value = False

        # Act
        with pytest.raises(InvalidCredentialsError):
            await auth_service.login(request)

        # Assert
        update_data = user_repo_mock.update_one.await_args[0][1]
        assert update_data["$set"]["loginStats.failedAttempts"] == 5
        assert "loginStats.lockedUntil" in update_data["$set"]

        locked_until = update_data["$set"]["loginStats.lockedUntil"]
        assert locked_until > datetime.now(UTC)

    async def test_login_blocked_status(
        self, auth_service, user_repo_mock, password_handler_mock
    ):
        """Test login blocked for suspended users even with correct password."""
        # Arrange
        request = LoginRequest(phoneNumber="+1234567890", password="CorrectPass")
        user_data = UserFactory.build(
            phoneNumber="+1234567890",
            status="suspended",
            loginStats={"failedAttempts": 0},
        )
        user_repo_mock.find_by_phone.return_value = user_data
        password_handler_mock.verify_password.return_value = True

        # Act & Assert
        with pytest.raises(AccountStatusError) as exc_info:
            await auth_service.login(request)
        assert "suspended" in exc_info.value.message


# ========================================================================
# 4. Token Refresh Tests
# ========================================================================


class TestAuthServiceRefreshToken:
    async def test_refresh_token_success(
        self, auth_service, jwt_handler_mock, user_repo_mock
    ):
        """Test successful token rotation."""
        # Arrange
        request = RefreshTokenRequest(refreshToken="valid_refresh_token")

        # Mock JWT decode
        jwt_handler_mock.decode_token.return_value = MagicMock(
            sub="usr_507f1f77bcf86cd799439011", jti="old_jti_value"
        )

        # Mock User lookup
        user_repo_mock.find_by_id.return_value = UserFactory.build(
            _id=ObjectId("507f1f77bcf86cd799439011"), status="active"
        )
        user_repo_mock.collection.update_one.return_value = MagicMock(modified_count=1)

        # Act
        response = await auth_service.refresh_token(request)

        # Assert
        # 1. Decoded token
        jwt_handler_mock.decode_token.assert_called_with(
            "valid_refresh_token", token_type="refresh"
        )

        # 2. Found user
        user_repo_mock.find_by_id.assert_awaited_once()

        # 3. Rotated session (Pipeline check)
        user_repo_mock.collection.update_one.assert_awaited_once()
        pipeline = user_repo_mock.collection.update_one.await_args[0][1]

        # Verify pipeline removes old JTI
        assert "$filter" in str(pipeline)
        assert "old_jti_value" in str(pipeline)

        # 4. Response
        assert response.success is True
        assert response.data.access_token == "mock_access_token"

    async def test_refresh_token_malformed_subject(
        self, auth_service, jwt_handler_mock
    ):
        """Test error if token subject is malformed."""
        # Arrange
        request = RefreshTokenRequest(refreshToken="valid_refresh_token")
        jwt_handler_mock.decode_token.return_value = MagicMock(sub="invalid_format")

        # Act & Assert
        with pytest.raises(TokenError) as exc_info:
            await auth_service.refresh_token(request)
        assert "Malformed" in exc_info.value.message

    async def test_refresh_token_suspended_user(
        self, auth_service, jwt_handler_mock, user_repo_mock
    ):
        """Test error if user is suspended during refresh."""
        # Arrange
        request = RefreshTokenRequest(refreshToken="valid_refresh_token")
        jwt_handler_mock.decode_token.return_value = MagicMock(
            sub="usr_507f1f77bcf86cd799439011"
        )

        user_repo_mock.find_by_id.return_value = UserFactory.build(status="suspended")

        # Act & Assert
        with pytest.raises(TokenError) as exc_info:
            await auth_service.refresh_token(request)
        assert "not active" in exc_info.value.message

    async def test_refresh_token_invalid_jwt(self, auth_service, jwt_handler_mock):
        """Test error if JWT is invalid."""
        # Arrange
        request = RefreshTokenRequest(refreshToken="expired_token")
        jwt_handler_mock.decode_token.side_effect = Exception("Invalid token")

        # Act & Assert
        with pytest.raises(TokenError) as exc_info:
            await auth_service.refresh_token(request)
        assert "Invalid or expired" in exc_info.value.message


# ========================================================================
# 5. Logout Tests
# ========================================================================


class TestAuthServiceLogout:
    async def test_logout_single_device(self, auth_service, user_repo_mock):
        """Test logout removes session and device."""
        # Arrange
        request = LogoutRequest(logoutAllDevices=False)
        user_id = "usr_507f1f77bcf86cd799439011"

        # Act
        await auth_service.logout(
            user_id=user_id,
            request=request,
            current_token="token_xyz",
            device_id="device_123",
        )

        # Assert
        # 1. Remove Device
        user_repo_mock.remove_device.assert_awaited_once()

        # 2. Pull Session
        user_repo_mock.update_one.assert_awaited_with(
            {
                "_id": ObjectId("507f1f77bcf86cd799439011"),
                "recentSessions.token": "token_xyz",
            },
            {"$pull": {"recentSessions": {"token": "token_xyz"}}},
        )

    async def test_logout_all_devices(self, auth_service, user_repo_mock):
        """Test logout clears all devices and sessions."""
        # Arrange
        request = LogoutRequest(logoutAllDevices=True)
        user_id = "usr_507f1f77bcf86cd799439011"
        user_repo_mock.update_one.return_value = (1, None)

        # Act
        await auth_service.logout(user_id=user_id, request=request)

        # Assert
        user_repo_mock.update_one.assert_awaited_once_with(
            {"_id": ObjectId("507f1f77bcf86cd799439011")},
            {"$set": {"activeDevices": [], "recentSessions": []}},
        )

    async def test_logout_invalid_user_id(self, auth_service, user_repo_mock):
        """Test logout fails for malformed user ID."""
        # Arrange
        request = LogoutRequest()
        user_id = "invalid_format_no_usr_prefix"  # Should pass prefix check if we just test ObjectId conversion
        # Actually, code does user_id.removeprefix("usr_") then ObjectId().
        # Let's test an ID that fails ObjectId conversion.
        bad_id = "usr_not_an_object_id"

        # Act & Assert
        with pytest.raises(UserNotFoundError):
            await auth_service.logout(user_id=bad_id, request=request)

    async def test_logout_fallback_no_token(self, auth_service, user_repo_mock):
        """Test logout clears sessions if token context missing."""
        # Arrange
        request = LogoutRequest()
        user_id = "usr_507f1f77bcf86cd799439011"

        # Act
        await auth_service.logout(user_id=user_id, request=request)

        # Assert
        user_repo_mock.update_one.assert_awaited_once_with(
            {"_id": ObjectId("507f1f77bcf86cd799439011")},
            {"$set": {"recentSessions": []}},
        )
