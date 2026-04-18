"""
Router for OpenAPI tag: Admin
Implements endpoints: getAnalytics, deleteResource
Generated from OpenAPI spec v1.0.0 - EduLearn API
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Response, status
from typing import Annotated, Optional

# Async PyMongo (v4.9+ native async)
from pymongo.asynchronous.database import AsyncDatabase
from bson import ObjectId

# Pre-generated imports (DO NOT modify these layers)
from app.schemas.admin import AnalyticsDashboard, AnalyticsQueryParams
from app.services.admin_service import AdminService
from app.repositories.resources import ResourceRepository
from app.dependencies.database import get_db
from app.dependencies.auth import get_current_admin_user
from app.schemas.common import ProblemDetail
from app.dependencies.services import get_admin_service,get_resource_repo

# Router definition - MUST match OpenAPI tag exactly
router = APIRouter(
    prefix="/admin",
    tags=["Admin"],
    responses={
        400: {"model": ProblemDetail, "description": "Validation error"},
        401: {"model": ProblemDetail, "description": "Authentication required"},
        403: {"model": ProblemDetail, "description": "Insufficient permissions"},
        404: {"model": ProblemDetail, "description": "Resource not found"},
        422: {"model": ProblemDetail, "description": "Semantic validation error"},
        500: {"model": ProblemDetail, "description": "Internal server error"},
        503: {"model": ProblemDetail, "description": "Service unavailable"},
    },
)

# ============================================================================
# Endpoint: GET /admin/analytics (getAnalytics)
# ============================================================================
@router.get(
    "/analytics",
    operation_id="getAnalytics",
    responses={
        200: {"model": AnalyticsDashboard, "description": "Analytics data retrieved successfully"},
        400: {"model": ProblemDetail, "description": "Validation error"},
        401: {"model": ProblemDetail, "description": "Authentication required"},
        403: {"model": ProblemDetail, "description": "Insufficient permissions"},
    },
    description=(
        "Retrieves comprehensive analytics for the admin dashboard.\n\n"
        "**Security:** Requires `admin` or `analyst` role claim in the JWT."
    ),
)
async def get_analytics(
    params: Annotated[AnalyticsQueryParams, Depends()],
    current_user: Annotated[dict, Depends(get_current_admin_user)],
    service: Annotated[AdminService, Depends(get_admin_service)],
) -> AnalyticsDashboard:
    """
    Get comprehensive analytics dashboard data.
    """
    user_roles = current_user.get("roles", [])
    if current_user.get("role") and current_user.get("role") not in user_roles:
        user_roles.append(current_user.get("role"))

    return await service.get_analytics(
        query_params=params,
        requested_by=current_user.get("sub"),
        user_roles=user_roles,
    )


# ============================================================================
# Endpoint: DELETE /admin/resources/{resource_id} (deleteResource)
# ============================================================================
@router.delete(
    "/resources/{resource_id}",
    operation_id="deleteResource",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={
        204: {"description": "Resource deleted successfully"},
        403: {"model": ProblemDetail, "description": "Insufficient permissions"},
        404: {"model": ProblemDetail, "description": "Resource not found"},
    },
    description="Permanently deletes a resource from the system. Requires admin role.",
)
async def delete_resource(
    resource_id: str = Path(
        ...,
        pattern=r"^res_[a-zA-Z0-9_]+$",
        description="Unique identifier of the resource",
        example="res_grammar_123",
    ),
    admin_user: Annotated[dict, Depends(get_current_admin_user)] = ...,
    repo: Annotated[ResourceRepository, Depends(get_resource_repo)] = ...,
) -> Response:
    """
    Delete resource (Admin only).
    Uses ResourceRepository directly to perform deletion.
    """
    # Extract ObjectId from the 'res_' prefixed string
    clean_id = resource_id.removeprefix("res_")
    try:
        oid = ObjectId(clean_id)
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=ProblemDetail(
                type="https://api.edulearn.com/errors/invalid-id",
                title="Invalid Resource ID",
                status=404,
                detail="Resource ID must be a valid hex string",
                instance=f"/admin/resources/{resource_id}",
            ),
        )

    # Check if resource exists before attempting deletion to return proper 404
    resource_doc = await repo.find_by_id(oid)
    if not resource_doc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=ProblemDetail(
                type="https://api.edulearn.com/errors/not-found",
                title="Resource Not Found",
                status=404,
                detail="The requested resource does not exist",
                instance=f"/admin/resources/{resource_id}",
            ),
        )

    # Perform deletion
    await repo.delete_by_id(oid)
    return Response(status_code=status.HTTP_204_NO_CONTENT)