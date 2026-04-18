"""
Router for OpenAPI tag: Resources
Implements endpoints: listResources, getResource, contributeResource, deleteResource
Generated from OpenAPI spec v1.0.0 - EduLearn API
"""
from __future__ import annotations

import hashlib
from bson import ObjectId
from fastapi import APIRouter, Depends, File, Form, Header, HTTPException, Query, UploadFile, status
from fastapi.responses import JSONResponse, Response
from typing import Annotated, List, Optional


# Pre-generated imports (DO NOT modify these layers)
from app.schemas.resources import (
    ResourceListResponse,
    ResourceDetail,
    ResourceContribution,
    ResourceContributionResponse,
    ResourceFilterParams,
)
from app.schemas.common import ProblemDetail
from app.services.resource_service import (
    ResourceService,
    ResourceNotFoundError,
    AccessDeniedError,
    ContributionError,
)
from app.dependencies.services import get_resource_service
from app.dependencies.auth import get_current_user_oid, get_current_admin_user
from app.schemas.common import  ProblemDetail
from app.utils.logging import logger

# Router definition - MUST match OpenAPI tag exactly
router = APIRouter(
    prefix="/resources",
    tags=["Resources"],
    responses={
        400: {"model": ProblemDetail, "description": "Validation error"},
        401: {"model": ProblemDetail, "description": "Authentication required"},
        403: {"model": ProblemDetail, "description": "Insufficient permissions"},
        404: {"model": ProblemDetail, "description": "Resource not found"},
        413: {"model": ProblemDetail, "description": "File too large"},
        422: {"model": ProblemDetail, "description": "Semantic validation error"},
        429: {"model": ProblemDetail, "description": "Rate limit exceeded"},
        500: {"model": ProblemDetail, "description": "Internal server error"},
        503: {"model": ProblemDetail, "description": "Service unavailable"},
    },
)

# ============================================================================
# Endpoint: GET /resources (listResources)
# ============================================================================
@router.get(
    "/",
    operation_id="listResources",
    responses={
        200: {"model": ResourceListResponse, "description": "Resources retrieved successfully"},
        304: {"description": "Not modified (conditional GET with If-None-Match)"},
    },
    description=(
        "Retrieves a paginated list of educational resources with comprehensive filtering.\n\n"
        "**Search Syntax:**\n"
        "- `\"exact phrase\"` - exact match\n"
        "- `+required -excluded` - boolean operators\n"
        "- `subject:math` - field-specific search"
    ),
)
async def list_resources(
    params: Annotated[ResourceFilterParams, Depends()],
    if_none_match: Annotated[Optional[str], Header(alias="If-None-Match")] = None,
    user_id: Annotated[ObjectId, Depends(get_current_user_oid)] = ...,
    service: Annotated[ResourceService, Depends(get_resource_service)] = ...,
) -> Response:
    """
    List resources with filtering, pagination, and caching support.
    Implements conditional GET via `If-None-Match` header.
    """
    result = await service.list_resources(params, user_id=user_id)
    
    # Generate ETag based on total items count (simple invalidation strategy)
    etag_payload = f"count_{result.pagination.total_items}"
    etag_value = hashlib.sha256(etag_payload.encode()).hexdigest()[:16]
    etag = f'W/"{etag_value}"'
    
    # Conditional GET check
    if if_none_match and etag in if_none_match:
        return Response(status_code=status.HTTP_304_NOT_MODIFIED)
    
    response = JSONResponse(
        status_code=status.HTTP_200_OK,
        content=result.model_dump(mode="json", by_alias=True),
    )
    response.headers["ETag"] = etag
    response.headers["Cache-Control"] = "private, max-age=60, must-revalidate"
    response.headers["X-Total-Count"] = str(result.pagination.total_items)
    response.headers["X-Page-Count"] = str(result.pagination.total_pages)
    return response


# ============================================================================
# Endpoint: GET /resources/{resource_id} (getResource)
# ============================================================================
@router.get(
    "/{resource_id}",
    operation_id="getResource",
    responses={
        200: {"model": ResourceDetail, "description": "Resource retrieved successfully"},
        403: {"model": ProblemDetail, "description": "Access denied"},
        404: {"model": ProblemDetail, "description": "Resource not found"},
    },
    description="Retrieves detailed information about a specific resource, including content structure and access validation.",
)
async def get_resource(
    resource_id: str,
    user_id: Annotated[ObjectId, Depends(get_current_user_oid)] = ...,
    service: Annotated[ResourceService, Depends(get_resource_service)] = ...,
) -> ResourceDetail:
    """
    Get resource detail with access validation.
    Validates `accessType` (free, premium, enrolled_only) against user status.
    """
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
                instance=f"/resources/{resource_id}",
            ),
        )
        
    return await service.get_resource(oid, user_id)


# ============================================================================
# Endpoint: POST /resources/contributions (contributeResource)
# ============================================================================
@router.post(
    "/contributions",
    operation_id="contributeResource",
    status_code=status.HTTP_202_ACCEPTED,
    responses={
        202: {"model": ResourceContributionResponse, "description": "Contribution submitted for review"},
        413: {"model": ProblemDetail, "description": "File too large (max 100MB)"},
    },
    description=(
        "Allows users to contribute new resources for admin review.\n\n"
        "**Contribution Process:**\n"
        "1. Submit resource with metadata and optional file/URL\n"
        "2. Resource enters \"pending_review\" status\n"
        "3. Admin reviews within 48 hours\n"
        "4. Contributor notified of decision"
    ),
)
async def contribute_resource(
    # Form fields: Defaults MUST be assigned with `=`, NOT inside `Form()`
    title: Annotated[str, Form()],
    resource_type: Annotated[str, Form(alias="type")],
    content_license: Annotated[str, Form(alias="license")],
    description: Annotated[Optional[str], Form()] = None,
    education_level: Annotated[Optional[str], Form(alias="educationLevel")] = None,
    exam_type: Annotated[Optional[str], Form(alias="examType")] = None,
    subject: Annotated[Optional[str], Form()] = None,
    course_id: Annotated[Optional[str], Form(alias="courseId")] = None,
    tags: Annotated[Optional[List[str]], Form()] = None,
    file: Annotated[Optional[UploadFile], File()] = None,
    external_url: Annotated[Optional[str], Form(alias="externalUrl")] = None,
    notes: Annotated[Optional[str], Form()] = None,
    user_id: Annotated[ObjectId, Depends(get_current_user_oid)] = ...,
    service: Annotated[ResourceService, Depends(get_resource_service)] = ...,
) -> ResourceContributionResponse:
    """
    Contribute a new resource via multipart form data.
    Handles file upload stream reading and Pydantic validation before service delegation.
    """
    # 1. Read file bytes if present
    file_bytes = None
    if file:
        file_bytes = await file.read()
    
    # 2. Construct Pydantic model for validation
    contribution_data = {
        "title": title,
        "type": resource_type,
        "license": content_license,
        "description": description,
        "educationLevel": education_level,
        "examType": exam_type,
        "subject": subject,
        "courseId": course_id,
        "tags": tags or [],
        "file": file_bytes,
        "externalUrl": external_url,
        "notes": notes,
    }
    
    try:
        # Validate against ResourceContribution schema
        contribution = ResourceContribution(**contribution_data)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=ProblemDetail(
                type="https://api.edulearn.com/errors/validation-error",
                title="Contribution Validation Error",
                status=422,
                detail=str(e),
                instance="/resources/contributions",
            ),
        )

    # 3. Delegate to service
    return await service.contribute_resource(contribution, user_id)


# ============================================================================
# Endpoint: DELETE /resources/{resource_id} (deleteResource)
# ============================================================================
@router.delete(
    "/{resource_id}",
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
    resource_id: str,
    current_user: Annotated[dict, Depends(get_current_admin_user)],
    service: Annotated[ResourceService, Depends(get_resource_service)] = ...,
) -> Response:
    """
    Delete resource (Admin only).
    Uses `get_current_admin_user` to enforce role-based access control.
    """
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
                instance=f"/resources/{resource_id}",
            ),
        )
        
    # Pass 'admin' role explicitly since access is already gated by get_current_admin_user
    await service.delete_resource(oid, requester_role="admin")
    return Response(status_code=status.HTTP_204_NO_CONTENT)