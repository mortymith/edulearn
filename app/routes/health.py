"""
Router for OpenAPI tag: Health
Implements endpoints: healthCheck
Generated from OpenAPI spec v1.0.0 - EduLearn API
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Response, status
from typing import Annotated

# Async PyMongo (v4.9+ native async)
from pymongo.asynchronous.database import AsyncDatabase

# Pre-generated imports
from app.schemas.health import HealthStatus
from app.services.health_service import HealthService
from app.dependencies.services import get_health_service
from app.schemas.common import ProblemDetail

# Router definition - MUST match OpenAPI tag exactly
router = APIRouter(
    prefix="/health",
    tags=["Health"],
    responses={
        200: {
            "model": HealthStatus,
            "description": "API is healthy or degraded but operational",
        },
        503: {
            "model": HealthStatus,
            "description": "One or more critical services are unhealthy",
        },
        400: {"model": ProblemDetail, "description": "Validation error"},
        422: {"model": ProblemDetail, "description": "Semantic validation error"},
    },
)


# ============================================================================
# Endpoint: GET /health (healthCheck)
# ============================================================================
@router.get(
    "/",
    operation_id="healthCheck",
    responses={
        200: {
            "model": HealthStatus,
            "description": "API is healthy or degraded but operational",
        },
        503: {
            "model": HealthStatus,
            "description": "One or more critical services are unhealthy",
        },
    },
    description=(
        "Performs detailed health checks of all system components.\n\n"
        "**Checks Performed:**\n"
        "- Database connectivity\n"
        "- AI service availability\n"
        "- Storage service status\n"
        "- Cache service health\n"
        "- Message queue status\n\n"
        "**Note:** The `detailed` flag returns internal latency metrics and should\n"
        "only be exposed to infrastructure tools."
    ),
)
async def health_check(
    # ✅ FIX: Removed default from Query() and used assignment (= False)
    detailed: Annotated[
        bool,
        Query(
            description="Include detailed component status and latencies",
        ),
    ] = False,
    service: Annotated[HealthService, Depends(get_health_service)] = ...,
) -> Response:
    """
    Comprehensive health check endpoint.
    Returns 200 OK for healthy/degraded states, 503 Service Unavailable for critical failures.
    """
    result = await service.check_health(detailed=detailed)

    # Map HealthStatus to HTTP status codes per OpenAPI spec
    status_code = (
        status.HTTP_503_SERVICE_UNAVAILABLE
        if result.status == "unhealthy"
        else status.HTTP_200_OK
    )

    return Response(
        status_code=status_code,
        content=result.model_dump_json(),
        media_type="application/json",
    )