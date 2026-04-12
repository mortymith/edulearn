"""
Comprehensive Unit Test Suite for HealthService
Tests system health orchestration, dependency checks, metrics calculation, and global state tracking.
Uses AAA pattern and mocks all external dependencies (DB, Redis, settings, time).
"""

from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import pytest_asyncio
from app.schemas.health import HealthMetrics, HealthStatus, ServiceStatus
from app.services.health_service import (
    HealthService,
    record_request,
)

# ========================================================================
# Fixtures & Setup
# ========================================================================


@pytest.fixture
def settings_mock():
    """Mock application settings."""
    mock = MagicMock()
    mock.REDIS_URL = None  # Default: skip Redis check
    mock.APP_VERSION = "1.2.3"
    mock.ENVIRONMENT = MagicMock()
    mock.ENVIRONMENT.value = "staging"
    return mock


@pytest.fixture
def db_mock():
    """Creates an AsyncMock for the Motor DB client."""
    mock = AsyncMock()
    mock.command = AsyncMock(return_value={"ok": 1})
    return mock


@pytest.fixture
def fixed_datetime():
    """Returns a fixed datetime for deterministic timestamp assertions."""
    return datetime(2026, 4, 12, 10, 0, 0, tzinfo=UTC)


@pytest.fixture
def time_mocks():
    """Mock time functions for deterministic latency and uptime calculations."""
    with patch("app.services.health_service.time.perf_counter") as mock_perf:
        with patch("app.services.health_service.time.time") as mock_time:
            # perf_counter: start -> end (45ms delta)
            mock_perf.side_effect = [10.000, 10.045]
            # time.time: fixed baseline for uptime math
            mock_time.return_value = 2000.0
            yield mock_perf, mock_time


@pytest.fixture
def metrics_reset():
    """Isolate global _metrics state per test."""
    with patch("app.services.health_service._metrics") as mock_metrics:
        mock_metrics.start_time = 1000.0
        mock_metrics.request_count = 0
        mock_metrics.total_response_time_ms = 0.0
        mock_metrics.error_count = 0
        yield mock_metrics


@pytest_asyncio.fixture
def health_service(db_mock, settings_mock, metrics_reset, fixed_datetime, time_mocks):
    """Instantiates HealthService with all dependencies mocked."""
    # Correct way to mock datetime.now: replace the class, not the method
    mock_datetime = MagicMock()
    mock_datetime.now.return_value = fixed_datetime

    with patch("app.services.health_service.settings", settings_mock):
        with patch("app.services.health_service.datetime", mock_datetime):
            service = HealthService(db=db_mock)
            yield service


# ========================================================================
# 1. Overall Health Check Orchestration
# ========================================================================


class TestCheckHealth:
    async def test_check_health_basic_non_detailed(
        self, health_service, settings_mock, fixed_datetime
    ):
        """Test basic health check returns overall status without detailed services/metrics."""
        # Act
        result = await health_service.check_health(detailed=False)

        # Assert
        assert isinstance(result, HealthStatus)
        assert result.status == "healthy"
        assert result.version == "1.2.3"
        assert result.timestamp == fixed_datetime
        assert result.environment == "staging"
        # Non-detailed should exclude services and metrics
        assert result.services is None
        assert result.metrics is None

    async def test_check_health_detailed_includes_services_and_metrics(
        self, health_service, fixed_datetime
    ):
        """Test detailed=True includes per-service status and metrics."""
        # Act
        result = await health_service.check_health(detailed=True)

        # Assert
        assert result.services is not None
        assert "database" in result.services
        assert isinstance(result.services["database"], ServiceStatus)
        assert result.services["database"].status == "up"
        assert result.services["database"].latency == 44  # From time_mocks fixture

        assert result.metrics is not None
        assert isinstance(result.metrics, HealthMetrics)

    async def test_check_health_db_down_makes_overall_unhealthy(
        self, health_service, db_mock, fixed_datetime
    ):
        """Test overall status becomes 'unhealthy' when DB is down."""
        # Arrange
        db_mock.command.side_effect = Exception("Connection refused")

        # Act
        result = await health_service.check_health(detailed=True)

        # Assert
        assert result.status == "unhealthy"
        assert result.services["database"].status == "down"
        assert "Connection refused" in result.services["database"].message

    async def test_check_health_redis_conditional_skip(
        self, health_service, settings_mock, fixed_datetime
    ):
        """Test Redis is skipped when REDIS_URL is falsy."""
        # Arrange
        settings_mock.REDIS_URL = None

        # Act
        result = await health_service.check_health(detailed=True)

        # Assert
        assert "cache" not in result.services
        assert result.status == "healthy"  # Only DB checked, DB is up


# ========================================================================
# 2. MongoDB Checker Tests (_check_mongodb)
# ========================================================================


class TestCheckMongoDB:
    async def test_mongodb_check_success(self, health_service, db_mock, fixed_datetime):
        """Test successful DB ping returns 'up' with calculated latency."""
        # Act
        result = await health_service._check_mongodb()

        # Assert
        db_mock.command.assert_awaited_once_with("ping")
        assert result.status == "up"
        assert 40 <= result.latency <= 50
        assert result.last_check == fixed_datetime
        assert result.message is None

    async def test_mongodb_check_timeout(self, health_service, db_mock, fixed_datetime):
        """Test DB timeout returns 'down' status."""
        # Arrange
        with patch(
            "app.services.health_service.asyncio.wait_for",
            side_effect=TimeoutError("Timeout"),
        ):
            # Act
            result = await health_service._check_mongodb()

        # Assert
        assert result.status == "down"
        assert result.message == "Connection timed out"
        assert result.last_check == fixed_datetime

    async def test_mongodb_check_generic_error(
        self, health_service, db_mock, fixed_datetime
    ):
        """Test generic DB error returns 'down' with exception message."""
        # Arrange
        db_mock.command.side_effect = ConnectionError("Network unreachable")

        # Act
        result = await health_service._check_mongodb()

        # Assert
        assert result.status == "down"
        assert result.message == "Network unreachable"
        assert result.last_check == fixed_datetime

    async def test_mongodb_check_missing_client(
        self, settings_mock, fixed_datetime, time_mocks, metrics_reset
    ):
        """Test immediate 'down' if db client is not initialized."""
        # Arrange
        mock_datetime = MagicMock()
        mock_datetime.now.return_value = fixed_datetime
        service_no_db = HealthService(db=None)

        with patch("app.services.health_service.settings", settings_mock):
            with patch("app.services.health_service.datetime", mock_datetime):
                # Act
                result = await service_no_db._check_mongodb()

        # Assert
        assert result.status == "down"
        assert result.message == "Database client not initialized"
        assert result.last_check == fixed_datetime


# ========================================================================
# Metrics Computation Tests (_compute_metrics)
# ========================================================================


class TestComputeMetrics:
    def test_compute_metrics_normal_flow(self, health_service, metrics_reset):
        """Test standard metric calculation with active requests."""
        # Arrange
        metrics_reset.request_count = 10
        metrics_reset.total_response_time_ms = 1500.0
        metrics_reset.error_count = 2

        # Act
        result = health_service._compute_metrics()

        # Assert
        assert isinstance(result, HealthMetrics)
        # elapsed = 2000.0 - 1000.0 = 1000s
        assert result.uptime == 1000000  # 1000 * 1000
        # rpm = 10 / max(1000/60, 1) = 10 / 16.66 = 0.6
        assert result.requests_per_minute == 0.6
        # avg = 1500 / max(10, 1) = 150.0
        assert result.average_response_time == 150.0
        # error_rate = (2 / max(10, 1)) * 100 = 20.0
        assert result.error_rate == 20.0

    def test_compute_metrics_zero_requests_division_guard(
        self, health_service, metrics_reset
    ):
        """Test division-by-zero protection when request_count is 0."""
        # Arrange
        metrics_reset.request_count = 0
        metrics_reset.total_response_time_ms = 0.0
        metrics_reset.error_count = 0

        # Act
        result = health_service._compute_metrics()

        # Assert
        assert result.requests_per_minute == 0.0  # 0 / max(1000/60, 1)
        assert result.average_response_time == 0.0  # 0 / max(0, 1)
        assert result.error_rate == 0.0  # (0 / max(0, 1)) * 100


# ========================================================================
# 5. Global Metrics Recorder Tests (record_request)
# ========================================================================


class TestRecordRequest:
    def test_record_request_success(self, metrics_reset):
        """Test successful request increments counters."""
        # Arrange
        metrics_reset.request_count = 5
        metrics_reset.total_response_time_ms = 500.0
        metrics_reset.error_count = 1

        # Act
        record_request(response_time_ms=45.5, is_error=False)

        # Assert
        assert metrics_reset.request_count == 6
        assert metrics_reset.total_response_time_ms == 545.5
        assert metrics_reset.error_count == 1  # Unchanged

    def test_record_request_error(self, metrics_reset):
        """Test error request increments error counter."""
        # Arrange
        metrics_reset.request_count = 0
        metrics_reset.total_response_time_ms = 0.0
        metrics_reset.error_count = 0

        # Act
        record_request(response_time_ms=120.0, is_error=True)

        # Assert
        assert metrics_reset.request_count == 1
        assert metrics_reset.total_response_time_ms == 120.0
        assert metrics_reset.error_count == 1
