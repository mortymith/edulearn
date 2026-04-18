"""
Authentication dependencies: token extraction, validation, and user state checks.
"""
from typing import Optional
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from app.core.security import jwt_handler
from app.schemas.common import ProblemDetail
from app.services.auth_service import TokenError, AccountStatusError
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

async def get_current_active_user(current_user: dict = Depends(get_current_user)) -> dict:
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