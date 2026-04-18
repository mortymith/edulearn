"""
Router for OpenAPI tag: AI Assistance
Implements endpoints: submitAIQuery
Generated from OpenAPI spec v1.0.0 - EduLearn API
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Response, status
from typing import Annotated

# Async PyMongo (v4.9+ native async)
from pymongo.asynchronous.database import AsyncDatabase
from bson import ObjectId

# Pre-generated imports (DO NOT modify these layers)
from app.schemas.ai_interactions import AIQueryRequest, AIQueryResponse
from app.services.ai_service import (
    AIService,
    AIQueryLimitError,
    AIModelTimeoutError,
    AIGenerationError,
)
from app.dependencies.services import get_ai_service
from app.dependencies.auth import get_current_active_user
from app.schemas.common import ProblemDetail
from app.utils.logging import logger

# Router definition - MUST match OpenAPI tag exactly
router = APIRouter(
    prefix="/ai",
    tags=["AI Assistance"],
    responses={
        400: {"model": ProblemDetail, "description": "Validation error"},
        401: {"model": ProblemDetail, "description": "Authentication required"},
        429: {"model": ProblemDetail, "description": "Daily query limit exceeded"},
        500: {"model": ProblemDetail, "description": "Internal server error"},
        503: {"model": ProblemDetail, "description": "AI service unavailable"},
    },
)

# ============================================================================
# Endpoint: POST /ai/query (submitAIQuery)
# ============================================================================
@router.post(
    "/query",
    operation_id="submitAIQuery",
    responses={
        200: {
            "model": AIQueryResponse,
            "description": "AI response generated successfully",
            "headers": {
                "X-Query-Remaining": {
                    "schema": {"type": "integer"},
                    "description": "Remaining AI queries for today",
                }
            },
        },
        429: {
            "model": ProblemDetail,
            "description": "Daily query limit exceeded",
            "headers": {
                "Retry-After": {"schema": {"type": "integer"}},
            },
        },
        503: {"model": ProblemDetail, "description": "AI service unavailable"},
    },
    description=(
        "Submit a natural language query to the AI assistant about course materials.\n\n"
        "**AI Capabilities:**\n"
        "- Context-aware answers based on specific course content\n"
        "- Multi-language support (English, Spanish, French, Chinese, Arabic)\n"
        "- Step-by-step solutions\n\n"
        "**Usage Limits:**\n"
        "- Free tier: 50 queries/day\n"
        "- Premium tier: Unlimited"
    ),
)
async def submit_ai_query(
    request: AIQueryRequest,
    current_user: Annotated[dict, Depends(get_current_active_user)],
    service: Annotated[AIService, Depends(get_ai_service)],
) -> Response:
    """
    Submit a query to the AI assistant.
    Extracts user tier from JWT claims to enforce daily limits.
    Injects 'X-Query-Remaining' header based on service response.
    """
    # Extract User ID from JWT Subject (format: "usr_<ObjectId>")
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
    
    # Convert to ObjectId for repository interaction
    user_id = ObjectId(sub.removeprefix("usr_"))
    
    # Extract User Tier (defaults to 'free' if claim is missing)
    user_tier = current_user.get("tier", "free")

    # Delegate to Service Layer
    # Raises AIQueryLimitError (429), AIModelTimeoutError (503), or AIGenerationError (500)
    result = await service.process_query(
        user_id=user_id,
        request=request,
        user_tier=user_tier,
    )

    # Construct Response with custom Header
    response = Response(
        status_code=status.HTTP_200_OK,
        content=result.model_dump_json(),
        media_type="application/json",
    )

    if result.remaining_queries is not None:
        response.headers["X-Query-Remaining"] = str(result.remaining_queries)

    return response