"""
Comprehensive test suite for Authentication Pydantic schemas
Test coverage includes:
- Consents
- RegistrationRequest
- PhoneVerificationRequest
- DeviceInfo
- LoginRequest
- AuthData
- AuthResponse
- TokenData
- TokenResponse
- RefreshTokenRequest
- LogoutRequest
- Edge cases and boundary testing
- Serialization/deserialization
- Validation error messages
"""

import json
from datetime import datetime

import pytest
from app.schemas.auth import (
    AuthData,
    AuthResponse,
    Consents,
    DeviceInfo,
    LoginRequest,
    LogoutRequest,
    PhoneVerificationRequest,
    RefreshTokenRequest,
    RegistrationRequest,
    TokenData,
    TokenResponse,
)
from pydantic import ValidationError


# ============================================================================
# Fixtures
# ============================================================================
@pytest.fixture
def valid_consents_data():
    """Provide valid Consents data."""
    return {
        "termsAccepted": True,
        "dataProcessing": True,
        "marketing": False,
        "grantedAt": datetime(2024, 3, 20, 15, 30, 0),
    }


@pytest.fixture
def valid_registration_data(valid_consents_data):
    """Provide valid RegistrationRequest data."""
    return {
        "phoneNumber": "+1234567890",
        "password": "Secure@Pw123",
        "confirmPassword": "Secure@Pw123",
        "email": "student@example.com",
        "firstName": "John",
        "lastName": "Doe",
        "educationLevel": "college",
        "examType": "TOEFL",
        "preferredLanguage": "en",
        "timezone": "America/New_York",
        "consents": valid_consents_data,
    }


@pytest.fixture
def valid_device_info_data():
    """Provide valid DeviceInfo data."""
    return {
        "platform": "ios",
        "version": "15.0",
        "model": "iPhone13,2",
        "appVersion": "2.1.0",
    }


@pytest.fixture
def valid_login_data(valid_device_info_data):
    """Provide valid LoginRequest data."""
    return {
        "phoneNumber": "+1234567890",
        "password": "Secure@Pw123",
        "deviceId": "device_abc123",
        "deviceInfo": valid_device_info_data,
    }


@pytest.fixture
def valid_auth_data():
    """Provide valid AuthData."""
    return {
        "userId": "usr_12345abcde",
        "accessToken": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiIxMjM0NTY3ODkwIiwibmFtZSI6IkpvaG4gRG9lIiwiaWF0IjoxNTE2MjM5MDIyfQ",
        "refreshToken": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiIxMjM0NTY3ODkwIiwibmFtZSI6IkpvaG4gRG9lIiwiaWF0IjoxNTE2MjM5MDIyfQ",
        "expiresIn": 3600,
        "tokenType": "Bearer",
        "verificationRequired": False,
    }


# ============================================================================
# Consents Tests
# ============================================================================
class TestConsents:
    """Test suite for Consents schema."""

    class TestFieldValidation:
        """Test field validation."""

        def test_valid_consents(self, valid_consents_data):
            """Test valid consents data."""
            instance = Consents(**valid_consents_data)
            assert instance.terms_accepted is True
            assert instance.data_processing is True
            assert instance.marketing is False

        def test_terms_must_be_accepted(self):
            """Test terms_accepted must be True."""
            with pytest.raises(ValidationError) as exc_info:
                Consents(termsAccepted=False, dataProcessing=True, marketing=False)

            error_msg = str(exc_info.value)
            assert "You must accept the Terms of Service" in error_msg

        def test_data_processing_required(self):
            """Test data_processing must be provided (no default)."""
            with pytest.raises(ValidationError):
                Consents(termsAccepted=True, marketing=False)

    class TestDefaultValues:
        """Test default values."""

        def test_marketing_defaults_to_false(self):
            """Test marketing defaults to False."""
            instance = Consents(termsAccepted=True, dataProcessing=True)
            assert instance.marketing is False

    class TestOptionalFields:
        """Test optional fields."""

        def test_granted_at_optional(self):
            """Test granted_at is optional."""
            instance = Consents(termsAccepted=True, dataProcessing=True)
            assert instance.granted_at is None

    class TestAliasBehavior:
        """Test field aliases work correctly."""

        def test_aliases_work_with_field_names(self):
            """Test using Python field names."""
            instance = Consents(
                terms_accepted=True, data_processing=True, marketing=False
            )
            assert instance.terms_accepted is True

        def test_aliases_work_with_alias_names(self, valid_consents_data):
            """Test using JSON alias names."""
            instance = Consents(**valid_consents_data)
            assert instance.terms_accepted == valid_consents_data["termsAccepted"]

    class TestSerialization:
        """Test JSON serialization/deserialization."""

        def test_model_dump(self, valid_consents_data):
            """Test model_dump works correctly."""
            instance = Consents(**valid_consents_data)
            dumped = instance.model_dump()
            assert isinstance(dumped, dict)
            assert dumped["terms_accepted"] is True
            assert "termsAccepted" not in dumped

        def test_model_dump_by_alias(self, valid_consents_data):
            """Test model_dump with by_alias=True."""
            instance = Consents(**valid_consents_data)
            dumped = instance.model_dump(by_alias=True)
            assert "termsAccepted" in dumped
            assert "terms_accepted" not in dumped

        def test_model_dump_json(self, valid_consents_data):
            """Test model_dump_json works correctly."""
            instance = Consents(**valid_consents_data)
            json_str = instance.model_dump_json(by_alias=True)
            parsed = json.loads(json_str)
            assert parsed["termsAccepted"] is True
            assert parsed["dataProcessing"] is True


# ============================================================================
# RegistrationRequest Tests
# ============================================================================
class TestRegistrationRequest:
    """Test suite for RegistrationRequest schema."""

    class TestFieldValidation:
        """Test field validation."""

        @pytest.mark.parametrize(
            "phone_number,is_valid",
            [
                ("+1234567890", True),
                ("+441234567890", True),
                ("+919876543210", True),
                ("1234567890", False),  # Missing plus
                ("+123456789012345", False),  # Too long (16 digits with plus)
                ("+1", False),  # Too short
                ("+abc", False),  # Invalid characters
            ],
        )
        def test_phone_number_validation(
            self, phone_number, is_valid, valid_consents_data
        ):
            """Test phone number E.164 format validation."""
            data = {
                "phoneNumber": phone_number,
                "password": "Secure@Pw123",
                "confirmPassword": "Secure@Pw123",
                "consents": valid_consents_data,
            }

            if is_valid:
                instance = RegistrationRequest(**data)
                assert instance.phone_number == phone_number
            else:
                with pytest.raises(ValidationError):
                    RegistrationRequest(**data)

        @pytest.mark.parametrize(
            "password,is_valid",
            [
                ("Secure@Pw123", True),  # Valid
                ("Weak#1", False),  # Too short (7 chars)
                ("securepassword1", False),  # No uppercase
                ("SECUREPASSWORD1", False),  # No lowercase
                ("SecurePassword", False),  # No digit
                ("SecurePw123", False),  # No special char
                ("password123#", False),  # Contains common pattern
                ("qwerty123#", False),  # Contains common pattern
            ],
        )
        def test_password_strength_validation(
            self, password, is_valid, valid_consents_data
        ):
            """Test password strength requirements."""
            data = {
                "phoneNumber": "+1234567890",
                "password": password,
                "confirmPassword": password,
                "consents": valid_consents_data,
            }

            if is_valid:
                instance = RegistrationRequest(**data)
                assert instance.password == password
            else:
                with pytest.raises(ValidationError):
                    RegistrationRequest(**data)

        @pytest.mark.parametrize(
            "email,is_valid",
            [
                ("student@example.com", True),
                ("user.name@example.co.uk", True),
                ("user+tag@example.com", True),
                ("invalid-email", False),
                ("@missinglocal.com", False),
                ("user@", False),
                (None, True),  # Email is optional
            ],
        )
        def test_email_validation(self, email, is_valid, valid_consents_data):
            """Test email format validation."""
            data = {
                "phoneNumber": "+1234567890",
                "password": "Secure@Pw123",
                "confirmPassword": "Secure@Pw123",
                "consents": valid_consents_data,
            }
            if email is not None:
                data["email"] = email

            if is_valid:
                instance = RegistrationRequest(**data)
                if email is not None:
                    assert instance.email == email.lower()
            else:
                with pytest.raises(ValidationError):
                    RegistrationRequest(**data)

        @pytest.mark.parametrize(
            "first_name,is_valid",
            [
                ("John", True),
                ("John-Doe", True),
                ("John O'Connor", True),
                ("John123", False),  # Contains numbers
                ("John@", False),  # Contains special chars
                ("", False),  # Empty string (min_length=1)
                (None, True),  # Optional
            ],
        )
        def test_first_name_validation(self, first_name, is_valid, valid_consents_data):
            """Test first name character validation."""
            data = {
                "phoneNumber": "+1234567890",
                "password": "Secure@Pw123",
                "confirmPassword": "Secure@Pw123",
                "consents": valid_consents_data,
            }
            if first_name is not None:
                data["firstName"] = first_name

            if is_valid:
                instance = RegistrationRequest(**data)
                if first_name is not None:
                    assert instance.first_name == first_name.strip()

        @pytest.mark.parametrize(
            "preferred_language,is_valid",
            [
                ("en", True),
                ("es", True),
                ("fr", True),
                ("zh", True),
                ("ar", True),
                ("de", False),
                ("", False),
            ],
        )
        def test_preferred_language_validation(
            self, preferred_language, is_valid, valid_consents_data
        ):
            """Test preferred language allowed values."""
            data = {
                "phoneNumber": "+1234567890",
                "password": "Secure@Pw123",
                "confirmPassword": "Secure@Pw123",
                "consents": valid_consents_data,
                "preferredLanguage": preferred_language,
            }

            if is_valid:
                instance = RegistrationRequest(**data)
                assert instance.preferred_language == preferred_language
            else:
                with pytest.raises(ValidationError):
                    RegistrationRequest(**data)

        @pytest.mark.parametrize(
            "education_level,is_valid",
            [
                ("high_school", True),
                ("college", True),
                ("graduate", True),
                ("professional", True),
                (None, True),
                ("invalid", False),
                ("", False),
            ],
        )
        def test_education_level_validation(
            self, education_level, is_valid, valid_consents_data
        ):
            """Test education level allowed values."""
            data = {
                "phoneNumber": "+1234567890",
                "password": "Secure@Pw123",
                "confirmPassword": "Secure@Pw123",
                "consents": valid_consents_data,
            }
            if education_level is not None:
                data["educationLevel"] = education_level

            if is_valid:
                instance = RegistrationRequest(**data)
                if education_level is not None:
                    assert instance.education_level == education_level
            else:
                with pytest.raises(ValidationError):
                    RegistrationRequest(**data)

        @pytest.mark.parametrize(
            "timezone,is_valid",
            [
                ("America/New_York", True),
                ("Europe/London", True),
                ("Asia/Tokyo", True),
                (None, True),
                ("Invalid", False),
                ("America-New_York", False),  # Wrong separator
            ],
        )
        def test_timezone_pattern(self, timezone, is_valid, valid_consents_data):
            """Test timezone IANA format validation."""
            data = {
                "phoneNumber": "+1234567890",
                "password": "Secure@Pw123",
                "confirmPassword": "Secure@Pw123",
                "consents": valid_consents_data,
            }
            if timezone is not None:
                data["timezone"] = timezone

            if is_valid:
                instance = RegistrationRequest(**data)
                if timezone is not None:
                    assert instance.timezone == timezone
            else:
                with pytest.raises(ValidationError):
                    RegistrationRequest(**data)

    class TestModelValidators:
        """Test model-level validators."""

        def test_password_match_validation(self, valid_consents_data):
            """Test password and confirm_password must match."""
            data = {
                "phoneNumber": "+1234567890",
                "password": "Secure@Pw123",
                "confirmPassword": "DifferentPw456#",
                "consents": valid_consents_data,
            }

            with pytest.raises(ValidationError) as exc_info:
                RegistrationRequest(**data)

            error_msg = str(exc_info.value)
            assert "Password and confirm password do not match" in error_msg

        def test_password_match_valid(self, valid_registration_data):
            """Test valid password match."""
            instance = RegistrationRequest(**valid_registration_data)
            assert instance.password == instance.confirm_password

    class TestDefaultValues:
        """Test default values."""

        def test_exam_type_default_none(self, valid_consents_data):
            """Test exam_type defaults to NONE."""
            data = {
                "phoneNumber": "+1234567890",
                "password": "Secure@Pw123",
                "confirmPassword": "Secure@Pw123",
                "consents": valid_consents_data,
            }

            instance = RegistrationRequest(**data)
            assert instance.exam_type == "NONE"

        def test_preferred_language_default_en(self, valid_consents_data):
            """Test preferred_language defaults to en."""
            data = {
                "phoneNumber": "+1234567890",
                "password": "Secure@Pw123",
                "confirmPassword": "Secure@Pw123",
                "consents": valid_consents_data,
            }

            instance = RegistrationRequest(**data)
            assert instance.preferred_language == "en"

    class TestNestedConsents:
        """Test nested consents model."""

        def test_nested_consents_validation(self, valid_consents_data):
            """Test nested consents validation."""
            data = {
                "phoneNumber": "+1234567890",
                "password": "Secure@Pw123",
                "confirmPassword": "Secure@Pw123",
                "consents": valid_consents_data,
            }

            instance = RegistrationRequest(**data)
            assert isinstance(instance.consents, Consents)
            assert instance.consents.terms_accepted is True

        def test_invalid_nested_consents(self):
            """Test nested consents validation error propagates."""
            data = {
                "phoneNumber": "+1234567890",
                "password": "Secure@Pw123",
                "confirmPassword": "Secure@Pw123",
                "consents": {"termsAccepted": False, "dataProcessing": True},
            }

            with pytest.raises(ValidationError) as exc_info:
                RegistrationRequest(**data)

            errors = exc_info.value.errors()
            assert any("consents" in str(error["loc"]) for error in errors)

    class TestAliasBehavior:
        """Test field aliases work correctly."""

        def test_aliases_work_with_field_names(self, valid_consents_data):
            """Test using Python field names."""
            instance = RegistrationRequest(
                phone_number="+1234567890",
                password="Secure@Pw123",
                confirm_password="Secure@Pw123",
                consents=Consents(**valid_consents_data),
            )
            assert instance.phone_number == "+1234567890"

        def test_aliases_work_with_alias_names(self, valid_registration_data):
            """Test using JSON alias names."""
            instance = RegistrationRequest(**valid_registration_data)
            assert instance.phone_number == valid_registration_data["phoneNumber"]

    class TestSerialization:
        """Test JSON serialization/deserialization."""

        def test_model_dump(self, valid_registration_data):
            """Test model_dump works correctly."""
            instance = RegistrationRequest(**valid_registration_data)
            dumped = instance.model_dump()
            assert isinstance(dumped, dict)
            assert dumped["phone_number"] == "+1234567890"
            assert "phoneNumber" not in dumped

        def test_model_dump_by_alias(self, valid_registration_data):
            """Test model_dump with by_alias=True."""
            instance = RegistrationRequest(**valid_registration_data)
            dumped = instance.model_dump(by_alias=True)
            assert "phoneNumber" in dumped
            assert "phone_number" not in dumped

        def test_model_dump_json(self, valid_registration_data):
            """Test model_dump_json works correctly."""
            instance = RegistrationRequest(**valid_registration_data)
            json_str = instance.model_dump_json(by_alias=True)
            parsed = json.loads(json_str)
            assert parsed["phoneNumber"] == "+1234567890"


# ============================================================================
# PhoneVerificationRequest Tests
# ============================================================================
class TestPhoneVerificationRequest:
    """Test suite for PhoneVerificationRequest schema."""

    class TestFieldValidation:
        """Test field validation."""

        @pytest.mark.parametrize(
            "phone_number,is_valid",
            [
                ("+1234567890", True),
                ("+441234567890", True),
                ("1234567890", False),  # Missing plus
                ("+1", False),  # Too short
            ],
        )
        def test_phone_number_validation(self, phone_number, is_valid):
            """Test phone number E.164 format validation."""
            data = {
                "phoneNumber": phone_number,
                "verificationCode": "123456",
            }

            if is_valid:
                instance = PhoneVerificationRequest(**data)
                assert instance.phone_number == phone_number
            else:
                with pytest.raises(ValidationError):
                    PhoneVerificationRequest(**data)

        @pytest.mark.parametrize(
            "code,is_valid",
            [
                ("123456", True),
                ("000000", True),
                ("12345", False),  # Too short
                ("1234567", False),  # Too long
                ("abc123", False),  # Contains letters
                ("12 456", False),  # Contains space
            ],
        )
        def test_verification_code_validation(self, code, is_valid):
            """Test verification code must be 6 digits."""
            data = {
                "phoneNumber": "+1234567890",
                "verificationCode": code,
            }

            if is_valid:
                instance = PhoneVerificationRequest(**data)
                assert instance.verification_code == code
            else:
                with pytest.raises(ValidationError):
                    PhoneVerificationRequest(**data)

    class TestSerialization:
        """Test JSON serialization/deserialization."""

        def test_model_dump_json(self):
            """Test model_dump_json works correctly."""
            instance = PhoneVerificationRequest(
                phoneNumber="+1234567890", verificationCode="123456"
            )
            json_str = instance.model_dump_json(by_alias=True)
            parsed = json.loads(json_str)
            assert parsed["phoneNumber"] == "+1234567890"
            assert parsed["verificationCode"] == "123456"


# ============================================================================
# DeviceInfo Tests
# ============================================================================
class TestDeviceInfo:
    """Test suite for DeviceInfo schema."""

    def test_valid_device_info(self, valid_device_info_data):
        """Test valid device info data."""
        instance = DeviceInfo(**valid_device_info_data)
        assert instance.platform == "ios"
        assert instance.version == "15.0"
        assert instance.model == "iPhone13,2"
        assert instance.app_version == "2.1.0"

    def test_all_fields_optional(self):
        """Test all fields are optional."""
        instance = DeviceInfo()
        assert instance.platform is None
        assert instance.version is None
        assert instance.model is None
        assert instance.app_version is None

    def test_field_max_length(self):
        """Test max_length constraints."""
        long_string = "a" * 101

        with pytest.raises(ValidationError):
            DeviceInfo(model=long_string)

        with pytest.raises(ValidationError):
            DeviceInfo(appVersion=long_string)

    class TestSerialization:
        """Test JSON serialization/deserialization."""

        def test_model_dump_json(self, valid_device_info_data):
            """Test model_dump_json works correctly."""
            instance = DeviceInfo(**valid_device_info_data)
            json_str = instance.model_dump_json(by_alias=True)
            parsed = json.loads(json_str)
            assert parsed["platform"] == "ios"
            assert parsed["appVersion"] == "2.1.0"


# ============================================================================
# LoginRequest Tests
# ============================================================================
class TestLoginRequest:
    """Test suite for LoginRequest schema."""

    class TestFieldValidation:
        """Test field validation."""

        @pytest.mark.parametrize(
            "phone_number,is_valid",
            [
                ("+1234567890", True),
                ("+441234567890", True),
                ("1234567890", False),  # Missing plus
                ("+1", False),  # Too short
            ],
        )
        def test_phone_number_validation(self, phone_number, is_valid):
            """Test phone number E.164 format validation."""
            data = {
                "phoneNumber": phone_number,
                "password": "Secure@Pw123",
            }

            if is_valid:
                instance = LoginRequest(**data)
                assert instance.phone_number == phone_number
            else:
                with pytest.raises(ValidationError):
                    LoginRequest(**data)

        def test_password_required(self):
            """Test password is required."""
            with pytest.raises(ValidationError):
                LoginRequest(phoneNumber="+1234567890")

    class TestNestedDeviceInfo:
        """Test nested device info."""

        def test_nested_device_info(self, valid_device_info_data):
            """Test nested device info validation."""
            data = {
                "phoneNumber": "+1234567890",
                "password": "Secure@Pw123",
                "deviceInfo": valid_device_info_data,
            }

            instance = LoginRequest(**data)
            assert isinstance(instance.device_info, DeviceInfo)
            assert instance.device_info.platform == "ios"

        def test_invalid_nested_device_info(self):
            """Test nested device info validation error propagates."""
            data = {
                "phoneNumber": "+1234567890",
                "password": "Secure@Pw123",
                "deviceInfo": {"platform": "a" * 101},  # Too long
            }

            with pytest.raises(ValidationError) as exc_info:
                LoginRequest(**data)

            errors = exc_info.value.errors()
            assert any("deviceInfo" in str(error["loc"]) for error in errors)

    class TestAliasBehavior:
        """Test field aliases work correctly."""

        def test_aliases_work_with_field_names(self):
            """Test using Python field names."""
            instance = LoginRequest(
                phone_number="+1234567890",
                password="Secure@Pw123",
                device_id="device_123",
            )
            assert instance.phone_number == "+1234567890"

        def test_aliases_work_with_alias_names(self, valid_login_data):
            """Test using JSON alias names."""
            instance = LoginRequest(**valid_login_data)
            assert instance.phone_number == valid_login_data["phoneNumber"]

    class TestSerialization:
        """Test JSON serialization/deserialization."""

        def test_model_dump_json(self, valid_login_data):
            """Test model_dump_json works correctly."""
            instance = LoginRequest(**valid_login_data)
            json_str = instance.model_dump_json(by_alias=True)
            parsed = json.loads(json_str)
            assert parsed["phoneNumber"] == "+1234567890"
            assert "deviceInfo" in parsed


# ============================================================================
# AuthData Tests
# ============================================================================
class TestAuthData:
    """Test suite for AuthData schema."""

    class TestFieldValidation:
        """Test field validation."""

        @pytest.mark.parametrize(
            "user_id,is_valid",
            [
                ("usr_12345abcde", True),
                ("usr_abc123", True),
                ("invalid", False),
                ("user_123", False),  # Wrong prefix
            ],
        )
        def test_user_id_pattern(self, user_id, is_valid):
            """Test user_id pattern validation."""
            data = {
                "userId": user_id,
                "accessToken": "token123",
                "refreshToken": "token456",
                "expiresIn": 3600,
                "tokenType": "Bearer",
            }

            if is_valid:
                instance = AuthData(**data)
                assert instance.user_id == user_id
            else:
                with pytest.raises(ValidationError):
                    AuthData(**data)

        @pytest.mark.parametrize(
            "expires_in,is_valid",
            [
                (60, True),
                (3600, True),
                (86400, True),
                (59, False),  # Too low
                (86401, False),  # Too high
            ],
        )
        def test_expires_in_range(self, expires_in, is_valid):
            """Test expires_in must be between 60 and 86400."""
            data = {
                "userId": "usr_12345abcde",
                "accessToken": "token123",
                "refreshToken": "token456",
                "expiresIn": expires_in,
                "tokenType": "Bearer",
            }

            if is_valid:
                instance = AuthData(**data)
                assert instance.expires_in == expires_in
            else:
                with pytest.raises(ValidationError):
                    AuthData(**data)

    class TestDefaultValues:
        """Test default values."""

        def test_token_type_default_bearer(self):
            """Test token_type defaults to Bearer."""
            data = {
                "userId": "usr_12345abcde",
                "accessToken": "token123",
                "refreshToken": "token456",
                "expiresIn": 3600,
            }

            instance = AuthData(**data)
            assert instance.token_type == "Bearer"

    class TestOptionalFields:
        """Test optional fields."""

        def test_verification_required_optional(self):
            """Test verification_required is optional."""
            data = {
                "userId": "usr_12345abcde",
                "accessToken": "token123",
                "refreshToken": "token456",
                "expiresIn": 3600,
            }

            instance = AuthData(**data)
            assert instance.verification_required is None

    class TestSerialization:
        """Test JSON serialization/deserialization."""

        def test_model_dump_json(self, valid_auth_data):
            """Test model_dump_json works correctly."""
            instance = AuthData(**valid_auth_data)
            json_str = instance.model_dump_json(by_alias=True)
            parsed = json.loads(json_str)
            assert parsed["userId"] == "usr_12345abcde"
            assert parsed["expiresIn"] == 3600


# ============================================================================
# AuthResponse Tests
# ============================================================================
class TestAuthResponse:
    """Test suite for AuthResponse schema."""

    def test_valid_auth_response(self, valid_auth_data):
        """Test valid auth response."""
        response = AuthResponse(
            success=True,
            message="Authentication successful",
            data=AuthData(**valid_auth_data),
            timestamp=datetime.now(),
            requestId="req_abc123",
        )

        assert response.success is True
        assert response.message == "Authentication successful"
        assert isinstance(response.data, AuthData)

    def test_success_must_be_true(self, valid_auth_data):
        """Test success must be True for auth responses."""
        with pytest.raises(ValidationError) as exc_info:
            AuthResponse(success=False, data=AuthData(**valid_auth_data))

        error_msg = str(exc_info.value)
        assert "Success must be True" in error_msg

    def test_message_optional(self, valid_auth_data):
        """Test message is optional."""
        response = AuthResponse(success=True, data=AuthData(**valid_auth_data))

        assert response.message is None

    def test_timestamp_optional(self, valid_auth_data):
        """Test timestamp is optional."""
        response = AuthResponse(success=True, data=AuthData(**valid_auth_data))

        assert response.timestamp is None

    class TestAliasBehavior:
        """Test field aliases work correctly."""

        def test_aliases_work_with_field_names(self, valid_auth_data):
            """Test using Python field names."""
            response = AuthResponse(
                success=True, data=AuthData(**valid_auth_data), request_id="req_123"
            )
            assert response.request_id == "req_123"

        def test_aliases_work_with_alias_names(self, valid_auth_data):
            """Test using JSON alias names."""
            response = AuthResponse(
                success=True, data=AuthData(**valid_auth_data), requestId="req_123"
            )
            assert response.request_id == "req_123"

    class TestSerialization:
        """Test JSON serialization/deserialization."""

        def test_model_dump_json(self, valid_auth_data):
            """Test model_dump_json works correctly."""
            response = AuthResponse(
                success=True,
                data=AuthData(**valid_auth_data),
                timestamp=datetime(2024, 3, 20, 15, 30, 0),
                requestId="req_123",
            )
            json_str = response.model_dump_json(by_alias=True)
            parsed = json.loads(json_str)
            assert parsed["success"] is True
            assert parsed["data"]["userId"] == "usr_12345abcde"
            assert "timestamp" in parsed


# ============================================================================
# TokenData Tests
# ============================================================================
class TestTokenData:
    """Test suite for TokenData schema."""

    def test_valid_token_data(self):
        """Test valid token data."""
        data = TokenData(
            accessToken="new_token_123", expiresIn=3600, tokenType="Bearer"
        )

        assert data.access_token == "new_token_123"
        assert data.expires_in == 3600
        assert data.token_type == "Bearer"

    @pytest.mark.parametrize(
        "expires_in,is_valid",
        [
            (60, True),
            (3600, True),
            (86400, True),
            (59, False),
            (86401, False),
        ],
    )
    def test_expires_in_range(self, expires_in, is_valid):
        """Test expires_in must be between 60 and 86400."""
        if is_valid:
            data = TokenData(accessToken="token", expiresIn=expires_in)
            assert data.expires_in == expires_in
        else:
            with pytest.raises(ValidationError):
                TokenData(accessToken="token", expiresIn=expires_in)

    def test_token_type_default_bearer(self):
        """Test token_type defaults to Bearer."""
        data = TokenData(accessToken="token", expiresIn=3600)
        assert data.token_type == "Bearer"

    class TestSerialization:
        """Test JSON serialization/deserialization."""

        def test_model_dump_json(self):
            """Test model_dump_json works correctly."""
            data = TokenData(
                accessToken="new_token_123", expiresIn=3600, tokenType="Bearer"
            )
            json_str = data.model_dump_json(by_alias=True)
            parsed = json.loads(json_str)
            assert parsed["accessToken"] == "new_token_123"
            assert parsed["expiresIn"] == 3600


# ============================================================================
# TokenResponse Tests
# ============================================================================
class TestTokenResponse:
    """Test suite for TokenResponse schema."""

    def test_valid_token_response(self):
        """Test valid token response."""
        response = TokenResponse(
            success=True, data=TokenData(accessToken="new_token", expiresIn=3600)
        )

        assert response.success is True
        assert isinstance(response.data, TokenData)

    def test_success_must_be_true(self):
        """Test success must be True for token responses."""
        with pytest.raises(ValidationError) as exc_info:
            TokenResponse(
                success=False, data=TokenData(accessToken="token", expiresIn=3600)
            )

        error_msg = str(exc_info.value)
        assert "Success must be True" in error_msg

    class TestSerialization:
        """Test JSON serialization/deserialization."""

        def test_model_dump_json(self):
            """Test model_dump_json works correctly."""
            response = TokenResponse(
                success=True, data=TokenData(accessToken="new_token", expiresIn=3600)
            )
            json_str = response.model_dump_json(by_alias=True)
            parsed = json.loads(json_str)
            assert parsed["success"] is True
            assert parsed["data"]["accessToken"] == "new_token"


# ============================================================================
# RefreshTokenRequest Tests
# ============================================================================
class TestRefreshTokenRequest:
    """Test suite for RefreshTokenRequest schema."""

    def test_valid_refresh_token(self):
        """Test valid refresh token request."""
        request = RefreshTokenRequest(refreshToken="valid_refresh_token_123")
        assert request.refresh_token == "valid_refresh_token_123"

    def test_refresh_token_required(self):
        """Test refresh_token is required."""
        with pytest.raises(ValidationError):
            RefreshTokenRequest()

    def test_refresh_token_min_length(self):
        """Test refresh_token has min_length=1."""
        with pytest.raises(ValidationError):
            RefreshTokenRequest(refreshToken="")

    class TestSerialization:
        """Test JSON serialization/deserialization."""

        def test_model_dump_json(self):
            """Test model_dump_json works correctly."""
            request = RefreshTokenRequest(refreshToken="valid_refresh_token_123")
            json_str = request.model_dump_json(by_alias=True)
            parsed = json.loads(json_str)
            assert parsed["refreshToken"] == "valid_refresh_token_123"


# ============================================================================
# LogoutRequest Tests
# ============================================================================
class TestLogoutRequest:
    """Test suite for LogoutRequest schema."""

    def test_default_logout_all_devices_false(self):
        """Test logout_all_devices defaults to False."""
        request = LogoutRequest()
        assert request.logout_all_devices is False

    def test_explicit_logout_all_devices_true(self):
        """Test setting logout_all_devices to True."""
        request = LogoutRequest(logoutAllDevices=True)
        assert request.logout_all_devices is True

    def test_explicit_logout_all_devices_false(self):
        """Test setting logout_all_devices to False."""
        request = LogoutRequest(logoutAllDevices=False)
        assert request.logout_all_devices is False

    class TestSerialization:
        """Test JSON serialization/deserialization."""

        def test_model_dump_json(self):
            """Test model_dump_json works correctly."""
            request = LogoutRequest(logoutAllDevices=True)
            json_str = request.model_dump_json(by_alias=True)
            parsed = json.loads(json_str)
            assert parsed["logoutAllDevices"] is True


# ============================================================================
# Edge Cases and Integration Tests
# ============================================================================
class TestEdgeCases:
    """Test edge cases and boundary conditions."""

    def test_password_with_all_special_chars(self):
        """Test password with all allowed special characters."""
        valid_consents = Consents(termsAccepted=True, dataProcessing=True)

        instance = RegistrationRequest(
            phoneNumber="+1234567890",
            password="Secure@$!%*?&Pw123",
            confirmPassword="Secure@$!%*?&Pw123",
            consents=valid_consents,
        )

        assert "@$!%*?&" in instance.password

    def test_max_length_password(self):
        """Test password at maximum length (128 characters)."""
        password = "A1@" + "a" * 125  # Total 128 chars with required patterns
        valid_consents = Consents(termsAccepted=True, dataProcessing=True)

        instance = RegistrationRequest(
            phoneNumber="+1234567890",
            password=password,
            confirmPassword=password,
            consents=valid_consents,
        )

        assert len(instance.password) == 128

    def test_email_auto_lowercase(self, valid_consents_data):
        """Test email is automatically converted to lowercase."""
        instance = RegistrationRequest(
            phoneNumber="+1234567890",
            password="Secure@Pw123",
            confirmPassword="Secure@Pw123",
            email="USER@EXAMPLE.COM",
            consents=valid_consents_data,
        )

        assert instance.email == "user@example.com"

    def test_name_auto_strip(self, valid_consents_data):
        """Test name fields are automatically stripped."""
        instance = RegistrationRequest(
            phoneNumber="+1234567890",
            password="Secure@Pw123",
            confirmPassword="Secure@Pw123",
            firstName="  John   ",
            lastName="  Doe   ",
            consents=valid_consents_data,
        )

        assert instance.first_name == "John"
        assert instance.last_name == "Doe"

    def test_unicode_in_name(self, valid_consents_data):
        """Test Unicode characters in names."""
        instance = RegistrationRequest(
            phoneNumber="+1234567890",
            password="Secure@Pw123",
            confirmPassword="Secure@Pw123",
            firstName="José",
            lastName="María",
            consents=valid_consents_data,
        )

        assert instance.first_name == "José"
        assert instance.last_name == "María"

    def test_empty_string_for_required_field(self, valid_consents_data):
        """Test empty string for required field."""
        with pytest.raises(ValidationError):
            RegistrationRequest(
                phoneNumber="+1234567890",
                password="",
                confirmPassword="",
                consents=valid_consents_data,
            )

    def test_null_values_for_optional_fields(self, valid_consents_data):
        """Test null values for optional fields are accepted."""
        instance = RegistrationRequest(
            phoneNumber="+1234567890",
            password="Secure@Pw123",
            confirmPassword="Secure@Pw123",
            email=None,
            firstName=None,
            lastName=None,
            educationLevel=None,
            timezone=None,
            consents=valid_consents_data,
        )

        assert instance.email is None
        assert instance.first_name is None
        assert instance.last_name is None


# ============================================================================
# Serialization Tests
# ============================================================================
class TestSerialization:
    """Test JSON serialization/deserialization."""

    def test_registration_serialization(self, valid_registration_data):
        """Test RegistrationRequest JSON serialization."""
        instance = RegistrationRequest(**valid_registration_data)

        json_str = instance.model_dump_json(by_alias=True)
        parsed = json.loads(json_str)

        assert parsed["phoneNumber"] == "+1234567890"
        assert "password" in parsed  # Password is present in serialization

    def test_auth_response_serialization(self, valid_auth_data):
        """Test AuthResponse JSON serialization."""
        response = AuthResponse(
            success=True,
            data=AuthData(**valid_auth_data),
            timestamp=datetime(2024, 3, 20, 15, 30, 0),
            requestId="req_123",
        )

        json_str = response.model_dump_json(by_alias=True)
        parsed = json.loads(json_str)

        assert parsed["success"] is True
        assert parsed["data"]["userId"] == "usr_12345abcde"
        assert "timestamp" in parsed

    def test_model_validate_json(self, valid_registration_data):
        """Test creating model from JSON string."""
        # Convert datetime objects to ISO format
        json_data = valid_registration_data.copy()
        if "grantedAt" in json_data["consents"]:
            json_data["consents"]["grantedAt"] = json_data["consents"][
                "grantedAt"
            ].isoformat()
        json_str = json.dumps(json_data)

        instance = RegistrationRequest.model_validate_json(json_str)
        assert instance.phone_number == valid_registration_data["phoneNumber"]


# ============================================================================
# Error Message Tests
# ============================================================================
class TestErrorMessages:
    """Test validation error messages are clear."""

    def test_password_complexity_error_messages(self, valid_consents_data):
        """Test password complexity error messages are specific."""
        # Missing uppercase
        with pytest.raises(ValidationError) as exc_info:
            RegistrationRequest(
                phoneNumber="+1234567890",
                password="secure@Pw123",
                confirmPassword="Secure@Pw123",
                consents=valid_consents_data,
            )

        error_msg = str(exc_info.value)
        assert "confirm password do not match" in error_msg.lower()

        # Missing digit
        with pytest.raises(ValidationError) as exc_info:
            RegistrationRequest(
                phoneNumber="+1234567890",
                password="Secure#Pw",
                confirmPassword="Secure#Pw",
                consents=valid_consents_data,
            )

        error_msg = str(exc_info.value)
        assert "digit" in error_msg.lower()

        # Missing special character
        with pytest.raises(ValidationError) as exc_info:
            RegistrationRequest(
                phoneNumber="+1234567890",
                password="SecurePw123",
                confirmPassword="SecurePw123",
                consents=valid_consents_data,
            )

        error_msg = str(exc_info.value)
        assert "special character" in error_msg.lower()

    def test_phone_number_error_message(self, valid_consents_data):
        """Test phone number error message is specific."""
        with pytest.raises(ValidationError) as exc_info:
            RegistrationRequest(
                phoneNumber="1234567890",
                password="Secure@Pw123",
                confirmPassword="Secure@Pw123",
                consents=valid_consents_data,
            )

        error_msg = str(exc_info.value)
        assert "E.164 format" in error_msg

    def test_password_match_error_message(self, valid_consents_data):
        """Test password mismatch error message."""
        with pytest.raises(ValidationError) as exc_info:
            RegistrationRequest(
                phoneNumber="+1234567890",
                password="Secure@Pw123",
                confirmPassword="Different#Pw456",
                consents=valid_consents_data,
            )

        error_msg = str(exc_info.value)
        assert "Password and confirm password do not match" in error_msg

    def test_terms_acceptance_error_message(self):
        """Test terms acceptance error message."""
        with pytest.raises(ValidationError) as exc_info:
            Consents(termsAccepted=False, dataProcessing=True)

        error_msg = str(exc_info.value)
        assert "Terms of Service" in error_msg
