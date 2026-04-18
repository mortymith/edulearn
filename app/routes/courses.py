"""
Router for OpenAPI tag: Courses
Implements endpoints: getCourse, getCourseModules
Generated from OpenAPI spec v1.0.0 - EduLearn API
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Path, status
from typing import Annotated

# Async PyMongo (v4.9+ native async)
from pymongo.asynchronous.database import AsyncDatabase
from bson import ObjectId

# Pre-generated imports (DO NOT modify these layers)
from app.schemas.courses import (
    Course,
    CourseModulesResponse,
)
from app.schemas.common import ProblemDetail
from app.services.course_service import (
    CourseService,
    CourseNotFoundError,
)
from app.dependencies.services import get_course_service
from app.dependencies.auth import get_current_user_oid
from app.schemas.common import ProblemDetail

# Router definition - MUST match OpenAPI tag exactly
router = APIRouter(
    prefix="/courses",
    tags=["Courses"],
    responses={
        400: {"model": ProblemDetail, "description": "Validation error"},
        401: {"model": ProblemDetail, "description": "Authentication required"},
        403: {"model": ProblemDetail, "description": "Insufficient permissions"},
        404: {"model": ProblemDetail, "description": "Resource not found"},
        500: {"model": ProblemDetail, "description": "Internal server error"},
        503: {"model": ProblemDetail, "description": "Service unavailable"},
    },
)


# ============================================================================
# Dependency Factories & Helpers
# ============================================================================



# ============================================================================
# Endpoint: GET /courses/{course_id} (getCourse)
# ============================================================================
@router.get(
    "/{course_id}",
    operation_id="getCourse",
    responses={
        200: {"model": Course, "description": "Course details retrieved successfully"},
        404: {"model": ProblemDetail, "description": "Course not found"},
    },
    description="Retrieves detailed information about a specific course including enrollment context.",
)
async def get_course(
    course_id: str = Path(
        ...,
        pattern=r"^crs_[a-zA-Z0-9]+$",
        description="Unique identifier of the course (slug)",
        example="crs_english_101",
    ),
    user_id: Annotated[ObjectId, Depends(get_current_user_oid)] = ...,
    service: Annotated[CourseService, Depends(get_course_service)] = ...,
) -> Course:
    """
    Get course detail.
    The service layer resolves the 'crs_...' slug to the DB document and enriches
    the response with 'is_enrolled' and 'progress' based on the authenticated user.
    """
    return await service.get_course(course_id, user_id)


# ============================================================================
# Endpoint: GET /courses/{course_id}/modules (getCourseModules)
# ============================================================================
@router.get(
    "/{course_id}/modules",
    operation_id="getCourseModules",
    responses={
        200: {
            "model": CourseModulesResponse,
            "description": "Course modules retrieved successfully",
        },
        403: {"model": ProblemDetail, "description": "Course is draft or restricted"},
        404: {"model": ProblemDetail, "description": "Course not found"},
    },
    description="Retrieves all modules and lessons for a specific course with user completion status.",
)
async def get_course_modules(
    course_id: str = Path(
        ...,
        pattern=r"^crs_[a-zA-Z0-9]+$",
        description="Unique identifier of the course (slug)",
        example="crs_english_101",
    ),
    user_id: Annotated[ObjectId, Depends(get_current_user_oid)] = ...,
    service: Annotated[CourseService, Depends(get_course_service)] = ...,
) -> CourseModulesResponse:
    """
    Get course modules and lessons.
    The service layer maps raw resources to CourseLesson schemas and injects
    'is_completed' flags by cross-referencing the user's enrollment progress.
    """
    return await service.get_modules(course_id, user_id)