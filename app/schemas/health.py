"""
Health Check Pydantic Schemas for EduLearn API

This module contains schemas for API health monitoring:
- Service health status
- Component-level health checks
- Performance metrics

Usage Examples:
    # Health check response
    health = HealthStatus(
        status="healthy",
        version="1.0.0",
        timestamp=datetime.now(),
        services={
            "database": ServiceStatus(status="up", latency=45),
            "ai_service": ServiceStatus(status="up", latency=120)
        },
        metrics=HealthMetrics(
            uptime=3600000,
            requests_per_minute=250,
            average_response_time=89
        )
    )
"""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

# ============================================================================
# Service Status Schemas
# ============================================================================


class ServiceStatus(BaseModel):
    """Status of an individual service component."""

    status: str = Field(
        ..., description="Service health status", examples=["up", "down", "degraded"]
    )
    latency: int | None = Field(
        None, description="Response time in milliseconds", ge=0, examples=[45, 120]
    )
    message: str | None = Field(
        None,
        description="Additional status message",
        examples=["Connection pool at 85% capacity"],
    )
    last_check: datetime | None = Field(
        None, alias="lastCheck", description="Timestamp of last health check"
    )

    @field_validator("status")
    @classmethod
    def validate_status(cls, v: str) -> str:
        """Validate status value."""
        allowed = ["up", "down", "degraded"]
        if v not in allowed:
            raise ValueError(f"Status must be one of: {', '.join(allowed)}")
        return v

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "status": "up",
                "latency": 45,
                "message": "Database connection pool healthy",
            }
        },
        populate_by_name=True,
    )


# ============================================================================
# Health Metrics Schemas
# ============================================================================


class HealthMetrics(BaseModel):
    """Performance metrics for the API."""

    uptime: int = Field(
        ..., description="Server uptime in milliseconds", ge=0, examples=[3600000]
    )
    requests_per_minute: float = Field(
        ...,
        alias="requestsPerMinute",
        description="Average requests per minute",
        ge=0,
        examples=[250.5],
    )
    average_response_time: float = Field(
        ...,
        alias="averageResponseTime",
        description="Average response time in milliseconds",
        ge=0,
        examples=[89.3],
    )
    error_rate: float | None = Field(
        None,
        alias="errorRate",
        description="Error rate as percentage (0-100)",
        ge=0,
        le=100,
        examples=[0.5],
    )
    active_connections: int | None = Field(
        None,
        alias="activeConnections",
        description="Number of active connections",
        ge=0,
    )

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "uptime": 3600000,
                "requestsPerMinute": 250,
                "averageResponseTime": 89,
                "errorRate": 0.5,
                "activeConnections": 150,
            }
        },
        populate_by_name=True,
    )


# ============================================================================
# Complete Health Status Schemas
# ============================================================================


class HealthStatus(BaseModel):
    """
    Comprehensive health check response.

    Provides detailed health information about the API and its dependencies.
    """

    status: str = Field(
        ...,
        description="Overall API health status",
        examples=["healthy", "degraded", "unhealthy"],
    )
    version: str = Field(
        ..., description="API version", pattern=r"^\d+\.\d+\.\d+$", examples=["1.0.0"]
    )
    timestamp: datetime = Field(..., description="Timestamp of health check")
    services: dict[str, ServiceStatus] | None = Field(
        None, description="Status of individual services"
    )
    metrics: HealthMetrics | None = Field(None, description="Performance metrics")
    environment: str | None = Field(
        None,
        description="Deployment environment",
        examples=["production", "staging", "development"],
    )

    @field_validator("status")
    @classmethod
    def validate_status(cls, v: str) -> str:
        """Validate overall status value."""
        allowed = ["healthy", "degraded", "unhealthy"]
        if v not in allowed:
            raise ValueError(f"Status must be one of: {', '.join(allowed)}")
        return v

    @model_validator(mode="after")
    def validate_status_consistency(self) -> "HealthStatus":
        """Ensure overall status is consistent with service statuses."""
        if self.services:
            # Count unhealthy services
            unhealthy_services = [
                name for name, svc in self.services.items() if svc.status == "down"
            ]
            degraded_services = [
                name for name, svc in self.services.items() if svc.status == "degraded"
            ]

            # Auto-correct status if inconsistent
            if unhealthy_services and self.status == "healthy":
                self.status = "unhealthy"
            elif (
                degraded_services
                and not unhealthy_services
                and self.status == "healthy"
            ):
                self.status = "degraded"

        return self

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "status": "healthy",
                "version": "1.0.0",
                "timestamp": "2024-03-20T15:30:00Z",
                "services": {
                    "database": {"status": "up", "latency": 45},
                    "ai_service": {"status": "up", "latency": 120},
                    "storage": {"status": "up", "latency": 67},
                    "cache": {"status": "up", "latency": 12},
                },
                "metrics": {
                    "uptime": 3600000,
                    "requestsPerMinute": 250,
                    "averageResponseTime": 89,
                    "errorRate": 0.5,
                    "activeConnections": 150,
                },
                "environment": "production",
            }
        },
        populate_by_name=True,
    )


# ============================================================================
# Health Check Parameters
# ============================================================================


class HealthCheckParams(BaseModel):
    """Query parameters for health check endpoint."""

    detailed: bool = Field(
        False, description="Include detailed component status and latencies"
    )
    service: str | None = Field(
        None,
        description="Check specific service only",
        examples=["database", "ai_service", "storage", "cache"],
    )

    @field_validator("service")
    @classmethod
    def validate_service(cls, v: str | None) -> str | None:
        """Validate service name."""
        if v is None:
            return v

        allowed = ["database", "ai_service", "storage", "cache", "message_queue"]
        if v not in allowed:
            raise ValueError(f"Service must be one of: {', '.join(allowed)}")
        return v

    model_config = ConfigDict(populate_by_name=True)
