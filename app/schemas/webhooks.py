"""
Webhook Pydantic Schemas for EduLearn API

This module contains schemas for webhook handling:
- Payment provider webhooks (Stripe, PayPal, Apple Pay, Google Pay)
- Event notifications
- Webhook delivery tracking
- Webhook security and signature verification

Usage Examples:
    # Stripe webhook payload
    stripe_webhook = PaymentWebhookPayload(
        provider="stripe",
        event="payment_intent.succeeded",
        data={
            "id": "pi_123456789",
            "amount": 4999,
            "currency": "usd",
            "status": "succeeded",
            "customer": "cus_123456789"
        },
        signature_headers={
            "Stripe-Signature": "t=1710950400,v1=5257a869e7e2f3d9b4e8f7a6b5c4d3e2f1a0b9c8"
        }
    )

    # Webhook delivery attempt
    delivery = WebhookDelivery(
        id="wh_del_abc123",
        webhookId="wh_xyz789",
        eventType="payment.succeeded",
        payload={},
        signature="sha256=abc123...",
        responseStatus=200,
        responseBody="OK",
        deliveredAt=datetime.now(),
        attempts=1
    )
"""

from datetime import datetime
from typing import Any

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    HttpUrl,
    field_validator,
    model_validator,
)

from app.schemas.common import Pagination

# ============================================================================
# Webhook Provider Schemas
# ============================================================================


class StripeWebhookData(BaseModel):
    """Stripe-specific webhook data structure."""

    id: str = Field(..., description="Stripe event ID", min_length=1)
    object: str = Field(..., description="Stripe object type", min_length=1)
    api_version: str | None = Field(
        None, alias="api_version", description="API version"
    )
    created: int = Field(..., description="Unix timestamp of event", ge=0)
    data: dict[str, Any] = Field(..., description="Event data")
    livemode: bool = Field(..., description="Whether in live mode")
    pending_webhooks: int = Field(..., description="Pending webhooks count", ge=0)
    request: dict[str, Any] | None = Field(None, description="Request information")
    type: str = Field(..., description="Event type", min_length=1)

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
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
        },
        populate_by_name=True,
    )


class PayPalWebhookData(BaseModel):
    """PayPal-specific webhook data structure."""

    id: str = Field(..., description="Webhook event ID")
    event_type: str = Field(..., alias="event_type", description="Event type")
    resource_type: str = Field(..., alias="resource_type", description="Resource type")
    resource: dict[str, Any] = Field(..., description="Resource data")
    summary: str = Field(..., description="Event summary")
    create_time: str = Field(..., alias="create_time", description="Creation time")

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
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
        },
        populate_by_name=True,
    )


class ApplePayWebhookData(BaseModel):
    """Apple Pay-specific webhook data structure."""

    notification_type: str = Field(
        ..., alias="notificationType", description="Notification type", min_length=1
    )
    data: dict[str, Any] = Field(..., description="Notification data")
    version: str = Field(..., description="API version", min_length=1)

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "notificationType": "payment.authorized",
                "data": {
                    "transactionIdentifier": "T123456789",
                    "amount": "49.99",
                    "currency": "USD",
                },
                "version": "1.0",
            }
        },
        populate_by_name=True,
    )


class GooglePayWebhookData(BaseModel):
    """Google Pay-specific webhook data structure."""

    type: str = Field(..., description="Event type", min_length=1)
    resource_id: str = Field(
        ..., alias="resourceId", description="Resource identifier", min_length=1
    )
    resource: dict[str, Any] = Field(..., description="Resource data")
    event_time: str = Field(..., alias="eventTime", description="Event timestamp")

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "type": "payment.updated",
                "resourceId": "pay_123456789",
                "resource": {
                    "state": "COMPLETED",
                    "amount": "49.99",
                    "currency": "USD",
                },
                "eventTime": "2024-03-20T15:30:00Z",
            }
        },
        populate_by_name=True,
    )


# ============================================================================
# Generic Webhook Payload Schemas
# ============================================================================


class PaymentWebhookPayload(BaseModel):
    """
    Generic payment webhook payload.

    Handles webhooks from multiple payment providers.
    """

    provider: str = Field(
        ...,
        description="Payment provider",
        examples=["stripe", "paypal", "apple_pay", "google_pay"],
    )
    event: str = Field(
        ...,
        description="Provider-specific event type",
        max_length=100,
        examples=["payment_intent.succeeded", "PAYMENT.CAPTURE.COMPLETED"],
    )
    data: dict[str, Any] = Field(..., description="Provider-specific event payload")
    signature_headers: dict[str, str] | None = Field(
        None,
        alias="signatureHeaders",
        description="Webhook signature headers for verification",
    )
    timestamp: datetime | None = Field(None, description="Event timestamp")

    @field_validator("provider")
    @classmethod
    def validate_provider(cls, v: str) -> str:
        """Validate provider."""
        allowed = ["stripe", "paypal", "apple_pay", "google_pay"]
        if v not in allowed:
            raise ValueError(f"Provider must be one of: {', '.join(allowed)}")
        return v

    @model_validator(mode="after")
    def validate_provider_data(self) -> "PaymentWebhookPayload":
        """Validate data structure based on provider."""
        if self.provider == "stripe":
            # Validate Stripe-specific fields
            if "id" not in self.data:
                raise ValueError("Stripe webhook must contain 'id' field")
        elif self.provider == "paypal" and "event_type" not in self.data:
            # Validate PayPal-specific fields
            raise ValueError("PayPal webhook must contain 'event_type' field")
        elif self.provider == "apple_pay":
            # Validate Apple Pay-specific fields
            if "notificationType" not in self.data:
                raise ValueError(
                    "Apple Pay webhook must contain 'notificationType' field"
                )
        elif self.provider == "google_pay" and "type" not in self.data:
            # Validate Google Pay-specific fields
            raise ValueError("Google Pay webhook must contain 'type' field")

        return self

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "provider": "stripe",
                "event": "payment_intent.succeeded",
                "data": {
                    "id": "pi_123456789",
                    "amount": 4999,
                    "currency": "usd",
                    "status": "succeeded",
                    "customer": "cus_123456789",
                },
                "timestamp": "2024-03-20T15:30:00Z",
            }
        },
        populate_by_name=True,
    )


# ============================================================================
# Webhook Registration Schemas
# ============================================================================


class WebhookRegistration(BaseModel):
    """
    Webhook registration for external services.

    Allows users to register custom webhook endpoints for receiving events.
    """

    id: str | None = Field(
        None,
        description="Webhook registration identifier",
        pattern=r"^wh_[a-zA-Z0-9]+$",
    )
    url: HttpUrl = Field(..., description="Webhook endpoint URL", max_length=500)
    events: list[str] = Field(
        ...,
        description="List of events to subscribe to",
        min_length=1,
        examples=[["payment.succeeded", "payment.refunded", "enrollment.created"]],
    )
    secret: str | None = Field(
        None, description="Webhook secret for signature generation", min_length=32
    )
    active: bool = Field(True, description="Whether webhook is active")
    description: str | None = Field(
        None, description="Webhook description", max_length=200
    )
    retry_config: dict[str, Any] | None = Field(
        None,
        alias="retryConfig",
        description="Retry configuration",
        example={"max_attempts": 3, "backoff_seconds": 60},
    )
    created_at: datetime | None = Field(
        None, alias="createdAt", description="Creation timestamp"
    )
    updated_at: datetime | None = Field(
        None, alias="updatedAt", description="Last update timestamp"
    )

    @field_validator("events")
    @classmethod
    def validate_events(cls, v: list[str]) -> list[str]:
        """Validate event types."""
        allowed_events = [
            "payment.succeeded",
            "payment.failed",
            "payment.refunded",
            "enrollment.created",
            "enrollment.completed",
            "course.published",
            "resource.approved",
            "achievement.unlocked",
        ]

        for event in v:
            if event not in allowed_events:
                raise ValueError(
                    f"Event '{event}' is not supported. Supported events: {', '.join(allowed_events)}"
                )

        return v

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "url": "https://example.com/webhooks/payment",
                "events": ["payment.succeeded", "payment.refunded"],
                "description": "Payment webhook endpoint",
                "retryConfig": {"max_attempts": 3, "backoff_seconds": 60},
            }
        },
        populate_by_name=True,
    )


class WebhookRegistrationResponse(BaseModel):
    """Response after webhook registration."""

    success: bool = Field(True, description="Indicates registration success")
    data: WebhookRegistration = Field(..., description="Registered webhook details")
    secret: str | None = Field(
        None, description="Webhook secret for signature generation (only returned once)"
    )

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "success": True,
                "data": {
                    "id": "wh_abc123def",
                    "url": "https://example.com/webhooks/payment",
                    "events": ["payment.succeeded", "payment.refunded"],
                    "active": True,
                    "createdAt": "2024-03-20T15:30:00Z",
                },
                "secret": "whsec_abc123def456xyz789",
            }
        },
        populate_by_name=True,
    )


# ============================================================================
# Webhook Delivery Schemas
# ============================================================================


class WebhookDeliveryAttempt(BaseModel):
    """Record of a webhook delivery attempt."""

    id: str = Field(
        ..., description="Delivery attempt identifier", pattern=r"^wh_del_[a-zA-Z0-9]+$"
    )
    webhook_id: str = Field(
        ...,
        alias="webhookId",
        description="Webhook identifier",
        pattern=r"^wh_[a-zA-Z0-9]+$",
    )
    event_type: str = Field(
        ..., alias="eventType", description="Event type that triggered the webhook"
    )
    payload: dict[str, Any] = Field(..., description="Webhook payload sent")
    signature: str | None = Field(None, description="Signature sent with payload")
    url: HttpUrl = Field(..., description="Webhook endpoint URL")
    response_status: int | None = Field(
        None,
        alias="responseStatus",
        description="HTTP status code received",
        ge=100,
        le=599,
    )
    response_body: str | None = Field(
        None,
        alias="responseBody",
        description="Response body received",
        max_length=10000,
    )
    delivered_at: datetime = Field(
        ..., alias="deliveredAt", description="Delivery attempt timestamp"
    )
    attempts: int = Field(1, description="Number of attempts for this delivery", ge=1)
    success: bool = Field(..., description="Whether delivery was successful")
    error_message: str | None = Field(
        None, alias="errorMessage", description="Error message if delivery failed"
    )

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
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
                "deliveredAt": "2024-03-20T15:30:01Z",
                "attempts": 1,
                "success": True,
            }
        },
        populate_by_name=True,
    )


class WebhookDeliveryStats(BaseModel):
    """Statistics for webhook deliveries."""

    total_deliveries: int = Field(
        ..., alias="totalDeliveries", description="Total number of deliveries", ge=0
    )
    successful_deliveries: int = Field(
        ...,
        alias="successfulDeliveries",
        description="Number of successful deliveries",
        ge=0,
    )
    failed_deliveries: int = Field(
        ..., alias="failedDeliveries", description="Number of failed deliveries", ge=0
    )
    average_response_time: float = Field(
        ...,
        alias="averageResponseTime",
        description="Average response time in milliseconds",
        ge=0,
    )
    last_delivery_at: datetime | None = Field(
        None, alias="lastDeliveryAt", description="Timestamp of last delivery"
    )

    @property
    def success_rate(self) -> float:
        """Compute success rate."""
        if self.total_deliveries == 0:
            return 0.0
        return self.successful_deliveries / self.total_deliveries

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "totalDeliveries": 1250,
                "successfulDeliveries": 1245,
                "failedDeliveries": 5,
                "averageResponseTime": 245,
                "lastDeliveryAt": "2024-03-20T15:30:01Z",
            }
        },
        populate_by_name=True,
    )


# ============================================================================
# Webhook Event Schemas
# ============================================================================


class WebhookEvent(BaseModel):
    """
    Webhook event that can be sent to registered endpoints.

    Standardized event format for all webhook deliveries.
    """

    id: str = Field(
        ..., description="Event identifier", pattern=r"^wh_evt_[a-zA-Z0-9]+$"
    )
    type: str = Field(
        ...,
        description="Event type",
        examples=["payment.succeeded", "enrollment.completed"],
    )
    created_at: datetime = Field(
        ..., alias="createdAt", description="Event creation timestamp"
    )
    data: dict[str, Any] = Field(..., description="Event data")
    webhook_id: str | None = Field(
        None, alias="webhookId", description="Webhook identifier this event was sent to"
    )
    delivery_id: str | None = Field(
        None, alias="deliveryId", description="Delivery attempt identifier"
    )
    signature: str | None = Field(None, description="Event signature")
    version: str = Field("1.0", description="Event schema version")

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "id": "wh_evt_abc123def",
                "type": "payment.succeeded",
                "createdAt": "2024-03-20T15:30:00Z",
                "data": {
                    "purchaseId": "pur_123456",
                    "userId": "usr_12345abcde",
                    "amount": 49.99,
                    "currency": "USD",
                },
                "version": "1.0",
            }
        },
        populate_by_name=True,
    )


# ============================================================================
# Webhook Security Schemas
# ============================================================================


class WebhookSignatureVerification(BaseModel):
    """Webhook signature verification result."""

    verified: bool = Field(..., description="Whether signature was verified")
    provider: str = Field(..., description="Provider that was verified")
    timestamp: datetime | None = Field(None, description="Verification timestamp")
    error: str | None = Field(None, description="Error message if verification failed")

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "verified": True,
                "provider": "stripe",
                "timestamp": "2024-03-20T15:30:01Z",
            }
        },
        populate_by_name=True,
    )


# ============================================================================
# Webhook Filter Parameters
# ============================================================================


class WebhookFilterParams(BaseModel):
    """Query parameters for filtering webhook deliveries."""

    page: int = Field(1, ge=1, description="Page number")
    limit: int = Field(20, ge=1, le=100, description="Items per page")
    webhook_id: str | None = Field(
        None,
        alias="webhookId",
        description="Filter by webhook",
        pattern=r"^wh_[a-zA-Z0-9]+$",
    )
    event_type: str | None = Field(
        None, alias="eventType", description="Filter by event type"
    )
    success: bool | None = Field(None, description="Filter by success status")
    from_date: datetime | None = Field(
        None, alias="fromDate", description="Start date filter"
    )
    to_date: datetime | None = Field(
        None, alias="toDate", description="End date filter"
    )

    @model_validator(mode="after")
    def validate_date_range(self) -> "WebhookFilterParams":
        """Validate date range."""
        if self.from_date and self.to_date and self.from_date > self.to_date:
            raise ValueError("fromDate must be before toDate")
        return self

    model_config = ConfigDict(populate_by_name=True)


# ============================================================================
# Webhook List Response
# ============================================================================


class WebhookListResponse(BaseModel):
    """Paginated list of webhook deliveries."""

    success: bool = Field(True, description="Indicates operation success")
    data: list[WebhookDeliveryAttempt] = Field(..., description="List of deliveries")
    pagination: "Pagination" = Field(..., description="Pagination metadata")
    stats: WebhookDeliveryStats | None = Field(None, description="Delivery statistics")

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "success": True,
                "data": [],
                "pagination": {
                    "page": 1,
                    "limit": 20,
                    "totalPages": 5,
                    "totalItems": 97,
                    "hasNext": True,
                    "hasPrev": False,
                },
                "stats": {
                    "totalDeliveries": 1250,
                    "successfulDeliveries": 1245,
                    "failedDeliveries": 5,
                    "averageResponseTime": 245,
                },
            }
        },
        populate_by_name=True,
    )


WebhookListResponse.model_rebuild()
