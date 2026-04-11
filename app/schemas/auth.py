"""
Authentication Pydantic Schemas for EduLearn API
This module contains schemas for user authentication and account management:
- Registration with phone number and password
- Phone verification
- Login with credentials
- Token refresh and logout

Usage Examples:
    # Registration request
    register_request = RegistrationRequest(
        phoneNumber="+1234567890",
        password="Secure@Pw123",
        confirmPassword="Secure@Pw123",
        email="user@example.com",
        firstName="John",
        lastName="Doe",
        educationLevel="college",
        consents=Consents(
            termsAccepted=True,
            dataProcessing=True,
            marketing=False
        )
    )

    # Login request
    login_request = LoginRequest(
        phoneNumber="+1234567890",
        password="Secure@Pw123",
        deviceId="device_abc123"
    )

    # Auth response
    auth_response = AuthResponse(
        success=True,
        data=AuthData(
            userId="usr_12345abcde",
            accessToken="eyJhbGciOiJIUzI1NiIs...",
            refreshToken="eyJhbGciOiJIUzI1NiIs...",
            expiresIn=3600,
            tokenType="Bearer",
            verificationRequired=False
        )
    )
"""

import re
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


# ============================================================================
# Registration Schemas
# ============================================================================
class Consents(BaseModel):
    """User consent preferences for data processing and marketing."""

    terms_accepted: bool = Field(
        ...,
        alias="termsAccepted",
        description="Acceptance of the Terms of Service (must be true)",
        examples=[True],
    )
    data_processing: bool = Field(
        ...,
        alias="dataProcessing",
        description="Consent to process personal data per the Privacy Policy",
        examples=[True],
    )
    marketing: bool = Field(
        False,
        description="Consent to receive marketing communications",
        examples=[False, True],
    )
    granted_at: datetime | None = Field(
        None, alias="grantedAt", description="Timestamp when consents were granted"
    )

    @field_validator("terms_accepted")
    @classmethod
    def terms_must_be_accepted(cls, v: bool) -> bool:
        """Enforce that terms must be accepted."""
        if not v:
            raise ValueError("You must accept the Terms of Service to register")
        return v

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "termsAccepted": True,
                "dataProcessing": True,
                "marketing": False,
            }
        },
        populate_by_name=True,
    )


class RegistrationRequest(BaseModel):
    """
    User registration request schema.
    Creates a new user account with phone number authentication.
    Phone verification is required before full account access.
    """

    phone_number: str = Field(
        ...,
        alias="phoneNumber",
        max_length=15,
        description="Phone number in E.164 format (max 15 digits including +)",
        examples=["+1234567890", "+441234567890"],
    )
    password: str = Field(
        ...,
        description="Password must contain uppercase, lowercase, digit, and special character (@$!%*?&)",
        min_length=8,
        max_length=128,
    )
    confirm_password: str = Field(
        ...,
        alias="confirmPassword",
        description="Must match the password field",
        min_length=8,
        max_length=128,
    )
    email: str | None = Field(
        None,
        description="Optional email address for account recovery",
        max_length=254,
        examples=["student@example.com"],
    )
    first_name: str | None = Field(
        None,
        alias="firstName",
        description="User's first name",
        min_length=1,
        max_length=50,
        examples=["John", "Maria"],
    )
    last_name: str | None = Field(
        None,
        alias="lastName",
        description="User's last name",
        min_length=1,
        max_length=50,
        examples=["Doe", "Garcia"],
    )
    education_level: str | None = Field(
        None,
        alias="educationLevel",
        description="Current education level",
        examples=["high_school", "college", "graduate", "professional"],
    )
    exam_type: str = Field(
        "NONE",
        alias="examType",
        description="Exam type the user is preparing for",
        examples=["TOEFL", "IGCSE", "SAT", "ACT", "GRE", "GMAT", "IELTS", "NONE"],
    )
    preferred_language: str = Field(
        "en",
        alias="preferredLanguage",
        description="Preferred language for the interface",
        examples=["en", "es", "fr", "zh", "ar"],
    )
    timezone: str | None = Field(
        "Africa/Addis_Ababa",
        description="IANA timezone identifier",
        examples=["America/New_York", "Europe/London", "Asia/Tokyo"],
        pattern=r"^[A-Za-z_]+/[A-Za-z_]+$",
    )
    consents: Consents = Field(
        ..., description="User consents for data processing and marketing"
    )

    @field_validator("phone_number")
    @classmethod
    def validate_phone_number(cls, v: str) -> str:
        """Validate phone number format and clean it."""
        # Remove any whitespace
        v = v.strip()

        # Validate E.164 format
        pattern = r"^\+[1-9]\d{1,14}$"
        if not re.match(pattern, v):
            raise ValueError("Phone number must be in E.164 format (e.g., +1234567890)")

        return v

    @field_validator("password")
    @classmethod
    def validate_password_strength(cls, v: str) -> str:
        """
        Validate password strength according to NIST guidelines.

        Requirements:
        - At least 8 characters
        - Contains uppercase letter
        - Contains lowercase letter
        - Contains digit
        - Contains special character (@$!%*?&)
        """
        if len(v) < 8:
            raise ValueError("Password must be at least 8 characters long")

        if len(v) > 128:
            raise ValueError("Password must not exceed 128 characters")

        if not re.search(r"[A-Z]", v):
            raise ValueError("Password must contain at least one uppercase letter")

        if not re.search(r"[a-z]", v):
            raise ValueError("Password must contain at least one lowercase letter")

        if not re.search(r"\d", v):
            raise ValueError("Password must contain at least one digit")

        if not re.search(r"[@$!%*?&]", v):
            raise ValueError(
                "Password must contain at least one special character (@$!%*?&)"
            )

        # Check for common patterns (simplified)
        common_patterns = ["password", "123456", "qwerty", "admin"]
        if any(pattern in v.lower() for pattern in common_patterns):
            raise ValueError(
                "Password contains common patterns that are easily guessable"
            )

        return v

    @field_validator("email")
    @classmethod
    def validate_email(cls, v: str | None) -> str | None:
        """Validate email format if provided."""
        if v is None:
            return v

        # Basic email validation
        email_pattern = r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$"
        if not re.match(email_pattern, v):
            raise ValueError("Invalid email format")

        return v.lower()

    @field_validator("first_name", "last_name")
    @classmethod
    def validate_name(cls, v: str | None) -> str | None:
        """Validate name fields for allowed characters."""
        if v is None:
            return v

        # Allow letters, spaces, hyphens, and apostrophes
        name_pattern = r"^[\w\s\-']+$"
        if not re.match(name_pattern, v):
            raise ValueError(
                "Name can only contain letters, spaces, hyphens, and apostrophes"
            )

        return v.strip()

    @field_validator("preferred_language")
    @classmethod
    def validate_language(cls, v: str) -> str:
        """Validate preferred language code."""
        allowed = ["en", "es", "fr", "zh", "ar"]
        if v not in allowed:
            raise ValueError(f"Language must be one of: {', '.join(allowed)}")
        return v

    @field_validator("education_level")
    @classmethod
    def validate_education_level(cls, v: str | None) -> str | None:
        """Validate education level value."""
        if v is None:
            return v

        allowed = ["high_school", "college", "graduate", "professional"]
        if v not in allowed:
            raise ValueError(f"Education level must be one of: {', '.join(allowed)}")
        return v

    @model_validator(mode="after")
    def validate_password_match(self) -> "RegistrationRequest":
        """Ensure password and confirm_password match."""
        if self.password != self.confirm_password:
            raise ValueError("Password and confirm password do not match")
        return self

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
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
                "consents": {
                    "termsAccepted": True,
                    "dataProcessing": True,
                    "marketing": False,
                },
            }
        },
        populate_by_name=True,
    )


class PhoneVerificationRequest(BaseModel):
    """Phone number verification request."""

    phone_number: str = Field(
        ...,
        alias="phoneNumber",
        description="Phone number in E.164 format used during registration",
        examples=["+1234567890"],
    )
    verification_code: str = Field(
        ...,
        alias="verificationCode",
        description="6-digit verification code from SMS",
        min_length=6,
        max_length=6,
        examples=["123456"],
    )

    @field_validator("phone_number")
    @classmethod
    def validate_phone_number(cls, v: str) -> str:
        """Validate phone number format."""
        v = v.strip()
        pattern = r"^\+[1-9]\d{1,14}$"
        if not re.match(pattern, v):
            raise ValueError("Phone number must be in E.164 format (e.g., +1234567890)")
        return v

    @field_validator("verification_code")
    @classmethod
    def validate_verification_code(cls, v: str) -> str:
        """Validate verification code format."""
        if not v.isdigit():
            raise ValueError("Verification code must contain only digits")
        if len(v) != 6:
            raise ValueError("Verification code must be exactly 6 digits")
        return v

    model_config = ConfigDict(
        json_schema_extra={
            "example": {"phoneNumber": "+1234567890", "verificationCode": "123456"}
        },
        populate_by_name=True,
    )


# ============================================================================
# Login Schemas
# ============================================================================
class DeviceInfo(BaseModel):
    """Device information for session tracking."""

    platform: str | None = Field(
        None,
        description="Device platform",
        examples=["ios", "android", "web"],
        max_length=20,
    )
    version: str | None = Field(
        None,
        description="OS version",
        max_length=20,
        examples=["15.0", "12", "Windows 11"],
    )
    model: str | None = Field(
        None,
        description="Device model",
        max_length=100,
        examples=["iPhone13,2", "Samsung Galaxy S21"],
    )
    app_version: str | None = Field(
        None,
        alias="appVersion",
        description="App version",
        max_length=20,
        examples=["2.1.0", "1.0.0"],
    )

    model_config = ConfigDict(populate_by_name=True)


class LoginRequest(BaseModel):
    """User login request schema."""

    phone_number: str = Field(
        ...,
        alias="phoneNumber",
        description="Registered phone number in E.164 format",
        examples=["+1234567890"],
    )
    password: str = Field(..., description="Account password", min_length=1)
    device_id: str | None = Field(
        None,
        alias="deviceId",
        description="Unique device identifier for session tracking",
        max_length=128,
        examples=["device_abc123", "f47ac10b-58cc-4372-a567-0e02b2c3d479"],
    )
    device_info: DeviceInfo | None = Field(
        None, alias="deviceInfo", description="Detailed device information"
    )

    @field_validator("phone_number")
    @classmethod
    def validate_phone_number(cls, v: str) -> str:
        """Validate phone number format."""
        v = v.strip()
        pattern = r"^\+[1-9]\d{1,14}$"
        if not re.match(pattern, v):
            raise ValueError("Phone number must be in E.164 format (e.g., +1234567890)")
        return v

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "phoneNumber": "+1234567890",
                "password": "Secure@Pw123",
                "deviceId": "device_abc123",
                "deviceInfo": {
                    "platform": "ios",
                    "version": "15.0",
                    "model": "iPhone13,2",
                    "appVersion": "2.1.0",
                },
            }
        },
        populate_by_name=True,
    )


# ============================================================================
# Authentication Response Schemas
# ============================================================================
class AuthData(BaseModel):
    """Authentication data returned on successful login/registration."""

    user_id: str = Field(
        ...,
        alias="userId",
        description="Unique user identifier which is UUID",
    )
    access_token: str = Field(
        ...,
        alias="accessToken",
        description="JWT access token (expires in 1 hour)",
        examples=["eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9..."],
    )
    refresh_token: str = Field(
        ...,
        alias="refreshToken",
        description="JWT refresh token (expires in 30 days)",
        examples=["eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9..."],
    )
    expires_in: int = Field(
        ...,
        alias="expiresIn",
        description="Access token lifetime in seconds",
        ge=60,
        le=86400,
        examples=[3600],
    )
    token_type: str = Field(
        "Bearer",
        alias="tokenType",
        description="Token type for Authorization header",
        examples=["Bearer"],
    )
    verification_required: bool | None = Field(
        None,
        alias="verificationRequired",
        description="True if phone or email verification is still pending",
        examples=[True, False],
    )

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "userId": "usr_12345abcde",
                "accessToken": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
                "refreshToken": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
                "expiresIn": 3600,
                "tokenType": "Bearer",
                "verificationRequired": False,
            }
        },
        populate_by_name=True,
    )


class AuthResponse(BaseModel):
    """Authentication response wrapper."""

    success: bool = Field(True, description="Indicates authentication success")
    message: str | None = Field(
        None,
        description="Optional success message",
        examples=[
            "Authentication successful",
            "User registered successfully. Verification required.",
        ],
    )
    data: AuthData = Field(..., description="Authentication data")
    timestamp: datetime | None = Field(None, description="Response timestamp")
    request_id: str | None = Field(
        None,
        alias="requestId",
        description="Unique request identifier",
        examples=["req_abc123def456"],
    )

    @field_validator("success")
    @classmethod
    def success_must_be_true(cls, v: bool) -> bool:
        """Ensure success is True for auth responses."""
        if not v:
            raise ValueError("Success must be True for authentication responses")
        return v

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "success": True,
                "message": "Authentication successful",
                "data": {
                    "userId": "usr_12345abcde",
                    "accessToken": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
                    "refreshToken": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
                    "expiresIn": 3600,
                    "tokenType": "Bearer",
                    "verificationRequired": False,
                },
                "timestamp": "2024-03-20T15:30:00Z",
                "requestId": "req_abc123def456",
            }
        },
        populate_by_name=True,
    )


class TokenData(BaseModel):
    """Token refresh response data."""

    access_token: str = Field(
        ...,
        alias="accessToken",
        description="New JWT access token",
        examples=["eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9..."],
    )
    expires_in: int = Field(
        ...,
        alias="expiresIn",
        description="Token lifetime in seconds",
        ge=60,
        le=86400,
        examples=[3600],
    )
    token_type: str = Field(
        "Bearer",
        alias="tokenType",
        description="Token type for Authorization header",
        examples=["Bearer"],
    )

    model_config = ConfigDict(populate_by_name=True)


class TokenResponse(BaseModel):
    """Token refresh response wrapper."""

    success: bool = Field(True, description="Indicates token refresh success")
    data: TokenData = Field(..., description="New token data")

    @field_validator("success")
    @classmethod
    def success_must_be_true(cls, v: bool) -> bool:
        """Ensure success is True for token responses."""
        if not v:
            raise ValueError("Success must be True for token refresh responses")
        return v

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "success": True,
                "data": {
                    "accessToken": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
                    "expiresIn": 3600,
                    "tokenType": "Bearer",
                },
            }
        },
        populate_by_name=True,
    )


class RefreshTokenRequest(BaseModel):
    """Refresh token request schema."""

    refresh_token: str = Field(
        ...,
        alias="refreshToken",
        description="Valid refresh token issued at login or last refresh",
        min_length=1,
    )

    model_config = ConfigDict(
        json_schema_extra={
            "example": {"refreshToken": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9..."}
        },
        populate_by_name=True,
    )


class LogoutRequest(BaseModel):
    """Logout request schema (optional)."""

    logout_all_devices: bool = Field(
        False,
        alias="logoutAllDevices",
        description="If true, logs out from all active sessions",
        examples=[False, True],
    )

    model_config = ConfigDict(
        json_schema_extra={"example": {"logoutAllDevices": False}},
        populate_by_name=True,
    )
