"""
Comprehensive test suite for Webhook Pydantic schemas
Generated: 2026-03-30
Test coverage includes:
- StripeWebhookData
- PayPalWebhookData
- ApplePayWebhookData
- GooglePayWebhookData
- PaymentWebhookPayload
- WebhookRegistration
- WebhookRegistrationResponse
- WebhookDeliveryAttempt
- WebhookDeliveryStats
- WebhookEvent
- WebhookSignatureVerification
- WebhookFilterParams
- WebhookListResponse
"""

import json
from datetime import datetime

import pytest
from app.schemas.common import Pagination
from app.schemas.webhooks import (
    ApplePayWebhookData,
    GooglePayWebhookData,
    PaymentWebhookPayload,
    PayPalWebhookData,
    StripeWebhookData,
    WebhookDeliveryAttempt,
    WebhookDeliveryStats,
    WebhookEvent,
    WebhookFilterParams,
    WebhookListResponse,
    WebhookRegistration,
    WebhookRegistrationResponse,
    WebhookSignatureVerification,
)
from pydantic import ValidationError

# ============================================================================
# Fixtures
# ============================================================================


@pytest.fixture
def valid_stripe_webhook_data():
    """Provide valid StripeWebhookData."""
    return {
        "id": "evt_123456789",
        "object": "event",
        "api_version": "2024-01-01",
        "created": 1710950400,
        "data": {
            "object": {
                "id": "pi_123456789",
                "amount": 4999,
                "currency": "usd",
                "status": "succeeded",
            }
        },
        "livemode": False,
        "pending_webhooks": 1,
        "type": "payment_intent.succeeded",
    }


@pytest.fixture
def valid_paypal_webhook_data():
    """Provide valid PayPalWebhookData."""
    return {
        "id": "WH-123456789",
        "event_type": "PAYMENT.CAPTURE.COMPLETED",
        "resource_type": "capture",
        "resource": {
            "id": "9HX123456789",
            "amount": {"value": "49.99", "currency_code": "USD"},
        },
        "summary": "Payment completed",
        "create_time": "2024-03-20T15:30:00Z",
    }


@pytest.fixture
def valid_apple_pay_webhook_data():
    """Provide valid ApplePayWebhookData."""
    return {
        "notificationType": "payment.authorized",
        "data": {
            "transactionIdentifier": "T123456789",
            "amount": "49.99",
            "currency": "USD",
        },
        "version": "1.0",
    }


@pytest.fixture
def valid_google_pay_webhook_data():
    """Provide valid GooglePayWebhookData."""
    return {
        "type": "payment.updated",
        "resourceId": "pay_123456789",
        "resource": {
            "state": "COMPLETED",
            "amount": "49.99",
            "currency": "USD",
        },
        "eventTime": "2024-03-20T15:30:00Z",
    }


@pytest.fixture
def valid_payment_webhook_payload():
    """Provide valid PaymentWebhookPayload."""
    return {
        "provider": "stripe",
        "event": "payment_intent.succeeded",
        "data": {
            "id": "pi_123456789",
            "amount": 4999,
            "currency": "usd",
            "status": "succeeded",
            "customer": "cus_123456789",
        },
        "timestamp": datetime(2024, 3, 20, 15, 30, 0),
    }


@pytest.fixture
def valid_webhook_registration():
    """Provide valid WebhookRegistration."""
    return {
        "url": "https://example.com/webhooks/payment",
        "events": ["payment.succeeded", "payment.refunded"],
        "description": "Payment webhook endpoint",
        "retryConfig": {"max_attempts": 3, "backoff_seconds": 60},
    }


@pytest.fixture
def valid_webhook_delivery_attempt():
    """Provide valid WebhookDeliveryAttempt."""
    return {
        "id": "wh_del_abc123def",
        "webhookId": "wh_xyz789",
        "eventType": "payment.succeeded",
        "payload": {
            "event": "payment.succeeded",
            "data": {"id": "pay_123", "amount": 49.99},
        },
        "url": "https://example.com/webhooks/payment",
        "responseStatus": 200,
        "responseBody": "OK",
        "deliveredAt": datetime(2024, 3, 20, 15, 30, 1),
        "attempts": 1,
        "success": True,
    }


@pytest.fixture
def valid_webhook_event():
    """Provide valid WebhookEvent."""
    return {
        "id": "wh_evt_abc123def",
        "type": "payment.succeeded",
        "createdAt": datetime(2024, 3, 20, 15, 30, 0),
        "data": {
            "purchaseId": "pur_123456",
            "userId": "usr_12345abcde",
            "amount": 49.99,
            "currency": "USD",
        },
        "version": "1.0",
    }


@pytest.fixture
def valid_pagination():
    """Provide valid Pagination."""
    return {
        "page": 1,
        "limit": 20,
        "totalPages": 5,
        "totalItems": 97,
        "hasNext": True,
        "hasPrev": False,
    }


# ============================================================================
# StripeWebhookData Tests
# ============================================================================


class TestStripeWebhookData:
    """Test suite for StripeWebhookData schema."""

    def test_valid_stripe_webhook(self, valid_stripe_webhook_data):
        """Test valid Stripe webhook data."""
        instance = StripeWebhookData(**valid_stripe_webhook_data)
        assert instance.id == "evt_123456789"
        assert instance.type == "payment_intent.succeeded"

    def test_required_fields(self):
        """Test required fields."""
        with pytest.raises(ValidationError):
            # Missing required fields: object, created, data, livemode, pending_webhooks, type
            StripeWebhookData(id="evt_123")

    def test_empty_string_id(self):
        """Test empty string for id field."""
        with pytest.raises(ValidationError):
            StripeWebhookData(
                id="",
                object="event",
                created=123,
                data={},
                livemode=False,
                pending_webhooks=1,
                type="test",
            )

    def test_negative_created_timestamp(self):
        """Test negative created timestamp."""
        with pytest.raises(ValidationError):
            StripeWebhookData(
                id="evt_123",
                object="event",
                created=-1,
                data={},
                livemode=False,
                pending_webhooks=1,
                type="test",
            )


# ============================================================================
# PayPalWebhookData Tests
# ============================================================================


class TestPayPalWebhookData:
    """Test suite for PayPalWebhookData schema."""

    def test_valid_paypal_webhook(self, valid_paypal_webhook_data):
        """Test valid PayPal webhook data."""
        instance = PayPalWebhookData(**valid_paypal_webhook_data)
        assert instance.id == "WH-123456789"
        assert instance.event_type == "PAYMENT.CAPTURE.COMPLETED"

    def test_required_fields(self):
        """Test required fields."""
        with pytest.raises(ValidationError):
            PayPalWebhookData(id="WH-123")


class TestPayPalAliasBehavior:
    """Test field aliases work correctly for PayPal."""

    def test_aliases_work_with_field_names(self):
        """Test using Python field names."""
        instance = PayPalWebhookData(
            id="WH-123",
            event_type="test",
            resource_type="capture",
            resource={},
            summary="Test",
            create_time="2024-01-01",
        )
        assert instance.event_type == "test"

    def test_aliases_work_with_alias_names(self, valid_paypal_webhook_data):
        """Test using JSON alias names."""
        instance = PayPalWebhookData(**valid_paypal_webhook_data)
        assert instance.event_type == valid_paypal_webhook_data["event_type"]


# ============================================================================
# ApplePayWebhookData Tests
# ============================================================================


class TestApplePayWebhookData:
    """Test suite for ApplePayWebhookData schema."""

    def test_valid_apple_pay_webhook(self, valid_apple_pay_webhook_data):
        """Test valid Apple Pay webhook data."""
        instance = ApplePayWebhookData(**valid_apple_pay_webhook_data)
        assert instance.notification_type == "payment.authorized"
        assert instance.version == "1.0"

    def test_required_fields(self):
        """Test required fields."""
        with pytest.raises(ValidationError):
            ApplePayWebhookData(data={}, version="1.0")

    def test_empty_notification_type(self):
        """Test empty notification_type."""
        with pytest.raises(ValidationError):
            ApplePayWebhookData(
                notification_type="",
                data={},
                version="1.0",
            )


class TestApplePayAliasBehavior:
    """Test field aliases work correctly for Apple Pay."""

    def test_aliases_work_with_field_names(self):
        """Test using Python field names."""
        instance = ApplePayWebhookData(
            notification_type="test",
            data={},
            version="1.0",
        )
        assert instance.notification_type == "test"

    def test_aliases_work_with_alias_names(self, valid_apple_pay_webhook_data):
        """Test using JSON alias names."""
        instance = ApplePayWebhookData(**valid_apple_pay_webhook_data)
        assert (
            instance.notification_type
            == valid_apple_pay_webhook_data["notificationType"]
        )


# ============================================================================
# GooglePayWebhookData Tests
# ============================================================================


class TestGooglePayWebhookData:
    """Test suite for GooglePayWebhookData schema."""

    def test_valid_google_pay_webhook(self, valid_google_pay_webhook_data):
        """Test valid Google Pay webhook data."""
        instance = GooglePayWebhookData(**valid_google_pay_webhook_data)
        assert instance.type == "payment.updated"
        assert instance.resource_id == "pay_123456789"

    def test_required_fields(self):
        """Test required fields."""
        with pytest.raises(ValidationError):
            GooglePayWebhookData(resource={}, event_time="2024-01-01")

    def test_empty_type(self):
        """Test empty type field."""
        with pytest.raises(ValidationError):
            GooglePayWebhookData(
                type="",
                resource_id="res_123",
                resource={},
                event_time="2024-01-01",
            )


class TestGooglePayAliasBehavior:
    """Test field aliases work correctly for Google Pay."""

    def test_aliases_work_with_field_names(self):
        """Test using Python field names."""
        instance = GooglePayWebhookData(
            type="test",
            resource_id="res_123",
            resource={},
            event_time="2024-01-01",
        )
        assert instance.type == "test"

    def test_aliases_work_with_alias_names(self, valid_google_pay_webhook_data):
        """Test using JSON alias names."""
        instance = GooglePayWebhookData(**valid_google_pay_webhook_data)
        assert instance.resource_id == valid_google_pay_webhook_data["resourceId"]


# ============================================================================
# PaymentWebhookPayload Tests
# ============================================================================


class TestPaymentWebhookPayload:
    """Test suite for PaymentWebhookPayload schema."""

    class TestFieldValidation:
        """Test field validation."""

        def test_valid_payload(self, valid_payment_webhook_payload):
            """Test valid payment webhook payload."""
            instance = PaymentWebhookPayload(**valid_payment_webhook_payload)
            assert instance.provider == "stripe"
            assert instance.event == "payment_intent.succeeded"

        @pytest.mark.parametrize(
            "provider,is_valid,data_fields",
            [
                ("stripe", True, {"id": "123"}),
                ("paypal", True, {"event_type": "test"}),
                ("apple_pay", True, {"notificationType": "test"}),
                ("google_pay", True, {"type": "test"}),
                ("invalid", False, {"id": "123"}),
                ("", False, {"id": "123"}),
                ("STRIPE", False, {"id": "123"}),  # Case sensitive
            ],
        )
        def test_provider_validation(self, provider, is_valid, data_fields):
            """Test provider allowed values with provider-specific data."""
            data = {
                "provider": provider,
                "event": "test",
                "data": data_fields,
            }

            if is_valid:
                instance = PaymentWebhookPayload(**data)
                assert instance.provider == provider
            else:
                with pytest.raises(ValidationError):
                    PaymentWebhookPayload(**data)

        def test_event_max_length(self):
            """Test event field max length."""
            data = {
                "provider": "stripe",
                "event": "a" * 101,
                "data": {"id": "123"},
            }
            with pytest.raises(ValidationError):
                PaymentWebhookPayload(**data)

        def test_event_exact_max_length(self):
            """Test event field at exact max length."""
            data = {
                "provider": "stripe",
                "event": "a" * 100,
                "data": {"id": "123"},
            }
            instance = PaymentWebhookPayload(**data)
            assert len(instance.event) == 100

    class TestModelValidators:
        """Test model-level validators."""

        def test_stripe_webhook_requires_id(self):
            """Test Stripe webhook must contain id field."""
            data = {
                "provider": "stripe",
                "event": "test",
                "data": {"amount": 100},
            }

            with pytest.raises(ValidationError) as exc_info:
                PaymentWebhookPayload(**data)

            error_msg = str(exc_info.value)
            assert "Stripe webhook must contain 'id' field" in error_msg

        def test_paypal_webhook_requires_event_type(self):
            """Test PayPal webhook must contain event_type field."""
            data = {
                "provider": "paypal",
                "event": "test",
                "data": {"id": "123"},
            }

            with pytest.raises(ValidationError) as exc_info:
                PaymentWebhookPayload(**data)

            error_msg = str(exc_info.value)
            assert "PayPal webhook must contain 'event_type' field" in error_msg

        def test_apple_pay_webhook_requires_notification_type(self):
            """Test Apple Pay webhook must contain notificationType field."""
            data = {
                "provider": "apple_pay",
                "event": "test",
                "data": {"id": "123"},
            }

            with pytest.raises(ValidationError) as exc_info:
                PaymentWebhookPayload(**data)

            error_msg = str(exc_info.value)
            assert (
                "Apple Pay webhook must contain 'notificationType' field" in error_msg
            )

        def test_google_pay_webhook_requires_type(self):
            """Test Google Pay webhook must contain type field."""
            data = {
                "provider": "google_pay",
                "event": "test",
                "data": {"id": "123"},
            }

            with pytest.raises(ValidationError) as exc_info:
                PaymentWebhookPayload(**data)

            error_msg = str(exc_info.value)
            assert "Google Pay webhook must contain 'type' field" in error_msg

        def test_valid_stripe_webhook_passes_validation(
            self, valid_payment_webhook_payload
        ):
            """Test valid Stripe webhook passes validation."""
            instance = PaymentWebhookPayload(**valid_payment_webhook_payload)
            assert instance.provider == "stripe"

    class TestOptionalFields:
        """Test optional fields."""

        def test_signature_headers_optional(self):
            """Test signature_headers is optional."""
            data = {
                "provider": "stripe",
                "event": "test",
                "data": {"id": "123"},
            }

            instance = PaymentWebhookPayload(**data)
            assert instance.signature_headers is None

        def test_timestamp_optional(self):
            """Test timestamp is optional."""
            data = {
                "provider": "stripe",
                "event": "test",
                "data": {"id": "123"},
            }

            instance = PaymentWebhookPayload(**data)
            assert instance.timestamp is None

    class TestSerialization:
        """Test serialization methods."""

        def test_model_dump(self, valid_payment_webhook_payload):
            """Test model_dump serialization."""
            instance = PaymentWebhookPayload(**valid_payment_webhook_payload)
            dumped = instance.model_dump()

            assert dumped["provider"] == "stripe"
            assert "timestamp" in dumped

        def test_model_dump_json(self, valid_payment_webhook_payload):
            """Test model_dump_json serialization."""
            instance = PaymentWebhookPayload(**valid_payment_webhook_payload)
            json_str = instance.model_dump_json()
            parsed = json.loads(json_str)

            assert parsed["provider"] == "stripe"
            assert "timestamp" in parsed

        def test_model_dump_by_alias(self, valid_payment_webhook_payload):
            """Test model_dump with by_alias=True."""
            instance = PaymentWebhookPayload(**valid_payment_webhook_payload)
            dumped = instance.model_dump(by_alias=True)

            assert "signatureHeaders" in dumped or "signature_headers" in dumped


# ============================================================================
# WebhookRegistration Tests
# ============================================================================


class TestWebhookRegistration:
    """Test suite for WebhookRegistration schema."""

    class TestFieldValidation:
        """Test field validation."""

        def test_valid_registration(self, valid_webhook_registration):
            """Test valid webhook registration."""
            instance = WebhookRegistration(**valid_webhook_registration)
            assert str(instance.url) == "https://example.com/webhooks/payment"
            assert len(instance.events) == 2

        def test_url_validation(self):
            """Test URL must be valid."""
            with pytest.raises(ValidationError):
                WebhookRegistration(
                    url="invalid-url",
                    events=["payment.succeeded"],
                )

        def test_url_with_spaces(self):
            """Test URL with spaces fails - HttpUrl auto-strips, test truly invalid."""
            with pytest.raises(ValidationError):
                WebhookRegistration(
                    url="ht tp://invalid.com",  # Space in scheme
                    events=["payment.succeeded"],
                )

        def test_events_min_length(self):
            """Test events must have at least one item."""
            with pytest.raises(ValidationError):
                WebhookRegistration(
                    url="https://example.com/webhook",
                    events=[],
                )

        @pytest.mark.parametrize(
            "event,is_valid",
            [
                ("payment.succeeded", True),
                ("payment.failed", True),
                ("payment.refunded", True),
                ("enrollment.created", True),
                ("enrollment.completed", True),
                ("course.published", True),
                ("resource.approved", True),
                ("achievement.unlocked", True),
                ("invalid.event", False),
                ("", False),
            ],
        )
        def test_events_validation(self, event, is_valid):
            """Test event types validation."""
            data = {
                "url": "https://example.com/webhook",
                "events": [event] if event else [],
            }

            if is_valid:
                instance = WebhookRegistration(**data)
                assert instance.events == [event]
            else:
                with pytest.raises(ValidationError):
                    WebhookRegistration(**data)

        def test_secret_min_length(self):
            """Test secret must be at least 32 characters."""
            with pytest.raises(ValidationError):
                WebhookRegistration(
                    url="https://example.com/webhook",
                    events=["payment.succeeded"],
                    secret="short",
                )

        def test_secret_exact_min_length(self):
            """Test secret at exact minimum length."""
            instance = WebhookRegistration(
                url="https://example.com/webhook",
                events=["payment.succeeded"],
                secret="a" * 32,
            )
            assert len(instance.secret) == 32

        def test_description_max_length(self):
            """Test description max length."""
            with pytest.raises(ValidationError):
                WebhookRegistration(
                    url="https://example.com/webhook",
                    events=["payment.succeeded"],
                    description="a" * 201,
                )

        def test_id_pattern_validation(self):
            """Test id pattern validation."""
            with pytest.raises(ValidationError):
                WebhookRegistration(
                    id="invalid_id",
                    url="https://example.com/webhook",
                    events=["payment.succeeded"],
                )

        def test_id_valid_pattern(self):
            """Test valid id pattern."""
            instance = WebhookRegistration(
                id="wh_abc123",
                url="https://example.com/webhook",
                events=["payment.succeeded"],
            )
            assert instance.id == "wh_abc123"

    class TestOptionalFields:
        """Test optional fields."""

        def test_id_optional(self):
            """Test id is optional."""
            instance = WebhookRegistration(
                url="https://example.com/webhook",
                events=["payment.succeeded"],
            )
            assert instance.id is None

        def test_secret_optional(self):
            """Test secret is optional."""
            instance = WebhookRegistration(
                url="https://example.com/webhook",
                events=["payment.succeeded"],
            )
            assert instance.secret is None

        def test_active_default_true(self):
            """Test active defaults to True."""
            instance = WebhookRegistration(
                url="https://example.com/webhook",
                events=["payment.succeeded"],
            )
            assert instance.active is True

        def test_active_explicit_false(self):
            """Test active can be set to False."""
            instance = WebhookRegistration(
                url="https://example.com/webhook",
                events=["payment.succeeded"],
                active=False,
            )
            assert instance.active is False

        def test_description_optional(self):
            """Test description is optional."""
            instance = WebhookRegistration(
                url="https://example.com/webhook",
                events=["payment.succeeded"],
            )
            assert instance.description is None

        def test_retry_config_optional(self):
            """Test retry_config is optional."""
            instance = WebhookRegistration(
                url="https://example.com/webhook",
                events=["payment.succeeded"],
            )
            assert instance.retry_config is None

        def test_created_at_optional(self):
            """Test created_at is optional."""
            instance = WebhookRegistration(
                url="https://example.com/webhook",
                events=["payment.succeeded"],
            )
            assert instance.created_at is None

        def test_updated_at_optional(self):
            """Test updated_at is optional."""
            instance = WebhookRegistration(
                url="https://example.com/webhook",
                events=["payment.succeeded"],
            )
            assert instance.updated_at is None

    class TestAliasBehavior:
        """Test field aliases work correctly."""

        def test_aliases_work_with_field_names(self):
            """Test using Python field names."""
            instance = WebhookRegistration(
                url="https://example.com",
                events=["payment.succeeded"],
                retry_config={"max_attempts": 3},
            )
            assert instance.retry_config == {"max_attempts": 3}

        def test_aliases_work_with_alias_names(self, valid_webhook_registration):
            """Test using JSON alias names."""
            instance = WebhookRegistration(**valid_webhook_registration)
            assert instance.retry_config == valid_webhook_registration["retryConfig"]

    class TestSerialization:
        """Test serialization methods."""

        def test_model_dump(self, valid_webhook_registration):
            """Test model_dump serialization."""
            instance = WebhookRegistration(**valid_webhook_registration)
            dumped = instance.model_dump()

            assert "url" in dumped
            assert "events" in dumped

        def test_model_dump_json(self, valid_webhook_registration):
            """Test model_dump_json serialization."""
            instance = WebhookRegistration(**valid_webhook_registration)
            json_str = instance.model_dump_json()
            parsed = json.loads(json_str)

            assert "url" in parsed
            assert "events" in parsed

        def test_model_dump_by_alias(self, valid_webhook_registration):
            """Test model_dump with by_alias=True."""
            instance = WebhookRegistration(**valid_webhook_registration)
            dumped = instance.model_dump(by_alias=True)

            assert "retryConfig" in dumped


# ============================================================================
# WebhookRegistrationResponse Tests
# ============================================================================


class TestWebhookRegistrationResponse:
    """Test suite for WebhookRegistrationResponse schema."""

    def test_valid_response(self, valid_webhook_registration):
        """Test valid registration response."""
        registration = WebhookRegistration(**valid_webhook_registration)
        response = WebhookRegistrationResponse(
            success=True,
            data=registration,
            secret="whsec_abc123def456xyz789",
        )

        assert response.success is True
        assert response.secret == "whsec_abc123def456xyz789"

    def test_secret_optional(self, valid_webhook_registration):
        """Test secret is optional."""
        registration = WebhookRegistration(**valid_webhook_registration)
        response = WebhookRegistrationResponse(
            success=True,
            data=registration,
        )

        assert response.secret is None

    def test_success_default_true(self, valid_webhook_registration):
        """Test success defaults to True."""
        registration = WebhookRegistration(**valid_webhook_registration)
        response = WebhookRegistrationResponse(
            data=registration,
        )

        assert response.success is True

    def test_model_dump_json(self, valid_webhook_registration):
        """Test model_dump_json serialization."""
        registration = WebhookRegistration(**valid_webhook_registration)
        response = WebhookRegistrationResponse(
            success=True,
            data=registration,
            secret="whsec_abc123def456xyz789",
        )

        json_str = response.model_dump_json()
        parsed = json.loads(json_str)

        assert parsed["success"] is True
        assert "data" in parsed


# ============================================================================
# WebhookDeliveryAttempt Tests
# ============================================================================


class TestWebhookDeliveryAttempt:
    """Test suite for WebhookDeliveryAttempt schema."""

    class TestFieldValidation:
        """Test field validation."""

        def test_valid_delivery(self, valid_webhook_delivery_attempt):
            """Test valid delivery attempt."""
            instance = WebhookDeliveryAttempt(**valid_webhook_delivery_attempt)
            assert instance.id == "wh_del_abc123def"
            assert instance.response_status == 200

        @pytest.mark.parametrize(
            "delivery_id,is_valid",
            [
                ("wh_del_abc123", True),
                ("wh_del_123abc", True),
                ("invalid", False),
                ("", False),
                ("wh_abc123", False),  # Wrong prefix
            ],
        )
        def test_id_pattern(self, request, delivery_id, is_valid):
            """Test delivery ID pattern validation."""
            base_data = request.getfixturevalue("valid_webhook_delivery_attempt").copy()
            base_data["id"] = delivery_id

            if is_valid:
                instance = WebhookDeliveryAttempt(**base_data)
                assert instance.id == delivery_id
            else:
                with pytest.raises(ValidationError):
                    WebhookDeliveryAttempt(**base_data)

        @pytest.mark.parametrize(
            "webhook_id,is_valid",
            [
                ("wh_abc123", True),
                ("wh_123abc", True),
                ("invalid", False),
                ("", False),
                ("wh_del_abc123", False),  # Wrong prefix
            ],
        )
        def test_webhook_id_pattern(self, request, webhook_id, is_valid):
            """Test webhook ID pattern validation."""
            base_data = request.getfixturevalue("valid_webhook_delivery_attempt").copy()
            base_data["webhookId"] = webhook_id

            if is_valid:
                instance = WebhookDeliveryAttempt(**base_data)
                assert instance.webhook_id == webhook_id
            else:
                with pytest.raises(ValidationError):
                    WebhookDeliveryAttempt(**base_data)

        @pytest.mark.parametrize(
            "response_status,is_valid",
            [
                (100, True),
                (200, True),
                (400, True),
                (500, True),
                (599, True),
                (99, False),
                (600, False),
                (0, False),
                (-1, False),
            ],
        )
        def test_response_status_range(self, request, response_status, is_valid):
            """Test response_status must be between 100 and 599."""
            base_data = request.getfixturevalue("valid_webhook_delivery_attempt").copy()
            base_data["responseStatus"] = response_status

            if is_valid:
                instance = WebhookDeliveryAttempt(**base_data)
                assert instance.response_status == response_status
            else:
                with pytest.raises(ValidationError):
                    WebhookDeliveryAttempt(**base_data)

        @pytest.mark.parametrize(
            "attempts,is_valid",
            [
                (1, True),
                (5, True),
                (100, True),
                (0, False),
                (-1, False),
            ],
        )
        def test_attempts_validation(self, request, attempts, is_valid):
            """Test attempts must be >= 1."""
            base_data = request.getfixturevalue("valid_webhook_delivery_attempt").copy()
            base_data["attempts"] = attempts

            if is_valid:
                instance = WebhookDeliveryAttempt(**base_data)
                assert instance.attempts == attempts
            else:
                with pytest.raises(ValidationError):
                    WebhookDeliveryAttempt(**base_data)

        def test_url_validation(self, valid_webhook_delivery_attempt):
            """Test URL must be valid."""
            data = valid_webhook_delivery_attempt.copy()
            data["url"] = "invalid-url"

            with pytest.raises(ValidationError):
                WebhookDeliveryAttempt(**data)

        def test_response_body_max_length(self, valid_webhook_delivery_attempt):
            """Test response_body max length."""
            data = valid_webhook_delivery_attempt.copy()
            data["responseBody"] = "a" * 10001

            with pytest.raises(ValidationError):
                WebhookDeliveryAttempt(**data)

        def test_response_body_exact_max_length(self, valid_webhook_delivery_attempt):
            """Test response_body at exact max length."""
            data = valid_webhook_delivery_attempt.copy()
            data["responseBody"] = "a" * 10000

            instance = WebhookDeliveryAttempt(**data)
            assert len(instance.response_body) == 10000

    class TestOptionalFields:
        """Test optional fields."""

        def test_signature_optional(self, request):
            """Test signature is optional."""
            base_data = request.getfixturevalue("valid_webhook_delivery_attempt").copy()
            base_data.pop("signature", None)

            instance = WebhookDeliveryAttempt(**base_data)
            assert instance.signature is None

        def test_response_body_optional(self, request):
            """Test response_body is optional."""
            base_data = request.getfixturevalue("valid_webhook_delivery_attempt").copy()
            base_data.pop("responseBody", None)

            instance = WebhookDeliveryAttempt(**base_data)
            assert instance.response_body is None

        def test_error_message_optional(self, request):
            """Test error_message is optional."""
            base_data = request.getfixturevalue("valid_webhook_delivery_attempt").copy()
            base_data["success"] = False
            base_data["errorMessage"] = "Connection timeout"

            instance = WebhookDeliveryAttempt(**base_data)
            assert instance.error_message == "Connection timeout"

        def test_response_status_optional(self, request):
            """Test response_status is optional."""
            base_data = request.getfixturevalue("valid_webhook_delivery_attempt").copy()
            base_data.pop("responseStatus", None)

            instance = WebhookDeliveryAttempt(**base_data)
            assert instance.response_status is None

    class TestAliasBehavior:
        """Test field aliases work correctly."""

        def test_aliases_work_with_field_names(self):
            """Test using Python field names."""
            instance = WebhookDeliveryAttempt(
                id="wh_del_123",
                webhook_id="wh_123",
                event_type="test",
                payload={},
                url="https://example.com",
                delivered_at=datetime.now(),
                attempts=1,
                success=True,
            )
            assert instance.event_type == "test"

        def test_aliases_work_with_alias_names(self, valid_webhook_delivery_attempt):
            """Test using JSON alias names."""
            instance = WebhookDeliveryAttempt(**valid_webhook_delivery_attempt)
            assert instance.event_type == valid_webhook_delivery_attempt["eventType"]

    class TestSerialization:
        """Test serialization methods."""

        def test_model_dump(self, valid_webhook_delivery_attempt):
            """Test model_dump serialization."""
            instance = WebhookDeliveryAttempt(**valid_webhook_delivery_attempt)
            dumped = instance.model_dump()

            assert "id" in dumped
            assert "webhook_id" in dumped

        def test_model_dump_json(self, valid_webhook_delivery_attempt):
            """Test model_dump_json serialization."""
            instance = WebhookDeliveryAttempt(**valid_webhook_delivery_attempt)
            json_str = instance.model_dump_json()
            parsed = json.loads(json_str)

            assert parsed["id"] == "wh_del_abc123def"
            # Check snake_case by default
            assert "delivered_at" in parsed

        def test_model_dump_by_alias(self, valid_webhook_delivery_attempt):
            """Test model_dump with by_alias=True."""
            instance = WebhookDeliveryAttempt(**valid_webhook_delivery_attempt)
            dumped = instance.model_dump(by_alias=True)

            assert "webhookId" in dumped
            assert "eventType" in dumped
            assert "responseStatus" in dumped
            assert "responseBody" in dumped
            assert "deliveredAt" in dumped


# ============================================================================
# WebhookDeliveryStats Tests
# ============================================================================


class TestWebhookDeliveryStats:
    """Test suite for WebhookDeliveryStats schema."""

    def test_valid_stats(self):
        """Test valid delivery stats."""
        instance = WebhookDeliveryStats(
            totalDeliveries=1250,
            successfulDeliveries=1245,
            failedDeliveries=5,
            averageResponseTime=245,
            lastDeliveryAt=datetime.now(),
        )

        assert instance.total_deliveries == 1250
        assert instance.success_rate == 1245 / 1250

    def test_zero_deliveries(self):
        """Test stats with zero deliveries."""
        instance = WebhookDeliveryStats(
            totalDeliveries=0,
            successfulDeliveries=0,
            failedDeliveries=0,
            averageResponseTime=0,
        )

        assert instance.success_rate == 0.0

    @pytest.mark.parametrize(
        "field,value,pydantic_field,is_valid",
        [
            ("totalDeliveries", 0, "total_deliveries", True),
            ("totalDeliveries", -1, "total_deliveries", False),
            ("successfulDeliveries", 0, "successful_deliveries", True),
            ("successfulDeliveries", -1, "successful_deliveries", False),
            ("failedDeliveries", 0, "failed_deliveries", True),
            ("failedDeliveries", -1, "failed_deliveries", False),
            ("averageResponseTime", 0, "average_response_time", True),
            ("averageResponseTime", -1, "average_response_time", False),
        ],
    )
    def test_numeric_constraints(self, field, value, pydantic_field, is_valid):
        """Test numeric field constraints using correct field names."""
        data = {
            "totalDeliveries": 100,
            "successfulDeliveries": 95,
            "failedDeliveries": 5,
            "averageResponseTime": 100,
        }
        data[field] = value

        if is_valid:
            instance = WebhookDeliveryStats(**data)
            # Use snake_case field name for attribute access
            assert getattr(instance, pydantic_field) == value
        else:
            with pytest.raises(ValidationError):
                WebhookDeliveryStats(**data)

    def test_last_delivery_at_optional(self):
        """Test last_delivery_at is optional."""
        instance = WebhookDeliveryStats(
            totalDeliveries=100,
            successfulDeliveries=95,
            failedDeliveries=5,
            averageResponseTime=100,
        )

        assert instance.last_delivery_at is None

    def test_success_rate_property(self):
        """Test success_rate property calculation."""
        instance = WebhookDeliveryStats(
            totalDeliveries=100,
            successfulDeliveries=80,
            failedDeliveries=20,
            averageResponseTime=100,
        )

        assert instance.success_rate == 0.8

    def test_model_dump_json(self):
        """Test model_dump_json serialization."""
        instance = WebhookDeliveryStats(
            totalDeliveries=100,
            successfulDeliveries=80,
            failedDeliveries=20,
            averageResponseTime=100,
        )

        json_str = instance.model_dump_json()
        parsed = json.loads(json_str)

        # Check snake_case by default
        assert "total_deliveries" in parsed
        assert "successful_deliveries" in parsed


# ============================================================================
# WebhookEvent Tests
# ============================================================================


class TestWebhookEvent:
    """Test suite for WebhookEvent schema."""

    def test_valid_event(self, valid_webhook_event):
        """Test valid webhook event."""
        instance = WebhookEvent(**valid_webhook_event)
        assert instance.id == "wh_evt_abc123def"
        assert instance.type == "payment.succeeded"

    @pytest.mark.parametrize(
        "event_id,is_valid",
        [
            ("wh_evt_abc123", True),
            ("wh_evt_123abc", True),
            ("invalid", False),
            ("", False),
            ("wh_del_abc123", False),  # Wrong prefix
        ],
    )
    def test_id_pattern(self, request, event_id, is_valid):
        """Test event ID pattern validation."""
        base_data = request.getfixturevalue("valid_webhook_event").copy()
        base_data["id"] = event_id

        if is_valid:
            instance = WebhookEvent(**base_data)
            assert instance.id == event_id
        else:
            with pytest.raises(ValidationError):
                WebhookEvent(**base_data)

    def test_version_default(self, request):
        """Test version defaults to 1.0."""
        base_data = request.getfixturevalue("valid_webhook_event").copy()
        base_data.pop("version", None)

        instance = WebhookEvent(**base_data)
        assert instance.version == "1.0"

    def test_webhook_id_optional(self, request):
        """Test webhook_id is optional."""
        base_data = request.getfixturevalue("valid_webhook_event").copy()
        base_data.pop("webhookId", None)

        instance = WebhookEvent(**base_data)
        assert instance.webhook_id is None

    def test_delivery_id_optional(self, request):
        """Test delivery_id is optional."""
        base_data = request.getfixturevalue("valid_webhook_event").copy()
        base_data.pop("deliveryId", None)

        instance = WebhookEvent(**base_data)
        assert instance.delivery_id is None

    def test_signature_optional(self, request):
        """Test signature is optional."""
        base_data = request.getfixturevalue("valid_webhook_event").copy()
        base_data.pop("signature", None)

        instance = WebhookEvent(**base_data)
        assert instance.signature is None

    class TestAliasBehavior:
        """Test field aliases work correctly."""

        def test_aliases_work_with_field_names(self):
            """Test using Python field names."""
            instance = WebhookEvent(
                id="wh_evt_123",
                type="test",
                created_at=datetime.now(),
                data={},
            )
            assert instance.created_at is not None

        def test_aliases_work_with_alias_names(self, valid_webhook_event):
            """Test using JSON alias names."""
            instance = WebhookEvent(**valid_webhook_event)
            assert instance.created_at == valid_webhook_event["createdAt"]

    class TestSerialization:
        """Test serialization methods."""

        def test_model_dump_json(self, valid_webhook_event):
            """Test model_dump_json serialization."""
            instance = WebhookEvent(**valid_webhook_event)
            json_str = instance.model_dump_json()
            parsed = json.loads(json_str)

            assert parsed["id"] == "wh_evt_abc123def"
            # Check snake_case by default
            assert "created_at" in parsed

        def test_model_dump_by_alias(self, valid_webhook_event):
            """Test model_dump with by_alias=True."""
            instance = WebhookEvent(**valid_webhook_event)
            dumped = instance.model_dump(by_alias=True)

            assert "createdAt" in dumped
            assert "webhookId" in dumped or "webhook_id" in dumped


# ============================================================================
# WebhookSignatureVerification Tests
# ============================================================================


class TestWebhookSignatureVerification:
    """Test suite for WebhookSignatureVerification schema."""

    def test_valid_verification(self):
        """Test valid signature verification."""
        instance = WebhookSignatureVerification(
            verified=True,
            provider="stripe",
            timestamp=datetime.now(),
        )

        assert instance.verified is True
        assert instance.provider == "stripe"

    def test_verification_failed(self):
        """Test failed verification."""
        instance = WebhookSignatureVerification(
            verified=False,
            provider="paypal",
            error="Invalid signature",
        )

        assert instance.verified is False
        assert instance.error == "Invalid signature"

    def test_error_optional(self):
        """Test error is optional."""
        instance = WebhookSignatureVerification(
            verified=True,
            provider="stripe",
        )
        assert instance.error is None

    def test_timestamp_optional(self):
        """Test timestamp is optional."""
        instance = WebhookSignatureVerification(
            verified=True,
            provider="stripe",
        )
        assert instance.timestamp is None

    def test_required_fields(self):
        """Test required fields."""
        with pytest.raises(ValidationError):
            WebhookSignatureVerification(provider="stripe")

    def test_model_dump_json(self):
        """Test model_dump_json serialization."""
        instance = WebhookSignatureVerification(
            verified=True,
            provider="stripe",
        )

        json_str = instance.model_dump_json()
        parsed = json.loads(json_str)

        assert parsed["verified"] is True
        assert parsed["provider"] == "stripe"


# ============================================================================
# WebhookFilterParams Tests
# ============================================================================


class TestWebhookFilterParams:
    """Test suite for WebhookFilterParams schema."""

    class TestFieldValidation:
        """Test field validation."""

        def test_default_values(self):
            """Test default values."""
            params = WebhookFilterParams()
            assert params.page == 1
            assert params.limit == 20

        @pytest.mark.parametrize(
            "webhook_id,is_valid",
            [
                ("wh_abc123", True),
                ("wh_123abc", True),
                (None, True),
                ("invalid", False),
                ("", False),
            ],
        )
        def test_webhook_id_pattern(self, webhook_id, is_valid):
            """Test webhook_id pattern validation."""
            data = {"webhookId": webhook_id} if webhook_id is not None else {}

            if is_valid:
                params = WebhookFilterParams(**data)
                if webhook_id is not None:
                    assert params.webhook_id == webhook_id
            else:
                with pytest.raises(ValidationError):
                    WebhookFilterParams(**data)

        @pytest.mark.parametrize(
            "page,is_valid",
            [
                (1, True),
                (10, True),
                (0, False),
                (-1, False),
            ],
        )
        def test_page_validation(self, page, is_valid):
            """Test page must be >= 1."""
            data = {"page": page}

            if is_valid:
                params = WebhookFilterParams(**data)
                assert params.page == page
            else:
                with pytest.raises(ValidationError):
                    WebhookFilterParams(**data)

        @pytest.mark.parametrize(
            "limit,is_valid",
            [
                (1, True),
                (20, True),
                (100, True),
                (0, False),
                (101, False),
                (-1, False),
            ],
        )
        def test_limit_validation(self, limit, is_valid):
            """Test limit must be between 1 and 100."""
            data = {"limit": limit}

            if is_valid:
                params = WebhookFilterParams(**data)
                assert params.limit == limit
            else:
                with pytest.raises(ValidationError):
                    WebhookFilterParams(**data)

    class TestModelValidators:
        """Test model-level validators."""

        def test_date_range_validation(self):
            """Test from_date must be before to_date."""
            with pytest.raises(ValidationError) as exc_info:
                WebhookFilterParams(
                    fromDate=datetime(2024, 3, 1),
                    toDate=datetime(2024, 1, 1),
                )

            error_msg = str(exc_info.value)
            assert "fromDate must be before toDate" in error_msg

        def test_valid_date_range(self):
            """Test valid date range."""
            params = WebhookFilterParams(
                fromDate=datetime(2024, 1, 1),
                toDate=datetime(2024, 3, 1),
            )
            assert params.from_date == datetime(2024, 1, 1)

        def test_same_date_range(self):
            """Test same date for from_date and to_date."""
            params = WebhookFilterParams(
                fromDate=datetime(2024, 1, 1),
                toDate=datetime(2024, 1, 1),
            )
            assert params.from_date == params.to_date

        def test_only_from_date(self):
            """Test only from_date provided."""
            params = WebhookFilterParams(
                fromDate=datetime(2024, 1, 1),
            )
            assert params.from_date == datetime(2024, 1, 1)
            assert params.to_date is None

        def test_only_to_date(self):
            """Test only to_date provided."""
            params = WebhookFilterParams(
                toDate=datetime(2024, 3, 1),
            )
            assert params.to_date == datetime(2024, 3, 1)
            assert params.from_date is None

    class TestSerialization:
        """Test serialization methods."""

        def test_model_dump_json(self):
            """Test model_dump_json serialization."""
            params = WebhookFilterParams(
                page=2,
                limit=50,
            )

            json_str = params.model_dump_json()
            parsed = json.loads(json_str)

            assert parsed["page"] == 2
            assert parsed["limit"] == 50

        def test_model_dump_by_alias(self):
            """Test model_dump with by_alias=True."""
            params = WebhookFilterParams(
                webhook_id="wh_abc123",
                event_type="payment.succeeded",
            )
            dumped = params.model_dump(by_alias=True)

            assert "webhookId" in dumped
            assert "eventType" in dumped


# ============================================================================
# WebhookListResponse Tests
# ============================================================================


class TestWebhookListResponse:
    """Test suite for WebhookListResponse schema."""

    def test_valid_response(self, valid_webhook_delivery_attempt, valid_pagination):
        """Test valid list response."""
        pagination = Pagination(**valid_pagination)

        delivery = WebhookDeliveryAttempt(**valid_webhook_delivery_attempt)

        response = WebhookListResponse(
            success=True,
            data=[delivery],
            pagination=pagination,
            stats=WebhookDeliveryStats(
                totalDeliveries=1250,
                successfulDeliveries=1245,
                failedDeliveries=5,
                averageResponseTime=245,
            ),
        )

        assert response.success is True
        assert len(response.data) == 1
        assert response.stats is not None

    def test_stats_optional(self, valid_webhook_delivery_attempt, valid_pagination):
        """Test stats is optional."""
        pagination = Pagination(**valid_pagination)

        delivery = WebhookDeliveryAttempt(**valid_webhook_delivery_attempt)

        response = WebhookListResponse(
            success=True,
            data=[delivery],
            pagination=pagination,
        )

        assert response.stats is None

    def test_success_default_true(
        self, valid_webhook_delivery_attempt, valid_pagination
    ):
        """Test success defaults to True."""
        pagination = Pagination(**valid_pagination)
        delivery = WebhookDeliveryAttempt(**valid_webhook_delivery_attempt)

        response = WebhookListResponse(
            data=[delivery],
            pagination=pagination,
        )

        assert response.success is True

    def test_empty_data_list(self, valid_pagination):
        """Test empty data list."""
        pagination = Pagination(**valid_pagination)

        response = WebhookListResponse(
            success=True,
            data=[],
            pagination=pagination,
        )

        assert len(response.data) == 0

    def test_model_dump_json(self, valid_webhook_delivery_attempt, valid_pagination):
        """Test model_dump_json serialization."""
        pagination = Pagination(**valid_pagination)
        delivery = WebhookDeliveryAttempt(**valid_webhook_delivery_attempt)

        response = WebhookListResponse(
            success=True,
            data=[delivery],
            pagination=pagination,
        )

        json_str = response.model_dump_json()
        parsed = json.loads(json_str)

        assert parsed["success"] is True
        assert "pagination" in parsed
        assert "data" in parsed

    def test_model_dump_by_alias(
        self, valid_webhook_delivery_attempt, valid_pagination
    ):
        """Test model_dump with by_alias=True."""
        pagination = Pagination(**valid_pagination)
        delivery = WebhookDeliveryAttempt(**valid_webhook_delivery_attempt)

        response = WebhookListResponse(
            success=True,
            data=[delivery],
            pagination=pagination,
        )

        dumped = response.model_dump(by_alias=True)

        # stats is optional, so check if it exists first
        if dumped.get("stats") is not None:
            assert "totalDeliveries" in dumped["stats"]
        assert "pagination" in dumped


# ============================================================================
# Pagination Tests
# ============================================================================


class TestPagination:
    """Test suite for Pagination schema."""

    def test_valid_pagination(self, valid_pagination):
        """Test valid pagination."""
        instance = Pagination(**valid_pagination)
        assert instance.page == 1
        assert instance.limit == 20

    @pytest.mark.parametrize(
        "page,is_valid",
        [
            (1, True),
            (10, True),
            (0, False),
            (-1, False),
        ],
    )
    def test_page_validation(self, page, is_valid):
        """Test page must be >= 1."""
        data = {
            "page": page,
            "limit": 20,
            "totalPages": 5,
            "totalItems": 97,
            "hasNext": True,
            "hasPrev": False,
        }

        if is_valid:
            instance = Pagination(**data)
            assert instance.page == page
        else:
            with pytest.raises(ValidationError):
                Pagination(**data)

    @pytest.mark.parametrize(
        "limit,is_valid",
        [
            (1, True),
            (20, True),
            (100, True),
            (0, False),
            (101, False),
        ],
    )
    def test_limit_validation(self, limit, is_valid):
        """Test limit must be between 1 and 100."""
        data = {
            "page": 1,
            "limit": limit,
            "totalPages": 5,
            "totalItems": 97,
            "hasNext": True,
            "hasPrev": False,
        }

        if is_valid:
            instance = Pagination(**data)
            assert instance.limit == limit
        else:
            with pytest.raises(ValidationError):
                Pagination(**data)

    def test_model_dump_json(self, valid_pagination):
        """Test model_dump_json serialization."""
        instance = Pagination(**valid_pagination)
        json_str = instance.model_dump_json()
        parsed = json.loads(json_str)

        assert parsed["page"] == 1
        # Check snake_case by default
        assert "total_pages" in parsed


# ============================================================================
# Edge Cases and Integration Tests
# ============================================================================


class TestEdgeCases:
    """Test edge cases and boundary conditions."""

    def test_stripe_webhook_with_full_data(self, valid_stripe_webhook_data):
        """Test Stripe webhook with complete data."""
        instance = StripeWebhookData(**valid_stripe_webhook_data)
        assert instance.api_version == "2024-01-01"
        assert instance.livemode is False

    def test_paypal_webhook_with_minimal_data(self):
        """Test PayPal webhook with minimal data."""
        instance = PayPalWebhookData(
            id="WH-123",
            event_type="test",
            resource_type="capture",
            resource={},
            summary="Test",
            create_time="2024-01-01T00:00:00Z",
        )
        assert instance.id == "WH-123"

    def test_webhook_delivery_with_max_attempts(self):
        """Test webhook delivery with maximum attempts."""
        instance = WebhookDeliveryAttempt(
            id="wh_del_123",
            webhookId="wh_123",
            eventType="test",
            payload={},
            url="https://example.com",
            deliveredAt=datetime.now(),
            attempts=10,
            success=False,
            errorMessage="Max retries exceeded",
        )

        assert instance.attempts == 10

    def test_webhook_event_with_long_data(self):
        """Test webhook event with large data payload."""
        large_data = {"key" + str(i): "value" * 100 for i in range(100)}

        instance = WebhookEvent(
            id="wh_evt_123",
            type="test",
            createdAt=datetime.now(),
            data=large_data,
        )

        assert len(instance.data) == 100

    def test_unicode_in_webhook_data(self):
        """Test Unicode characters in webhook data."""
        instance = PaymentWebhookPayload(
            provider="stripe",
            event="test",
            data={"id": "123", "message": "Payment received 🚀", "currency": "€"},
        )

        assert "🚀" in instance.data["message"]
        assert "€" in instance.data["currency"]

    def test_none_values_in_optional_fields(self):
        """Test None values in optional fields."""
        instance = PaymentWebhookPayload(
            provider="stripe",
            event="test",
            data={"id": "123"},
            signature_headers=None,
            timestamp=None,
        )

        assert instance.signature_headers is None
        assert instance.timestamp is None

    def test_empty_string_in_data_dict(self):
        """Test empty string values in data dict."""
        instance = PaymentWebhookPayload(
            provider="stripe",
            event="test",
            data={"id": "", "message": ""},
        )

        assert instance.data["id"] == ""
        assert instance.data["message"] == ""

    def test_nested_dict_in_payload(self):
        """Test nested dictionary in payload."""
        instance = PaymentWebhookPayload(
            provider="stripe",
            event="test",
            data={
                "id": "123",
                "metadata": {"key1": "value1", "key2": {"nested": "value"}},
            },
        )

        assert instance.data["metadata"]["key2"]["nested"] == "value"

    def test_special_characters_in_event_type(self):
        """Test special characters in event type."""
        instance = PaymentWebhookPayload(
            provider="stripe",
            event="payment_intent.succeeded",
            data={"id": "123"},
        )

        assert "." in instance.event

    def test_webhook_registration_with_all_optional_fields(self):
        """Test webhook registration with all optional fields."""
        instance = WebhookRegistration(
            id="wh_abc123",
            url="https://example.com/webhook",
            events=["payment.succeeded"],
            secret="a" * 32,
            active=False,
            description="Test webhook",
            retryConfig={"max_attempts": 5},
            createdAt=datetime.now(),
            updatedAt=datetime.now(),
        )

        assert instance.id == "wh_abc123"
        assert instance.active is False
        assert instance.description == "Test webhook"


# ============================================================================
# Serialization Tests
# ============================================================================


class TestSerialization:
    """Test JSON serialization/deserialization."""

    def test_payment_webhook_serialization(self, valid_payment_webhook_payload):
        """Test PaymentWebhookPayload JSON serialization."""
        instance = PaymentWebhookPayload(**valid_payment_webhook_payload)

        json_str = instance.model_dump_json()
        parsed = json.loads(json_str)

        assert parsed["provider"] == "stripe"
        assert "timestamp" in parsed

    def test_webhook_delivery_serialization(self, valid_webhook_delivery_attempt):
        """Test WebhookDeliveryAttempt JSON serialization."""
        instance = WebhookDeliveryAttempt(**valid_webhook_delivery_attempt)

        json_str = instance.model_dump_json()
        parsed = json.loads(json_str)

        assert parsed["id"] == "wh_del_abc123def"
        # Check snake_case by default
        assert "delivered_at" in parsed

    def test_webhook_list_response_serialization(
        self, valid_webhook_delivery_attempt, valid_pagination
    ):
        """Test WebhookListResponse JSON serialization."""
        pagination = Pagination(**valid_pagination)

        delivery = WebhookDeliveryAttempt(**valid_webhook_delivery_attempt)

        response = WebhookListResponse(
            success=True,
            data=[delivery],
            pagination=pagination,
        )

        json_str = response.model_dump_json()
        parsed = json.loads(json_str)

        assert parsed["success"] is True
        assert "pagination" in parsed

    def test_model_dump_by_alias(self, valid_webhook_delivery_attempt):
        """Test model_dump with by_alias=True."""
        instance = WebhookDeliveryAttempt(**valid_webhook_delivery_attempt)
        dumped = instance.model_dump(by_alias=True)

        assert "webhookId" in dumped
        assert "eventType" in dumped
        assert "responseStatus" in dumped
        assert "responseBody" in dumped
        assert "deliveredAt" in dumped

    def test_round_trip_serialization(self, valid_payment_webhook_payload):
        """Test round-trip serialization."""
        instance = PaymentWebhookPayload(**valid_payment_webhook_payload)
        json_str = instance.model_dump_json()
        parsed = json.loads(json_str)
        reconstructed = PaymentWebhookPayload(**parsed)

        assert reconstructed.provider == instance.provider
        assert reconstructed.event == instance.event


# ============================================================================
# Error Message Tests
# ============================================================================


class TestErrorMessages:
    """Test validation error messages are clear."""

    def test_provider_error_message(self):
        """Test provider validation error message."""
        with pytest.raises(ValidationError) as exc_info:
            PaymentWebhookPayload(
                provider="invalid",
                event="test",
                data={},
            )

        error_msg = str(exc_info.value)
        assert "Provider must be one of:" in error_msg

    def test_event_validation_error_message(self):
        """Test event validation error message."""
        with pytest.raises(ValidationError) as exc_info:
            WebhookRegistration(
                url="https://example.com",
                events=["invalid.event"],
            )

        error_msg = str(exc_info.value)
        assert "Event 'invalid.event' is not supported" in error_msg

    def test_date_range_error_message(self):
        """Test date range validation error message."""
        with pytest.raises(ValidationError) as exc_info:
            WebhookFilterParams(
                fromDate=datetime(2024, 3, 1),
                toDate=datetime(2024, 1, 1),
            )

        error_msg = str(exc_info.value)
        assert "fromDate must be before toDate" in error_msg

    def test_stripe_webhook_error_message(self):
        """Test Stripe webhook validation error message."""
        with pytest.raises(ValidationError) as exc_info:
            PaymentWebhookPayload(
                provider="stripe",
                event="test",
                data={"amount": 100},
            )

        error_msg = str(exc_info.value)
        assert "Stripe webhook must contain 'id' field" in error_msg

    def test_url_validation_error_message(self):
        """Test URL validation error message."""
        with pytest.raises(ValidationError) as exc_info:
            WebhookRegistration(
                url="not-a-url",
                events=["payment.succeeded"],
            )

        error_msg = str(exc_info.value)
        assert "url" in error_msg.lower() or "http" in error_msg.lower()

    def test_secret_length_error_message(self):
        """Test secret length validation error message."""
        with pytest.raises(ValidationError) as exc_info:
            WebhookRegistration(
                url="https://example.com",
                events=["payment.succeeded"],
                secret="short",
            )

        error_msg = str(exc_info.value)
        assert "secret" in error_msg.lower() or "32" in error_msg.lower()

    def test_id_pattern_error_message(self):
        """Test ID pattern validation error message."""
        with pytest.raises(ValidationError) as exc_info:
            WebhookDeliveryAttempt(
                id="invalid",
                webhookId="wh_123",
                eventType="test",
                payload={},
                url="https://example.com",
                deliveredAt=datetime.now(),
                attempts=1,
                success=True,
            )

        error_msg = str(exc_info.value)
        assert "id" in error_msg.lower() or "pattern" in error_msg.lower()


# ============================================================================
# Integration Tests
# ============================================================================


class TestIntegration:
    """Integration tests for multiple schemas working together."""

    def test_full_webhook_flow(
        self,
        valid_payment_webhook_payload,
        valid_webhook_registration,
        valid_webhook_delivery_attempt,
        valid_pagination,
    ):
        """Test complete webhook flow."""
        # Create payment payload
        payload = PaymentWebhookPayload(**valid_payment_webhook_payload)

        # Create webhook registration
        registration = WebhookRegistration(**valid_webhook_registration)

        # Create delivery attempt
        delivery = WebhookDeliveryAttempt(**valid_webhook_delivery_attempt)

        # Create pagination
        pagination = Pagination(**valid_pagination)

        # Create list response
        response = WebhookListResponse(
            success=True,
            data=[delivery],
            pagination=pagination,
        )

        assert payload.provider == "stripe"
        assert len(registration.events) == 2
        assert delivery.success is True
        assert response.success is True

    def test_serialization_chain(
        self,
        valid_payment_webhook_payload,
        valid_webhook_registration,
    ):
        """Test serialization chain across multiple schemas."""
        payload = PaymentWebhookPayload(**valid_payment_webhook_payload)
        registration = WebhookRegistration(**valid_webhook_registration)

        # Serialize both
        payload_json = payload.model_dump_json()
        registration_json = registration.model_dump_json()

        # Deserialize both
        payload_parsed = json.loads(payload_json)
        registration_parsed = json.loads(registration_json)

        # Verify
        assert payload_parsed["provider"] == "stripe"
        assert "url" in registration_parsed

    def test_validation_chain(self):
        """Test validation propagates through nested schemas."""
        # Invalid nested data should fail
        with pytest.raises(ValidationError):
            WebhookRegistration(
                url="https://example.com",
                events=["invalid.event"],
            )
