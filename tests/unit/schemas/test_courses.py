"""
Comprehensive test suite for Course Management Pydantic schemas

This module validates the integrity, constraints, and serialization behavior of all course-related schemas.
It ensures that data models adhere to business rules (e.g., pricing logic, ID patterns) and handle edge cases correctly.

Test coverage includes:
- CourseMedia
- CourseClassification
- CoursePricing
- CourseStats
- CourseLesson
- CourseModule
- CourseModulesResponse
- Course
- CourseListResponse
- PurchaseDetails
- EnrollmentProgress
- Certificate
- Enrollment
- CourseFilterParams
- LessonProgress
- ModuleProgress
- CourseProgressDetail

Best Practices:
- All tests use pytest fixtures for reusable data
- Descriptive, PEP 8 compliant test function names
- Comprehensive edge case coverage
- Serialization/deserialization validation
"""

import json
from datetime import datetime

import pytest
from app.schemas.common import Pagination
from app.schemas.courses import (
    Certificate,
    Course,
    CourseClassification,
    CourseFilterParams,
    CourseLesson,
    CourseListResponse,
    CourseMedia,
    CourseModule,
    CourseModulesResponse,
    CoursePricing,
    CourseProgressDetail,
    CourseStats,
    Enrollment,
    EnrollmentProgress,
    LessonProgress,
    ModuleProgress,
    PurchaseDetails,
)
from pydantic import HttpUrl, ValidationError

# =============================================================================
# Fixtures
# =============================================================================


@pytest.fixture
def valid_course_media():
    """Provide valid CourseMedia data."""
    return {
        "coverImage": "https://cdn.edulearn.com/courses/cover.jpg",
        "previewVideo": "https://cdn.edulearn.com/courses/preview.mp4",
        "introVideo": "https://cdn.edulearn.com/courses/intro.mp4",
    }


@pytest.fixture
def valid_course_classification():
    """Provide valid CourseClassification data."""
    return {
        "educationLevel": "college",
        "examType": "TOEFL",
        "difficulty": "intermediate",
        "categories": ["grammar", "writing", "exam-prep"],
    }


@pytest.fixture
def valid_course_pricing():
    """Provide valid CoursePricing data."""
    return {
        "basePrice": 49.99,
        "discountedPrice": 39.99,
        "currency": "USD",
        "isFree": False,
        "hasLifetimeAccess": True,
    }


@pytest.fixture
def valid_course_stats():
    """Provide valid CourseStats data."""
    return {
        "estimatedHours": 12,
        "totalModules": 12,
        "totalResources": 85,
        "totalQuizzes": 24,
        "averageRating": 4.8,
        "totalRatings": 1250,
        "totalEnrollments": 5432,
        "completionRate": 0.68,
    }


@pytest.fixture
def valid_course_lesson():
    """Provide valid CourseLesson data."""
    return {
        "id": "les_grammar_intro",
        "title": "Introduction to Parts of Speech",
        "order": 0,
        "type": "video",
        "duration": 15,
        "resourceId": "res_grammar_123",
        "description": "Learn about nouns, verbs, adjectives",
        "isFreePreview": False,
        "isCompleted": False,
    }


@pytest.fixture
def valid_course_module(valid_course_lesson):
    """Provide valid CourseModule data."""
    return {
        "id": "mod_grammar_basics",
        "title": "Grammar Basics",
        "order": 0,
        "description": "Learn the fundamentals of English grammar",
        "estimatedMinutes": 120,
        "isFreePreview": False,
        "lessons": [valid_course_lesson],
    }


@pytest.fixture
def valid_course_data(
    valid_course_media,
    valid_course_classification,
    valid_course_pricing,
    valid_course_stats,
):
    """Provide valid Course data."""
    return {
        "id": "crs_english_101",
        "title": "English Grammar Mastery",
        "subtitle": "Complete grammar course for exam preparation",
        "slug": "english-grammar-mastery",
        "description": "Complete English grammar course for exam preparation",
        "media": valid_course_media,
        "classification": valid_course_classification,
        "pricing": valid_course_pricing,
        "stats": valid_course_stats,
        "instructor": "Dr. Sarah Johnson",
        "instructorBio": "PhD in Linguistics with 15 years experience",
        "instructorImage": "https://cdn.edulearn.com/instructors/sarah.jpg",
        "tags": ["grammar", "writing", "exam-prep"],
        "learningObjectives": ["Master all English tenses", "Improve writing skills"],
        "prerequisites": ["Basic English understanding"],
        "targetAudience": ["Students preparing for TOEFL", "IELTS candidates"],
        "certificateAvailable": True,
        "modulesCount": 12,
        "isEnrolled": False,
        "progress": None,
        "rating": 4.8,
        "ratingCount": 1250,
        "enrolledCount": 5432,
        "duration": 720,
        "modules": 12,
        "resources": 85,
        "quizzes": 24,
        "createdAt": datetime(2024, 1, 15, 10, 30, 0),
        "updatedAt": datetime(2024, 3, 1, 12, 0, 0),
        "publishedAt": datetime(2024, 1, 20, 0, 0, 0),
    }


@pytest.fixture
def valid_purchase_details():
    """Provide valid PurchaseDetails data."""
    return {
        "purchaseId": "purchase_abc123",
        "type": "one_time",
        "amount": 49.99,
        "currency": "USD",
        "status": "completed",
        "expiresAt": None,
    }


@pytest.fixture
def valid_enrollment_progress():
    """Provide valid EnrollmentProgress data."""
    return {
        "percentage": 65.0,
        "completedResources": ["res_grammar_123", "res_grammar_124"],
        "lastAccessed": datetime(2024, 3, 19, 14, 25, 0),
        "totalStudyTime": 840,
        "isCompleted": False,
        "completedAt": None,
    }


@pytest.fixture
def valid_enrollment(valid_purchase_details, valid_enrollment_progress):
    """Provide valid Enrollment data."""
    return {
        "id": "enr_abc123def",
        "userId": "usr_12345abcde",
        "courseId": "crs_english_101",
        "courseTitle": "English Grammar Mastery",
        "purchase": valid_purchase_details,
        "progress": valid_enrollment_progress,
        "certificate": None,
        "notes": "Really enjoying this course!",
        "enrolledAt": datetime(2024, 1, 15, 10, 30, 0),
        "lastAccessedAt": datetime(2024, 3, 19, 14, 25, 0),
    }


# =============================================================================
# CourseMedia Tests
# =============================================================================


class TestCourseMedia:
    """Test suite for CourseMedia schema."""

    def test_valid_media(self, valid_course_media):
        """Test valid course media instantiation and URL parsing."""
        instance = CourseMedia(**valid_course_media)
        assert isinstance(instance.cover_image, HttpUrl)
        assert str(instance.cover_image) == "https://cdn.edulearn.com/courses/cover.jpg"

    def test_all_fields_optional(self):
        """Test that all fields in CourseMedia are optional and default to None."""
        instance = CourseMedia()
        assert instance.cover_image is None
        assert instance.preview_video is None
        assert instance.intro_video is None

    def test_invalid_url(self):
        """Test that invalid URLs raise a ValidationError."""
        with pytest.raises(ValidationError):
            CourseMedia(coverImage="not-a-url")


# =============================================================================
# CourseClassification Tests
# =============================================================================


class TestCourseClassification:
    """Test suite for CourseClassification schema."""

    def test_valid_classification(self, valid_course_classification):
        """Test valid classification data instantiation."""
        instance = CourseClassification(**valid_course_classification)
        assert instance.education_level == "college"
        assert instance.difficulty == "intermediate"

    @pytest.mark.parametrize(
        "education_level,is_valid",
        [
            ("high_school", True),
            ("college", True),
            ("graduate", True),
            ("professional", True),
            (None, True),
            ("invalid", False),
        ],
    )
    def test_education_level_validation(self, education_level, is_valid):
        """Test education level allowed values and rejection of invalid ones."""
        data = (
            {"educationLevel": education_level} if education_level is not None else {}
        )

        if is_valid:
            instance = CourseClassification(**data)
            if education_level is not None:
                assert instance.education_level == education_level
        else:
            with pytest.raises(ValidationError):
                CourseClassification(**data)

    @pytest.mark.parametrize(
        "difficulty,is_valid",
        [
            ("beginner", True),
            ("intermediate", True),
            ("advanced", True),
            ("expert", True),
            (None, True),
            ("invalid", False),
        ],
    )
    def test_difficulty_validation(self, difficulty, is_valid):
        """Test difficulty level allowed values and rejection of invalid ones."""
        data = {"difficulty": difficulty} if difficulty is not None else {}

        if is_valid:
            instance = CourseClassification(**data)
            if difficulty is not None:
                assert instance.difficulty == difficulty
        else:
            with pytest.raises(ValidationError):
                CourseClassification(**data)

    def test_categories_max_length(self):
        """Test that exceeding the maximum number of categories raises an error."""
        categories = ["cat"] * 11
        with pytest.raises(ValidationError):
            CourseClassification(categories=categories)


# =============================================================================
# CoursePricing Tests
# =============================================================================


class TestCoursePricing:
    """Test suite for CoursePricing schema."""

    def test_valid_pricing(self, valid_course_pricing):
        """Test valid pricing data instantiation."""
        instance = CoursePricing(**valid_course_pricing)
        assert instance.base_price == 49.99
        assert instance.discounted_price == 39.99

    @pytest.mark.parametrize(
        "base_price,is_valid",
        [
            (0, True),
            (49.99, True),
            (999.99, True),
            (-0.01, False),
        ],
    )
    def test_base_price_ge_0(self, base_price, is_valid):
        """Test base_price must be greater than or equal to 0."""
        data = {"basePrice": base_price, "currency": "USD"}
        if is_valid:
            instance = CoursePricing(**data)
            assert instance.base_price == base_price
        else:
            with pytest.raises(ValidationError):
                CoursePricing(**data)

    @pytest.mark.parametrize(
        "currency,is_valid",
        [
            ("USD", True),
            ("EUR", True),
            ("GBP", True),
            ("JPY", True),
            ("US", False),
            ("USDD", False),
            ("usd", False),
        ],
    )
    def test_currency_format(self, currency, is_valid):
        """Test currency ISO 4217 format (3 uppercase letters)."""
        data = {"basePrice": 49.99, "currency": currency}
        if is_valid:
            instance = CoursePricing(**data)
            assert instance.currency == currency
        else:
            with pytest.raises(ValidationError):
                CoursePricing(**data)

    class TestModelValidators:
        """Test model-level validators for CoursePricing."""

        def test_free_course_must_have_zero_base_price(self):
            """Test that free courses cannot have a non-zero base price."""
            with pytest.raises(ValidationError) as exc_info:
                CoursePricing(basePrice=49.99, isFree=True, currency="USD")
            assert "Free courses must have base price of 0" in str(exc_info.value)

        def test_discounted_price_cannot_exceed_base_price(self):
            """Test that discounted price cannot be higher than base price."""
            with pytest.raises(ValidationError) as exc_info:
                CoursePricing(basePrice=49.99, discountedPrice=59.99, currency="USD")
            assert "Discounted price cannot exceed base price" in str(exc_info.value)

        def test_discounted_price_cannot_be_negative(self):
            """Test that discounted price cannot be negative."""
            with pytest.raises(ValidationError) as exc_info:
                CoursePricing(basePrice=49.99, discountedPrice=-10.00, currency="USD")
            assert "Input should be greater than or equal to 0" in str(exc_info.value)

        def test_valid_free_course(self):
            """Test valid free course pricing configuration."""
            instance = CoursePricing(basePrice=0, isFree=True, currency="USD")
            assert instance.base_price == 0
            assert instance.is_free is True

    class TestDefaultValues:
        """Test default values for CoursePricing fields."""

        def test_currency_default_usd(self):
            """Test currency defaults to USD if not provided."""
            instance = CoursePricing(basePrice=49.99)
            assert instance.currency == "USD"

        def test_is_free_default_false(self):
            """Test is_free defaults to False."""
            instance = CoursePricing(basePrice=49.99)
            assert instance.is_free is False

        def test_has_lifetime_access_default_true(self):
            """Test has_lifetime_access defaults to True."""
            instance = CoursePricing(basePrice=49.99)
            assert instance.has_lifetime_access is True


# =============================================================================
# CourseStats Tests
# =============================================================================


class TestCourseStats:
    """Test suite for CourseStats schema."""

    def test_valid_stats(self, valid_course_stats):
        """Test valid stats data instantiation."""
        instance = CourseStats(**valid_course_stats)
        assert instance.total_modules == 12
        assert instance.average_rating == 4.8

    @pytest.mark.parametrize(
        "field,value,is_valid",
        [
            ("estimatedHours", 1, True),
            ("estimatedHours", 0, False),
            ("totalModules", 0, True),
            ("totalModules", -1, False),
            ("totalResources", 0, True),
            ("totalResources", -1, False),
            ("totalQuizzes", 0, True),
            ("totalQuizzes", -1, False),
            ("averageRating", 0, True),
            ("averageRating", 5, True),
            ("averageRating", 5.1, False),
            ("averageRating", -0.1, False),
            ("completionRate", 0, True),
            ("completionRate", 1, True),
            ("completionRate", 1.1, False),
        ],
    )
    def test_numeric_field_constraints(
        self, valid_course_stats, field, value, is_valid
    ):
        """Test numeric field constraints (ge, le) for various stats fields."""
        data = valid_course_stats.copy()
        data[field] = value

        # Map alias keys to attribute names for assertion
        attr_map = {
            "estimatedHours": "estimated_hours",
            "totalModules": "total_modules",
            "totalResources": "total_resources",
            "totalQuizzes": "total_quizzes",
            "averageRating": "average_rating",
            "completionRate": "completion_rate",
        }
        attr_name = attr_map.get(field, field)

        if is_valid:
            instance = CourseStats(**data)
            assert getattr(instance, attr_name) == value
        else:
            with pytest.raises(ValidationError):
                CourseStats(**data)


# =============================================================================
# CourseLesson Tests
# =============================================================================


class TestCourseLesson:
    """Test suite for CourseLesson schema."""

    def test_valid_lesson(self, valid_course_lesson):
        """Test valid lesson data instantiation."""
        instance = CourseLesson(**valid_course_lesson)
        assert instance.id == "les_grammar_intro"
        assert instance.type == "video"

    @pytest.mark.parametrize(
        "lesson_type,is_valid",
        [
            ("video", True),
            ("pdf", True),
            ("quiz", True),
            ("exercise", True),
            ("interactive", True),
            ("audio", True),
            ("invalid", False),
        ],
    )
    def test_lesson_type_validation(self, valid_course_lesson, lesson_type, is_valid):
        """Test lesson type allowed values."""
        data = valid_course_lesson.copy()
        data["type"] = lesson_type

        if is_valid:
            instance = CourseLesson(**data)
            assert instance.type == lesson_type
        else:
            with pytest.raises(ValidationError):
                CourseLesson(**data)

    @pytest.mark.parametrize(
        "order,is_valid",
        [
            (0, True),
            (5, True),
            (-1, False),
        ],
    )
    def test_order_validation(self, valid_course_lesson, order, is_valid):
        """Test order must be greater than or equal to 0."""
        data = valid_course_lesson.copy()
        data["order"] = order

        if is_valid:
            instance = CourseLesson(**data)
            assert instance.order == order
        else:
            with pytest.raises(ValidationError):
                CourseLesson(**data)

    def test_duration_can_be_none(self, valid_course_lesson):
        """Test duration is optional and can be omitted."""
        data = valid_course_lesson.copy()
        del data["duration"]
        instance = CourseLesson(**data)
        assert instance.duration is None

    def test_resource_id_pattern(self, valid_course_lesson):
        """Test resource_id pattern validation."""
        data = valid_course_lesson.copy()
        data["resourceId"] = "invalid"
        with pytest.raises(ValidationError):
            CourseLesson(**data)

    class TestDefaultValues:
        """Test default values for CourseLesson fields."""

        def test_is_free_preview_default_false(self, valid_course_lesson):
            """Test is_free_preview defaults to False."""
            data = valid_course_lesson.copy()
            del data["isFreePreview"]
            instance = CourseLesson(**data)
            assert instance.is_free_preview is False

        def test_is_completed_default_false(self, valid_course_lesson):
            """Test is_completed defaults to False."""
            data = valid_course_lesson.copy()
            del data["isCompleted"]
            instance = CourseLesson(**data)
            assert instance.is_completed is False


# =============================================================================
# CourseModule Tests
# =============================================================================


class TestCourseModule:
    """Test suite for CourseModule schema."""

    def test_valid_module(self, valid_course_module):
        """Test valid module data instantiation."""
        instance = CourseModule(**valid_course_module)
        assert instance.id == "mod_grammar_basics"
        assert len(instance.lessons) == 1

    def test_lesson_ordering_auto_sort(self, valid_course_lesson):
        """Test lessons are automatically sorted by order if out of sequence."""
        lesson1 = valid_course_lesson.copy()
        lesson1["order"] = 2
        lesson2 = valid_course_lesson.copy()
        lesson2["id"] = "les_second"
        lesson2["order"] = 0

        instance = CourseModule(
            id="mod_test", title="Test Module", order=0, lessons=[lesson1, lesson2]
        )

        assert instance.lessons[0].order == 0
        assert instance.lessons[1].order == 2

    def test_duplicate_lesson_order_raises_error(self, valid_course_lesson):
        """Test duplicate lesson orders raise a validation error."""
        lesson1 = valid_course_lesson.copy()
        lesson1["order"] = 0
        lesson2 = valid_course_lesson.copy()
        lesson2["id"] = "les_second"
        lesson2["order"] = 0

        with pytest.raises(ValidationError) as exc_info:
            CourseModule(
                id="mod_test", title="Test Module", order=0, lessons=[lesson1, lesson2]
            )

        assert "Duplicate lesson order values found" in str(exc_info.value)

    @pytest.mark.parametrize(
        "order,is_valid",
        [
            (0, True),
            (5, True),
            (-1, False),
        ],
    )
    def test_module_order_validation(self, valid_course_module, order, is_valid):
        """Test module order must be greater than or equal to 0."""
        data = valid_course_module.copy()
        data["order"] = order

        if is_valid:
            instance = CourseModule(**data)
            assert instance.order == order
        else:
            with pytest.raises(ValidationError):
                CourseModule(**data)


# =============================================================================
# CourseModulesResponse Tests
# =============================================================================


class TestCourseModulesResponse:
    """Test suite for CourseModulesResponse schema."""

    def test_valid_response(self, valid_course_module):
        """Test valid modules response instantiation."""
        response = CourseModulesResponse(
            success=True,
            data=[CourseModule(**valid_course_module)],
            courseId="crs_english_101",
            courseTitle="English Grammar Mastery",
        )
        assert response.success is True
        assert len(response.data) == 1

    def test_optional_fields(self):
        """Test optional fields can be None."""
        response = CourseModulesResponse(success=True, data=[])
        assert response.course_id is None
        assert response.course_title is None


# =============================================================================
# Course Tests
# =============================================================================


class TestCourse:
    """Test suite for Course schema."""

    def test_valid_course(self, valid_course_data):
        """Test valid course data instantiation."""
        instance = Course(**valid_course_data)
        assert instance.id == "crs_english_101"
        assert instance.slug == "english-grammar-mastery"

    @pytest.mark.parametrize(
        "slug,is_valid",
        [
            ("english-grammar-mastery", True),
            ("course-123", True),
            ("English-Grammar", False),
            ("course--mastery", False),
            ("-course", False),
            ("course-", False),
        ],
    )
    def test_slug_pattern(self, valid_course_data, slug, is_valid):
        """Test slug pattern validation (lowercase, hyphens only)."""
        data = valid_course_data.copy()
        data["slug"] = slug

        if is_valid:
            instance = Course(**data)
            assert instance.slug == slug
        else:
            with pytest.raises(ValidationError):
                Course(**data)

    def test_tags_validation(self, valid_course_data):
        """Test tags validation (stripping, lowercasing, max length, empty check)."""
        data = valid_course_data.copy()
        data["tags"] = ["  Grammar  ", "  Writing  "]

        instance = Course(**data)
        assert instance.tags == ["grammar", "writing"]

        data["tags"] = ["tag"] * 21
        with pytest.raises(ValidationError):
            Course(**data)

        data["tags"] = ["valid", "  "]
        with pytest.raises(ValidationError):
            Course(**data)

    def test_learning_objectives_max_length(self, valid_course_data):
        """Test learning objectives max_length constraint."""
        data = valid_course_data.copy()
        data["learningObjectives"] = ["obj"] * 21
        with pytest.raises(ValidationError):
            Course(**data)

    class TestModelValidators:
        """Test model-level validators for Course."""

        def test_progress_reset_when_not_enrolled(self, valid_course_data):
            """Test progress is reset to 0 when user is not enrolled."""
            data = valid_course_data.copy()
            data["isEnrolled"] = False
            data["progress"] = 50

            instance = Course(**data)
            assert instance.progress == 0

        def test_progress_retained_when_enrolled(self, valid_course_data):
            """Test progress is retained when user is enrolled."""
            data = valid_course_data.copy()
            data["isEnrolled"] = True
            data["progress"] = 50

            instance = Course(**data)
            assert instance.progress == 50

    class TestNestedModels:
        """Test nested models within Course."""

        def test_nested_media(self, valid_course_data, valid_course_media):
            """Test nested media object instantiation."""
            data = valid_course_data.copy()
            instance = Course(**data)
            assert isinstance(instance.media, CourseMedia)
            assert instance.media.cover_image is not None

        def test_nested_classification(
            self, valid_course_data, valid_course_classification
        ):
            """Test nested classification object instantiation."""
            data = valid_course_data.copy()
            instance = Course(**data)
            assert isinstance(instance.classification, CourseClassification)
            assert instance.classification.difficulty == "intermediate"

        def test_nested_pricing(self, valid_course_data, valid_course_pricing):
            """Test nested pricing object instantiation."""
            data = valid_course_data.copy()
            instance = Course(**data)
            assert isinstance(instance.pricing, CoursePricing)
            assert instance.pricing.base_price == 49.99

        def test_nested_stats(self, valid_course_data, valid_course_stats):
            """Test nested stats object instantiation."""
            data = valid_course_data.copy()
            instance = Course(**data)
            assert isinstance(instance.stats, CourseStats)
            assert instance.stats.total_modules == 12


# =============================================================================
# CourseListResponse Tests
# =============================================================================


class TestCourseListResponse:
    """Test suite for CourseListResponse schema."""

    def test_valid_response(self, valid_course_data):
        """Test valid list response instantiation."""
        pagination = Pagination(
            page=1, limit=20, totalPages=5, totalItems=97, hasNext=True, hasPrev=False
        )
        response = CourseListResponse(
            success=True, data=[Course(**valid_course_data)], pagination=pagination
        )
        assert response.success is True
        assert len(response.data) == 1


# =============================================================================
# PurchaseDetails Tests
# =============================================================================


class TestPurchaseDetails:
    """Test suite for PurchaseDetails schema."""

    def test_valid_purchase(self, valid_purchase_details):
        """Test valid purchase details instantiation."""
        instance = PurchaseDetails(**valid_purchase_details)
        assert instance.type == "one_time"
        assert instance.status == "completed"

    @pytest.mark.parametrize(
        "purchase_type,is_valid",
        [
            ("one_time", True),
            ("subscription", True),
            ("rental", True),
            ("invalid", False),
        ],
    )
    def test_purchase_type_validation(
        self, valid_purchase_details, purchase_type, is_valid
    ):
        """Test purchase type allowed values."""
        data = valid_purchase_details.copy()
        data["type"] = purchase_type

        if is_valid:
            instance = PurchaseDetails(**data)
            assert instance.type == purchase_type
        else:
            with pytest.raises(ValidationError):
                PurchaseDetails(**data)

    @pytest.mark.parametrize(
        "status,is_valid",
        [
            ("pending", True),
            ("completed", True),
            ("failed", True),
            ("refunded", True),
            ("invalid", False),
        ],
    )
    def test_purchase_status_validation(self, valid_purchase_details, status, is_valid):
        """Test purchase status allowed values."""
        data = valid_purchase_details.copy()
        data["status"] = status

        if is_valid:
            instance = PurchaseDetails(**data)
            assert instance.status == status
        else:
            with pytest.raises(ValidationError):
                PurchaseDetails(**data)


# =============================================================================
# EnrollmentProgress Tests
# =============================================================================


class TestEnrollmentProgress:
    """Test suite for EnrollmentProgress schema."""

    def test_valid_progress(self, valid_enrollment_progress):
        """Test valid enrollment progress instantiation."""
        instance = EnrollmentProgress(**valid_enrollment_progress)
        assert instance.percentage == 65.0
        assert instance.total_study_time == 840

    @pytest.mark.parametrize(
        "percentage,is_valid",
        [
            (0, True),
            (50, True),
            (100, True),
            (-1, False),
            (101, False),
        ],
    )
    def test_percentage_range(self, valid_enrollment_progress, percentage, is_valid):
        """Test percentage must be between 0 and 100."""
        data = valid_enrollment_progress.copy()
        data["percentage"] = percentage

        if is_valid:
            instance = EnrollmentProgress(**data)
            assert instance.percentage == percentage
        else:
            with pytest.raises(ValidationError):
                EnrollmentProgress(**data)

    def test_default_values(self):
        """Test default values for EnrollmentProgress fields."""
        instance = EnrollmentProgress()
        assert instance.percentage == 0.0
        assert instance.completed_resources == []
        assert instance.total_study_time == 0
        assert instance.is_completed is False


# =============================================================================
# Certificate Tests
# =============================================================================


class TestCertificate:
    """Test suite for Certificate schema."""

    def test_valid_certificate(self):
        """Test valid certificate instantiation."""
        instance = Certificate(
            generated=True,
            url="https://cdn.edulearn.com/certs/cert_123.pdf",
            generatedAt=datetime.now(),
            certificateId="cert_123",
        )
        assert instance.generated is True
        assert isinstance(instance.url, HttpUrl)

    def test_default_values(self):
        """Test default values for Certificate fields."""
        instance = Certificate()
        assert instance.generated is False
        assert instance.url is None


# =============================================================================
# Enrollment Tests
# =============================================================================


class TestEnrollment:
    """Test suite for Enrollment schema."""

    def test_valid_enrollment(self, valid_enrollment):
        """Test valid enrollment instantiation."""
        instance = Enrollment(**valid_enrollment)
        assert instance.id == "enr_abc123def"
        assert instance.user_id == "usr_12345abcde"

    def test_nested_models(self, valid_enrollment):
        """Test nested models within Enrollment."""
        instance = Enrollment(**valid_enrollment)
        assert isinstance(instance.purchase, PurchaseDetails)
        assert isinstance(instance.progress, EnrollmentProgress)


# =============================================================================
# CourseFilterParams Tests
# =============================================================================


class TestCourseFilterParams:
    """Test suite for CourseFilterParams schema."""

    class TestFieldValidation:
        """Test field validation for CourseFilterParams."""

        def test_default_values(self):
            """Test default values for filter parameters."""
            params = CourseFilterParams()
            assert params.page == 1
            assert params.limit == 20
            assert params.sort_by == "createdAt"
            assert params.sort_order == "desc"

        @pytest.mark.parametrize(
            "difficulty,is_valid",
            [
                ("beginner", True),
                ("intermediate", True),
                ("advanced", True),
                ("expert", True),
                (None, True),
                ("invalid", False),
            ],
        )
        def test_difficulty_validation(self, difficulty, is_valid):
            """Test difficulty allowed values."""
            data = {"difficulty": difficulty} if difficulty is not None else {}

            if is_valid:
                params = CourseFilterParams(**data)
                if difficulty is not None:
                    assert params.difficulty == difficulty
            else:
                with pytest.raises(ValidationError):
                    CourseFilterParams(**data)

        @pytest.mark.parametrize(
            "sort_by,is_valid",
            [
                ("title", True),
                ("createdAt", True),
                ("price", True),
                ("rating", True),
                ("popularity", True),
                ("invalid", False),
            ],
        )
        def test_sort_by_validation(self, sort_by, is_valid):
            """Test sort_by allowed values."""
            data = {"sortBy": sort_by}

            if is_valid:
                params = CourseFilterParams(**data)
                assert params.sort_by == sort_by
            else:
                with pytest.raises(ValidationError):
                    CourseFilterParams(**data)

        @pytest.mark.parametrize(
            "sort_order,is_valid",
            [
                ("asc", True),
                ("desc", True),
                ("invalid", False),
            ],
        )
        def test_sort_order_validation(self, sort_order, is_valid):
            """Test sort_order allowed values."""
            data = {"sortOrder": sort_order}

            if is_valid:
                params = CourseFilterParams(**data)
                assert params.sort_order == sort_order
            else:
                with pytest.raises(ValidationError):
                    CourseFilterParams(**data)

        def test_tags_max_length(self):
            """Test tags max_length constraint."""
            tags = ["tag"] * 21
            with pytest.raises(ValidationError):
                CourseFilterParams(tags=tags)

    class TestModelValidators:
        """Test model-level validators for CourseFilterParams."""

        def test_price_range_validation(self):
            """Test price range validation (min cannot exceed max)."""
            with pytest.raises(ValidationError) as exc_info:
                CourseFilterParams(priceRangeMin=100, priceRangeMax=50)
            assert "Minimum price cannot exceed maximum price" in str(exc_info.value)

        def test_valid_price_range(self):
            """Test valid price range instantiation."""
            params = CourseFilterParams(priceRangeMin=10, priceRangeMax=100)
            assert params.price_range_min == 10
            assert params.price_range_max == 100

        def test_price_range_one_side_none(self):
            """Test price range with only one side defined."""
            params1 = CourseFilterParams(priceRangeMin=10)
            assert params1.price_range_min == 10
            assert params1.price_range_max is None

            params2 = CourseFilterParams(priceRangeMax=100)
            assert params2.price_range_min is None
            assert params2.price_range_max == 100


# =============================================================================
# LessonProgress Tests
# =============================================================================


class TestLessonProgress:
    """Test suite for LessonProgress schema."""

    def test_valid_lesson_progress(self):
        """Test valid lesson progress instantiation."""
        instance = LessonProgress(
            lessonId="les_grammar_123",
            isCompleted=True,
            completedAt=datetime.now(),
            timeSpent=15,
        )
        assert instance.lesson_id == "les_grammar_123"
        assert instance.is_completed is True

    def test_default_values(self):
        """Test default values for LessonProgress fields."""
        instance = LessonProgress(lessonId="les_123", isCompleted=False)
        assert instance.time_spent == 0


# =============================================================================
# ModuleProgress Tests
# =============================================================================


class TestModuleProgress:
    """Test suite for ModuleProgress schema."""

    def test_valid_module_progress(self):
        """Test valid module progress instantiation."""
        lessons = [
            LessonProgress(lessonId="les_1", isCompleted=True, timeSpent=10),
            LessonProgress(lessonId="les_2", isCompleted=False, timeSpent=5),
        ]

        instance = ModuleProgress(
            moduleId="mod_123",
            moduleTitle="Grammar Basics",
            completedLessons=1,
            totalLessons=2,
            completionPercentage=50.0,
            lessons=lessons,
        )

        assert instance.module_id == "mod_123"
        assert instance.completion_percentage == 50.0

    @pytest.mark.parametrize(
        "completed, total, percentage",
        [
            (0, 10, 0),
            (5, 10, 50),
            (10, 10, 100),
        ],
    )
    def test_completion_percentage_calculation(self, completed, total, percentage):
        """Test completion percentage validation."""
        instance = ModuleProgress(
            moduleId="mod_123",
            moduleTitle="Test",
            completedLessons=completed,
            totalLessons=total,
            completionPercentage=percentage,
            lessons=[],
        )
        assert instance.completion_percentage == percentage


# =============================================================================
# CourseProgressDetail Tests
# =============================================================================


class TestCourseProgressDetail:
    """Test suite for CourseProgressDetail schema."""

    def test_valid_progress_detail(self):
        """Test valid progress detail instantiation."""
        modules = [
            ModuleProgress(
                moduleId="mod_1",
                moduleTitle="Module 1",
                completedLessons=5,
                totalLessons=10,
                completionPercentage=50.0,
                lessons=[],
            )
        ]

        instance = CourseProgressDetail(
            courseId="crs_english_101",
            courseTitle="English Grammar Mastery",
            overallPercentage=50.0,
            totalStudyTime=840,
            modules=modules,
            lastAccessed=datetime.now(),
            estimatedRemaining=360,
        )

        assert instance.course_id == "crs_english_101"
        assert instance.overall_percentage == 50.0

    def test_optional_fields(self):
        """Test optional fields in CourseProgressDetail."""
        instance = CourseProgressDetail(
            courseId="crs_123",
            courseTitle="Test",
            overallPercentage=0,
            totalStudyTime=0,
            modules=[],
        )
        assert instance.last_accessed is None
        assert instance.estimated_remaining is None


# =============================================================================
# Edge Cases and Integration Tests
# =============================================================================


class TestEdgeCases:
    """Test edge cases and boundary conditions."""

    def test_course_with_max_length_fields(self):
        """Test course with maximum length fields."""
        data = {
            "id": "crs_test_123",
            "title": "a" * 300,
            "slug": "a-b-c-d-e-f-g-h-i-j-k-l-m-n-o-p-q-r-s-t-u-v-w-x-y-z",
            "pricing": {"basePrice": 0, "isFree": True},
            "createdAt": datetime.now(),
        }
        instance = Course(**data)
        assert len(instance.title) == 300

    def test_pricing_with_max_discounted_price(self):
        """Test pricing with discounted price equal to base price."""
        instance = CoursePricing(basePrice=49.99, discountedPrice=49.99, currency="USD")
        assert instance.discounted_price == 49.99

    def test_course_with_unicode_characters(self):
        """Test course with Unicode characters in text fields."""
        data = {
            "id": "crs_test_123",
            "title": "English Grammar 🚀 ",
            "slug": "english-grammar",
            "description": "Learn English grammar  ",
            "pricing": {"basePrice": 0, "isFree": True},
            "createdAt": datetime.now(),
        }
        instance = Course(**data)
        assert "🚀" in instance.title
        assert "" in instance.description

    def test_progress_detail_with_many_modules(self):
        """Test progress detail with many modules (boundary check)."""
        # FIX: Ensure completionPercentage does not exceed 100
        modules = [
            ModuleProgress(
                moduleId=f"mod_{i}",
                moduleTitle=f"Module {i}",
                completedLessons=i % 10,
                totalLessons=10,
                completionPercentage=(i % 10) * 10,
                lessons=[],
            )
            for i in range(50)
        ]

        instance = CourseProgressDetail(
            courseId="crs_123",
            courseTitle="Test",
            overallPercentage=50,
            totalStudyTime=1000,
            modules=modules,
        )
        assert len(instance.modules) == 50


# =============================================================================
# Serialization Tests
# =============================================================================


class TestSerialization:
    """Test JSON serialization/deserialization."""

    def test_course_serialization(self, valid_course_data):
        """Test Course JSON serialization with aliases."""
        instance = Course(**valid_course_data)
        json_str = instance.model_dump_json(by_alias=True)
        parsed = json.loads(json_str)
        assert parsed["id"] == "crs_english_101"
        assert "createdAt" in parsed

    def test_enrollment_serialization(self, valid_enrollment):
        """Test Enrollment JSON serialization with aliases."""
        instance = Enrollment(**valid_enrollment)
        json_str = instance.model_dump_json(by_alias=True)
        parsed = json.loads(json_str)
        assert parsed["id"] == "enr_abc123def"
        assert "enrolledAt" in parsed

    def test_model_validate_json(self, valid_course_data):
        """Test creating model from JSON string."""
        json_data = json.loads(json.dumps(valid_course_data, default=str))
        json_str = json.dumps(json_data)
        instance = Course.model_validate_json(json_str)
        assert instance.id == valid_course_data["id"]


# =============================================================================
# Error Message Tests
# =============================================================================


class TestErrorMessages:
    """Test validation error messages are clear."""

    def test_pricing_error_messages(self):
        """Test pricing validation error messages."""
        with pytest.raises(ValidationError) as exc_info:
            CoursePricing(basePrice=49.99, discountedPrice=59.99, currency="USD")
        assert "Discounted price cannot exceed base price" in str(exc_info.value)

    def test_lesson_type_error_message(self):
        """Test lesson type validation error message."""
        with pytest.raises(ValidationError) as exc_info:
            CourseLesson(id="les_test", title="Test", order=0, type="invalid")
        assert "Lesson type must be one of:" in str(exc_info.value)

    def test_duplicate_lesson_order_error(self, valid_course_lesson):
        """Test duplicate lesson order error message."""
        lesson1 = valid_course_lesson.copy()
        lesson1["order"] = 0
        lesson2 = valid_course_lesson.copy()
        lesson2["id"] = "les_second"
        lesson2["order"] = 0

        with pytest.raises(ValidationError) as exc_info:
            CourseModule(
                id="mod_test", title="Test", order=0, lessons=[lesson1, lesson2]
            )
        assert "Duplicate lesson order values found" in str(exc_info.value)
