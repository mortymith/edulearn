"""
Resource Management Pydantic Schemas for EduLearn API
This module contains schemas for educational resource management:
- Resource listing with advanced filtering
- Resource details with content and metadata
- Resource contributions and reviews
- AI-powered query assistance

Usage Examples:
    # Resource list response
    resources = ResourceListResponse(
        success=True,
        data=[
            Resource(
                id="res_grammar_123",
                title="English Grammar Mastery: Present Perfect",
                type="video",
                accessType="premium",
                educationLevel="college",
                tags=["grammar", "present-perfect"]
            )
        ],
        pagination=Pagination(page=1, limit=20, totalItems=97, totalPages=5)
    )

    # Resource contribution
    contribution = ResourceContribution(
        title="Advanced Calculus Exercises",
        type="exercise",
        license="creative_commons",
        educationLevel="college",
        tags=["calculus", "derivatives"]
    )

    # AI query request
    ai_query = AIQueryRequest(
        query="Explain the difference between present perfect and past simple",
        context=AIQueryContext(courseId="crs_english_101"),
        language="en",
        stepByStep=True
    )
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
# Base Resource Schemas
# =============================================================================
class Resource(BaseModel):
    """
    Core resource information for list views.
    Includes essential metadata for resource listing and search results.
    """

    id: str = Field(
        ...,
        description="Unique resource identifier",
        pattern=r"^res_[a-zA-Z0-9_]+$",  # FIXED: Added underscore to pattern
        examples=["res_grammar_123"],
    )
    title: str = Field(
        ...,
        description="Resource title",
        max_length=300,
        examples=["English Grammar Mastery: Present Perfect"],
    )
    description: str | None = Field(
        None,
        description="Resource description",
        max_length=2000,
        examples=["Comprehensive guide to present perfect tense with exercises"],
    )
    type: str = Field(
        ...,
        description="Resource type",
        examples=["video", "pdf", "quiz", "exercise", "interactive", "audio"],
    )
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
        examples=[
            "TOEFL",
            "IGCSE",
            "SAT",
            "ACT",
            "GRE",
            "GMAT",
            "IELTS",
            "CUSTOM",
            "NONE",
        ],
    )
    subject: str | None = Field(
        None,
        description="Subject area",
        max_length=100,
        examples=["English Grammar", "Calculus"],
    )
    course_id: str | None = Field(
        None,
        alias="courseId",
        description="Associated course identifier",
        pattern=r"^crs_[a-zA-Z0-9_]+$",  # FIXED: Added underscore to pattern
        examples=["crs_english_101"],
    )
    tags: list[str] = Field(
        default_factory=list,
        description="Resource tags for categorization",
        max_length=20,
        examples=[["grammar", "present-perfect", "intermediate"]],
    )
    thumbnail: HttpUrl | None = Field(
        None,
        description="Thumbnail image URL",
        examples=["https://cdn.edulearn.com/resources/thumbnails/grammar-123.jpg"],
    )
    file_size: int | None = Field(
        None,
        alias="fileSize",
        description="File size in bytes",
        ge=0,
        examples=[15728640],
    )
    duration: int | None = Field(
        None,
        description="Duration in minutes (for video/audio/quiz)",
        ge=0,
        examples=[15],
    )
    pages: int | None = Field(
        None,
        description="Number of pages (for PDF resources)",
        ge=1,
        examples=[25],
    )
    author: str | None = Field(
        None,
        description="Resource author",
        max_length=200,
        examples=["Dr. Sarah Johnson"],
    )
    version: str = Field(
        "1.0.0",
        description="Resource version",
        pattern=r"^\d+\.\d+\.\d+$",
        examples=["2.1.0"],
    )
    created_at: datetime = Field(
        ..., alias="createdAt", description="Creation timestamp"
    )
    updated_at: datetime | None = Field(
        None, alias="updatedAt", description="Last update timestamp"
    )
    popularity: int = Field(
        0, description="Number of accesses/downloads", ge=0, examples=[15420]
    )
    rating: float | None = Field(
        None, description="Average rating (1-5)", ge=0, le=5, examples=[4.7]
    )
    rating_count: int = Field(
        0, alias="ratingCount", description="Number of ratings", ge=0, examples=[325]
    )
    is_bookmarked: bool = Field(
        False,
        alias="isBookmarked",
        description="Whether user has bookmarked this resource",
    )
    is_downloaded: bool = Field(
        False,
        alias="isDownloaded",
        description="Whether resource is downloaded for offline access",
    )
    access_type: str = Field(
        ...,
        alias="accessType",
        description="Access requirement",
        examples=["free", "premium", "enrolled_only"],
    )
    difficulty: str | None = Field(
        None,
        description="Difficulty level",
        examples=["beginner", "intermediate", "advanced", "expert"],
    )
    language: str = Field(
        "en",
        description="Resource language",
        examples=["en", "es", "fr", "zh", "ar"],
    )
    links: dict[str, str] | None = Field(
        None, alias="_links", description="HATEOAS links for resource actions"
    )

    @field_validator("type")
    @classmethod
    def validate_type(cls, v: str) -> str:
        """Validate resource type."""
        allowed = ["video", "pdf", "quiz", "exercise", "interactive", "audio"]
        if v not in allowed:
            raise ValueError(f"Resource type must be one of: {', '.join(allowed)}")
        return v

    @field_validator("access_type")
    @classmethod
    def validate_access_type(cls, v: str) -> str:
        """Validate access type."""
        allowed = ["free", "premium", "enrolled_only"]
        if v not in allowed:
            raise ValueError(f"Access type must be one of: {', '.join(allowed)}")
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

    @field_validator("language")
    @classmethod
    def validate_language(cls, v: str) -> str:
        """Validate language code."""
        allowed = ["en", "es", "fr", "zh", "ar"]
        if v not in allowed:
            raise ValueError(f"Language must be one of: {', '.join(allowed)}")
        return v

    @field_validator("tags")
    @classmethod
    def validate_tags(cls, v: list[str]) -> list[str]:
        """Validate tags format - strip whitespace, lowercase, and reject empty tags."""
        if not v:
            return []

        cleaned_tags = []
        for tag in v:
            cleaned = tag.strip()
            if not cleaned:
                raise ValueError("Tags cannot be empty or whitespace-only")
            cleaned_tags.append(cleaned.lower())

        if len(cleaned_tags) > 20:
            raise ValueError("Maximum 20 tags allowed")

        return cleaned_tags

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "id": "res_grammar_123",
                "title": "English Grammar Mastery: Present Perfect",
                "description": "Comprehensive guide to present perfect tense with exercises",
                "type": "video",
                "educationLevel": "college",
                "examType": "TOEFL",
                "subject": "English Grammar",
                "courseId": "crs_english_101",
                "tags": ["grammar", "present-perfect", "intermediate"],
                "thumbnail": "https://cdn.edulearn.com/resources/thumbnails/grammar-123.jpg",
                "fileSize": 15728640,
                "duration": 15,
                "author": "Dr. Sarah Johnson",
                "version": "2.1.0",
                "createdAt": "2024-01-15T10:30:00Z",
                "updatedAt": "2024-02-20T14:25:00Z",
                "popularity": 15420,
                "rating": 4.7,
                "ratingCount": 325,
                "isBookmarked": True,
                "isDownloaded": False,
                "accessType": "premium",
                "difficulty": "intermediate",
                "language": "en",
            }
        },
        populate_by_name=True,
    )


# =============================================================================
# Resource Detail Schemas
# =============================================================================
class ContentSection(BaseModel):
    """Content section within a resource."""

    id: str = Field(..., description="Section identifier")
    title: str = Field(..., description="Section title")
    type: str = Field(
        ...,
        description="Section type",
        examples=["section", "chapter", "page", "attachment"],
    )
    url: HttpUrl | None = Field(None, description="Section content URL")
    order: int = Field(..., description="Section order", ge=0)

    @field_validator("type")
    @classmethod
    def validate_type(cls, v: str) -> str:
        """Validate section type."""
        allowed = ["section", "chapter", "page", "attachment"]
        if v not in allowed:
            raise ValueError(f"Section type must be one of: {', '.join(allowed)}")
        return v


class DownloadFormat(BaseModel):
    """Available download formats for a resource."""

    format: str = Field(
        ...,
        description="File format",
        examples=["pdf", "epub", "mobi", "mp4", "mp3"],
    )
    size: int = Field(..., description="File size in bytes", ge=0)
    url: HttpUrl = Field(..., description="Download URL")

    @field_validator("format")
    @classmethod
    def validate_format(cls, v: str) -> str:
        """Validate format type."""
        allowed = ["pdf", "epub", "mobi", "mp4", "mp3"]
        if v not in allowed:
            raise ValueError(f"Format must be one of: {', '.join(allowed)}")
        return v


class ResourceMetadata(BaseModel):
    """Extended resource metadata."""

    isbn: str | None = Field(
        None,
        description="ISBN number for books",
        pattern=r"^(?:97[89]\d{10}|\d{9}[\dX])$",
        examples=["9783161484100"],
    )
    publisher: str | None = Field(None, description="Publisher name")
    publication_year: int | None = Field(
        None,
        alias="publicationYear",
        description="Year of publication",
        ge=1900,
        le=2100,
        examples=[2024],
    )
    edition: str | None = Field(None, description="Edition information")

    model_config = ConfigDict(populate_by_name=True)


class ResourceDetail(Resource):
    """
    Detailed resource information.
    Extends base Resource with content, prerequisites, reviews, and download options.
    """

    content: list[ContentSection] | None = Field(
        None, description="Resource content structure"
    )
    prerequisites: list[str] = Field(
        default_factory=list,
        description="Prerequisite resource IDs",
        examples=[["res_basic_grammar_101", "res_parts_of_speech"]],
    )
    related_resources: list[Resource] = Field(
        default_factory=list, alias="relatedResources", description="Related resources"
    )
    reviews: list["Review"] = Field(default_factory=list, description="User reviews")
    metadata: ResourceMetadata | None = Field(None, description="Extended metadata")
    download_formats: list[DownloadFormat] = Field(
        default_factory=list,
        alias="downloadFormats",
        description="Available download formats",
    )

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "id": "res_grammar_123",
                "title": "English Grammar Mastery: Present Perfect",
                "type": "video",
                "accessType": "premium",
                "content": [
                    {
                        "id": "sec_1",
                        "title": "Introduction",
                        "type": "section",
                        "order": 0,
                    }
                ],
                "prerequisites": ["res_basic_grammar_101"],
                "relatedResources": [],
                "downloadFormats": [
                    {
                        "format": "mp4",
                        "size": 15728640,
                        "url": "https://cdn.edulearn.com/resources/grammar-123.mp4",
                    }
                ],
            }
        },
        populate_by_name=True,
    )


# =============================================================================
# Review Schemas
# =============================================================================
class Review(BaseModel):
    """User review for a resource."""

    id: str = Field(..., description="Review identifier")
    user_id: str = Field(
        ...,
        alias="userId",
        description="User identifier",
        pattern=r"^usr_[a-zA-Z0-9_]+$",  # FIXED: Added underscore to pattern
        examples=["usr_12345abcde"],
    )
    display_name: str = Field(
        ...,
        alias="displayName",
        description="User's display name (not real name for privacy)",
        max_length=50,
        examples=["John D.", "EnglishLearner"],
    )
    rating: int = Field(..., description="Rating (1-5)", ge=1, le=5, examples=[4])
    comment: str | None = Field(
        None,
        description="Review comment",
        max_length=2000,
        examples=[
            "Excellent resource! Very helpful for understanding present perfect."
        ],
    )
    created_at: datetime = Field(
        ..., alias="createdAt", description="Review creation timestamp"
    )
    updated_at: datetime | None = Field(
        None, alias="updatedAt", description="Last update timestamp"
    )
    helpful_count: int = Field(
        0,
        alias="helpfulCount",
        description="Number of users who found this review helpful",
        ge=0,
    )

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "id": "rev_abc123",
                "userId": "usr_12345abcde",
                "displayName": "John D.",
                "rating": 4,
                "comment": "Excellent resource! Very helpful for understanding present perfect.",
                "createdAt": "2024-02-15T10:30:00Z",
                "helpfulCount": 12,
            }
        },
        populate_by_name=True,
    )


# =============================================================================
# Resource List Response Schemas
# =============================================================================
class ResourceListResponse(BaseModel):
    """Paginated list of resources."""

    success: bool = Field(True, description="Indicates operation success")
    data: list[Resource] = Field(..., description="List of resources")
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
                    "self": "/v1/resources?page=1&limit=20",
                    "next": "/v1/resources?page=2&limit=20",
                },
            }
        },
        populate_by_name=True,
    )


# =============================================================================
# Resource Contribution Schemas
# =============================================================================
class ResourceContribution(BaseModel):
    """
    Resource contribution schema.
    Allows users to submit new resources for review.
    Uses multipart/form-data for file uploads.
    """

    title: str = Field(..., description="Resource title", min_length=1, max_length=200)
    description: str | None = Field(
        None, description="Resource description", max_length=2000
    )
    type: str = Field(
        ...,
        description="Resource type",
        examples=["pdf", "video", "quiz", "exercise", "interactive"],
    )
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
        examples=["TOEFL", "IGCSE", "SAT", "ACT", "GRE", "GMAT", "IELTS", "NONE"],
    )
    subject: str | None = Field(None, description="Subject area", max_length=100)
    course_id: str | None = Field(
        None,
        alias="courseId",
        description="Associated course identifier",
        pattern=r"^crs_[a-zA-Z0-9_]+$",  # FIXED: Added underscore to pattern
    )
    tags: list[str] = Field(
        default_factory=list,
        description="Resource tags",
        max_length=20,
        max_items=20,
    )
    file: bytes | None = Field(
        None, description="Resource file (multipart/form-data only)"
    )
    external_url: HttpUrl | None = Field(
        None, alias="externalUrl", description="External URL if contributing a link"
    )
    notes: str | None = Field(
        None, description="Notes for the reviewer", max_length=500
    )
    license: str = Field(
        ...,
        description="Content license",
        examples=["original", "public_domain", "creative_commons", "fair_use"],
    )

    @field_validator("type")
    @classmethod
    def validate_type(cls, v: str) -> str:
        """Validate resource type."""
        allowed = ["pdf", "video", "quiz", "exercise", "interactive"]
        if v not in allowed:
            raise ValueError(f"Resource type must be one of: {', '.join(allowed)}")
        return v

    @field_validator("license")
    @classmethod
    def validate_license(cls, v: str) -> str:
        """Validate license type."""
        allowed = ["original", "public_domain", "creative_commons", "fair_use"]
        if v not in allowed:
            raise ValueError(f"License must be one of: {', '.join(allowed)}")
        return v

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
    def validate_file_or_url(self) -> "ResourceContribution":
        """Ensure either file or external_url is provided, but not both."""
        has_file = self.file is not None
        has_url = self.external_url is not None

        if not has_file and not has_url:
            raise ValueError("Either file or externalUrl must be provided")

        if has_file and has_url:
            raise ValueError("Cannot provide both file and externalUrl")

        return self

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "title": "Advanced Calculus Exercises",
                "type": "exercise",
                "license": "creative_commons",
                "educationLevel": "college",
                "subject": "Calculus",
                "tags": ["calculus", "derivatives", "limits"],
                "externalUrl": "https://example.com/calculus-exercises.pdf",
                "notes": "This is a collection of exercises for advanced calculus students",
            }
        },
        populate_by_name=True,
    )


class ContributionData(BaseModel):
    """Data portion of resource contribution response."""

    contribution_id: str = Field(
        ...,
        alias="contributionId",
        description="Contribution identifier",
        pattern=r"^cont_[a-zA-Z0-9_]+$",  # FIXED: Added underscore to pattern
        examples=["cont_abc123def"],
    )
    status: str = Field(
        ...,
        description="Contribution status",
        examples=["pending", "under_review", "approved", "rejected"],
    )
    estimated_review_time: str | None = Field(
        None,
        alias="estimatedReviewTime",
        description="Estimated review time",
        examples=["48 hours"],
    )
    tracking_url: HttpUrl = Field(
        ..., alias="trackingUrl", description="URL to check contribution status"
    )

    @field_validator("status")
    @classmethod
    def validate_status(cls, v: str) -> str:
        """Validate status value."""
        allowed = ["pending", "under_review", "approved", "rejected"]
        if v not in allowed:
            raise ValueError(f"Status must be one of: {', '.join(allowed)}")
        return v

    model_config = ConfigDict(populate_by_name=True)


class ResourceContributionResponse(BaseModel):
    """Response after submitting a resource contribution."""

    success: bool = Field(True, description="Indicates submission success")
    message: str = Field("Resource submitted for review", description="Success message")
    data: ContributionData = Field(..., description="Contribution details")

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "success": True,
                "message": "Resource submitted for review",
                "data": {
                    "contributionId": "cont_abc123def",
                    "status": "pending",
                    "estimatedReviewTime": "48 hours",
                    "trackingUrl": "https://api.edulearn.com/v1/resources/contributions/cont_abc123def",
                },
            }
        },
        populate_by_name=True,
    )


# =============================================================================
# Resource Filter Parameters
# =============================================================================
class ResourceFilterParams(BaseModel):
    """Query parameters for filtering resources."""

    page: int = Field(1, ge=1, description="Page number")
    limit: int = Field(20, ge=1, le=100, description="Items per page")
    education_level: str | None = Field(
        None, alias="educationLevel", description="Filter by education level"
    )
    exam_type: str | None = Field(
        None, alias="examType", description="Filter by exam type"
    )
    course_id: str | None = Field(
        None,
        alias="courseId",
        description="Filter by course",
        pattern=r"^crs_[a-zA-Z0-9_]+$",  # FIXED: Added underscore to pattern
    )
    resource_type: str | None = Field(
        None, alias="resourceType", description="Filter by resource type"
    )
    subject: str | None = Field(None, description="Filter by subject", max_length=100)
    search: str | None = Field(None, description="Search keywords", max_length=200)
    tags: list[str] | None = Field(None, description="Filter by tags", max_length=20)
    difficulty: str | None = Field(None, description="Filter by difficulty")
    access_type: str | None = Field(
        None, alias="accessType", description="Filter by access type"
    )
    sort_by: str = Field(
        "createdAt",
        alias="sortBy",
        description="Sort field",
        examples=["title", "createdAt", "popularity", "rating", "relevance"],
    )
    sort_order: str = Field(
        "desc",
        alias="sortOrder",
        description="Sort order",
        examples=["asc", "desc"],
    )
    include_bookmarked: bool = Field(
        False,
        alias="includeBookmarked",
        description="Include user's bookmarked status",
    )

    @field_validator("resource_type")
    @classmethod
    def validate_resource_type(cls, v: str | None) -> str | None:
        """Validate resource type."""
        if v is None:
            return v
        allowed = ["video", "pdf", "quiz", "exercise", "interactive", "audio"]
        if v not in allowed:
            raise ValueError(f"Resource type must be one of: {', '.join(allowed)}")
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

    @field_validator("access_type")
    @classmethod
    def validate_access_type(cls, v: str | None) -> str | None:
        """Validate access type."""
        if v is None:
            return v
        allowed = ["free", "premium", "enrolled_only"]
        if v not in allowed:
            raise ValueError(f"Access type must be one of: {', '.join(allowed)}")
        return v

    @field_validator("sort_by")
    @classmethod
    def validate_sort_by(cls, v: str) -> str:
        """Validate sort field."""
        allowed = ["title", "createdAt", "popularity", "rating", "relevance"]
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

    model_config = ConfigDict(populate_by_name=True)


# =============================================================================
# AI Query Schemas
# =============================================================================
class AIQueryContext(BaseModel):
    """Context for AI query."""

    course_id: str | None = Field(
        None,
        alias="courseId",
        description="Course context",
        pattern=r"^crs_[a-zA-Z0-9_]+$",  # FIXED: Added underscore to pattern
    )
    resource_id: str | None = Field(
        None,
        alias="resourceId",
        description="Resource context",
        pattern=r"^res_[a-zA-Z0-9_]+$",  # FIXED: Added underscore to pattern
    )
    page_number: int | None = Field(
        None, alias="pageNumber", description="Page number within resource", ge=1
    )
    selected_text: str | None = Field(
        None,
        alias="selectedText",
        description="Selected text the user is asking about",
        max_length=1000,
    )
    previous_query_id: str | None = Field(
        None,
        alias="previousQueryId",
        description="Previous query ID for conversation context",
        pattern=r"^aiq_[a-zA-Z0-9_]+$",  # FIXED: Added underscore to pattern
    )

    model_config = ConfigDict(populate_by_name=True)


class AIQueryRequest(BaseModel):
    """AI query request schema."""

    query: str = Field(
        ..., description="Natural language question", min_length=3, max_length=2000
    )
    context: AIQueryContext | None = Field(None, description="Query context")
    language: str = Field(
        "en",
        description="Response language",
        examples=["en", "es", "fr", "zh", "ar"],
    )
    response_format: str = Field(
        "text",
        alias="responseFormat",
        description="Response format",
        examples=["text", "markdown", "json"],
    )
    include_sources: bool = Field(
        True,
        alias="includeSources",
        description="Include source references in response",
    )
    step_by_step: bool = Field(
        False, alias="stepByStep", description="Request step-by-step explanation"
    )

    @field_validator("language")
    @classmethod
    def validate_language(cls, v: str) -> str:
        """Validate language code."""
        allowed = ["en", "es", "fr", "zh", "ar"]
        if v not in allowed:
            raise ValueError(f"Language must be one of: {', '.join(allowed)}")
        return v

    @field_validator("response_format")
    @classmethod
    def validate_response_format(cls, v: str) -> str:
        """Validate response format."""
        allowed = ["text", "markdown", "json"]
        if v not in allowed:
            raise ValueError(f"Response format must be one of: {', '.join(allowed)}")
        return v

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "query": "Explain the difference between present perfect and past simple",
                "context": {
                    "courseId": "crs_english_101",
                    "resourceId": "res_grammar_123",
                    "pageNumber": 45,
                },
                "language": "en",
                "responseFormat": "markdown",
                "stepByStep": True,
            }
        },
        populate_by_name=True,
    )


class AIQuerySource(BaseModel):
    """Source reference for AI response."""

    resource_id: str = Field(
        ...,
        alias="resourceId",
        description="Source resource identifier",
        pattern=r"^res_[a-zA-Z0-9_]+$",  # FIXED: Added underscore to pattern
    )
    title: str = Field(..., description="Source title")
    page_number: int | None = Field(
        None, alias="pageNumber", description="Page number within resource", ge=1
    )
    excerpt: str | None = Field(None, description="Relevant excerpt")
    relevance: float = Field(
        ..., description="Relevance score (0-1)", ge=0, le=1, examples=[0.95]
    )

    model_config = ConfigDict(populate_by_name=True)


class AIQueryMetadata(BaseModel):
    """Metadata about AI response."""

    model: str | None = Field(None, description="AI model used")
    tokens_used: int | None = Field(
        None, alias="tokensUsed", description="Number of tokens used", ge=0
    )

    model_config = ConfigDict(populate_by_name=True)


class AIQueryData(BaseModel):
    """Data portion of AI query response."""

    answer: str = Field(..., description="AI-generated answer")
    sources: list[AIQuerySource] | None = Field(None, description="Source references")
    confidence: float | None = Field(
        None, description="Confidence score (0-1)", ge=0, le=1
    )
    suggestions: list[str] | None = Field(None, description="Follow-up suggestions")
    related_questions: list[str] | None = Field(
        None, alias="relatedQuestions", description="Related questions to explore"
    )
    metadata: AIQueryMetadata | None = Field(None, description="Response metadata")

    model_config = ConfigDict(populate_by_name=True)


class AIQueryResponse(BaseModel):
    """AI query response schema."""

    success: bool = Field(True, description="Indicates query success")
    data: AIQueryData = Field(..., description="AI response data")
    processing_time: int = Field(
        ...,
        alias="processingTime",
        description="Processing time in milliseconds",
        ge=0,
    )
    query_id: str = Field(
        ...,
        alias="queryId",
        description="Unique query identifier",
        pattern=r"^aiq_[a-zA-Z0-9_]+$",  # FIXED: Added underscore to pattern
    )
    remaining_queries: int | None = Field(
        None,
        alias="remainingQueries",
        description="Remaining queries for today",
        ge=0,
    )

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "success": True,
                "data": {
                    "answer": "The present perfect tense connects past actions to the present...",
                    "sources": [
                        {
                            "resourceId": "res_grammar_123",
                            "title": "English Grammar Guide",
                            "pageNumber": 45,
                            "relevance": 0.95,
                        }
                    ],
                    "confidence": 0.95,
                    "suggestions": ["Practice with these exercises"],
                    "relatedQuestions": ["When do we use present perfect continuous?"],
                },
                "processingTime": 1250,
                "queryId": "aiq_abc123def",
                "remainingQueries": 42,
            }
        },
        populate_by_name=True,
    )


# =============================================================================
# Webhook Schemas
# =============================================================================
class PaymentWebhookPayload(BaseModel):
    """Payment provider webhook payload."""

    provider: str = Field(
        ...,
        description="Payment provider",
        examples=["stripe", "paypal", "apple_pay", "google_pay"],
    )
    event: str = Field(
        ...,
        description="Provider-specific event type",
        max_length=100,
        examples=["payment_intent.succeeded", "checkout.session.completed"],
    )
    data: dict[str, Any] = Field(..., description="Provider-specific event payload")

    @field_validator("provider")
    @classmethod
    def validate_provider(cls, v: str) -> str:
        """Validate provider."""
        allowed = ["stripe", "paypal", "apple_pay", "google_pay"]
        if v not in allowed:
            raise ValueError(f"Provider must be one of: {', '.join(allowed)}")
        return v

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "provider": "stripe",
                "event": "payment_intent.succeeded",
                "data": {
                    "id": "pi_123456789",
                    "amount": 4999,
                    "currency": "usd",
                    "status": "succeeded",
                },
            }
        },
        populate_by_name=True,
    )


# Forward reference for Review
ResourceDetail.model_rebuild()
