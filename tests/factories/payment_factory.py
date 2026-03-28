"""
Payment factory for generating payment transaction data.

Matches payment transactions with various payment methods,
statuses, and integration with enrollments.
"""

import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import factory
from bson import ObjectId
from factory import Faker

from tests.factories.base import BaseFactory, object_id_generator


class PaymentFactory(BaseFactory):
    """
    Factory for creating payment transaction records.

    Example:
        payment = PaymentFactory.build()
        completed = PaymentFactory.completed()
        refunded = PaymentFactory.refunded()
    """

    class Meta:
        model = dict

    # Core fields
    _id = factory.LazyFunction(object_id_generator)
    userId = factory.LazyFunction(object_id_generator)
    enrollmentId = factory.LazyFunction(object_id_generator)
    courseId = factory.LazyFunction(object_id_generator)

    # Payment details
    transactionId = factory.LazyFunction(lambda: f"txn_{uuid.uuid4().hex[:16]}")
    paymentMethod = Faker(
        "random_element",
        elements=[
            "credit_card",
            "debit_card",
            "paypal",
            "apple_pay",
            "google_pay",
            "bank_transfer",
            "gift_card",
        ],
    )

    # Amount
    amount = Faker("pydecimal", left_digits=2, right_digits=2, positive=True).evaluate(
        None, None, {"locale": None}
    )
    currency = Faker("random_element", elements=["USD", "EUR", "GBP", "JPY", "CAD"])

    # Status
    status = Faker(
        "random_element",
        elements=[
            "pending",
            "processing",
            "completed",
            "failed",
            "refunded",
            "disputed",
        ],
    )

    # Payment provider data
    provider = Faker(
        "random_element", elements=["stripe", "paypal", "braintree", "square"]
    )
    providerData = factory.SubFactory(
        "tests.factories.base.BaseFactory",
        paymentIntentId=factory.LazyFunction(lambda: f"pi_{uuid.uuid4().hex[:16]}"),
        customerId=factory.LazyFunction(lambda: f"cus_{uuid.uuid4().hex[:10]}"),
    )

    # Timestamps
    createdAt = Faker("date_time_this_month")
    updatedAt = Faker("date_time_this_month")
    completedAt = None
    refundedAt = None

    # Metadata
    metadata = factory.SubFactory(
        "tests.factories.base.BaseFactory",
        ipAddress=Faker("ipv4"),
        userAgent=Faker("user_agent"),
        riskScore=(
            Faker("pyfloat", min_value=0, max_value=100, right_digits=1)
            if Faker("boolean")
            else None
        ),
    )

    @classmethod
    def for_user(cls, user_id: ObjectId, **kwargs):
        """Create payments for a specific user."""
        kwargs["userId"] = user_id
        return cls(**kwargs)

    @classmethod
    def for_enrollment(cls, enrollment_id: ObjectId, **kwargs):
        """Create a payment for a specific enrollment."""
        kwargs["enrollmentId"] = enrollment_id
        return cls(**kwargs)

    @classmethod
    def for_course(cls, course_id: ObjectId, **kwargs):
        """Create a payment for a specific course."""
        kwargs["courseId"] = course_id
        return cls(**kwargs)

    @classmethod
    def pending(cls, **kwargs):
        """Create a pending payment."""
        kwargs["status"] = "pending"
        kwargs["completedAt"] = None
        return cls(**kwargs)

    @classmethod
    def processing(cls, **kwargs):
        """Create a payment being processed."""
        kwargs["status"] = "processing"
        kwargs["completedAt"] = None
        return cls(**kwargs)

    @classmethod
    def completed(cls, **kwargs):
        """Create a completed payment."""
        kwargs["status"] = "completed"
        kwargs["completedAt"] = Faker("date_time_this_week")
        return cls(**kwargs)

    @classmethod
    def failed(cls, reason: str | None = None, **kwargs):
        """Create a failed payment."""
        kwargs["status"] = "failed"
        kwargs["metadata"] = {
            "failureReason": reason
            or Faker(
                "random_element",
                elements=[
                    "insufficient_funds",
                    "card_declined",
                    "expired_card",
                    "incorrect_cvv",
                    "network_error",
                    "fraud_suspected",
                ],
            )
        }
        return cls(**kwargs)

    @classmethod
    def refunded(cls, full: bool = True, **kwargs):
        """Create a refunded payment."""
        payment = cls.completed(**kwargs)
        payment.status = "refunded"
        payment.refundedAt = Faker("date_time_this_week")

        if "refundData" not in payment.metadata:
            payment.metadata["refundData"] = {}

        payment.metadata["refundData"].update(
            {
                "refundId": f"ref_{uuid.uuid4().hex[:16]}",
                "refundAmount": payment.amount if full else payment.amount / 2,
                "refundReason": Faker(
                    "random_element",
                    elements=[
                        "customer_request",
                        "duplicate",
                        "fraudulent",
                        "service_issue",
                    ],
                ),
            }
        )
        return payment

    @classmethod
    def disputed(cls, **kwargs):
        """Create a disputed payment."""
        payment = cls.completed(**kwargs)
        payment.status = "disputed"
        payment.metadata["disputeData"] = {
            "disputeId": f"dp_{uuid.uuid4().hex[:16]}",
            "disputeReason": Faker(
                "random_element",
                elements=[
                    "fraudulent",
                    "product_not_received",
                    "unrecognized",
                    "other",
                ],
            ),
            "disputeAmount": payment.amount,
            "disputeFiledAt": Faker("date_time_this_week"),
        }
        return payment

    @classmethod
    def credit_card(cls, **kwargs):
        """Create a credit card payment."""
        kwargs["paymentMethod"] = "credit_card"
        kwargs["provider"] = "stripe"
        kwargs["providerData"] = {
            "paymentIntentId": f"pi_{uuid.uuid4().hex[:16]}",
            "paymentMethodId": f"pm_{uuid.uuid4().hex[:16]}",
            "cardBrand": Faker(
                "random_element", elements=["visa", "mastercard", "amex", "discover"]
            ),
            "cardLast4": Faker("credit_card_number", card_type="visa")[-4:],
            "cardExpMonth": Faker("random_int", min=1, max=12),
            "cardExpYear": Faker("random_int", min=2025, max=2030),
        }
        return cls(**kwargs)

    @classmethod
    def paypal(cls, **kwargs):
        """Create a PayPal payment."""
        kwargs["paymentMethod"] = "paypal"
        kwargs["provider"] = "paypal"
        kwargs["providerData"] = {
            "paypalOrderId": f"order_{uuid.uuid4().hex[:16]}",
            "paypalPayerId": f"payer_{uuid.uuid4().hex[:8]}",
            "paypalEmail": Faker("email"),
        }
        return cls(**kwargs)

    @classmethod
    def large_payment(cls, **kwargs):
        """Create a large payment (over $1000)."""
        kwargs["amount"] = Decimal(
            str(
                Faker(
                    "pydecimal",
                    left_digits=4,
                    right_digits=2,
                    min_value=1000,
                    max_value=10000,
                )
            )
        )
        return cls(**kwargs)

    @classmethod
    def micropayment(cls, **kwargs):
        """Create a micropayment (under $5)."""
        kwargs["amount"] = Decimal(
            str(
                Faker(
                    "pydecimal",
                    left_digits=1,
                    right_digits=2,
                    min_value=0.5,
                    max_value=4.99,
                )
            )
        )
        return cls(**kwargs)

    @classmethod
    def international(cls, **kwargs):
        """Create an international payment."""
        kwargs["currency"] = Faker("random_element", elements=["EUR", "GBP", "JPY"])
        if "metadata" not in kwargs:
            kwargs["metadata"] = {}
        kwargs["metadata"]["country"] = Faker("country_code")
        return cls(**kwargs)

    @classmethod
    def with_receipt(cls, **kwargs):
        """Create a payment with receipt data."""
        payment = cls.completed(**kwargs)
        payment.metadata["receipt"] = {
            "receiptUrl": Faker("url"),
            "receiptNumber": f"RCPT-{uuid.uuid4().hex[:8].upper()}",
            "receiptSent": True,
            "receiptSentAt": Faker("date_time_this_week"),
        }
        return payment


class CreditCardPaymentFactory(PaymentFactory):
    """Factory for credit card payments."""

    paymentMethod = "credit_card"
    provider = "stripe"

    @factory.post_generation
    def providerData(self, create, extracted, **kwargs):
        """Generate credit card specific data."""
        self.providerData = {
            "paymentIntentId": f"pi_{uuid.uuid4().hex[:16]}",
            "paymentMethodId": f"pm_{uuid.uuid4().hex[:16]}",
            "cardBrand": Faker(
                "random_element", elements=["visa", "mastercard", "amex", "discover"]
            ),
            "cardLast4": Faker("credit_card_number", card_type="visa")[-4:],
            "cardExpMonth": Faker("random_int", min=1, max=12),
            "cardExpYear": Faker("random_int", min=2025, max=2030),
        }


class PayPalPaymentFactory(PaymentFactory):
    """Factory for PayPal payments."""

    paymentMethod = "paypal"
    provider = "paypal"

    @factory.post_generation
    def providerData(self, create, extracted, **kwargs):
        """Generate PayPal specific data."""
        self.providerData = {
            "paypalOrderId": f"order_{uuid.uuid4().hex[:16]}",
            "paypalPayerId": f"payer_{uuid.uuid4().hex[:8]}",
            "paypalEmail": Faker("email"),
        }


class SuccessfulPaymentFactory(PaymentFactory):
    """Factory for successful payments."""

    status = "completed"
    completedAt = factory.LazyFunction(lambda: datetime.now(UTC))


class FailedPaymentFactory(PaymentFactory):
    """Factory for failed payments."""

    status = "failed"

    @factory.post_generation
    def metadata(self, create, extracted, **kwargs):
        """Add failure reason."""
        self.metadata = {
            "failureReason": Faker(
                "random_element",
                elements=[
                    "insufficient_funds",
                    "card_declined",
                    "expired_card",
                    "incorrect_cvv",
                    "network_error",
                    "fraud_suspected",
                ],
            )
        }


class SubscriptionPaymentFactory(PaymentFactory):
    """Factory for subscription payments."""

    @factory.post_generation
    def metadata(self, create, extracted, **kwargs):
        """Add subscription data."""
        self.metadata = {
            "subscriptionId": f"sub_{uuid.uuid4().hex[:16]}",
            "billingPeriod": Faker("random_element", elements=["monthly", "annual"]),
            "nextBillingDate": datetime.now(UTC) + timedelta(days=30),
        }


__all__ = [
    "CreditCardPaymentFactory",
    "FailedPaymentFactory",
    "PayPalPaymentFactory",
    "PaymentFactory",
    "SubscriptionPaymentFactory",
    "SuccessfulPaymentFactory",
]
