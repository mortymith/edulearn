"""
Comprehensive test suite for User Profile Pydantic schemas

Test coverage includes:
- UserPreferences and UserPreferencesUpdate
- UserStats
- UserProfile
- UserProfileUpdate
- UserDevice and UserDevicesResponse
"""

import json
from datetime import datetime

import pytest
from app.schemas.users import (
    UserDevice,
    UserDevicesResponse,
    UserPreferences,
    UserPreferencesUpdate,
    UserProfile,
    UserProfileUpdate,
    UserStats,
)
from pydantic import ValidationError

# =============================================================================
# Fixtures
# =============================================================================


@pytest.fixture
def valid_preferences_data():
    """Provide valid UserPreferences data."""
    return {
        "language": "en",
        "notifications": True,
        "offlineDownloads": True,
        "studyReminders": False,
        "dailyGoalMinutes": 60,
    }


@pytest.fixture
def valid_stats_data():
    """Provide valid UserStats data."""
    return {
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


@pytest.fixture
def valid_profile_data():
    """Provide valid UserProfile data."""
    return {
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
        "createdAt": datetime(2024, 1, 15, 10, 30, 0),
        "lastLogin": datetime(2024, 3, 20, 14, 25, 0),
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


@pytest.fixture
def valid_device_data():
    """Provide valid UserDevice data."""
    return {
        "deviceId": "device_abc123",
        "platform": "ios",
        "model": "iPhone13,2",
        "osVersion": "15.0",
        "appVersion": "2.1.0",
        "pushToken": "ExponentPushToken[xxxxxxxxxxxxxxxxxxxxxx]",
        "fcmToken": "fcm_abc123def456",
        "lastActive": datetime(2024, 3, 20, 14, 25, 0),
        "isActive": True,
    }


# =============================================================================
# UserPreferences Tests
# =============================================================================


class TestUserPreferences:
    """Test suite for UserPreferences schema."""

    class TestFieldValidation:
        """Test individual field constraints."""

        _ALIAS_TO_FIELD = {
            "coursesEnrolled": "courses_enrolled",
            "coursesCompleted": "courses_completed",
            "totalStudyTime": "total_study_time",
            "resourcesAccessed": "resources_accessed",
            "quizzesTaken": "quizzes_taken",
            "averageScore": "average_score",
            "currentStreak": "current_streak",
            "longestStreak": "longest_streak",
            "totalPoints": "total_points",
        }

        @pytest.mark.parametrize(
            "language,is_valid",
            [
                ("en", True),
                ("es", True),
                ("fr", True),
                ("zh", True),
                ("ar", True),
                ("de", False),  # Not allowed
                ("", False),
                (None, False),  # Field has default but type doesn't allow None
            ],
        )
        def test_language_field_validation(self, language, is_valid):
            """Test language field allowed values."""
            data = {"language": language}

            if is_valid:
                instance = UserPreferences(**data)
                assert instance.language == language
            else:
                with pytest.raises(ValidationError):
                    UserPreferences(**data)

        @pytest.mark.parametrize(
            "daily_goal_minutes,is_valid",
            [
                (0, True),
                (30, True),
                (60, True),
                (480, True),
                (-1, False),
                (481, False),
            ],
        )
        def test_daily_goal_minutes_constraints(self, daily_goal_minutes, is_valid):
            """Test daily_goal_minutes ge=0 and le=480 constraints."""
            data = {"dailyGoalMinutes": daily_goal_minutes}

            if is_valid:
                instance = UserPreferences(**data)
                assert instance.daily_goal_minutes == daily_goal_minutes
            else:
                with pytest.raises(ValidationError):
                    UserPreferences(**data)

        def test_boolean_fields_accept_bool_values(self):
            """Test boolean fields accept True/False."""
            data = {
                "notifications": True,
                "offlineDownloads": False,
                "studyReminders": True,
            }

            instance = UserPreferences(**data)
            assert instance.notifications is True
            assert instance.offline_downloads is False
            assert instance.study_reminders is True

        def test_empty_string_language_rejected(self):
            """Test empty string is rejected for language."""
            with pytest.raises(ValidationError):
                UserPreferences(language="")

    class TestCustomValidators:
        """Test custom field validators."""

        def test_language_validator_with_valid_values(self):
            """Test language validator accepts all allowed languages."""
            allowed_languages = ["en", "es", "fr", "zh", "ar"]
            for lang in allowed_languages:
                instance = UserPreferences(language=lang)
                assert instance.language == lang

        def test_language_validator_with_invalid_value(self):
            """Test language validator rejects invalid language."""
            with pytest.raises(ValidationError) as exc_info:
                UserPreferences(language="de")

            error_msg = str(exc_info.value)
            assert "Language must be one of:" in error_msg

        def test_daily_goal_validator_with_boundary_values(self):
            """Test daily goal validator at boundaries."""
            # Test at minimum
            instance = UserPreferences(dailyGoalMinutes=0)
            assert instance.daily_goal_minutes == 0

            # Test at maximum
            instance = UserPreferences(dailyGoalMinutes=480)
            assert instance.daily_goal_minutes == 480

        def test_daily_goal_validator_out_of_range(self):
            """Test daily goal validator rejects out-of-range values."""
            with pytest.raises(ValidationError) as exc_info:
                UserPreferences(dailyGoalMinutes=500)

            error_msg = str(exc_info.value)
            # Pydantic's built-in constraint error - check for key indicators
            assert "less_than_equal" in error_msg or "480" in error_msg

    class TestAliasBehavior:
        """Test field aliases work correctly."""

        def test_alias_fields_work_with_python_names(self):
            """Test fields can be set using Python names."""
            instance = UserPreferences(
                language="en",
                notifications=True,
                offline_downloads=True,
                study_reminders=True,
                daily_goal_minutes=60,
            )
            assert instance.offline_downloads is True
            assert instance.study_reminders is True
            assert instance.daily_goal_minutes == 60

        def test_alias_fields_work_with_json_aliases(self):
            """Test fields can be set using JSON aliases."""
            instance = UserPreferences(
                language="en",
                notifications=True,
                offlineDownloads=True,
                studyReminders=True,
                dailyGoalMinutes=60,
            )
            assert instance.offline_downloads is True
            assert instance.study_reminders is True
            assert instance.daily_goal_minutes == 60

    class TestDefaultValues:
        """Test default values are applied correctly."""

        def test_default_values_when_not_provided(self):
            """Test default values are used when fields not provided."""
            instance = UserPreferences()

            assert instance.language == "en"
            assert instance.notifications is False
            assert instance.offline_downloads is True
            assert instance.study_reminders is False
            assert instance.daily_goal_minutes == 60

        def test_provided_values_override_defaults(self):
            """Test provided values override defaults."""
            instance = UserPreferences(
                language="es", notifications=True, dailyGoalMinutes=120
            )

            assert instance.language == "es"
            assert instance.notifications is True
            assert instance.daily_goal_minutes == 120
            # Should keep defaults for other fields
            assert instance.offline_downloads is True
            assert instance.study_reminders is False

    class TestSerialization:
        """Test serialization/deserialization."""

        def test_model_dump_uses_field_names(self):
            """Test model_dump returns Python field names."""
            instance = UserPreferences(
                offlineDownloads=True, studyReminders=True, dailyGoalMinutes=60
            )

            dumped = instance.model_dump()
            assert "offline_downloads" in dumped
            assert "study_reminders" in dumped
            assert "daily_goal_minutes" in dumped

        def test_model_dump_by_alias(self):
            """Test model_dump with by_alias=True returns alias names."""
            instance = UserPreferences(
                offlineDownloads=True, studyReminders=True, dailyGoalMinutes=60
            )

            dumped = instance.model_dump(by_alias=True)
            assert "offlineDownloads" in dumped
            assert "studyReminders" in dumped
            assert "dailyGoalMinutes" in dumped

        def test_model_dump_json(self):
            """Test JSON serialization."""
            instance = UserPreferences(dailyGoalMinutes=60)
            json_str = instance.model_dump_json()
            parsed = json.loads(json_str)

            assert parsed["daily_goal_minutes"] == 60

        def test_model_validate_from_dict(self):
            """Test creating model from dictionary."""
            data = {"language": "fr", "dailyGoalMinutes": 120}
            instance = UserPreferences.model_validate(data)

            assert instance.language == "fr"
            assert instance.daily_goal_minutes == 120

        def test_model_dump_json_with_all_fields(self, valid_preferences_data):
            """Test JSON serialization with all fields populated."""
            instance = UserPreferences(**valid_preferences_data)
            json_str = instance.model_dump_json()
            parsed = json.loads(json_str)

            assert parsed["language"] == "en"
            assert parsed["notifications"] is True
            assert parsed["daily_goal_minutes"] == 60


# =============================================================================
# UserPreferencesUpdate Tests
# =============================================================================


class TestUserPreferencesUpdate:
    """Test suite for UserPreferencesUpdate schema."""

    class TestFieldValidation:
        """Test optional field validation."""

        def test_all_fields_optional(self):
            """Test all fields are optional."""
            instance = UserPreferencesUpdate()
            assert instance.language is None
            assert instance.notifications is None
            assert instance.offline_downloads is None
            assert instance.study_reminders is None
            assert instance.daily_goal_minutes is None

        @pytest.mark.parametrize(
            "language,is_valid",
            [
                ("en", True),
                ("es", True),
                (None, True),
                ("de", False),
            ],
        )
        def test_language_validation_when_provided(self, language, is_valid):
            """Test language validation only when provided."""
            data = {"language": language}

            if is_valid:
                instance = UserPreferencesUpdate(**data)
                assert instance.language == language
            else:
                with pytest.raises(ValidationError):
                    UserPreferencesUpdate(**data)

        @pytest.mark.parametrize(
            "daily_goal,is_valid",
            [
                (30, True),
                (0, True),
                (480, True),
                (None, True),
                (-1, False),
                (481, False),
            ],
        )
        def test_daily_goal_validation_when_provided(self, daily_goal, is_valid):
            """Test daily goal validation only when provided."""
            data = {"dailyGoalMinutes": daily_goal}

            if is_valid:
                instance = UserPreferencesUpdate(**data)
                if daily_goal is not None:
                    assert instance.daily_goal_minutes == daily_goal
            else:
                with pytest.raises(ValidationError):
                    UserPreferencesUpdate(**data)

        def test_empty_update_object_valid(self):
            """Test empty update object is valid (all None)."""
            instance = UserPreferencesUpdate()
            assert instance.model_dump() == {
                "language": None,
                "notifications": None,
                "offline_downloads": None,
                "study_reminders": None,
                "daily_goal_minutes": None,
            }


# =============================================================================
# UserStats Tests
# =============================================================================


class TestUserStats:
    """Test suite for UserStats schema."""

    # Mapping from JSON aliases to Python field names for attribute access
    _ALIAS_TO_FIELD = {
        "coursesEnrolled": "courses_enrolled",
        "coursesCompleted": "courses_completed",
        "totalStudyTime": "total_study_time",
        "resourcesAccessed": "resources_accessed",
        "quizzesTaken": "quizzes_taken",
        "averageScore": "average_score",
        "currentStreak": "current_streak",
        "longestStreak": "longest_streak",
        "totalPoints": "total_points",
    }

    class TestFieldValidation:
        """Test numeric field constraints."""

    @pytest.mark.parametrize(
        "field,value,is_valid",
        [
            ("coursesEnrolled", 0, True),
            ("coursesEnrolled", 100, True),
            ("coursesEnrolled", -1, False),
            ("coursesCompleted", 5, True),
            ("coursesCompleted", -1, False),
            ("totalStudyTime", 0, True),
            ("totalStudyTime", 10000, True),
            ("totalStudyTime", -1, False),
            ("currentStreak", 0, True),
            ("currentStreak", 100, True),
            ("currentStreak", -1, False),
            ("level", 1, True),
            ("level", 100, True),
            ("level", 0, False),
        ],
    )
    def test_non_negative_integer_fields(self, field, value, is_valid):
        """Test integer fields with ge=0 or ge=1 constraints."""
        # Mapping from JSON aliases to Python field names (defined inline for accessibility)
        alias_to_field = {
            "coursesEnrolled": "courses_enrolled",
            "coursesCompleted": "courses_completed",
            "totalStudyTime": "total_study_time",
            "resourcesAccessed": "resources_accessed",
            "quizzesTaken": "quizzes_taken",
            "averageScore": "average_score",
            "currentStreak": "current_streak",
            "longestStreak": "longest_streak",
            "totalPoints": "total_points",
        }

        data = {field: value}

        # For coursesCompleted, provide coursesEnrolled to avoid model validator failure
        if field == "coursesCompleted" and value >= 0:
            data["coursesEnrolled"] = max(value, 5)

        if is_valid:
            instance = UserStats(**data)
            # Use Python field name for attribute access (not JSON alias)
            python_field = alias_to_field.get(field, field)
            assert getattr(instance, python_field) == value
        else:
            with pytest.raises(ValidationError):
                UserStats(**data)

        @pytest.mark.parametrize(
            "average_score,is_valid",
            [
                (0.0, True),
                (50.5, True),
                (100.0, True),
                (None, True),
                (-0.1, False),
                (100.1, False),
            ],
        )
        def test_average_score_constraints(self, average_score, is_valid):
            """Test average_score range constraints."""
            data = {"averageScore": average_score}

            if is_valid:
                instance = UserStats(**data)
                assert instance.average_score == average_score
            else:
                with pytest.raises(ValidationError):
                    UserStats(**data)

        def test_zero_values_accepted(self):
            """Test that zero values are accepted for all count fields."""
            instance = UserStats(
                coursesEnrolled=0,
                coursesCompleted=0,
                totalStudyTime=0,
                resourcesAccessed=0,
                quizzesTaken=0,
                currentStreak=0,
                longestStreak=0,
                totalPoints=0,
            )
            assert instance.courses_enrolled == 0
            assert instance.courses_completed == 0

    class TestCustomValidators:
        """Test custom field validators."""

        def test_average_score_validator_with_valid_values(self):
            """Test average_score validator accepts valid values."""
            valid_scores = [0, 50, 75.5, 100]
            for score in valid_scores:
                instance = UserStats(averageScore=score)
                assert instance.average_score == score

        def test_average_score_validator_with_invalid_values(self):
            """Test average_score validator rejects out-of-range values."""
            with pytest.raises(ValidationError) as exc_info:
                UserStats(averageScore=150)

            error_msg = str(exc_info.value)
            # Pydantic's built-in constraint error - check for key indicators
            assert "less_than_equal" in error_msg or "100" in error_msg

    class TestModelValidators:
        """Test cross-field model validators."""

        def test_completed_courses_cannot_exceed_enrolled(self):
            """Test completed courses <= enrolled courses."""
            data = {
                "coursesEnrolled": 5,
                "coursesCompleted": 3,
            }
            instance = UserStats(**data)
            assert instance.courses_completed == 3

        def test_completed_courses_exceeds_enrolled_raises_error(self):
            """Test error when completed > enrolled."""
            data = {
                "coursesEnrolled": 5,
                "coursesCompleted": 6,
            }

            with pytest.raises(ValidationError) as exc_info:
                UserStats(**data)

            error_msg = str(exc_info.value)
            assert "Completed courses cannot exceed enrolled courses" in error_msg

        def test_completed_courses_equal_to_enrolled_is_valid(self):
            """Test completed can equal enrolled."""
            data = {
                "coursesEnrolled": 5,
                "coursesCompleted": 5,
            }
            instance = UserStats(**data)
            assert instance.courses_completed == instance.courses_enrolled

    class TestDefaultValues:
        """Test default values are applied correctly."""

        def test_default_values(self):
            """Test default values for all fields."""
            instance = UserStats()

            assert instance.courses_enrolled == 0
            assert instance.courses_completed == 0
            assert instance.total_study_time == 0
            assert instance.resources_accessed == 0
            assert instance.quizzes_taken == 0
            assert instance.average_score is None
            assert instance.current_streak == 0
            assert instance.longest_streak == 0
            assert instance.total_points == 0
            assert instance.level == 1

    class TestSerialization:
        """Test serialization/deserialization."""

        def test_model_dump_by_alias(self, valid_stats_data):
            """Test model_dump with by_alias=True."""
            instance = UserStats(**valid_stats_data)
            dumped = instance.model_dump(by_alias=True)

            assert "coursesEnrolled" in dumped
            assert "coursesCompleted" in dumped
            assert "totalStudyTime" in dumped
            assert "averageScore" in dumped

        def test_model_dump_json_serialization(self, valid_stats_data):
            """Test JSON serialization preserves all fields."""
            instance = UserStats(**valid_stats_data)
            json_str = instance.model_dump_json()
            parsed = json.loads(json_str)

            assert parsed["courses_enrolled"] == 5
            assert parsed["average_score"] == 78.5
            assert parsed["level"] == 5


# =============================================================================
# UserProfile Tests
# =============================================================================


class TestUserProfile:
    """Test suite for UserProfile schema."""

    class TestFieldValidation:
        """Test field-level constraints."""

        @pytest.mark.parametrize(
            "user_id,is_valid",
            [
                ("usr_12345abcde", True),
                ("usr_abc123", True),
                ("usr_ABC123", True),
                ("user_12345", False),  # Wrong prefix
                ("usr_", False),  # No content after prefix
                ("usr_!@#$", False),  # Invalid characters
                ("", False),
            ],
        )
        def test_user_id_pattern_validation(self, user_id, is_valid):
            """Test user_id regex pattern."""
            data = {
                "userId": user_id,
                "phoneNumber": "+1234567890",
                "phoneVerified": True,
                "createdAt": datetime.now(),
                "preferences": {},
            }

            if is_valid:
                instance = UserProfile(**data)
                assert instance.user_id == user_id
            else:
                with pytest.raises(ValidationError):
                    UserProfile(**data)

        @pytest.mark.parametrize(
            "phone_number,is_valid",
            [
                ("+1234567890", True),
                ("+441234567890", True),
                ("+1", False),  # Too short
                ("1234567890", False),  # Missing plus
                (
                    "+1234567890123456",
                    False,
                ),  # Too long: 16 digits after + (E.164 max is 15 total)
                ("+abc", False),  # Invalid characters
            ],
        )
        def test_phone_number_e164_format(self, phone_number, is_valid):
            """Test phone number E.164 format validation."""
            data = {
                "userId": "usr_12345abcde",
                "phoneNumber": phone_number,
                "phoneVerified": True,
                "createdAt": datetime.now(),
                "preferences": {},
            }

            if is_valid:
                instance = UserProfile(**data)
                assert instance.phone_number == phone_number
            else:
                with pytest.raises(ValidationError):
                    UserProfile(**data)

        @pytest.mark.parametrize(
            "email,is_valid",
            [
                ("user@example.com", True),
                ("user.name@example.co.uk", True),
                ("user+tag@example.com", True),
                ("user@sub.example.com", True),
                ("invalid-email", False),
                ("@missinglocal.com", False),
                ("user@", False),
                ("", False),
                (None, True),  # Email is optional
            ],
        )
        def test_email_validation(self, email, is_valid):
            """Test email format validation."""
            data = {
                "userId": "usr_12345abcde",
                "phoneNumber": "+1234567890",
                "phoneVerified": True,
                "createdAt": datetime.now(),
                "preferences": {},
            }
            if email is not None:
                data["email"] = email

            if is_valid:
                instance = UserProfile(**data)
                if email is not None:
                    assert instance.email == email.lower()
            else:
                with pytest.raises(ValidationError):
                    UserProfile(**data)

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
        def test_education_level_validation(self, education_level, is_valid):
            """Test education level allowed values."""
            data = {
                "userId": "usr_12345abcde",
                "phoneNumber": "+1234567890",
                "phoneVerified": True,
                "createdAt": datetime.now(),
                "preferences": {},
            }
            if education_level is not None:
                data["educationLevel"] = education_level

            if is_valid:
                instance = UserProfile(**data)
                if education_level is not None:
                    assert instance.education_level == education_level
            else:
                with pytest.raises(ValidationError):
                    UserProfile(**data)

        @pytest.mark.parametrize(
            "exam_type,is_valid",
            [
                ("TOEFL", True),
                ("IELTS", True),
                ("GRE", True),
                ("GMAT", True),
                ("SAT", True),
                ("ACT", True),
                ("IGCSE", True),
                ("CUSTOM", True),
                ("NONE", True),
                (None, True),
                ("invalid", False),
            ],
        )
        def test_exam_type_validation(self, exam_type, is_valid):
            """Test exam type allowed values."""
            data = {
                "userId": "usr_12345abcde",
                "phoneNumber": "+1234567890",
                "phoneVerified": True,
                "createdAt": datetime.now(),
                "preferences": {},
            }
            if exam_type is not None:
                data["examType"] = exam_type

            if is_valid:
                instance = UserProfile(**data)
                if exam_type is not None:
                    assert instance.exam_type == exam_type
            else:
                with pytest.raises(ValidationError):
                    UserProfile(**data)

        def test_bio_max_length(self):
            """Test bio field max_length constraint."""
            long_bio = "a" * 501

            with pytest.raises(ValidationError) as exc_info:
                UserProfile(
                    userId="usr_12345abcde",
                    phoneNumber="+1234567890",
                    phoneVerified=True,
                    createdAt=datetime.now(),
                    preferences={},
                    bio=long_bio,
                )

            error_msg = str(exc_info.value)
            assert "bio" in error_msg.lower()

        def test_bio_at_max_length_valid(self):
            """Test bio at exactly 500 characters is valid."""
            bio = "a" * 500
            instance = UserProfile(
                userId="usr_12345abcde",
                phoneNumber="+1234567890",
                phoneVerified=True,
                createdAt=datetime.now(),
                preferences={},
                bio=bio,
            )
            assert len(instance.bio) == 500

    class TestCustomValidators:
        """Test custom field validators."""

        def test_email_auto_lowercase(self):
            """Test email is automatically converted to lowercase."""
            instance = UserProfile(
                userId="usr_12345abcde",
                phoneNumber="+1234567890",
                phoneVerified=True,
                createdAt=datetime.now(),
                preferences={},
                email="USER@Example.COM",
            )

            assert instance.email == "user@example.com"

        def test_phone_number_validator_accepts_valid_format(self):
            """Test phone number validator accepts valid E.164 numbers."""
            valid_numbers = [
                "+1234567890",
                "+441234567890",
                "+919876543210",
            ]
            for number in valid_numbers:
                instance = UserProfile(
                    userId="usr_12345abcde",
                    phoneNumber=number,
                    phoneVerified=True,
                    createdAt=datetime.now(),
                    preferences={},
                )
                assert instance.phone_number == number

    class TestNestedModels:
        """Test nested models (preferences and stats)."""

        def test_nested_preferences_model(self, valid_preferences_data):
            """Test nested UserPreferences is validated."""
            data = {
                "userId": "usr_12345abcde",
                "phoneNumber": "+1234567890",
                "phoneVerified": True,
                "createdAt": datetime.now(),
                "preferences": valid_preferences_data,
            }

            instance = UserProfile(**data)
            assert isinstance(instance.preferences, UserPreferences)
            assert instance.preferences.language == "en"
            assert instance.preferences.daily_goal_minutes == 60

        def test_nested_stats_model(self, valid_stats_data):
            """Test nested UserStats is validated."""
            data = {
                "userId": "usr_12345abcde",
                "phoneNumber": "+1234567890",
                "phoneVerified": True,
                "createdAt": datetime.now(),
                "preferences": {},
                "stats": valid_stats_data,
            }

            instance = UserProfile(**data)
            assert isinstance(instance.stats, UserStats)
            assert instance.stats.courses_enrolled == 5
            assert instance.stats.level == 5

        def test_invalid_nested_preferences(self):
            """Test nested model validation errors propagate."""
            data = {
                "userId": "usr_12345abcde",
                "phoneNumber": "+1234567890",
                "phoneVerified": True,
                "createdAt": datetime.now(),
                "preferences": {"language": "de"},  # Invalid language
            }

            with pytest.raises(ValidationError) as exc_info:
                UserProfile(**data)

            errors = exc_info.value.errors()
            assert any("preferences" in str(error["loc"]) for error in errors)

        def test_invalid_nested_stats(self):
            """Test nested stats validation errors propagate."""
            data = {
                "userId": "usr_12345abcde",
                "phoneNumber": "+1234567890",
                "phoneVerified": True,
                "createdAt": datetime.now(),
                "preferences": {},
                "stats": {"averageScore": 150},  # Invalid score
            }

            with pytest.raises(ValidationError) as exc_info:
                UserProfile(**data)

            errors = exc_info.value.errors()
            assert any("stats" in str(error["loc"]) for error in errors)

    class TestComputedProperties:
        """Test computed properties."""

        def test_full_name_with_both_names(self):
            """Test full_name with first and last name."""
            instance = UserProfile(
                userId="usr_12345abcde",
                phoneNumber="+1234567890",
                phoneVerified=True,
                createdAt=datetime.now(),
                preferences={},
                firstName="John",
                lastName="Doe",
            )

            assert instance.full_name == "John Doe"

        def test_full_name_with_only_first_name(self):
            """Test full_name with only first name."""
            instance = UserProfile(
                userId="usr_12345abcde",
                phoneNumber="+1234567890",
                phoneVerified=True,
                createdAt=datetime.now(),
                preferences={},
                firstName="John",
            )

            assert instance.full_name == "John"

        def test_full_name_with_only_last_name(self):
            """Test full_name with only last name."""
            instance = UserProfile(
                userId="usr_12345abcde",
                phoneNumber="+1234567890",
                phoneVerified=True,
                createdAt=datetime.now(),
                preferences={},
                lastName="Doe",
            )

            assert instance.full_name == "Doe"

        def test_full_name_with_no_names(self):
            """Test full_name when no names provided."""
            instance = UserProfile(
                userId="usr_12345abcde",
                phoneNumber="+1234567890",
                phoneVerified=True,
                createdAt=datetime.now(),
                preferences={},
            )

            assert instance.full_name is None

    class TestDefaultValues:
        """Test default values."""

        def test_email_verified_defaults_to_false(self):
            """Test emailVerified default value."""
            instance = UserProfile(
                userId="usr_12345abcde",
                phoneNumber="+1234567890",
                phoneVerified=True,
                createdAt=datetime.now(),
                preferences={},
            )

            assert instance.email_verified is False

        def test_preferences_default_factory(self):
            """Test preferences uses default factory."""
            instance = UserProfile(
                userId="usr_12345abcde",
                phoneNumber="+1234567890",
                phoneVerified=True,
                createdAt=datetime.now(),
            )

            assert isinstance(instance.preferences, UserPreferences)
            assert instance.preferences.language == "en"

        def test_stats_defaults_to_none(self):
            """Test stats defaults to None."""
            instance = UserProfile(
                userId="usr_12345abcde",
                phoneNumber="+1234567890",
                phoneVerified=True,
                createdAt=datetime.now(),
                preferences={},
            )

            assert instance.stats is None

    class TestSerialization:
        """Test serialization/deserialization."""

        def test_model_dump_by_alias(self, valid_profile_data):
            """Test model_dump with by_alias=True."""
            instance = UserProfile(**valid_profile_data)
            dumped = instance.model_dump(by_alias=True)

            assert "userId" in dumped
            assert "phoneNumber" in dumped
            assert "firstName" in dumped
            assert "lastName" in dumped

        def test_model_dump_excludes_none(self):
            """Test exclude_none removes None values."""
            instance = UserProfile(
                userId="usr_12345abcde",
                phoneNumber="+1234567890",
                phoneVerified=True,
                createdAt=datetime.now(),
                preferences={},
                email=None,
                first_name=None,
            )

            dumped = instance.model_dump(exclude_none=True)
            # Use Python field names (not aliases) for model_dump output
            assert "email" not in dumped
            assert "first_name" not in dumped
            assert "user_id" in dumped  # Python field name, not alias

        def test_model_validate_json(self, valid_profile_data):
            """Test creating model from JSON string."""
            # Convert datetime objects to ISO format strings
            json_data = valid_profile_data.copy()
            json_data["createdAt"] = json_data["createdAt"].isoformat()
            json_data["lastLogin"] = json_data["lastLogin"].isoformat()
            json_str = json.dumps(json_data, default=str)

            instance = UserProfile.model_validate_json(json_str)
            assert instance.user_id == valid_profile_data["userId"]
            assert instance.phone_number == valid_profile_data["phoneNumber"]

        def test_model_dump_json_datetime_serialization(self, valid_profile_data):
            """Test datetime fields serialize to ISO format in JSON."""
            instance = UserProfile(**valid_profile_data)
            json_str = instance.model_dump_json(by_alias=True)
            parsed = json.loads(json_str)

            assert "createdAt" in parsed
            assert isinstance(parsed["createdAt"], str)
            assert "T" in parsed["createdAt"]  # ISO format indicator


# =============================================================================
# UserProfileUpdate Tests
# =============================================================================


class TestUserProfileUpdate:
    """Test suite for UserProfileUpdate schema."""

    class TestFieldValidation:
        """Test optional field validation."""

        def test_all_fields_optional_individually(self):
            """Test all fields can be None individually."""
            # Provide at least one field to satisfy model validator
            instance = UserProfileUpdate(firstName="John")
            assert instance.last_name is None
            assert instance.email is None
            assert instance.bio is None

        @pytest.mark.parametrize(
            "name_value,is_valid",
            [
                ("John", True),
                ("John-Smith", True),
                ("John O'Connor", True),
                ("John D.", True),
                ("John  Doe", True),
                ("John123", False),  # Contains numbers
                ("John@", False),  # Contains special chars
                ("", False),  # Empty string (min_length=1)
            ],
        )
        def test_name_field_validation(self, name_value, is_valid):
            """Test name fields character validation."""
            data = {"firstName": name_value}

            if is_valid:
                instance = UserProfileUpdate(**data)
                assert instance.first_name == name_value.strip()
            else:
                with pytest.raises(ValidationError):
                    UserProfileUpdate(**data)

        @pytest.mark.parametrize(
            "email,is_valid,extra_fields",
            [
                ("user@example.com", True, {}),
                ("new.email@example.co.uk", True, {}),
                ("invalid", False, {}),
                ("", False, {}),
                # For None email, provide another field to satisfy "at least one field" validator
                (None, True, {"firstName": "Test"}),
            ],
        )
        def test_email_validation(self, email, is_valid, extra_fields):
            """Test email validation when provided."""
            data = extra_fields.copy()
            if email is not None:
                data["email"] = email

            if is_valid:
                instance = UserProfileUpdate(**data)
                if email is not None:
                    assert instance.email == email.lower()
            else:
                with pytest.raises(ValidationError):
                    UserProfileUpdate(**data)

    class TestModelValidators:
        """Test model-level validators."""

        def test_at_least_one_field_required(self):
            """Test error when no fields provided."""
            with pytest.raises(ValidationError) as exc_info:
                UserProfileUpdate()

            error_msg = str(exc_info.value)
            assert "At least one field must be provided for update" in error_msg

        def test_single_field_update_valid(self):
            """Test update with exactly one field is valid."""
            instance = UserProfileUpdate(firstName="John")
            assert instance.first_name == "John"

        def test_multiple_field_update_valid(self):
            """Test update with multiple fields is valid."""
            instance = UserProfileUpdate(
                firstName="John", lastName="Smith", bio="New bio"
            )
            assert instance.first_name == "John"
            assert instance.last_name == "Smith"
            assert instance.bio == "New bio"

        def test_empty_preferences_dict_still_counts_as_provided(self):
            """Test empty preferences dict counts as field provided."""
            instance = UserProfileUpdate(preferences={})
            assert instance.preferences is not None

    class TestNestedPreferences:
        """Test nested UserPreferencesUpdate."""

        def test_nested_preferences_update(self):
            """Test nested preferences update works."""
            instance = UserProfileUpdate(
                preferences={"language": "es", "dailyGoalMinutes": 120}
            )

            assert isinstance(instance.preferences, UserPreferencesUpdate)
            assert instance.preferences.language == "es"
            assert instance.preferences.daily_goal_minutes == 120

        def test_nested_preferences_empty(self):
            """Test empty preferences update works."""
            instance = UserProfileUpdate(preferences={})

            assert isinstance(instance.preferences, UserPreferencesUpdate)
            assert instance.preferences.language is None

    class TestSerialization:
        """Test serialization/deserialization."""

        def test_model_dump_by_alias(self):
            """Test model_dump with by_alias=True."""
            instance = UserProfileUpdate(
                firstName="John", lastName="Smith", educationLevel="graduate"
            )

            dumped = instance.model_dump(by_alias=True)
            assert "firstName" in dumped
            assert "lastName" in dumped
            assert "educationLevel" in dumped
            assert "first_name" not in dumped

        def test_model_dump_json_serialization(self):
            """Test JSON serialization of update schema."""
            instance = UserProfileUpdate(firstName="John", email="new@example.com")
            json_str = instance.model_dump_json()
            parsed = json.loads(json_str)

            assert parsed["first_name"] == "John"
            assert parsed["email"] == "new@example.com"


# =============================================================================
# UserDevice Tests
# =============================================================================


class TestUserDevice:
    """Test suite for UserDevice schema."""

    class TestFieldValidation:
        """Test field validation."""

        def test_required_fields(self):
            """Test required fields."""
            data = {
                "deviceId": "device_123",
                "lastActive": datetime.now(),
            }

            instance = UserDevice(**data)
            assert instance.device_id == "device_123"
            assert instance.is_active is True  # Default

        @pytest.mark.parametrize("is_active", [True, False])
        def test_is_active_field(self, is_active):
            """Test is_active field accepts booleans."""
            instance = UserDevice(
                deviceId="device_123", lastActive=datetime.now(), isActive=is_active
            )
            assert instance.is_active == is_active

        def test_device_id_required(self):
            """Test deviceId is required."""
            with pytest.raises(ValidationError):
                UserDevice(lastActive=datetime.now())

        def test_last_active_required(self):
            """Test lastActive is required."""
            with pytest.raises(ValidationError):
                UserDevice(deviceId="device_123")

    class TestDefaultValues:
        """Test default values."""

        def test_is_active_default_true(self):
            """Test is_active defaults to True."""
            instance = UserDevice(
                deviceId="device_123",
                lastActive=datetime.now(),
            )
            assert instance.is_active is True

        def test_optional_fields_default_none(self):
            """Test optional fields default to None."""
            instance = UserDevice(
                deviceId="device_123",
                lastActive=datetime.now(),
            )
            assert instance.platform is None
            assert instance.model is None
            assert instance.os_version is None
            assert instance.app_version is None


# =============================================================================
# UserDevicesResponse Tests
# =============================================================================


class TestUserDevicesResponse:
    """Test suite for UserDevicesResponse schema."""

    def test_valid_response(self):
        """Test valid devices response."""
        devices = [
            UserDevice(deviceId="device_1", lastActive=datetime.now()),
            UserDevice(deviceId="device_2", lastActive=datetime.now()),
        ]

        response = UserDevicesResponse(success=True, devices=devices, totalDevices=2)

        assert response.success is True
        assert len(response.devices) == 2
        assert response.total_devices == 2

    def test_total_devices_auto_computed(self):
        """Test total_devices should match devices list length."""
        devices = [UserDevice(deviceId="device_1", lastActive=datetime.now())]

        response = UserDevicesResponse(success=True, devices=devices, totalDevices=1)
        assert response.total_devices == 1

    def test_total_devices_mismatch_validation(self):
        """Test total_devices is validated as ge=0."""
        with pytest.raises(ValidationError):
            UserDevicesResponse(success=True, devices=[], totalDevices=-1)

    def test_empty_devices_list(self):
        """Test empty devices list is valid."""
        response = UserDevicesResponse(success=True, devices=[], totalDevices=0)
        assert response.success is True
        assert response.devices == []
        assert response.total_devices == 0

    def test_success_default_true(self):
        """Test success defaults to True."""
        response = UserDevicesResponse(devices=[], totalDevices=0)
        assert response.success is True


# =============================================================================
# Integration Tests
# =============================================================================


class TestIntegration:
    """Integration tests combining multiple schemas."""

    def test_complete_user_profile_flow(self, valid_profile_data):
        """Test creating and updating a complete user profile."""
        # Create initial profile
        profile = UserProfile(**valid_profile_data)
        assert profile.user_id == "usr_12345abcde"
        assert profile.preferences.language == "en"
        assert profile.stats.courses_enrolled == 5

        # Update profile
        update = UserProfileUpdate(
            firstName="Johnathan",
            preferences=UserPreferencesUpdate(language="es", dailyGoalMinutes=120),
        )

        # Simulate applying updates
        if update.first_name:
            profile.first_name = update.first_name
        if update.preferences and update.preferences.language:
            profile.preferences.language = update.preferences.language

        assert profile.first_name == "Johnathan"
        assert profile.preferences.language == "es"

    def test_device_management_flow(self):
        """Test device registration and listing."""
        # Register a device
        device = UserDevice(
            deviceId="device_abc123",
            platform="ios",
            lastActive=datetime.now(),
            isActive=True,
        )

        # List devices
        response = UserDevicesResponse(success=True, devices=[device], totalDevices=1)

        assert response.success is True
        assert response.devices[0].device_id == "device_abc123"
        assert response.devices[0].platform == "ios"

    def test_profile_with_stats_and_preferences(self, valid_profile_data):
        """Test profile with both stats and preferences populated."""
        profile = UserProfile(**valid_profile_data)

        assert isinstance(profile.preferences, UserPreferences)
        assert isinstance(profile.stats, UserStats)
        assert profile.preferences.notifications is True
        assert profile.stats.level == 5


# =============================================================================
# Edge Cases and Boundary Tests
# =============================================================================


class TestEdgeCases:
    """Test edge cases and boundary conditions."""

    def test_datetime_serialization(self):
        """Test datetime objects serialize correctly."""
        now = datetime.now()
        profile = UserProfile(
            userId="usr_test",
            phoneNumber="+1234567890",
            phoneVerified=True,
            createdAt=now,
            preferences={},
        )

        json_str = profile.model_dump_json(by_alias=True)
        parsed = json.loads(json_str)

        assert "createdAt" in parsed
        assert isinstance(parsed["createdAt"], str)

    def test_unicode_characters(self):
        """Test Unicode characters in string fields."""
        profile = UserProfile(
            userId="usr_test",
            phoneNumber="+1234567890",
            phoneVerified=True,
            createdAt=datetime.now(),
            preferences={},
            firstName="José",
            lastName="María",
            bio="Learning English 🚀 📚",
        )

        assert profile.first_name == "José"
        assert profile.last_name == "María"
        assert "🚀" in profile.bio

    def test_extremely_long_bio_at_boundary(self):
        """Test bio at maximum length (500 characters)."""
        bio = "a" * 500
        profile = UserProfile(
            userId="usr_test",
            phoneNumber="+1234567890",
            phoneVerified=True,
            createdAt=datetime.now(),
            preferences={},
            bio=bio,
        )

        assert len(profile.bio) == 500

    def test_bio_exceeds_max_length(self):
        """Test bio exceeding max length raises error."""
        bio = "a" * 501
        with pytest.raises(ValidationError):
            UserProfile(
                userId="usr_test",
                phoneNumber="+1234567890",
                phoneVerified=True,
                createdAt=datetime.now(),
                preferences={},
                bio=bio,
            )

    def test_none_vs_missing_fields(self):
        """Test difference between None and missing fields."""
        # Field explicitly set to None
        profile_with_none = UserProfile(
            userId="usr_test",
            phoneNumber="+1234567890",
            phoneVerified=True,
            createdAt=datetime.now(),
            preferences={},
            email=None,
        )
        assert profile_with_none.email is None

        # Field not provided
        profile_without_email = UserProfile(
            userId="usr_test",
            phoneNumber="+1234567890",
            phoneVerified=True,
            createdAt=datetime.now(),
            preferences={},
        )
        assert profile_without_email.email is None

    def test_minimum_valid_profile(self):
        """Test profile with only required fields."""
        profile = UserProfile(
            userId="usr_minimal",
            phoneNumber="+1234567890",
            phoneVerified=True,
            createdAt=datetime.now(),
            preferences={},
        )

        assert profile.user_id == "usr_minimal"
        assert profile.phone_number == "+1234567890"
        assert profile.phone_verified is True
        assert isinstance(profile.preferences, UserPreferences)
        assert profile.stats is None

    def test_email_case_insensitive_validation(self):
        """Test email validation is case insensitive."""
        profile1 = UserProfile(
            userId="usr_test",
            phoneNumber="+1234567890",
            phoneVerified=True,
            createdAt=datetime.now(),
            preferences={},
            email="USER@EXAMPLE.COM",
        )
        profile2 = UserProfile(
            userId="usr_test",
            phoneNumber="+1234567890",
            phoneVerified=True,
            createdAt=datetime.now(),
            preferences={},
            email="user@example.com",
        )
        assert profile1.email == profile2.email

    def test_whitespace_in_name_fields_stripped(self):
        """Test whitespace is stripped from name fields in update."""
        update = UserProfileUpdate(firstName="  John  ")
        assert update.first_name == "John"


# =============================================================================
# Error Message Validation Tests
# =============================================================================


class TestErrorMessages:
    """Test validation error messages are clear and helpful."""

    def test_email_error_message_contains_field(self):
        """Test email error includes field name."""
        with pytest.raises(ValidationError) as exc_info:
            UserProfileUpdate(email="invalid")

        errors = exc_info.value.errors()
        assert any("email" in error["loc"] for error in errors)

    def test_phone_error_message_specific(self):
        """Test phone number error message is specific."""
        with pytest.raises(ValidationError) as exc_info:
            UserProfile(
                userId="usr_test",
                phoneNumber="123",
                phoneVerified=True,
                createdAt=datetime.now(),
                preferences={},
            )

        error_msg = str(exc_info.value)
        assert "E.164 format" in error_msg

    def test_nested_error_location(self):
        """Test error location includes nested field path."""
        with pytest.raises(ValidationError) as exc_info:
            UserProfile(
                userId="usr_test",
                phoneNumber="+1234567890",
                phoneVerified=True,
                createdAt=datetime.now(),
                preferences={"language": "de"},
            )

        errors = exc_info.value.errors()
        assert any(
            "preferences" in error["loc"] and "language" in error["loc"]
            for error in errors
        )

    def test_language_error_message_lists_allowed_values(self):
        """Test language error message lists allowed values."""
        with pytest.raises(ValidationError) as exc_info:
            UserPreferences(language="invalid")

        error_msg = str(exc_info.value)
        assert "en" in error_msg
        assert "es" in error_msg

    def test_daily_goal_error_message_shows_range(self):
        """Test daily goal error message shows valid range."""
        with pytest.raises(ValidationError) as exc_info:
            UserPreferences(dailyGoalMinutes=500)

        error_msg = str(exc_info.value)
        # Pydantic's built-in constraint error shows the limit
        assert "480" in error_msg or "less_than_equal" in error_msg
