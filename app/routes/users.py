"""
Router for OpenAPI tag: Users
Implements endpoints: getUserProfile, updateUserProfile, listUserDevices, removeUserDevice
Generated from OpenAPI spec v1.0.0 - EduLearn API
"""

from __future__ import annotations

import hashlib
from typing import Annotated

from bson import ObjectId
from fastapi import APIRouter, Depends, Header, HTTPException, status
from fastapi.responses import JSONResponse, Response

# Async PyMongo (v4.9+ native async)
from app.core.exceptions import ProblemDetail
from app.dependencies.auth import get_current_active_user
from app.dependencies.services import get_user_service
from app.schemas.common import ProblemDetail

# Pre-generated imports (DO NOT modify these layers)
from app.schemas.users import (
    UserDevicesResponse,
    UserProfile,
    UserProfileUpdate,
)
from app.services.user_service import (
    UserService,
)

# Router definition - MUST match OpenAPI tag exactly
router = APIRouter(
    prefix="/users",
    tags=["Users"],
    responses={
        400: {"model": ProblemDetail, "description": "Validation error"},
        401: {"model": ProblemDetail, "description": "Authentication required"},
        403: {"model": ProblemDetail, "description": "Insufficient permissions"},
        404: {"model": ProblemDetail, "description": "Resource not found"},
        409: {
            "model": ProblemDetail,
            "description": "Conflict (e.g., duplicate email)",
        },
        422: {"model": ProblemDetail, "description": "Semantic validation error"},
        500: {"model": ProblemDetail, "description": "Internal server error"},
        503: {"model": ProblemDetail, "description": "Service unavailable"},
    },
)


# ============================================================================
# Dependency Factories & Helpers
# ============================================================================
async def get_current_user_oid(
    current_user: Annotated[dict, Depends(get_current_active_user)],
) -> ObjectId:
    """
    Extract and validate MongoDB ObjectId from JWT 'sub' claim.
    JWT subject format: "usr_<24-char-hex>"
    """
    sub = current_user.get("sub", "")
    if not sub.startswith("usr_"):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=ProblemDetail(
                type="https://api.edulearn.com/errors/invalid-token-subject",
                title="Invalid Token Subject",
                status=401,
                detail="JWT 'sub' claim does not match expected user ID format",
                instance="/users/profile",
            ),
        )
    raw_oid = sub.removeprefix("usr_")
    try:
        return ObjectId(raw_oid)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=ProblemDetail(
                type="https://api.edulearn.com/errors/malformed-user-id",
                title="Malformed User ID",
                status=401,
                detail=str(exc),
                instance="/users/profile",
            ),
        ) from exc


# ============================================================================
# Endpoint: GET /users/profile (getUserProfile)
# ============================================================================
@router.get(
    "/profile",
    operation_id="getUserProfile",
    responses={
        200: {
            "model": UserProfile,
            "description": "User profile retrieved successfully",
            "headers": {
                "ETag": {
                    "schema": {"type": "string"},
                    "description": "Entity tag for caching",
                },
                "Cache-Control": {
                    "schema": {"type": "string"},
                    "description": "Caching directive",
                },
            },
        },
        304: {"description": "Not modified (conditional GET with If-None-Match)"},
        401: {"model": ProblemDetail, "description": "Authentication required"},
    },
    description=(
        "Retrieves the authenticated user's complete profile information including preferences and statistics.\n\n"
        "Supports conditional GET via `If-None-Match` header. Returns `304 Not Modified` if profile is unchanged."
    ),
)
async def get_user_profile(
    if_none_match: Annotated[str | None, Header(alias="If-None-Match")] = None,
    user_id: Annotated[ObjectId, Depends(get_current_user_oid)] = ...,
    service: Annotated[UserService, Depends(get_user_service)] = ...,
) -> Response:
    """
    Fetch current user profile with ETag-based caching.
    Implements RFC 7232 Conditional GET semantics per OpenAPI spec `x-cache-ttl: 300`.
    """
    profile = await service.get_profile(user_id)

    # Generate deterministic ETag based on profile versioning fields
    # Uses last_login fallback for cache invalidation on profile updates
    version_seed = profile.last_login or profile.created_at
    etag_payload = f"{profile.user_id}:{version_seed.isoformat()}"
    etag_value = hashlib.sha256(etag_payload.encode()).hexdigest()[:16]
    etag = f'W/"{etag_value}"'

    # Conditional GET check
    if if_none_match and etag in if_none_match:
        return Response(status_code=status.HTTP_304_NOT_MODIFIED)

    response = JSONResponse(
        status_code=status.HTTP_200_OK,
        content=profile.model_dump(mode="json", by_alias=True),
    )
    response.headers["ETag"] = etag
    response.headers["Cache-Control"] = "private, max-age=300, must-revalidate"
    return response


# ============================================================================
# Endpoint: PATCH /users/profile (updateUserProfile)
# ============================================================================
@router.patch(
    "/profile",
    operation_id="updateUserProfile",
    responses={
        200: {"model": UserProfile, "description": "Profile updated successfully"},
        400: {"model": ProblemDetail, "description": "Validation error"},
        401: {"model": ProblemDetail, "description": "Authentication required"},
        409: {
            "model": ProblemDetail,
            "description": "Email already in use by another account",
        },
        422: {
            "model": ProblemDetail,
            "description": "Unprocessable entity - semantic validation error",
        },
    },
    description=(
        "Partially updates the authenticated user's profile information.\n\n"
        "Only the fields provided in the request body will be updated.\n"
        "**Note:** Email updates require re-verification. Phone number changes require SMS verification."
    ),
)
async def update_user_profile(
    update_data: UserProfileUpdate,
    user_id: Annotated[ObjectId, Depends(get_current_user_oid)] = ...,
    service: Annotated[UserService, Depends(get_user_service)] = ...,
) -> UserProfile:
    """
    Partial profile update (PATCH semantics).
    Delegates conflict resolution to MongoDB unique sparse index enforcement.
    Raises `EmailConflictError` on 409, handled by global RFC 7807 middleware.
    """
    return await service.update_profile(user_id, update_data)


# ============================================================================
# Endpoint: GET /users/devices (listUserDevices)
# ============================================================================
@router.get(
    "/devices",
    operation_id="listUserDevices",
    responses={
        200: {"model": UserDevicesResponse, "description": "Active devices retrieved"},
        401: {"model": ProblemDetail, "description": "Authentication required"},
        404: {"model": ProblemDetail, "description": "User not found"},
    },
    description="Lists all active devices/sessions associated with the authenticated user.",
)
async def list_user_devices(
    user_id: Annotated[ObjectId, Depends(get_current_user_oid)] = ...,
    service: Annotated[UserService, Depends(get_user_service)] = ...,
) -> UserDevicesResponse:
    """Retrieve registered devices for security review and session management."""
    return await service.list_devices(user_id)


# ============================================================================
# Endpoint: DELETE /users/devices/{device_id} (removeUserDevice)
# ============================================================================
@router.delete(
    "/devices/{device_id}",
    operation_id="removeUserDevice",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={
        204: {"description": "Device successfully removed"},
        401: {"model": ProblemDetail, "description": "Authentication required"},
        404: {
            "model": ProblemDetail,
            "description": "Device not found or already removed",
        },
    },
    description=(
        "Revokes a specific device's push tokens & session tracking.\n\n"
        "Returns `204 No Content` on success. Idempotent."
    ),
)
async def remove_user_device(
    device_id: str,
    user_id: Annotated[ObjectId, Depends(get_current_user_oid)] = ...,
    service: Annotated[UserService, Depends(get_user_service)] = ...,
) -> Response:
    """
    Remove device session and invalidate associated tokens.
    Propagates `DeviceNotFoundError` to global handler for RFC 7807 404 response.
    """
    await service.remove_device(user_id, device_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
