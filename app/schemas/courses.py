"""
Course Management Pydantic Schemas for EduLearn API

This module contains schemas for course management:
- Course details and listing
- Course modules and lessons
- Enrollment management
- Purchase and subscription handling
"""

from datetime import datetime
from typing import Any

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    HttpUrl,
    field_validator,
    model_validator,
)

from app.schemas.common import PaginatedLinks, Pagination

# =============================================================================
# Course Media Schemas
# =============================================================================


class CourseMedia(BaseModel):
    """Media assets for a course."""

    cover_image: HttpUrl | None = Field(
        None, alias="coverImage", description="Course cover image URL"
    )
    preview_video: HttpUrl | None = Field(
        None, alias="previewVideo", description="Course preview video URL"
    )
    intro_video: HttpUrl | None = Field(
        None, alias="introVideo", description="Course introduction video URL"
    )

    model_config = ConfigDict(populate_by_name=True)


class CourseClassification(BaseModel):
    """Course classification and categorization."""

    education_level: str | None = Field(
        None,
        alias="educationLevel",
        description="Target education level",
        examples=["high_school", "college", "graduate", "professional"],
    )
    exam_type: str | None = Field(
        None,
        alias="examType",
        description="Associated exam type",
        examples=["TOEFL", "IGCSE", "SAT", "ACT", "GRE", "GMAT", "IELTS", "CUSTOM"],
    )
    difficulty: str | None = Field(
        None,
        description="Course difficulty level",
        examples=["beginner", "intermediate", "advanced", "expert"],
    )
    categories: list[str] = Field(
        default_factory=list, description="Course categories", max_length=10
    )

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

    @field_validator("difficulty")
    @classmethod
    def validate_difficulty(cls, v: str | None) -> str | None:
        """Validate difficulty level."""
        if v is None:
            return v
        allowed = ["beginner", "intermediate", "advanced", "expert"]
        if v not in allowed:
            raise ValueError(f"Difficulty must be one of: {', '.join(allowed)}")
        return v

    model_config = ConfigDict(populate_by_name=True)


class CoursePricing(BaseModel):
    """Course pricing information."""

    base_price: float = Field(
        ...,
        alias="basePrice",
        description="Base price in currency units",
        ge=0,
        examples=[49.99],
    )
    discounted_price: float | None = Field(
        None, alias="discountedPrice", description="Discounted price (if on sale)", ge=0
    )
    currency: str = Field(
        "USD",
        description="Currency code (ISO 4217)",
        pattern=r"^[A-Z]{3}$",
        examples=["USD", "EUR", "GBP", "JPY"],
    )
    is_free: bool = Field(
        False, alias="isFree", description="Whether the course is free"
    )
    has_lifetime_access: bool = Field(
        True,
        alias="hasLifetimeAccess",
        description="Whether purchase provides lifetime access",
    )

    @model_validator(mode="after")
    def validate_pricing(self) -> "CoursePricing":
        """Validate pricing consistency."""
        if self.is_free and self.base_price > 0:
            raise ValueError("Free courses must have base price of 0")

        if (
            self.discounted_price is not None
            and self.discounted_price > self.base_price
        ):
            raise ValueError("Discounted price cannot exceed base price")

        return self

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "basePrice": 49.99,
                "discountedPrice": 39.99,
                "currency": "USD",
                "isFree": False,
            }
        },
        populate_by_name=True,
    )


class CourseStats(BaseModel):
    """Course statistics and metrics."""

    estimated_hours: int | None = Field(
        None,
        alias="estimatedHours",
        description="Estimated completion time in hours",
        ge=1,
        examples=[12],
    )
    total_modules: int = Field(
        0, alias="totalModules", description="Total number of modules", ge=0
    )
    total_resources: int = Field(
        0, alias="totalResources", description="Total number of resources", ge=0
    )
    total_quizzes: int = Field(
        0, alias="totalQuizzes", description="Total number of quizzes", ge=0
    )
    average_rating: float | None = Field(
        None,
        alias="averageRating",
        description="Average user rating (1-5)",
        ge=0,
        le=5,
        examples=[4.8],
    )
    total_ratings: int = Field(
        0,
        alias="totalRatings",
        description="Total number of ratings",
        ge=0,
        examples=[1250],
    )
    total_enrollments: int = Field(
        0,
        alias="totalEnrollments",
        description="Total number of enrollments",
        ge=0,
        examples=[5432],
    )
    completion_rate: float | None = Field(
        None,
        alias="completionRate",
        description="Course completion rate (0-1)",
        ge=0,
        le=1,
        examples=[0.68],
    )

    model_config = ConfigDict(populate_by_name=True)


# =============================================================================
# Course Lesson Schemas
# =============================================================================


class CourseLesson(BaseModel):
    """Individual lesson within a course module."""

    id: str = Field(
        ...,
        description="Lesson identifier",
        # FIX: Allow underscores in ID
        pattern=r"^les_[a-zA-Z0-9_]+$",
        examples=["les_grammar_intro"],
    )
    title: str = Field(
        ...,
        description="Lesson title",
        max_length=300,
        examples=["Introduction to Parts of Speech"],
    )
    order: int = Field(
        ..., description="Lesson order within module", ge=0, examples=[0, 1, 2]
    )
    type: str = Field(
        ...,
        description="Lesson type",
        examples=["video", "pdf", "quiz", "exercise", "interactive", "audio"],
    )
    duration: int | None = Field(
        None, description="Lesson duration in minutes", ge=0, examples=[15]
    )
    resource_id: str | None = Field(
        None,
        alias="resourceId",
        description="Associated resource identifier",
        # FIX: Allow underscores in ID
        pattern=r"^res_[a-zA-Z0-9_]+$",
        examples=["res_grammar_123"],
    )
    description: str | None = Field(
        None, description="Lesson description", max_length=500
    )
    is_free_preview: bool = Field(
        False,
        alias="isFreePreview",
        description="Whether lesson is available for free preview",
    )
    is_completed: bool = Field(
        False, alias="isCompleted", description="Whether user has completed this lesson"
    )
    completed_at: datetime | None = Field(
        None, alias="completedAt", description="Completion timestamp"
    )

    @field_validator("type")
    @classmethod
    def validate_type(cls, v: str) -> str:
        """Validate lesson type."""
        allowed = ["video", "pdf", "quiz", "exercise", "interactive", "audio"]
        if v not in allowed:
            raise ValueError(f"Lesson type must be one of: {', '.join(allowed)}")
        return v

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "id": "les_grammar_intro",
                "title": "Introduction to Parts of Speech",
                "order": 0,
                "type": "video",
                "duration": 15,
                "resourceId": "res_grammar_123",
                "isFreePreview": False,
                "isCompleted": False,
            }
        },
        populate_by_name=True,
    )


# =============================================================================
# Course Module Schemas
# =============================================================================


class CourseModule(BaseModel):
    """Module containing a collection of lessons."""

    id: str = Field(
        ...,
        description="Module identifier",
        # FIX: Allow underscores in ID
        pattern=r"^mod_[a-zA-Z0-9_]+$",
        examples=["mod_grammar_basics"],
    )
    title: str = Field(
        ..., description="Module title", max_length=300, examples=["Grammar Basics"]
    )
    order: int = Field(
        ..., description="Module order within course", ge=0, examples=[0, 1, 2]
    )
    description: str | None = Field(
        None, description="Module description", max_length=1000
    )
    estimated_minutes: int | None = Field(
        None,
        alias="estimatedMinutes",
        description="Estimated time to complete module in minutes",
        ge=1,
    )
    is_free_preview: bool = Field(
        False,
        alias="isFreePreview",
        description="Whether module is available for free preview",
    )
    lessons: list[CourseLesson] = Field(
        default_factory=list, description="Lessons in this module"
    )

    @model_validator(mode="after")
    def validate_lesson_ordering(self) -> "CourseModule":
        """Validate that lessons have correct ordering."""
        if self.lessons:
            orders = [lesson.order for lesson in self.lessons]

            # Check for duplicate orders
            if len(orders) != len(set(orders)):
                raise ValueError("Duplicate lesson order values found")

            # Sort lessons by order if needed
            if sorted(orders) != orders:
                self.lessons.sort(key=lambda lesson: lesson.order)

        return self

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "id": "mod_grammar_basics",
                "title": "Grammar Basics",
                "order": 0,
                "description": "Learn the fundamentals of English grammar",
                "estimatedMinutes": 120,
                "lessons": [],
            }
        },
        populate_by_name=True,
    )


class CourseModulesResponse(BaseModel):
    """Response containing course modules."""

    success: bool = Field(True, description="Indicates operation success")
    data: list[CourseModule] = Field(..., description="Course modules")
    course_id: str | None = Field(
        None,
        alias="courseId",
        description="Course identifier",
        # FIX: Allow underscores in ID
        pattern=r"^crs_[a-zA-Z0-9_]+$",
    )
    course_title: str | None = Field(
        None, alias="courseTitle", description="Course title"
    )

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "success": True,
                "data": [],
                "courseId": "crs_english_101",
                "courseTitle": "English Grammar Mastery",
            }
        },
        populate_by_name=True,
    )


# =============================================================================
# Course Schemas
# =============================================================================


class Course(BaseModel):
    """
    Complete course information.
    Includes details, pricing, statistics, and user-specific progress.
    """

    id: str = Field(
        ...,
        description="Course identifier",
        # FIX: Allow underscores in ID
        pattern=r"^crs_[a-zA-Z0-9_]+$",
        examples=["crs_english_101"],
    )
    title: str = Field(
        ...,
        description="Course title",
        max_length=300,
        examples=["English Grammar Mastery"],
    )
    subtitle: str | None = Field(
        None,
        description="Course subtitle",
        max_length=200,
        examples=["Complete grammar course for exam preparation"],
    )
    slug: str = Field(
        ...,
        description="URL-friendly identifier",
        pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$",
        examples=["english-grammar-mastery"],
    )
    description: str | None = Field(
        None,
        description="Course description",
        max_length=5000,
        examples=["Complete English grammar course for exam preparation"],
    )
    media: CourseMedia | None = Field(None, description="Course media assets")
    classification: CourseClassification | None = Field(
        None, description="Course classification"
    )
    pricing: CoursePricing = Field(..., description="Pricing information")
    stats: CourseStats | None = Field(None, description="Course statistics")
    instructor: str | None = Field(
        None,
        description="Course instructor name",
        max_length=200,
        examples=["Dr. Sarah Johnson"],
    )
    instructor_bio: str | None = Field(
        None, alias="instructorBio", description="Instructor biography", max_length=1000
    )
    instructor_image: HttpUrl | None = Field(
        None, alias="instructorImage", description="Instructor profile image URL"
    )
    tags: list[str] = Field(
        default_factory=list,
        description="Course tags",
        max_length=20,
        examples=[["grammar", "writing", "exam-prep"]],
    )
    learning_objectives: list[str] = Field(
        default_factory=list,
        alias="learningObjectives",
        description="Learning objectives",
        max_length=20,
        examples=[["Master all English tenses", "Improve writing skills"]],
    )
    prerequisites: list[str] = Field(
        default_factory=list,
        description="Prerequisite knowledge",
        max_length=10,
        examples=[["Basic English understanding"]],
    )
    target_audience: list[str] = Field(
        default_factory=list,
        alias="targetAudience",
        description="Target audience",
        max_length=10,
    )
    certificate_available: bool = Field(
        False,
        alias="certificateAvailable",
        description="Whether completion certificate is available",
    )
    modules_count: int = Field(
        0, alias="modulesCount", description="Number of modules", ge=0
    )
    is_enrolled: bool = Field(
        False, alias="isEnrolled", description="Whether current user is enrolled"
    )
    progress: int | None = Field(
        None, description="User's progress percentage (0-100)", ge=0, le=100
    )
    rating: float | None = Field(None, description="Average rating (1-5)", ge=0, le=5)
    rating_count: int | None = Field(
        None, alias="ratingCount", description="Number of ratings", ge=0
    )
    enrolled_count: int | None = Field(
        None, alias="enrolledCount", description="Number of enrollments", ge=0
    )
    duration: int | None = Field(None, description="Total duration in minutes", ge=0)
    modules: int | None = Field(None, description="Number of modules", ge=0)
    resources: int | None = Field(None, description="Number of resources", ge=0)
    quizzes: int | None = Field(None, description="Number of quizzes", ge=0)
    created_at: datetime = Field(
        ..., alias="createdAt", description="Creation timestamp"
    )
    updated_at: datetime | None = Field(
        None, alias="updatedAt", description="Last update timestamp"
    )
    published_at: datetime | None = Field(
        None, alias="publishedAt", description="Publication timestamp"
    )

    @field_validator("tags")
    @classmethod
    def validate_tags(cls, v: list[str]) -> list[str]:
        """Validate tags format."""
        if len(v) > 20:
            raise ValueError("Maximum 20 tags allowed")

        for tag in v:
            if len(tag) > 50:
                raise ValueError("Each tag must be at most 50 characters")
            if not tag.strip():
                raise ValueError("Tags cannot be empty")

        return [tag.strip().lower() for tag in v]

    @model_validator(mode="after")
    def validate_progress_consistency(self) -> "Course":
        """Validate progress consistency with enrollment status."""
        if not self.is_enrolled and self.progress is not None and self.progress > 0:
            self.progress = 0
        return self

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "id": "crs_english_101",
                "title": "English Grammar Mastery",
                "subtitle": "Complete grammar course for exam preparation",
                "slug": "english-grammar-mastery",
                "description": "Complete English grammar course for exam preparation",
                "pricing": {"basePrice": 49.99, "currency": "USD", "isFree": False},
                "instructor": "Dr. Sarah Johnson",
                "tags": ["grammar", "writing", "exam-prep"],
                "learningObjectives": [
                    "Master all English tenses",
                    "Improve writing skills",
                    "Prepare for TOEFL/IELTS",
                ],
                "prerequisites": ["Basic English understanding"],
                "certificateAvailable": True,
                "isEnrolled": False,
                "rating": 4.8,
                "ratingCount": 1250,
                "enrolledCount": 5432,
                "duration": 720,
                "modules": 12,
                "resources": 85,
                "quizzes": 24,
                "createdAt": "2024-01-15T10:30:00Z",
            }
        },
        populate_by_name=True,
    )


class CourseListResponse(BaseModel):
    """Paginated list of courses."""

    success: bool = Field(True, description="Indicates operation success")
    data: list[Course] = Field(..., description="List of courses")
    pagination: Pagination = Field(..., description="Pagination metadata")
    filters: dict[str, Any] | None = Field(
        None, description="Echo of applied filter parameters"
    )
    links: PaginatedLinks | None = Field(
        None, alias="_links", description="HATEOAS links for navigation"
    )

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "success": True,
                "data": [],
                "pagination": {
                    "page": 1,
                    "limit": 20,
                    "totalPages": 5,
                    "totalItems": 97,
                    "hasNext": True,
                    "hasPrev": False,
                },
                "_links": {
                    "self": "/v1/courses?page=1&limit=20",
                    "next": "/v1/courses?page=2&limit=20",
                },
            }
        },
        populate_by_name=True,
    )


# =============================================================================
# Enrollment Schemas
# =============================================================================


class PurchaseDetails(BaseModel):
    """Purchase details for course enrollment."""

    purchase_id: str | None = Field(
        None, alias="purchaseId", description="Purchase transaction identifier"
    )
    type: str = Field(
        ...,
        description="Purchase type",
        examples=["one_time", "subscription", "rental"],
    )
    amount: float = Field(..., description="Purchase amount", ge=0)
    currency: str = Field("USD", description="Currency code", pattern=r"^[A-Z]{3}$")
    status: str = Field(
        ...,
        description="Purchase status",
        examples=["pending", "completed", "failed", "refunded"],
    )
    expires_at: datetime | None = Field(
        None,
        alias="expiresAt",
        description="Expiration timestamp (for rentals/subscriptions)",
    )

    @field_validator("type")
    @classmethod
    def validate_type(cls, v: str) -> str:
        """Validate purchase type."""
        allowed = ["one_time", "subscription", "rental"]
        if v not in allowed:
            raise ValueError(f"Purchase type must be one of: {', '.join(allowed)}")
        return v

    @field_validator("status")
    @classmethod
    def validate_status(cls, v: str) -> str:
        """Validate purchase status."""
        allowed = ["pending", "completed", "failed", "refunded"]
        if v not in allowed:
            raise ValueError(f"Purchase status must be one of: {', '.join(allowed)}")
        return v

    model_config = ConfigDict(populate_by_name=True)


class EnrollmentProgress(BaseModel):
    """User progress within an enrolled course."""

    percentage: float = Field(0.0, description="Completion percentage", ge=0, le=100)
    completed_resources: list[str] = Field(
        default_factory=list,
        alias="completedResources",
        description="Completed resource IDs",
    )
    last_accessed: datetime | None = Field(
        None, alias="lastAccessed", description="Last access timestamp"
    )
    total_study_time: int = Field(
        0, alias="totalStudyTime", description="Total study time in minutes", ge=0
    )
    is_completed: bool = Field(
        False, alias="isCompleted", description="Course completed"
    )
    completed_at: datetime | None = Field(
        None, alias="completedAt", description="Completion timestamp"
    )

    model_config = ConfigDict(populate_by_name=True)


class Certificate(BaseModel):
    """Course completion certificate."""

    generated: bool = Field(False, description="Whether certificate has been generated")
    url: HttpUrl | None = Field(None, description="Certificate URL")
    generated_at: datetime | None = Field(
        None, alias="generatedAt", description="Certificate generation timestamp"
    )
    certificate_id: str | None = Field(
        None, alias="certificateId", description="Certificate identifier"
    )

    model_config = ConfigDict(populate_by_name=True)


class Enrollment(BaseModel):
    """Complete enrollment record."""

    id: str = Field(..., description="Enrollment identifier")
    user_id: str = Field(
        ...,
        alias="userId",
        description="User identifier",
        # FIX: Allow underscores in ID
        pattern=r"^usr_[a-zA-Z0-9_]+$",
    )
    course_id: str = Field(
        ...,
        alias="courseId",
        description="Course identifier",
        # FIX: Allow underscores in ID
        pattern=r"^crs_[a-zA-Z0-9_]+$",
    )
    course_title: str | None = Field(
        None, alias="courseTitle", description="Course title"
    )
    purchase: PurchaseDetails | None = Field(None, description="Purchase details")
    progress: EnrollmentProgress = Field(
        default_factory=EnrollmentProgress, description="User progress"
    )
    certificate: Certificate | None = Field(None, description="Certificate details")
    notes: str | None = Field(None, description="User notes", max_length=5000)
    enrolled_at: datetime = Field(
        ..., alias="enrolledAt", description="Enrollment timestamp"
    )
    last_accessed_at: datetime | None = Field(
        None, alias="lastAccessedAt", description="Last access timestamp"
    )

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "id": "enr_abc123def",
                "userId": "usr_12345abcde",
                "courseId": "crs_english_101",
                "courseTitle": "English Grammar Mastery",
                "purchase": {
                    "type": "one_time",
                    "amount": 49.99,
                    "currency": "USD",
                    "status": "completed",
                },
                "progress": {
                    "percentage": 65.0,
                    "completedResources": ["res_grammar_123", "res_grammar_124"],
                    "totalStudyTime": 840,
                    "isCompleted": False,
                },
                "enrolledAt": "2024-01-15T10:30:00Z",
                "lastAccessedAt": "2024-03-19T14:25:00Z",
            }
        },
        populate_by_name=True,
    )


# =============================================================================
# Course Filter Parameters
# =============================================================================


class CourseFilterParams(BaseModel):
    """Query parameters for filtering courses."""

    page: int = Field(1, ge=1, description="Page number")
    limit: int = Field(20, ge=1, le=100, description="Items per page")
    education_level: str | None = Field(
        None, alias="educationLevel", description="Filter by education level"
    )
    exam_type: str | None = Field(
        None, alias="examType", description="Filter by exam type"
    )
    category: str | None = Field(None, description="Filter by category")
    difficulty: str | None = Field(None, description="Filter by difficulty")
    price_range_min: float | None = Field(
        None, alias="priceRangeMin", description="Minimum price", ge=0
    )
    price_range_max: float | None = Field(
        None, alias="priceRangeMax", description="Maximum price", ge=0
    )
    is_free: bool | None = Field(
        None, alias="isFree", description="Filter free courses"
    )
    search: str | None = Field(None, description="Search keywords", max_length=200)
    tags: list[str] | None = Field(None, description="Filter by tags", max_length=20)
    sort_by: str = Field(
        "createdAt",
        alias="sortBy",
        description="Sort field",
        examples=["title", "createdAt", "price", "rating", "popularity"],
    )
    sort_order: str = Field(
        "desc", alias="sortOrder", description="Sort order", examples=["asc", "desc"]
    )
    include_enrolled: bool = Field(
        False,
        alias="includeEnrolled",
        description="Include enrolled courses in results",
    )

    @field_validator("difficulty")
    @classmethod
    def validate_difficulty(cls, v: str | None) -> str | None:
        """Validate difficulty level."""
        if v is None:
            return v
        allowed = ["beginner", "intermediate", "advanced", "expert"]
        if v not in allowed:
            raise ValueError(f"Difficulty must be one of: {', '.join(allowed)}")
        return v

    @field_validator("sort_by")
    @classmethod
    def validate_sort_by(cls, v: str) -> str:
        """Validate sort field."""
        allowed = ["title", "createdAt", "price", "rating", "popularity"]
        if v not in allowed:
            raise ValueError(f"Sort field must be one of: {', '.join(allowed)}")
        return v

    @field_validator("sort_order")
    @classmethod
    def validate_sort_order(cls, v: str) -> str:
        """Validate sort order."""
        if v not in ["asc", "desc"]:
            raise ValueError("Sort order must be 'asc' or 'desc'")
        return v

    @model_validator(mode="after")
    def validate_price_range(self) -> "CourseFilterParams":
        """Validate price range."""
        # FIX: Replaced '&' with 'and' and corrected logic flow
        if (
            self.price_range_min is not None
            and self.price_range_max is not None
            and self.price_range_min > self.price_range_max
        ):
            raise ValueError("Minimum price cannot exceed maximum price")
        return self

    model_config = ConfigDict(populate_by_name=True)


# =============================================================================
# Course Progress Schemas
# =============================================================================


class LessonProgress(BaseModel):
    """Progress for a specific lesson."""

    lesson_id: str = Field(
        ...,
        alias="lessonId",
        description="Lesson identifier",
        # FIX: Allow underscores in ID
        pattern=r"^les_[a-zA-Z0-9_]+$",
    )
    is_completed: bool = Field(..., alias="isCompleted", description="Lesson completed")
    completed_at: datetime | None = Field(
        None, alias="completedAt", description="Completion timestamp"
    )
    time_spent: int = Field(0, alias="timeSpent", description="Time spent in minutes")

    model_config = ConfigDict(populate_by_name=True)


class ModuleProgress(BaseModel):
    """Progress for a course module."""

    module_id: str = Field(
        ...,
        alias="moduleId",
        description="Module identifier",
        # FIX: Allow underscores in ID
        pattern=r"^mod_[a-zA-Z0-9_]+$",
    )
    module_title: str = Field(..., alias="moduleTitle", description="Module title")
    completed_lessons: int = Field(
        ..., alias="completedLessons", description="Number of completed lessons", ge=0
    )
    total_lessons: int = Field(
        ..., alias="totalLessons", description="Total number of lessons", ge=0
    )
    completion_percentage: float = Field(
        ...,
        alias="completionPercentage",
        description="Module completion percentage",
        ge=0,
        le=100,
    )
    lessons: list[LessonProgress] = Field(..., description="Lesson progress details")

    model_config = ConfigDict(populate_by_name=True)


class CourseProgressDetail(BaseModel):
    """Detailed course progress for a user."""

    course_id: str = Field(
        ...,
        alias="courseId",
        description="Course identifier",
        # FIX: Allow underscores in ID
        pattern=r"^crs_[a-zA-Z0-9_]+$",
    )
    course_title: str = Field(..., alias="courseTitle", description="Course title")
    overall_percentage: float = Field(
        ...,
        alias="overallPercentage",
        description="Overall course completion percentage",
        ge=0,
        le=100,
    )
    total_study_time: int = Field(
        ..., alias="totalStudyTime", description="Total study time in minutes", ge=0
    )
    modules: list[ModuleProgress] = Field(..., description="Module progress details")
    last_accessed: datetime | None = Field(
        None, alias="lastAccessed", description="Last access timestamp"
    )
    estimated_remaining: int | None = Field(
        None,
        alias="estimatedRemaining",
        description="Estimated remaining time in minutes",
    )

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "courseId": "crs_english_101",
                "courseTitle": "English Grammar Mastery",
                "overallPercentage": 65.0,
                "totalStudyTime": 840,
                "modules": [],
                "lastAccessed": "2024-03-19T14:25:00Z",
                "estimatedRemaining": 360,
            }
        },
        populate_by_name=True,
    )
