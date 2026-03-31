"""
Common Pydantic Schemas for EduLearn API

This module contains shared schema components used across multiple API endpoints:
- RFC 7807 Problem Details for error responses
- Pagination metadata
- Generic success responses
- Base timestamp and audit fields

Usage Examples:
    # Error response
    error = ProblemDetail(
        type="https://api.edulearn.com/errors/validation-error",
        title="Validation Error",
        status=400,
        detail="The request contains invalid fields",
        errors=[{"field": "password", "message": "Password too weak"}]
    )

    # Paginated response
    response = {
        "success": True,
        "data": items,
        "pagination": Pagination(page=1, limit=20, totalItems=97, totalPages=5)
    }

    # Success response
    success = SuccessResponse(
        success=True,
        message="Operation completed successfully",
        requestId="req_abc123def456"
    )
"""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

# ============================================================================
# RFC 7807 Problem Details for Error Responses
# ============================================================================


class ProblemDetailError(BaseModel):
    """Detailed field-level validation error."""

    field: str = Field(
        ...,
        description="Name of the field that caused the error",
        examples=["password", "email"],
    )
    message: str = Field(
        ...,
        description="Human-readable error message",
        examples=["Password must contain at least one uppercase letter"],
    )
    code: str | None = Field(
        None,
        description="Error code for programmatic handling",
        examples=["PASSWORD_TOO_WEAK", "EMAIL_ALREADY_EXISTS"],
    )

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "field": "password",
                "message": "Password must contain at least one uppercase letter",
                "code": "PASSWORD_TOO_WEAK",
            }
        }
    )


class ProblemDetail(BaseModel):
    """
    RFC 7807 Problem Details for HTTP APIs.

    Provides standardized error responses across all API endpoints.
    """

    type: str = Field(
        ...,
        description="URI identifying the problem type",
        examples=["https://api.edulearn.com/errors/validation-error"],
    )
    title: str = Field(
        ...,
        description="Short human-readable summary of the problem type",
        examples=["Validation Error", "Unauthorized"],
    )
    status: int = Field(
        ...,
        description="HTTP status code",
        ge=100,
        le=599,
        examples=[400, 401, 403, 404, 422, 429, 500],
    )
    detail: str | None = Field(
        None,
        description="Human-readable explanation specific to this occurrence",
        examples=["The request contains invalid fields"],
    )
    instance: str | None = Field(
        None,
        description="URI identifying the specific occurrence of the problem",
        examples=["/auth/register"],
    )
    errors: list[ProblemDetailError] | None = Field(
        None, description="Detailed field-level validation errors"
    )
    timestamp: datetime | None = Field(
        None, description="Timestamp of when the error occurred"
    )
    request_id: str | None = Field(
        None,
        alias="requestId",
        description="Unique request identifier for distributed tracing",
        examples=["req_abc123def456"],
    )

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "type": "https://api.edulearn.com/errors/validation-error",
                "title": "Validation Error",
                "status": 400,
                "detail": "The request contains invalid fields",
                "instance": "/auth/register",
                "errors": [
                    {
                        "field": "password",
                        "message": "Password must contain at least one uppercase letter",
                        "code": "PASSWORD_TOO_WEAK",
                    }
                ],
                "timestamp": "2024-03-20T15:30:00Z",
                "requestId": "req_abc123def456",
            }
        },
        populate_by_name=True,
    )


# ============================================================================
# Pagination Components
# ============================================================================


class Pagination(BaseModel):
    """
    Pagination metadata for list responses.

    Provides consistent pagination information across all list endpoints.
    """

    page: int = Field(
        ..., description="Current page number (1-indexed)", ge=1, examples=[1, 2, 3]
    )
    limit: int = Field(
        ...,
        description="Number of items per page",
        ge=1,
        le=100,
        examples=[20, 50, 100],
    )
    total_items: int = Field(
        ...,
        alias="totalItems",
        description="Total number of items across all pages",
        ge=0,
        examples=[97, 245, 1000],
    )
    total_pages: int = Field(
        ...,
        alias="totalPages",
        description="Total number of pages available",
        ge=0,
        examples=[5, 10, 25],
    )
    has_next: bool = Field(
        ...,
        alias="hasNext",
        description="Whether there is a next page available",
        examples=[True, False],
    )
    has_prev: bool = Field(
        ...,
        alias="hasPrev",
        description="Whether there is a previous page available",
        examples=[True, False],
    )

    @field_validator("total_pages", mode="before")
    @classmethod
    def validate_total_pages(cls, v: int, info) -> int:
        """Ensure total_pages is consistent with total_items and limit."""
        # Check 'total_items' (using the internal name) in info.data
        total_items = info.data.get("total_items")
        limit = info.data.get("limit")

        if total_items is not None and limit is not None:
            # Handle the zero items case specifically
            if total_items == 0:
                return 0

            # Standard ceiling division for pages
            return (total_items + limit - 1) // limit

        return v

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "page": 1,
                "limit": 20,
                "totalPages": 5,
                "totalItems": 97,
                "hasNext": True,
                "hasPrev": False,
            }
        },
        populate_by_name=True,
    )


class PaginatedLinks(BaseModel):
    """HATEOAS links for paginated responses."""

    self: str = Field(..., description="Link to the current page")
    next: str | None = Field(None, description="Link to the next page")
    prev: str | None = Field(None, description="Link to the previous page")
    first: str | None = Field(None, description="Link to the first page")
    last: str | None = Field(None, description="Link to the last page")

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "self": "/v1/resources?page=1&limit=20",
                "next": "/v1/resources?page=2&limit=20",
                "last": "/v1/resources?page=5&limit=20",
            }
        }
    )


# ============================================================================
# Generic Response Wrappers
# ============================================================================


class SuccessResponse(BaseModel):
    """
    Generic success response wrapper.

    Used for operations that don't return complex data structures.
    """

    success: bool = Field(
        ..., description="Indicates operation success", examples=[True]
    )
    message: str | None = Field(
        None,
        description="Human-readable success message",
        examples=["Operation completed successfully"],
    )
    timestamp: datetime | None = Field(None, description="Timestamp of the response")
    request_id: str | None = Field(
        None,
        alias="requestId",
        description="Unique request identifier",
        examples=["req_abc123def456"],
    )

    @field_validator("success")
    @classmethod
    def success_must_be_true(cls, v: bool) -> bool:
        """Ensure success is True for success responses."""
        if not v:
            raise ValueError("Success must be True for success responses")
        return v

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "success": True,
                "message": "Operation completed successfully",
                "timestamp": "2024-03-20T15:30:00Z",
                "requestId": "req_abc123def456",
            }
        },
        populate_by_name=True,
    )


class ListResponse(BaseModel):
    """
    Generic list response wrapper with pagination.

    Generic type T should be specified when using this schema.
    """

    success: bool = Field(True, description="Indicates operation success")
    data: list[Any] = Field(..., description="List of items")
    pagination: Pagination = Field(..., description="Pagination metadata")
    filters: dict[str, Any] | None = Field(
        None, description="Echo of the applied filter parameters"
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


# ============================================================================
# Common Field Types with Validation
# ============================================================================


class PhoneNumberStr(str):
    """Custom type for validated phone numbers in E.164 format."""

    @classmethod
    def __get_pydantic_core_schema__(cls, source_type, handler):
        from pydantic_core import core_schema

        def validate_phone(v: str) -> str:
            if not v or not isinstance(v, str):
                raise ValueError("Phone number must be a string")

            # Remove any whitespace
            v = v.strip()

            # Validate E.164 format: + followed by 1-15 digits
            import re

            pattern = r"^\+[1-9]\d{1,14}$"
            if not re.match(pattern, v):
                raise ValueError(
                    "Phone number must be in E.164 format (e.g., +1234567890)"
                )

            return v

        return core_schema.no_info_after_validator_function(
            validate_phone,
            core_schema.str_schema(),
        )


class ObjectIdStr(str):
    """Custom type for MongoDB ObjectId strings."""

    @classmethod
    def __get_pydantic_core_schema__(cls, source_type, handler):
        from pydantic_core import core_schema

        def validate_object_id(v: str) -> str:
            if not v or not isinstance(v, str):
                raise ValueError("ObjectId must be a string")

            # Validate MongoDB ObjectId format (24 hex chars)
            import re

            pattern = r"^[a-f0-9]{24}$"
            if not re.match(pattern, v):
                raise ValueError("Invalid ObjectId format")

            return v

        return core_schema.no_info_after_validator_function(
            validate_object_id,
            core_schema.str_schema(),
        )


# ============================================================================
# Timestamp Mixins
# ============================================================================


class TimestampMixin(BaseModel):
    """Mixin for models that include timestamp fields."""

    created_at: datetime | None = Field(
        None, alias="createdAt", description="Creation timestamp"
    )
    updated_at: datetime | None = Field(
        None, alias="updatedAt", description="Last update timestamp"
    )

    model_config = ConfigDict(populate_by_name=True)


# ============================================================================
# Audit Fields
# ============================================================================


class AuditFields(BaseModel):
    """Audit fields for tracking record changes."""

    created_by: str | None = Field(
        None,
        alias="createdBy",
        description="User ID who created the record",
        examples=["usr_12345abcde"],
    )
    created_at: datetime = Field(
        ..., alias="createdAt", description="Creation timestamp"
    )
    updated_at: datetime | None = Field(
        None, alias="updatedAt", description="Last update timestamp"
    )
    published_at: datetime | None = Field(
        None, alias="publishedAt", description="Publication timestamp"
    )

    model_config = ConfigDict(populate_by_name=True)
