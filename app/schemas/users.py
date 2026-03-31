"""
User Profile Pydantic Schemas for EduLearn API
This module contains schemas for user profile management:
- User profile retrieval and updates
- User preferences and statistics
- Profile management with partial updates (PATCH)

Usage Examples:
    # Get user profile response
    profile = UserProfile(
        userId="usr_12345abcde",
        phoneNumber="+1234567890",
        phoneVerified=True,
        email="john.doe@example.com",
        emailVerified=True,
        firstName="John",
        lastName="Doe",
        educationLevel="college",
        examType="TOEFL",
        preferences=UserPreferences(
            language="en",
            notifications=True,
            dailyGoalMinutes=60
        ),
        stats=UserStats(
            coursesEnrolled=5,
            totalStudyTime=3240,
            currentStreak=7,
            totalPoints=1250
        )
    )

    # Partial profile update (PATCH)
    update = UserProfileUpdate(
        firstName="Johnathan",
        preferences=UserPreferencesUpdate(
            dailyGoalMinutes=120,
            notifications=False
        )
    )
"""

import re
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

# =============================================================================
# User Preferences Schemas
# =============================================================================


class UserPreferences(BaseModel):
    """User interface and notification preferences."""

    language: str = Field(
        "en",
        description="Preferred language for the interface",
        examples=["en", "es", "fr", "zh", "ar"],
    )
    notifications: bool = Field(
        False, description="Enable push notifications", examples=[True, False]
    )
    offline_downloads: bool = Field(
        True,
        alias="offlineDownloads",
        description="Allow offline content downloads",
        examples=[True, False],
    )
    study_reminders: bool = Field(
        False,
        alias="studyReminders",
        description="Enable daily study reminders",
        examples=[True, False],
    )
    daily_goal_minutes: int = Field(
        60,
        alias="dailyGoalMinutes",
        description="Daily study time goal in minutes",
        ge=0,
        le=480,
        examples=[30, 60, 120],
    )

    @field_validator("language")
    @classmethod
    def validate_language(cls, v: str) -> str:
        """Validate language code."""
        allowed = ["en", "es", "fr", "zh", "ar"]
        if v not in allowed:
            raise ValueError(f"Language must be one of: {', '.join(allowed)}")
        return v

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "language": "en",
                "notifications": True,
                "offlineDownloads": True,
                "studyReminders": True,
                "dailyGoalMinutes": 60,
            }
        },
        populate_by_name=True,
    )


class UserPreferencesUpdate(BaseModel):
    """Partial update schema for user preferences."""

    language: str | None = Field(
        None,
        description="Preferred language for the interface",
        examples=["en", "es", "fr", "zh", "ar"],
    )
    notifications: bool | None = Field(None, description="Enable push notifications")
    offline_downloads: bool | None = Field(
        None, alias="offlineDownloads", description="Allow offline content downloads"
    )
    study_reminders: bool | None = Field(
        None, alias="studyReminders", description="Enable daily study reminders"
    )
    daily_goal_minutes: int | None = Field(
        None,
        alias="dailyGoalMinutes",
        description="Daily study time goal in minutes",
        ge=0,
        le=480,
    )

    @field_validator("language")
    @classmethod
    def validate_language(cls, v: str | None) -> str | None:
        """Validate language code if provided."""
        if v is None:
            return v
        allowed = ["en", "es", "fr", "zh", "ar"]
        if v not in allowed:
            raise ValueError(f"Language must be one of: {', '.join(allowed)}")
        return v

    model_config = ConfigDict(populate_by_name=True)


# =============================================================================
# User Statistics Schemas
# =============================================================================


class UserStats(BaseModel):
    """User learning statistics and achievements."""

    courses_enrolled: int = Field(
        0,
        alias="coursesEnrolled",
        description="Number of courses enrolled",
        ge=0,
        examples=[5, 12, 0],
    )
    courses_completed: int = Field(
        0,
        alias="coursesCompleted",
        description="Number of courses completed",
        ge=0,
        examples=[2, 5, 0],
    )
    total_study_time: int = Field(
        0,
        alias="totalStudyTime",
        description="Total study time in minutes",
        ge=0,
        examples=[3240, 15000],
    )
    resources_accessed: int = Field(
        0,
        alias="resourcesAccessed",
        description="Number of resources accessed",
        ge=0,
        examples=[87, 250],
    )
    quizzes_taken: int = Field(
        0,
        alias="quizzesTaken",
        description="Number of quizzes taken",
        ge=0,
        examples=[23, 45],
    )
    average_score: float | None = Field(
        None,
        alias="averageScore",
        description="Average quiz score percentage",
        ge=0,
        le=100,
        examples=[78.5, 85.0],
    )
    current_streak: int = Field(
        0,
        alias="currentStreak",
        description="Consecutive days with study activity",
        ge=0,
        examples=[7, 14, 0],
    )
    longest_streak: int = Field(
        0,
        alias="longestStreak",
        description="Longest streak achieved",
        ge=0,
        examples=[15, 30],
    )
    total_points: int = Field(
        0,
        alias="totalPoints",
        description="Gamification points earned",
        ge=0,
        examples=[1250, 5000],
    )
    level: int = Field(
        1, description="User level based on points", ge=1, examples=[5, 12]
    )

    @field_validator("average_score")
    @classmethod
    def validate_average_score(cls, v: float | None) -> float | None:
        """Validate average score range."""
        if v is not None and (v < 0 or v > 100):
            raise ValueError("Average score must be between 0 and 100")
        return v

    @model_validator(mode="after")
    def validate_completion_rate(self) -> "UserStats":
        """Validate that completed courses don't exceed enrolled."""
        if self.courses_completed > self.courses_enrolled:
            raise ValueError("Completed courses cannot exceed enrolled courses")
        return self

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "coursesEnrolled": 5,
                "coursesCompleted": 2,
                "totalStudyTime": 3240,
                "resourcesAccessed": 87,
                "quizzesTaken": 23,
                "averageScore": 78.5,
                "currentStreak": 7,
                "longestStreak": 15,
                "totalPoints": 1250,
                "level": 5,
            }
        },
        populate_by_name=True,
    )


# =============================================================================
# User Profile Schemas
# =============================================================================


class UserProfile(BaseModel):
    """
    Complete user profile information.
    Includes personal details, preferences, and learning statistics.
    """

    user_id: str = Field(
        ...,
        alias="userId",
        description="Unique user identifier",
        pattern=r"^usr_[a-zA-Z0-9]+$",
        examples=["usr_12345abcde"],
    )
    phone_number: str = Field(
        ...,
        alias="phoneNumber",
        description="Phone number in E.164 format",
        examples=["+1234567890"],
    )
    phone_verified: bool = Field(
        ...,
        alias="phoneVerified",
        description="Whether phone number has been verified",
        examples=[True, False],
    )
    email: str | None = Field(
        None, description="Email address", examples=["john.doe@example.com"]
    )
    email_verified: bool = Field(
        False, alias="emailVerified", description="Whether email has been verified"
    )
    first_name: str | None = Field(
        None,
        alias="firstName",
        description="User's first name",
        examples=["John", "Maria"],
    )
    last_name: str | None = Field(
        None,
        alias="lastName",
        description="User's last name",
        examples=["Doe", "Garcia"],
    )
    display_name: str | None = Field(
        None,
        alias="displayName",
        description="Display name for public profiles and reviews",
        examples=["John D.", "EnglishLearner123"],
    )
    education_level: str | None = Field(
        None,
        alias="educationLevel",
        description="Current education level",
        examples=["high_school", "college", "graduate", "professional"],
    )
    exam_type: str | None = Field(
        None,
        alias="examType",
        description="Exam type the user is preparing for",
        examples=["TOEFL", "IGCSE", "SAT", "ACT", "GRE", "GMAT", "IELTS", "NONE"],
    )
    profile_image_url: str | None = Field(
        None,
        alias="profileImageUrl",
        description="URL to profile image",
        examples=["https://cdn.edulearn.com/profiles/usr_12345abcde.jpg"],
    )
    bio: str | None = Field(
        None,
        description="User biography",
        max_length=500,
        examples=["Passionate English learner aiming for TOEFL 100+"],
    )
    created_at: datetime = Field(
        ..., alias="createdAt", description="Account creation timestamp"
    )
    last_login: datetime | None = Field(
        None, alias="lastLogin", description="Last login timestamp"
    )
    preferences: UserPreferences = Field(
        default_factory=UserPreferences, description="User preferences"
    )
    stats: UserStats | None = Field(None, description="Learning statistics")

    @field_validator("phone_number")
    @classmethod
    def validate_phone_number(cls, v: str) -> str:
        """Validate phone number format."""
        pattern = r"^\+[1-9]\d{1,14}$"
        if not re.match(pattern, v):
            raise ValueError("Phone number must be in E.164 format")
        return v

    @field_validator("email")
    @classmethod
    def validate_email(cls, v: str | None) -> str | None:
        """Validate email format if provided."""
        if v is None:
            return v
        email_pattern = r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$"
        if not re.match(email_pattern, v):
            raise ValueError("Invalid email format")
        return v.lower()

    @field_validator("education_level")
    @classmethod
    def validate_education_level(cls, v: str | None) -> str | None:
        """Validate education level."""
        if v is None:
            return v
        allowed = ["high_school", "college", "graduate", "professional"]
        if v not in allowed:
            raise ValueError(f"Education level must be one of: {', '.join(allowed)}")
        return v

    @field_validator("exam_type")
    @classmethod
    def validate_exam_type(cls, v: str | None) -> str | None:
        """Validate exam type."""
        if v is None:
            return v
        allowed = [
            "TOEFL",
            "IGCSE",
            "SAT",
            "ACT",
            "GRE",
            "GMAT",
            "IELTS",
            "CUSTOM",
            "NONE",
        ]
        if v not in allowed:
            raise ValueError(f"Exam type must be one of: {', '.join(allowed)}")
        return v

    @property
    def full_name(self) -> str | None:
        """Computed property for full name."""
        if self.first_name and self.last_name:
            return f"{self.first_name} {self.last_name}"
        if self.first_name:
            return self.first_name
        if self.last_name:
            return self.last_name
        return None

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "userId": "usr_12345abcde",
                "phoneNumber": "+1234567890",
                "phoneVerified": True,
                "email": "john.doe@example.com",
                "emailVerified": True,
                "firstName": "John",
                "lastName": "Doe",
                "displayName": "John D.",
                "educationLevel": "college",
                "examType": "TOEFL",
                "profileImageUrl": "https://cdn.edulearn.com/profiles/usr_12345abcde.jpg",
                "bio": "Passionate English learner aiming for TOEFL 100+",
                "createdAt": "2024-01-15T10:30:00Z",
                "lastLogin": "2024-03-20T14:25:00Z",
                "preferences": {
                    "language": "en",
                    "notifications": True,
                    "offlineDownloads": True,
                    "studyReminders": True,
                    "dailyGoalMinutes": 60,
                },
                "stats": {
                    "coursesEnrolled": 5,
                    "coursesCompleted": 2,
                    "totalStudyTime": 3240,
                    "resourcesAccessed": 87,
                    "quizzesTaken": 23,
                    "averageScore": 78.5,
                    "currentStreak": 7,
                    "longestStreak": 15,
                    "totalPoints": 1250,
                    "level": 5,
                },
            }
        },
        populate_by_name=True,
    )


# =============================================================================
# User Profile Update Schemas (Partial Updates - PATCH)
# =============================================================================


class UserProfileUpdate(BaseModel):
    """
    Partial user profile update schema.
    All fields are optional to support PATCH operations.
    Only provided fields will be updated.
    """

    first_name: str | None = Field(
        None,
        alias="firstName",
        description="User's first name",
        min_length=1,
        max_length=50,
        examples=["Johnathan"],
    )
    last_name: str | None = Field(
        None,
        alias="lastName",
        description="User's last name",
        min_length=1,
        max_length=50,
        examples=["Smith"],
    )
    display_name: str | None = Field(
        None,
        alias="displayName",
        description="Display name for public profiles",
        min_length=1,
        max_length=50,
        examples=["John S.", "EnglishPro"],
    )
    email: str | None = Field(
        None,
        description="Email address (requires re-verification)",
        max_length=254,
        examples=["newemail@example.com"],
    )
    education_level: str | None = Field(
        None,
        alias="educationLevel",
        description="Current education level",
        examples=["graduate"],
    )
    exam_type: str | None = Field(
        None,
        alias="examType",
        description="Exam type being prepared for",
        examples=["GRE"],
    )
    profile_image_url: str | None = Field(
        None,
        alias="profileImageUrl",
        description="URL to profile image",
        max_length=500,
    )
    bio: str | None = Field(None, description="User biography", max_length=500)
    preferences: UserPreferencesUpdate | None = Field(
        None, description="User preferences to update"
    )

    @field_validator("first_name", "last_name", "display_name")
    @classmethod
    def validate_name(cls, v: str | None) -> str | None:
        """Validate name fields for allowed characters."""
        if v is None:
            return v
        # Allow letters, spaces, hyphens, apostrophes, and dots
        name_pattern = r"^[a-zA-Z\s\-'\.]+$"
        if not re.match(name_pattern, v):
            raise ValueError(
                "Name can only contain letters, spaces, hyphens, apostrophes, and dots"
            )
        return v.strip()

    @field_validator("email")
    @classmethod
    def validate_email(cls, v: str | None) -> str | None:
        """Validate email format if provided."""
        if v is None:
            return v
        email_pattern = r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$"
        if not re.match(email_pattern, v):
            raise ValueError("Invalid email format")
        return v.lower()

    @field_validator("education_level")
    @classmethod
    def validate_education_level(cls, v: str | None) -> str | None:
        """Validate education level."""
        if v is None:
            return v
        allowed = ["high_school", "college", "graduate", "professional"]
        if v not in allowed:
            raise ValueError(f"Education level must be one of: {', '.join(allowed)}")
        return v

    @field_validator("exam_type")
    @classmethod
    def validate_exam_type(cls, v: str | None) -> str | None:
        """Validate exam type."""
        if v is None:
            return v
        allowed = [
            "TOEFL",
            "IGCSE",
            "SAT",
            "ACT",
            "GRE",
            "GMAT",
            "IELTS",
            "CUSTOM",
            "NONE",
        ]
        if v not in allowed:
            raise ValueError(f"Exam type must be one of: {', '.join(allowed)}")
        return v

    @model_validator(mode="after")
    def validate_at_least_one_field(self) -> "UserProfileUpdate":
        """Ensure at least one field is provided for update."""
        # Check if any field is provided (not None)
        fields_provided = any(
            [
                self.first_name is not None,
                self.last_name is not None,
                self.display_name is not None,
                self.email is not None,
                self.education_level is not None,
                self.exam_type is not None,
                self.profile_image_url is not None,
                self.bio is not None,
                self.preferences is not None,
            ]
        )

        if not fields_provided:
            raise ValueError("At least one field must be provided for update")

        return self

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "firstName": "Johnathan",
                "lastName": "Smith",
                "displayName": "John S.",
                "educationLevel": "graduate",
                "examType": "GRE",
                "bio": "Preparing for GRE and graduate studies",
                "preferences": {
                    "language": "es",
                    "dailyGoalMinutes": 120,
                    "notifications": False,
                },
            }
        },
        populate_by_name=True,
    )


# =============================================================================
# User Device Management Schemas
# =============================================================================


class UserDevice(BaseModel):
    """User device information for session management."""

    device_id: str = Field(
        ...,
        alias="deviceId",
        description="Unique device identifier",
        examples=["device_abc123", "f47ac10b-58cc-4372-a567-0e02b2c3d479"],
    )
    platform: str | None = Field(
        None, description="Device platform", examples=["ios", "android", "web"]
    )
    model: str | None = Field(
        None, description="Device model", examples=["iPhone13,2", "Samsung Galaxy S21"]
    )
    os_version: str | None = Field(
        None,
        alias="osVersion",
        description="Operating system version",
        examples=["15.0", "12"],
    )
    app_version: str | None = Field(
        None, alias="appVersion", description="App version", examples=["2.1.0"]
    )
    push_token: str | None = Field(
        None,
        alias="pushToken",
        description="Push notification token",
        examples=["ExponentPushToken[xxxxxxxxxxxxxxxxxxxxxx]"],
    )
    fcm_token: str | None = Field(
        None,
        alias="fcmToken",
        description="Firebase Cloud Messaging token",
        examples=["fcm_abc123def456..."],
    )
    last_active: datetime = Field(
        ..., alias="lastActive", description="Last activity timestamp"
    )
    is_active: bool = Field(
        True, alias="isActive", description="Whether device is currently active"
    )

    model_config = ConfigDict(populate_by_name=True)


class UserDevicesResponse(BaseModel):
    """Response for user's active devices list."""

    success: bool = Field(True, description="Indicates operation success")
    devices: list[UserDevice] = Field(..., description="List of active devices")
    total_devices: int = Field(
        ..., alias="totalDevices", description="Total number of active devices", ge=0
    )

    model_config = ConfigDict(populate_by_name=True)
