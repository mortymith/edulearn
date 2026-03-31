"""
Comprehensive test suite for Health Check Pydantic schemas

Generated: 2026-03-30
Test coverage includes:
- ServiceStatus
- HealthMetrics
- HealthStatus
- HealthCheckParams

All tests are compatible with Pydantic v2 and pytest 7+
"""

import json
from datetime import datetime

import pytest
from app.schemas.health import (
    HealthCheckParams,
    HealthMetrics,
    HealthStatus,
    ServiceStatus,
)
from pydantic import ValidationError

# ============================================================================
# Fixtures
# ============================================================================


@pytest.fixture
def valid_service_status():
    """Provide valid ServiceStatus data."""
    return {
        "status": "up",
        "latency": 45,
        "message": "Database connection pool healthy",
        "lastCheck": datetime(2024, 3, 20, 15, 30, 0),
    }


@pytest.fixture
def valid_health_metrics():
    """Provide valid HealthMetrics data."""
    return {
        "uptime": 3600000,
        "requestsPerMinute": 250.5,
        "averageResponseTime": 89.3,
        "errorRate": 0.5,
        "activeConnections": 150,
    }


@pytest.fixture
def valid_health_status(valid_service_status, valid_health_metrics):
    """Provide valid HealthStatus data."""
    return {
        "status": "healthy",
        "version": "1.0.0",
        "timestamp": datetime(2024, 3, 20, 15, 30, 0),
        "services": {
            "database": valid_service_status,
            "ai_service": {"status": "up", "latency": 120},
            "storage": {"status": "up", "latency": 67},
            "cache": {"status": "up", "latency": 12},
        },
        "metrics": valid_health_metrics,
        "environment": "production",
    }


@pytest.fixture
def minimal_health_status():
    """Provide minimal valid HealthStatus data."""
    return {
        "status": "healthy",
        "version": "1.0.0",
        "timestamp": datetime(2024, 3, 20, 15, 30, 0),
    }


# ============================================================================
# ServiceStatus Tests
# ============================================================================


class TestServiceStatus:
    """Test suite for ServiceStatus schema."""

    class TestFieldValidation:
        """Test field validation."""

        def test_valid_service_status(self, valid_service_status):
            """Test valid service status creation."""
            instance = ServiceStatus(**valid_service_status)
            assert instance.status == "up"
            assert instance.latency == 45
            assert instance.message == "Database connection pool healthy"

        @pytest.mark.parametrize(
            "status,is_valid",
            [
                ("up", True),
                ("down", True),
                ("degraded", True),
                ("unknown", False),
                ("", False),
                ("UP", False),  # Case sensitive
                ("Up", False),  # Case sensitive
            ],
        )
        def test_status_validation(self, status, is_valid):
            """Test status must be from allowed list."""
            data = {"status": status}

            if is_valid:
                instance = ServiceStatus(**data)
                assert instance.status == status
            else:
                with pytest.raises(ValidationError):
                    ServiceStatus(**data)

        @pytest.mark.parametrize(
            "latency,is_valid",
            [
                (0, True),
                (45, True),
                (1000, True),
                (999999, True),
                (-1, False),
                (None, True),  # Optional
            ],
        )
        def test_latency_validation(self, latency, is_valid):
            """Test latency must be >= 0."""
            data = {"status": "up"}
            if latency is not None:
                data["latency"] = latency

            if is_valid:
                instance = ServiceStatus(**data)
                if latency is not None:
                    assert instance.latency == latency
            else:
                with pytest.raises(ValidationError):
                    ServiceStatus(**data)

    class TestOptionalFields:
        """Test optional fields."""

        def test_optional_fields_can_be_none(self):
            """Test latency, message, and last_check are optional."""
            instance = ServiceStatus(status="up")
            assert instance.latency is None
            assert instance.message is None
            assert instance.last_check is None

        def test_message_can_be_set(self):
            """Test message can be set."""
            instance = ServiceStatus(status="down", message="Connection timeout")
            assert instance.message == "Connection timeout"

        def test_message_with_empty_string(self):
            """Test message accepts empty string."""
            instance = ServiceStatus(status="up", message="")
            assert instance.message == ""

        def test_message_with_unicode(self):
            """Test message accepts unicode characters."""
            instance = ServiceStatus(
                status="degraded", message="Service is running slow 🚀"
            )
            assert "🚀" in instance.message

    class TestAliasBehavior:
        """Test field aliases work correctly."""

        def test_aliases_work_with_field_names(self):
            """Test using Python field names."""
            instance = ServiceStatus(status="up", last_check=datetime(2024, 1, 1))
            assert instance.last_check == datetime(2024, 1, 1)

        def test_aliases_work_with_alias_names(self, valid_service_status):
            """Test using JSON alias names."""
            instance = ServiceStatus(**valid_service_status)
            assert instance.last_check == valid_service_status["lastCheck"]

        def test_model_dump_with_alias(self, valid_service_status):
            """Test model_dump respects alias configuration."""
            instance = ServiceStatus(**valid_service_status)
            dumped = instance.model_dump(by_alias=True)
            assert "lastCheck" in dumped
            assert "last_check" not in dumped

        def test_model_dump_without_alias(self, valid_service_status):
            """Test model_dump without alias uses field names."""
            instance = ServiceStatus(**valid_service_status)
            dumped = instance.model_dump(by_alias=False)
            assert "last_check" in dumped
            assert "lastCheck" not in dumped


# ============================================================================
# HealthMetrics Tests
# ============================================================================


class TestHealthMetrics:
    """Test suite for HealthMetrics schema."""

    class TestFieldValidation:
        """Test field validation."""

        def test_valid_metrics(self, valid_health_metrics):
            """Test valid health metrics creation."""
            instance = HealthMetrics(**valid_health_metrics)
            assert instance.uptime == 3600000
            assert instance.requests_per_minute == 250.5
            assert instance.average_response_time == 89.3

        @pytest.mark.parametrize(
            "uptime,is_valid",
            [
                (0, True),
                (3600000, True),
                (999999999, True),
                (-1, False),
            ],
        )
        def test_uptime_validation(self, uptime, is_valid):
            """Test uptime must be >= 0."""
            data = {
                "uptime": uptime,
                "requestsPerMinute": 100,
                "averageResponseTime": 50,
            }

            if is_valid:
                instance = HealthMetrics(**data)
                assert instance.uptime == uptime
            else:
                with pytest.raises(ValidationError):
                    HealthMetrics(**data)

        @pytest.mark.parametrize(
            "requests_per_minute,is_valid",
            [
                (0, True),
                (250.5, True),
                (1000.0, True),
                (-0.1, False),
            ],
        )
        def test_requests_per_minute_validation(self, requests_per_minute, is_valid):
            """Test requests_per_minute must be >= 0."""
            data = {
                "uptime": 1000,
                "requestsPerMinute": requests_per_minute,
                "averageResponseTime": 50,
            }

            if is_valid:
                instance = HealthMetrics(**data)
                assert instance.requests_per_minute == requests_per_minute
            else:
                with pytest.raises(ValidationError):
                    HealthMetrics(**data)

        @pytest.mark.parametrize(
            "avg_response_time,is_valid",
            [
                (0, True),
                (89.3, True),
                (1000.5, True),
                (-0.1, False),
            ],
        )
        def test_average_response_time_validation(self, avg_response_time, is_valid):
            """Test average_response_time must be >= 0."""
            data = {
                "uptime": 1000,
                "requestsPerMinute": 100,
                "averageResponseTime": avg_response_time,
            }

            if is_valid:
                instance = HealthMetrics(**data)
                assert instance.average_response_time == avg_response_time
            else:
                with pytest.raises(ValidationError):
                    HealthMetrics(**data)

        @pytest.mark.parametrize(
            "error_rate,is_valid",
            [
                (0, True),
                (50.5, True),
                (100, True),
                (None, True),
                (-0.1, False),
                (100.1, False),
                (150, False),
            ],
        )
        def test_error_rate_validation(self, error_rate, is_valid):
            """Test error_rate must be between 0 and 100."""
            data = {
                "uptime": 1000,
                "requestsPerMinute": 100,
                "averageResponseTime": 50,
            }
            if error_rate is not None:
                data["errorRate"] = error_rate

            if is_valid:
                instance = HealthMetrics(**data)
                if error_rate is not None:
                    assert instance.error_rate == error_rate
            else:
                with pytest.raises(ValidationError):
                    HealthMetrics(**data)

        @pytest.mark.parametrize(
            "active_connections,is_valid",
            [
                (0, True),
                (150, True),
                (999999, True),
                (None, True),
                (-1, False),
            ],
        )
        def test_active_connections_validation(self, active_connections, is_valid):
            """Test active_connections must be >= 0."""
            data = {
                "uptime": 1000,
                "requestsPerMinute": 100,
                "averageResponseTime": 50,
            }
            if active_connections is not None:
                data["activeConnections"] = active_connections

            if is_valid:
                instance = HealthMetrics(**data)
                if active_connections is not None:
                    assert instance.active_connections == active_connections
            else:
                with pytest.raises(ValidationError):
                    HealthMetrics(**data)

    class TestOptionalFields:
        """Test optional fields."""

        def test_optional_fields_can_be_none(self):
            """Test error_rate and active_connections are optional."""
            instance = HealthMetrics(
                uptime=1000, requestsPerMinute=100, averageResponseTime=50
            )
            assert instance.error_rate is None
            assert instance.active_connections is None

        def test_all_required_fields_present(self, valid_health_metrics):
            """Test all required fields must be present."""
            instance = HealthMetrics(**valid_health_metrics)
            assert instance.uptime is not None
            assert instance.requests_per_minute is not None
            assert instance.average_response_time is not None

    class TestAliasBehavior:
        """Test field aliases work correctly."""

        def test_aliases_work_with_field_names(self):
            """Test using Python field names."""
            instance = HealthMetrics(
                uptime=1000,
                requests_per_minute=100,
                average_response_time=50,
                error_rate=0.5,
                active_connections=150,
            )
            assert instance.requests_per_minute == 100
            assert instance.average_response_time == 50

        def test_aliases_work_with_alias_names(self, valid_health_metrics):
            """Test using JSON alias names."""
            instance = HealthMetrics(**valid_health_metrics)
            assert (
                instance.requests_per_minute
                == valid_health_metrics["requestsPerMinute"]
            )
            assert (
                instance.average_response_time
                == valid_health_metrics["averageResponseTime"]
            )

        def test_model_dump_with_alias(self, valid_health_metrics):
            """Test model_dump respects alias configuration."""
            instance = HealthMetrics(**valid_health_metrics)
            dumped = instance.model_dump(by_alias=True)
            assert "requestsPerMinute" in dumped
            assert "averageResponseTime" in dumped
            assert "errorRate" in dumped
            assert "activeConnections" in dumped

        def test_model_dump_json_serialization(self, valid_health_metrics):
            """Test JSON serialization preserves aliases."""
            instance = HealthMetrics(**valid_health_metrics)
            json_str = instance.model_dump_json(by_alias=True)
            parsed = json.loads(json_str)
            assert "requestsPerMinute" in parsed
            assert "averageResponseTime" in parsed


# ============================================================================
# HealthStatus Tests
# ============================================================================


class TestHealthStatus:
    """Test suite for HealthStatus schema."""

    class TestFieldValidation:
        """Test field validation."""

        def test_valid_health_status(self, valid_health_status):
            """Test valid health status creation."""
            instance = HealthStatus(**valid_health_status)
            assert instance.status == "healthy"
            assert instance.version == "1.0.0"
            assert len(instance.services) == 4

        @pytest.mark.parametrize(
            "status,is_valid",
            [
                ("healthy", True),
                ("degraded", True),
                ("unhealthy", True),
                ("unknown", False),
                ("", False),
                ("HEALTHY", False),  # Case sensitive
                ("Healthy", False),  # Case sensitive
            ],
        )
        def test_status_validation(self, status, is_valid):
            """Test status must be from allowed list."""
            data = {
                "status": status,
                "version": "1.0.0",
                "timestamp": datetime.now(),
            }

            if is_valid:
                instance = HealthStatus(**data)
                assert instance.status == status
            else:
                with pytest.raises(ValidationError):
                    HealthStatus(**data)

        @pytest.mark.parametrize(
            "version,is_valid",
            [
                ("1.0.0", True),
                ("2.1.3", True),
                ("10.20.30", True),
                ("0.0.1", True),
                ("1.0", False),  # Missing patch version
                ("1.0.0.0", False),  # Too many parts
                ("v1.0.0", False),  # Has prefix
                ("1.0.0-alpha", False),  # Has suffix
                ("1.0.0+build", False),  # Has build metadata
                ("", False),  # Empty string
            ],
        )
        def test_version_format(self, version, is_valid):
            """Test version must follow semver format."""
            data = {
                "status": "healthy",
                "version": version,
                "timestamp": datetime.now(),
            }

            if is_valid:
                instance = HealthStatus(**data)
                assert instance.version == version
            else:
                with pytest.raises(ValidationError):
                    HealthStatus(**data)

    class TestOptionalFields:
        """Test optional fields."""

        def test_services_optional(self, minimal_health_status):
            """Test services is optional."""
            instance = HealthStatus(**minimal_health_status)
            assert instance.services is None

        def test_metrics_optional(self, minimal_health_status):
            """Test metrics is optional."""
            instance = HealthStatus(**minimal_health_status)
            assert instance.metrics is None

        def test_environment_optional(self, minimal_health_status):
            """Test environment is optional."""
            instance = HealthStatus(**minimal_health_status)
            assert instance.environment is None

        def test_all_optional_fields_none(self, minimal_health_status):
            """Test all optional fields can be None."""
            instance = HealthStatus(**minimal_health_status)
            assert instance.services is None
            assert instance.metrics is None
            assert instance.environment is None

    class TestNestedServices:
        """Test nested services dictionary."""

        def test_services_dict_with_nested_validation(self, valid_service_status):
            """Test services dictionary with nested validation."""
            data = {
                "status": "healthy",
                "version": "1.0.0",
                "timestamp": datetime.now(),
                "services": {
                    "database": valid_service_status,
                    "cache": {"status": "up", "latency": 12},
                },
            }

            instance = HealthStatus(**data)
            assert isinstance(instance.services["database"], ServiceStatus)
            assert instance.services["database"].status == "up"

        def test_invalid_service_status_propagates(self):
            """Test nested service validation errors propagate."""
            data = {
                "status": "healthy",
                "version": "1.0.0",
                "timestamp": datetime.now(),
                "services": {
                    "database": {"status": "invalid"},  # Invalid status
                },
            }

            with pytest.raises(ValidationError) as exc_info:
                HealthStatus(**data)

            errors = exc_info.value.errors()
            assert any("services" in str(error["loc"]) for error in errors)
            assert any("database" in str(error["loc"]) for error in errors)

        def test_empty_services_dict(self, minimal_health_status):
            """Test empty services dictionary is valid."""
            minimal_health_status["services"] = {}
            instance = HealthStatus(**minimal_health_status)
            assert instance.services == {}

        def test_many_services(self):
            """Test health status with many services."""
            services = {f"service_{i}": {"status": "up"} for i in range(100)}

            instance = HealthStatus(
                status="healthy",
                version="1.0.0",
                timestamp=datetime.now(),
                services=services,
            )

            assert len(instance.services) == 100

    class TestModelValidators:
        """Test model-level validators."""

        def test_status_auto_corrects_with_unhealthy_services(self):
            """Test status auto-corrects to unhealthy when services are down."""
            data = {
                "status": "healthy",
                "version": "1.0.0",
                "timestamp": datetime.now(),
                "services": {
                    "database": {"status": "down"},
                    "cache": {"status": "up"},
                },
            }

            instance = HealthStatus(**data)
            assert instance.status == "unhealthy"

        def test_status_auto_corrects_with_degraded_services(self):
            """Test status auto-corrects to degraded when services are degraded."""
            data = {
                "status": "healthy",
                "version": "1.0.0",
                "timestamp": datetime.now(),
                "services": {
                    "database": {"status": "degraded"},
                    "cache": {"status": "up"},
                },
            }

            instance = HealthStatus(**data)
            assert instance.status == "degraded"

        def test_status_not_auto_corrected_when_already_unhealthy(self):
            """Test status not auto-corrected when already unhealthy."""
            data = {
                "status": "unhealthy",
                "version": "1.0.0",
                "timestamp": datetime.now(),
                "services": {
                    "database": {"status": "up"},
                    "cache": {"status": "up"},
                },
            }

            instance = HealthStatus(**data)
            assert instance.status == "unhealthy"

        def test_status_auto_corrects_when_mixed_services(self):
            """Test status auto-corrects to unhealthy when any service is down."""
            data = {
                "status": "healthy",
                "version": "1.0.0",
                "timestamp": datetime.now(),
                "services": {
                    "database": {"status": "down"},
                    "cache": {"status": "degraded"},
                },
            }

            instance = HealthStatus(**data)
            assert instance.status == "unhealthy"

        def test_status_remains_healthy_when_all_services_up(self):
            """Test status remains healthy when all services are up."""
            data = {
                "status": "healthy",
                "version": "1.0.0",
                "timestamp": datetime.now(),
                "services": {
                    "database": {"status": "up"},
                    "cache": {"status": "up"},
                },
            }

            instance = HealthStatus(**data)
            assert instance.status == "healthy"

        def test_status_without_services_remains_unchanged(self, minimal_health_status):
            """Test status without services remains unchanged."""
            instance = HealthStatus(**minimal_health_status)
            assert instance.status == "healthy"

    class TestNestedMetrics:
        """Test nested metrics."""

        def test_nested_metrics_validation(self, valid_health_metrics):
            """Test nested metrics validation."""
            data = {
                "status": "healthy",
                "version": "1.0.0",
                "timestamp": datetime.now(),
                "metrics": valid_health_metrics,
            }

            instance = HealthStatus(**data)
            assert isinstance(instance.metrics, HealthMetrics)
            assert instance.metrics.uptime == 3600000

        def test_invalid_metrics_propagates(self):
            """Test nested metrics validation errors propagate."""
            data = {
                "status": "healthy",
                "version": "1.0.0",
                "timestamp": datetime.now(),
                "metrics": {"uptime": -1},  # Invalid uptime
            }

            with pytest.raises(ValidationError) as exc_info:
                HealthStatus(**data)

            errors = exc_info.value.errors()
            assert any("metrics" in str(error["loc"]) for error in errors)

    class TestAliasBehavior:
        """Test field aliases work correctly."""

        def test_aliases_work_with_field_names(self, minimal_health_status):
            """Test using Python field names."""
            instance = HealthStatus(**minimal_health_status)
            assert instance.status == "healthy"

        def test_aliases_work_with_alias_names(self, valid_health_status):
            """Test using JSON alias names."""
            instance = HealthStatus(**valid_health_status)
            assert instance.timestamp == valid_health_status["timestamp"]

        def test_model_dump_with_alias(self, valid_health_status):
            """Test model_dump respects alias configuration."""
            instance = HealthStatus(**valid_health_status)
            dumped = instance.model_dump(by_alias=True)

            # Should have camelCase keys in nested objects
            assert "lastCheck" in dumped["services"]["database"]
            assert "requestsPerMinute" in dumped["metrics"]
            assert "averageResponseTime" in dumped["metrics"]

    class TestSerialization:
        """Test JSON serialization/deserialization."""

        def test_model_dump_json(self, valid_health_status):
            """Test model_dump_json serialization."""
            instance = HealthStatus(**valid_health_status)
            json_str = instance.model_dump_json()
            parsed = json.loads(json_str)

            assert parsed["status"] == "healthy"
            assert parsed["version"] == "1.0.0"
            assert "timestamp" in parsed

        def test_model_validate_json(self, valid_health_status):
            """Test creating model from JSON string."""
            # Convert datetime to ISO format
            json_data = valid_health_status.copy()
            json_data["timestamp"] = json_data["timestamp"].isoformat()

            # Convert nested datetime in services
            if "services" in json_data:
                for service in json_data["services"].values():
                    if service.get("lastCheck"):
                        service["lastCheck"] = service["lastCheck"].isoformat()

            json_str = json.dumps(json_data, default=str)

            instance = HealthStatus.model_validate_json(json_str)
            assert instance.status == valid_health_status["status"]

        def test_round_trip_serialization(self, valid_health_status):
            """Test round-trip serialization preserves data."""
            instance1 = HealthStatus(**valid_health_status)
            json_str = instance1.model_dump_json()
            instance2 = HealthStatus.model_validate_json(json_str)

            assert instance1.status == instance2.status
            assert instance1.version == instance2.version


# ============================================================================
# HealthCheckParams Tests
# ============================================================================


class TestHealthCheckParams:
    """Test suite for HealthCheckParams schema."""

    class TestFieldValidation:
        """Test field validation."""

        def test_default_values(self):
            """Test default values."""
            params = HealthCheckParams()
            assert params.detailed is False
            assert params.service is None

        @pytest.mark.parametrize("detailed", [True, False])
        def test_detailed_field(self, detailed):
            """Test detailed field accepts boolean values."""
            params = HealthCheckParams(detailed=detailed)
            assert params.detailed == detailed

        @pytest.mark.parametrize(
            "service,is_valid",
            [
                ("database", True),
                ("ai_service", True),
                ("storage", True),
                ("cache", True),
                ("message_queue", True),
                (None, True),
                ("invalid_service", False),
                ("", False),
                ("DATABASE", False),  # Case sensitive
            ],
        )
        def test_service_validation(self, service, is_valid):
            """Test service must be from allowed list."""
            data = {"service": service} if service is not None else {}

            if is_valid:
                params = HealthCheckParams(**data)
                if service is not None:
                    assert params.service == service
            else:
                with pytest.raises(ValidationError):
                    HealthCheckParams(**data)

    class TestAliasBehavior:
        """Test field aliases work correctly."""

        def test_service_field_name(self):
            """Test service field works with Python name."""
            params = HealthCheckParams(service="database")
            assert params.service == "database"

        def test_detailed_field_default(self):
            """Test detailed field defaults to False."""
            params = HealthCheckParams()
            assert params.detailed is False


# ============================================================================
# Edge Cases and Integration Tests
# ============================================================================


class TestEdgeCases:
    """Test edge cases and boundary conditions."""

    def test_zero_latency_service(self):
        """Test service with zero latency."""
        instance = ServiceStatus(status="up", latency=0)
        assert instance.latency == 0

    def test_zero_uptime_metrics(self):
        """Test metrics with zero uptime."""
        instance = HealthMetrics(uptime=0, requestsPerMinute=0, averageResponseTime=0)
        assert instance.uptime == 0

    def test_high_error_rate(self):
        """Test error rate at maximum."""
        instance = HealthMetrics(
            uptime=1000, requestsPerMinute=100, averageResponseTime=50, errorRate=100.0
        )
        assert instance.error_rate == 100.0

    def test_max_active_connections(self):
        """Test active connections with large number."""
        instance = HealthMetrics(
            uptime=1000,
            requestsPerMinute=100,
            averageResponseTime=50,
            activeConnections=999999,
        )
        assert instance.active_connections == 999999

    def test_health_status_with_all_fields(self, valid_health_status):
        """Test health status with all fields populated."""
        instance = HealthStatus(**valid_health_status)
        assert instance.services is not None
        assert instance.metrics is not None
        assert instance.environment == "production"

    def test_health_status_without_services(self, minimal_health_status):
        """Test health status without services."""
        instance = HealthStatus(**minimal_health_status)
        assert instance.services is None
        assert instance.status == "healthy"

    def test_unicode_in_messages(self):
        """Test Unicode characters in service messages."""
        instance = ServiceStatus(
            status="degraded", message="Service is running slow 🚀"
        )
        assert "🚀" in instance.message

    def test_timestamp_precision(self):
        """Test timestamp with microseconds."""
        now = datetime(2024, 3, 20, 15, 30, 0, 123456)
        instance = HealthStatus(status="healthy", version="1.0.0", timestamp=now)
        assert instance.timestamp.microsecond == 123456

    def test_empty_string_message(self):
        """Test empty string in message field."""
        instance = ServiceStatus(status="up", message="")
        assert instance.message == ""

    def test_null_values_in_optional_fields(self):
        """Test null values in optional fields."""
        instance = ServiceStatus(status="up")
        assert instance.latency is None
        assert instance.message is None
        assert instance.last_check is None


# ============================================================================
# Error Message Tests
# ============================================================================


class TestErrorMessages:
    """Test validation error messages are clear."""

    def test_service_status_error_message(self):
        """Test service status validation error message."""
        with pytest.raises(ValidationError) as exc_info:
            ServiceStatus(status="unknown")

        error_msg = str(exc_info.value)
        assert "Status must be one of:" in error_msg

    def test_health_status_error_message(self):
        """Test health status validation error message."""
        with pytest.raises(ValidationError) as exc_info:
            HealthStatus(status="unknown", version="1.0.0", timestamp=datetime.now())

        error_msg = str(exc_info.value)
        assert "Status must be one of:" in error_msg

    def test_version_format_error_message(self):
        """Test version format error message."""
        with pytest.raises(ValidationError) as exc_info:
            HealthStatus(status="healthy", version="1.0", timestamp=datetime.now())

        error_msg = str(exc_info.value)
        assert "version" in error_msg.lower()

    def test_error_rate_range_error_message(self):
        """Test error rate range error message."""
        with pytest.raises(ValidationError) as exc_info:
            HealthMetrics(
                uptime=1000,
                requestsPerMinute=100,
                averageResponseTime=50,
                errorRate=150,
            )

        error_msg = str(exc_info.value)
        assert "error_rate" in error_msg.lower() or "errorRate" in error_msg

    def test_service_validation_error_message(self):
        """Test service parameter validation error message."""
        with pytest.raises(ValidationError) as exc_info:
            HealthCheckParams(service="invalid")

        error_msg = str(exc_info.value)
        assert "Service must be one of:" in error_msg

    def test_latency_negative_error_message(self):
        """Test negative latency error message."""
        with pytest.raises(ValidationError) as exc_info:
            ServiceStatus(status="up", latency=-1)

        error_msg = str(exc_info.value)
        assert "latency" in error_msg.lower()


# ============================================================================
# Integration Tests
# ============================================================================


class TestIntegration:
    """Integration tests combining multiple schemas."""

    def test_complete_health_check_flow(self, valid_health_status):
        """Test complete health check flow."""
        # Create health status
        health = HealthStatus(**valid_health_status)

        # Verify overall health
        assert health.status in ["healthy", "degraded", "unhealthy"]
        assert health.version == "1.0.0"

        # Check individual services if present
        if health.services:
            for _, service_status in health.services.items():
                assert service_status.status in ["up", "down", "degraded"]

        # Verify metrics if present
        if health.metrics:
            assert health.metrics.uptime >= 0
            assert health.metrics.requests_per_minute >= 0

    def test_health_status_with_health_check_params(self):
        """Test health status with query parameters."""
        # Create base health status
        health = HealthStatus(
            status="healthy",
            version="1.0.0",
            timestamp=datetime.now(),
            services={
                "database": ServiceStatus(status="up", latency=45),
                "cache": ServiceStatus(status="up", latency=12),
            },
        )

        # Test with detailed flag
        params_detailed = HealthCheckParams(detailed=True)
        params_simple = HealthCheckParams(detailed=False)

        # Both should work with the same health data
        if params_detailed.detailed:
            assert health.services is not None

        assert params_simple.detailed is False

    def test_health_status_auto_correction_flow(self):
        """Test automatic status correction flow."""
        # Start with healthy status but degraded service
        health = HealthStatus(
            status="healthy",
            version="1.0.0",
            timestamp=datetime.now(),
            services={
                "database": ServiceStatus(status="degraded", latency=500),
            },
        )

        # Status should be auto-corrected to degraded
        assert health.status == "degraded"

        # If service goes down, status should become unhealthy
        health = HealthStatus(
            status="healthy",
            version="1.0.0",
            timestamp=datetime.now(),
            services={
                "database": ServiceStatus(status="down", latency=500),
            },
        )
        assert health.status == "unhealthy"

    def test_full_serialization_round_trip(self, valid_health_status):
        """Test full serialization round-trip preserves all data."""
        # Create instance
        original = HealthStatus(**valid_health_status)

        # Serialize to JSON
        json_str = original.model_dump_json()

        # Deserialize from JSON
        restored = HealthStatus.model_validate_json(json_str)

        # Verify all critical fields
        assert original.status == restored.status
        assert original.version == restored.version
        assert original.environment == restored.environment

        if original.metrics and restored.metrics:
            assert original.metrics.uptime == restored.metrics.uptime
            assert (
                original.metrics.requests_per_minute
                == restored.metrics.requests_per_minute
            )

    def test_nested_validation_propagation(self):
        """Test validation errors propagate through nested models."""
        # Invalid nested service
        with pytest.raises(ValidationError):
            HealthStatus(
                status="healthy",
                version="1.0.0",
                timestamp=datetime.now(),
                services={"db": ServiceStatus(status="invalid")},
            )

        # Invalid nested metrics
        with pytest.raises(ValidationError):
            HealthStatus(
                status="healthy",
                version="1.0.0",
                timestamp=datetime.now(),
                metrics=HealthMetrics(
                    uptime=-1, requestsPerMinute=100, averageResponseTime=50
                ),
            )
