"""
Authentication dependencies: token extraction, validation, and user state checks.
"""
from typing import Optional, Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from bson import ObjectId


from app.core.security import jwt_handler
from app.schemas.common import ProblemDetail
import logging

logger = logging.getLogger(__name__)
bearer_scheme = HTTPBearer(auto_error=False)


async def get_raw_token(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme)
) -> Optional[str]:
    """Extract raw JWT string from Authorization header."""
    return credentials.credentials if credentials else None


async def get_current_user(
    raw_token: Optional[str] = Depends(get_raw_token)
) -> dict:
    """Validate JWT access token and return decoded payload."""
    if not raw_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=ProblemDetail(
                type="https://api.edulearn.com/errors/unauthorized",
                title="Unauthorized",
                status=401,
                detail="Missing authentication token",
            ),
            headers={"WWW-Authenticate": "Bearer"},
        )
    try:
        payload = jwt_handler.decode_token(raw_token, token_type="access")
        return payload.model_dump()
    except Exception as e:
        logger.warning(f"Token validation failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=ProblemDetail(
                type="https://api.edulearn.com/errors/unauthorized",
                title="Unauthorized",
                status=401,
                detail="Invalid or expired token",
            ),
            headers={"WWW-Authenticate": "Bearer"},
        )

async def get_current_active_user(
    current_user: Annotated[dict, Depends(get_current_user)]
) -> dict:
    """Ensure the authenticated user's account is active."""
    account_status = current_user.get("status", "active")
    if account_status in ("suspended", "inactive"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=ProblemDetail(
                type="https://api.edulearn.com/errors/account-status",
                title="Account Disabled",
                status=403,
                detail=f"Account is {account_status.replace('_', ' ')}",
            ),
        )
    return current_user

async def get_current_user_oid(
    current_user: Annotated[dict, Depends(get_current_active_user)]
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
            ),
        ) from exc


async def get_current_admin_user(
    current_user: Annotated[dict, Depends(get_current_active_user)]
) -> dict:
    """
    Restricts access to endpoints requiring administrator or content manager privileges.
    Validates 'roles' or 'role' claims in the JWT payload against OpenAPI spec x-roles.
    """
    allowed_roles = {"admin", "content_manager"}

    # Support both list ('roles') and string ('role') claim formats from JWT
    roles_claim = current_user.get("roles", [])
    if isinstance(roles_claim, str):
        roles_claim = [roles_claim]

    role_claim = current_user.get("role")
    if role_claim and role_claim not in roles_claim:
        roles_claim.append(role_claim)

    # Check for required role
    if not any(role in allowed_roles for role in roles_claim):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=ProblemDetail(
                type="https://api.edulearn.com/errors/insufficient-permissions",
                title="Insufficient Permissions",
                status=403,
                detail="Administrator or Content Manager role required",
            ),
        )

    return current_user


async def get_current_admin_or_analyst(
    current_user: Annotated[dict, Depends(get_current_active_user)]
) -> dict:
    """
    Restricts access to endpoints requiring `admin` or `analyst` role claims.
    Matches OpenAPI spec `x-roles: [admin, analyst]`.
    """
    allowed_roles = {"admin", "analyst"}

    # Support both list ('roles') and string ('role') JWT claim formats
    roles_claim = current_user.get("roles", [])
    if isinstance(roles_claim, str):
        roles_claim = [roles_claim]

    role_claim = current_user.get("role")
    if role_claim and role_claim not in roles_claim:
        roles_claim.append(role_claim)

    if not any(role in allowed_roles for role in roles_claim):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=ProblemDetail(
                type="https://api.edulearn.com/errors/insufficient-permissions",
                title="Insufficient Permissions",
                status=403,
                detail="Administrator or Analyst role required",
            ),
        )

    return current_user


