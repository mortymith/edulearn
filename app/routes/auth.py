"""
Router for OpenAPI tag: Authentication
Implements endpoints: registerUser, verifyPhoneNumber, loginUser, refreshToken, logoutUser
Generated from OpenAPI spec v1.0.0 - EduLearn API
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from fastapi.responses import JSONResponse, Response

from app.core.exceptions import ProblemDetail
from app.dependencies.auth import get_current_active_user, get_raw_token
from app.dependencies.rate_limit import get_rate_limit_headers
from app.dependencies.services import get_auth_service

# Pre-generated imports (DO NOT modify these layers)
from app.schemas.auth import (
    AuthResponse,
    LoginRequest,
    LogoutRequest,
    PhoneVerificationRequest,
    RefreshTokenRequest,
    RegistrationRequest,
    TokenResponse,
)
from app.schemas.common import ProblemDetail, SuccessResponse
from app.services.auth_service import AuthService, VerificationCodeError

# Router definition - MUST match OpenAPI tag exactly
router = APIRouter(
    prefix="/auth",
    tags=["Authentication"],
    responses={
        400: {"model": ProblemDetail, "description": "Validation error"},
        401: {"model": ProblemDetail, "description": "Authentication required"},
        403: {"model": ProblemDetail, "description": "Insufficient permissions"},
        404: {"model": ProblemDetail, "description": "Resource not found"},
        409: {"model": ProblemDetail, "description": "Conflict (e.g., duplicate)"},
        410: {"model": ProblemDetail, "description": "Verification code expired"},
        422: {"model": ProblemDetail, "description": "Semantic validation error"},
        429: {"model": ProblemDetail, "description": "Rate limit exceeded"},
        500: {"model": ProblemDetail, "description": "Internal server error"},
        503: {"model": ProblemDetail, "description": "Service unavailable"},
    },
)


# ============================================================================
# Endpoint: POST /auth/register (registerUser)
# ============================================================================
@router.post(
    "/register",
    operation_id="registerUser",
    status_code=status.HTTP_201_CREATED,
    responses={
        201: {
            "model": AuthResponse,
            "description": "User successfully registered",
            "headers": {
                "Location": {
                    "schema": {"type": "string", "format": "uri"},
                    "description": "URL to retrieve the created user profile",
                }
            },
        },
        409: {"model": ProblemDetail, "description": "User already exists"},
        422: {"model": ProblemDetail, "description": "Unprocessable entity"},
        429: {"model": ProblemDetail, "description": "Too many registration attempts"},
    },
    description=(
        "Creates a new user account using phone number registration with SMS verification.\n\n"
        "**Verification Flow:**\n"
        "1. Client sends phone number\n"
        "2. Server sends SMS with 6-digit code\n"
        "3. Client verifies with `/auth/verify`\n"
        "4. Account created with limited access until email provided\n\n"
        "**Security Note:** Passwords must meet NIST guidelines for complexity."
    ),
)
async def register_user(
    data: RegistrationRequest,
    service: Annotated[AuthService, Depends(get_auth_service)],
    rate_limit_headers: dict = Depends(get_rate_limit_headers),
) -> Response:
    """
    Register a new user with phone number authentication.
    """
    result = await service.register(data)
    print("*" * 50)

    response = JSONResponse(
        status_code=status.HTTP_201_CREATED,
        content=result.model_dump(mode="json", by_alias=True),
    )
    response.headers["Location"] = "/v1/users/profile"
    response.headers.update(rate_limit_headers)
    return response


# ============================================================================
# Endpoint: POST /auth/verify (verifyPhoneNumber)
# ============================================================================
@router.post(
    "/verify",
    operation_id="verifyPhoneNumber",
    responses={
        200: {
            "model": SuccessResponse,
            "description": "Phone number verified successfully",
        },
        401: {"model": ProblemDetail, "description": "Invalid verification code"},
        410: {"model": ProblemDetail, "description": "Verification code has expired"},
        429: {"model": ProblemDetail, "description": "Too many verification attempts"},
    },
    description="Verifies the phone number using SMS code sent during registration",
)
async def verify_phone_number(
    data: PhoneVerificationRequest,
    service: Annotated[AuthService, Depends(get_auth_service)],
    rate_limit_headers: dict = Depends(get_rate_limit_headers),
) -> Response:
    """
    Verify phone number with 6-digit SMS code.
    Handles idempotent verification (already verified returns success).
    FIX [DESIGN-01]: Explicit 410 for expired codes (distinct from 400/401).
    """
    try:
        result = await service.verify_phone(data)
        response = JSONResponse(
            status_code=status.HTTP_200_OK,
            content=result.model_dump(mode="json", by_alias=True),
        )
        response.headers.update(rate_limit_headers)
        return response

    except VerificationCodeError as e:
        # Custom handling for expired codes (410 Gone) per OpenAPI spec
        if e.status_code == 410:
            raise HTTPException(
                status_code=status.HTTP_410_GONE,
                detail=ProblemDetail(
                    type="https://api.edulearn.com/errors/code-expired",
                    title="Verification Code Expired",
                    status=410,
                    detail=str(e),
                    instance="/auth/verify",
                ),
            )
        # Let other verification errors propagate to global RFC 7807 handler
        raise


# ============================================================================
# Endpoint: POST /auth/login (loginUser)
# ============================================================================
@router.post(
    "/login",
    operation_id="loginUser",
    responses={
        200: {
            "model": AuthResponse,
            "description": "Successfully authenticated",
            "headers": {
                "X-RateLimit-Remaining": {
                    "schema": {"type": "integer"},
                    "description": "Remaining requests",
                },
                "X-RateLimit-Limit": {
                    "schema": {"type": "integer"},
                    "description": "Rate limit ceiling",
                },
                "X-RateLimit-Reset": {
                    "schema": {"type": "integer"},
                    "description": "Window reset timestamp",
                },
            },
        },
        401: {
            "model": ProblemDetail,
            "description": "Invalid credentials or account locked",
        },
        429: {"model": ProblemDetail, "description": "Too many login attempts"},
    },
    description=(
        "Authenticates user credentials and returns JWT tokens.\n\n"
        "**Rate Limiting:** 5 failed attempts will lock account for 15 minutes."
    ),
)
async def login_user(
    data: LoginRequest,
    request: Request,
    service: Annotated[AuthService, Depends(get_auth_service)],
    rate_limit_headers: dict = Depends(get_rate_limit_headers),
) -> Response:
    """
    Authenticate user with phone number and password.
    FIX [SEC-03]: Examples use placeholder credentials (enforced at schema level).
    """
    client_ip = request.client.host if request.client else "127.0.0.1"
    result = await service.login(data, ip_address=client_ip)

    response = JSONResponse(
        status_code=status.HTTP_200_OK,
        content=result.model_dump(mode="json", by_alias=True),
    )
    response.headers.update(rate_limit_headers)
    return response


# ============================================================================
# Endpoint: POST /auth/refresh (refreshToken)
# ============================================================================
@router.post(
    "/refresh",
    operation_id="refreshToken",
    responses={
        200: {"model": TokenResponse, "description": "New access token generated"},
        401: {
            "model": ProblemDetail,
            "description": "Invalid or expired refresh token",
        },
    },
    description=(
        "Obtains a new access token using a valid refresh token.\n\n"
        "**Security:** Refresh tokens are single-use and rotated for security."
    ),
)
async def refresh_token(
    data: RefreshTokenRequest,
    service: Annotated[AuthService, Depends(get_auth_service)],
) -> TokenResponse:
    """
    Refresh access token using refresh token.
    FIX [SEC-04]: Explicit security: [] declared via omitted auth dependency.
    Note: Refresh tokens are exchanged via request body, NOT presented as Bearer.
    """
    return await service.refresh_token(data)


# ============================================================================
# Endpoint: POST /auth/logout (logoutUser)
# ============================================================================
@router.post(
    "/logout",
    operation_id="logoutUser",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={
        204: {"description": "Successfully logged out"},
        401: {"model": ProblemDetail, "description": "Authentication required"},
    },
    description=(
        "Invalidates user session and all active tokens.\n\n"
        "**Behavior:** \n"
        "- Revokes current access token\n"
        "- Invalidates refresh token\n"
        "- Removes device from active devices list\n"
        "- Optional: logout from all devices"
    ),
)
async def logout_user(
    request: Request,
    current_user: Annotated[dict, Depends(get_current_active_user)],
    raw_token: Annotated[str | None, Depends(get_raw_token)],
    service: Annotated[AuthService, Depends(get_auth_service)],
    logout_data: Annotated[LogoutRequest | None, Header()] = None,
) -> Response:
    """
    Logout user and invalidate sessions.
    FIX [DESIGN-02/03]: Optional small body, returns 204 No Content (REST idiom).
    """
    user_id = current_user.get("sub", "")
    device_id = request.headers.get("X-Device-Id")

    await service.logout(
        user_id=user_id,
        request=logout_data,
        current_token=raw_token,
        device_id=device_id,
    )

    return Response(status_code=status.HTTP_204_NO_CONTENT)


__all__ = ["router"]
