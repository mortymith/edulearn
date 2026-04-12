"""
Health Check Service Layer
Monitors system components, aggregates runtime metrics, and returns comprehensive health status.
Follows Clean Architecture: isolates diagnostic logic, handles timeouts gracefully,
and delegates status consistency validation to Pydantic models.
"""

from __future__ import annotations

import asyncio
import logging
import time
from datetime import UTC, datetime
from typing import Any

from app.core.settings import settings
from app.schemas.health import HealthMetrics, HealthStatus, ServiceStatus

logger = logging.getLogger(__name__)


# ==============================================================================
# In-Memory Metrics Tracker (Hook into FastAPI Middleware in Production)
# ==============================================================================
class _MetricsState:
    """Thread-safe-ish state container for request metrics."""

    def __init__(self) -> None:
        self.start_time = time.time()
        self.request_count = 0
        self.total_response_time_ms = 0.0
        self.error_count = 0


_metrics = _MetricsState()


def record_request(response_time_ms: float, is_error: bool = False) -> None:
    """
    Called by FastAPI middleware after each request.
    Updates in-memory counters for RPM, avg latency, and error rate.
    """
    _metrics.request_count += 1
    _metrics.total_response_time_ms += response_time_ms
    if is_error:
        _metrics.error_count += 1


# ==============================================================================
# Health Service Implementation
# ==============================================================================
class HealthService:
    """
    Orchestrates system health checks and aggregates runtime metrics.
    - Performs timeout-bounded pings to critical dependencies
    - Gracefully degrades if optional services (Redis, AI) are unconfigured
    - Returns typed HealthStatus aligned with OpenAPI /health contract
    """

    def __init__(self, db: Any | None = None) -> None:
        self.db = db
        self.check_timeout = 2.0  # Configurable via settings if desired

    async def check_health(self, detailed: bool = False) -> HealthStatus:
        """
        Perform comprehensive health checks.

        Args:
            detailed: If True, includes per-service latencies and runtime metrics.

        Returns:
            HealthStatus: Validated response ready for 200/503 routing.
        """
        services: dict[str, ServiceStatus] = {}
        now = datetime.now(UTC)

        # 1. Database Check (Critical Path)
        services["database"] = await self._check_mongodb()

        # 2. Cache/Redis Check (Optional)
        if settings.REDIS_URL:
            services["cache"] = await self._check_redis()

        # 3. AI Service Check (Optional - skip if not externally configured)
        # In production: services["ai_service"] = await self._check_ai_endpoint()

        # 4. Metrics (Only for detailed requests)
        metrics = self._compute_metrics() if detailed else None

        # 5. Determine Overall Status
        # Pydantic's validate_status_consistency will auto-correct if needed,
        # but we provide a sensible initial value here.
        overall_status = "healthy"
        if any(s.status == "down" for s in services.values()):
            overall_status = "unhealthy"
        elif any(s.status == "degraded" for s in services.values()):
            overall_status = "degraded"

        # Return schema-compliant response
        return HealthStatus(
            status=overall_status,
            version=settings.APP_VERSION,
            timestamp=now,
            services=services if detailed else None,
            metrics=metrics,
            environment=settings.ENVIRONMENT.value,
        )

    # ------------------------------------------------------------------
    # Dependency Checkers
    # ------------------------------------------------------------------
    async def _check_mongodb(self) -> ServiceStatus:
        if not self.db:
            return ServiceStatus(
                status="down",
                message="Database client not initialized",
                last_check=datetime.now(UTC),
            )

        try:
            start = time.perf_counter()
            await asyncio.wait_for(self.db.command("ping"), timeout=self.check_timeout)
            latency_ms = int((time.perf_counter() - start) * 1000)
            return ServiceStatus(
                status="up", latency=latency_ms, last_check=datetime.now(UTC)
            )
        except TimeoutError:
            logger.warning(
                "MongoDB health check timed out after %.1fs", self.check_timeout
            )
            return ServiceStatus(
                status="down",
                message="Connection timed out",
                last_check=datetime.now(UTC),
            )
        except Exception as e:
            logger.error("MongoDB health check failed: %s", e)
            return ServiceStatus(
                status="down", message=str(e), last_check=datetime.now(UTC)
            )
        """
        Placeholder for Redis/Aioredis ping.
        Replace with actual `redis.asyncio.Redis.from_url().ping()` in production.
        """
        try:
            # Simulate network latency for boilerplate
            start = time.perf_counter()
            await asyncio.sleep(0.01)  # Replace with actual Redis PONG check
            latency_ms = int((time.perf_counter() - start) * 1000)
            return ServiceStatus(
                status="up", latency=latency_ms, last_check=datetime.now(UTC)
            )
        except TimeoutError:
            return ServiceStatus(
                status="down",
                message="Cache connection timed out",
                last_check=datetime.now(UTC),
            )
        except Exception as e:
            return ServiceStatus(
                status="down", message=str(e), last_check=datetime.now(UTC)
            )

    # ------------------------------------------------------------------
    # Metrics Computation
    # ------------------------------------------------------------------
    def _compute_metrics(self) -> HealthMetrics:
        """Calculates runtime performance metrics from in-memory tracker."""
        elapsed_seconds = time.time() - _metrics.start_time
        uptime_ms = int(elapsed_seconds * 1000)

        requests_per_minute = _metrics.request_count / max(elapsed_seconds / 60.0, 1.0)
        average_response_time = _metrics.total_response_time_ms / max(
            _metrics.request_count, 1
        )
        error_rate = (_metrics.error_count / max(_metrics.request_count, 1)) * 100.0

        return HealthMetrics(
            uptime=uptime_ms,
            requests_per_minute=round(requests_per_minute, 1),
            average_response_time=round(average_response_time, 1),
            error_rate=round(error_rate, 2),
        )
