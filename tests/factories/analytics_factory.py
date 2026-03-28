"""
Analytics factory for generating analytics events data.

Matches analytics events for tracking user behavior and platform metrics.
"""

import uuid
from datetime import UTC, datetime, timedelta

import factory
from bson import ObjectId
from factory import Faker

from tests.factories.base import BaseFactory, object_id_generator


class AnalyticsEventFactory(BaseFactory):
    """
    Factory for creating analytics event documents.

    Tracks user behavior, feature usage, and platform metrics.
    Example:
        event = AnalyticsEventFactory.build()
        page_view = AnalyticsEventFactory.page_view()
        feature_usage = AnalyticsEventFactory.feature_usage()
    """

    class Meta:
        model = dict

    # Core fields
    _id = factory.LazyFunction(object_id_generator)
    eventId = factory.LazyFunction(lambda: f"evt_{uuid.uuid4().hex}")

    # User and session
    userId = factory.LazyFunction(object_id_generator)
    sessionId = factory.LazyFunction(lambda: str(uuid.uuid4()))
    anonymousId = (
        factory.LazyFunction(lambda: str(uuid.uuid4())) if Faker("boolean") else None
    )

    # Event details
    eventType = Faker(
        "random_element",
        elements=[
            "page_view",
            "feature_usage",
            "click",
            "scroll",
            "time_on_page",
            "search",
            "filter",
            "sort",
            "download",
            "share",
            "print",
            "login",
            "logout",
            "signup",
            "enrollment_start",
            "enrollment_complete",
            "payment_start",
            "payment_complete",
            "payment_failed",
        ],
    )
    eventName = Faker("sentence", nb_words=3)

    # Timestamp
    timestamp = Faker("date_time_this_month")

    # Properties
    properties = factory.SubFactory(
        "tests.factories.base.BaseFactory",
        **{
            "page": Faker("uri_path"),
            "referrer": Faker("uri") if Faker("boolean") else None,
            "userAgent": Faker("user_agent"),
            "screenResolution": Faker(
                "random_element", elements=["1920x1080", "1366x768", "375x812"]
            ),
            "language": Faker("language_code"),
            "timezone": Faker("timezone"),
        },
    )

    # Context
    context = factory.SubFactory(
        "tests.factories.base.BaseFactory",
        **{
            "ip": Faker("ipv4"),
            "location": {
                "country": Faker("country_code").evaluate(None, None, {"locale": None}),
                "city": Faker("city").evaluate(None, None, {"locale": None}),
                "latitude": Faker("latitude").evaluate(None, None, {"locale": None}),
                "longitude": Faker("longitude").evaluate(None, None, {"locale": None}),
            },
            "device": Faker("random_element", elements=["desktop", "mobile", "tablet"]),
            "os": Faker(
                "random_element", elements=["Windows", "macOS", "iOS", "Android"]
            ),
            "browser": Faker(
                "random_element", elements=["Chrome", "Firefox", "Safari", "Edge"]
            ),
        },
    )

    # Custom dimensions
    dimensions = factory.SubFactory(
        "tests.factories.base.BaseFactory",
        **{
            "dimension1": Faker("word"),
            "dimension2": Faker("random_int"),
            "dimension3": Faker("boolean"),
        },
    )

    @classmethod
    def for_user(cls, user_id: ObjectId, **kwargs):
        """Create events for a specific user."""
        kwargs["userId"] = user_id
        return cls(**kwargs)

    @classmethod
    def for_session(cls, session_id: str, **kwargs):
        """Create events for a specific session."""
        kwargs["sessionId"] = session_id
        return cls(**kwargs)

    @classmethod
    def page_view(cls, page: str | None = None, **kwargs):
        """Create a page view event."""
        kwargs["eventType"] = "page_view"
        if page:
            if "properties" not in kwargs:
                kwargs["properties"] = {}
            kwargs["properties"]["page"] = page
        return cls(**kwargs)

    @classmethod
    def feature_usage(cls, feature: str | None = None, **kwargs):
        """Create a feature usage event."""
        kwargs["eventType"] = "feature_usage"
        if feature:
            if "properties" not in kwargs:
                kwargs["properties"] = {}
            kwargs["properties"]["feature"] = feature
        return cls(**kwargs)

    @classmethod
    def click(cls, element: str | None = None, **kwargs):
        """Create a click event."""
        kwargs["eventType"] = "click"
        if element:
            if "properties" not in kwargs:
                kwargs["properties"] = {}
            kwargs["properties"]["element"] = element
        return cls(**kwargs)

    @classmethod
    def search(
        cls, query: str | None = None, results_count: int | None = None, **kwargs
    ):
        """Create a search event."""
        kwargs["eventType"] = "search"
        if "properties" not in kwargs:
            kwargs["properties"] = {}
        kwargs["properties"]["query"] = query or Faker("sentence", nb_words=2)
        kwargs["properties"]["resultsCount"] = results_count or Faker(
            "random_int", min=0, max=100
        )
        return cls(**kwargs)

    @classmethod
    def enrollment_start(cls, course_id: ObjectId | None = None, **kwargs):
        """Create an enrollment start event."""
        kwargs["eventType"] = "enrollment_start"
        if "properties" not in kwargs:
            kwargs["properties"] = {}
        kwargs["properties"]["courseId"] = course_id or object_id_generator()
        return cls(**kwargs)

    @classmethod
    def enrollment_complete(
        cls,
        course_id: ObjectId | None = None,
        enrollment_id: ObjectId | None = None,
        **kwargs,
    ):
        """Create an enrollment complete event."""
        kwargs["eventType"] = "enrollment_complete"
        if "properties" not in kwargs:
            kwargs["properties"] = {}
        kwargs["properties"]["courseId"] = course_id or object_id_generator()
        kwargs["properties"]["enrollmentId"] = enrollment_id or object_id_generator()
        return cls(**kwargs)

    @classmethod
    def payment_start(cls, amount: float | None = None, **kwargs):
        """Create a payment start event."""
        kwargs["eventType"] = "payment_start"
        if "properties" not in kwargs:
            kwargs["properties"] = {}
        kwargs["properties"]["amount"] = amount or float(
            Faker("pydecimal", left_digits=2, right_digits=2, positive=True)
        )
        kwargs["properties"]["currency"] = "USD"
        return cls(**kwargs)

    @classmethod
    def payment_complete(
        cls, amount: float | None = None, transaction_id: str | None = None, **kwargs
    ):
        """Create a payment complete event."""
        kwargs["eventType"] = "payment_complete"
        if "properties" not in kwargs:
            kwargs["properties"] = {}
        kwargs["properties"]["amount"] = amount or float(
            Faker("pydecimal", left_digits=2, right_digits=2, positive=True)
        )
        kwargs["properties"]["currency"] = "USD"
        kwargs["properties"]["transactionId"] = (
            transaction_id or f"txn_{uuid.uuid4().hex[:16]}"
        )
        return cls(**kwargs)

    @classmethod
    def payment_failed(cls, reason: str | None = None, **kwargs):
        """Create a payment failed event."""
        kwargs["eventType"] = "payment_failed"
        if "properties" not in kwargs:
            kwargs["properties"] = {}
        kwargs["properties"]["reason"] = reason or Faker(
            "random_element",
            elements=["insufficient_funds", "card_declined", "network_error"],
        )
        return cls(**kwargs)

    @classmethod
    def login(cls, method: str | None = None, **kwargs):
        """Create a login event."""
        kwargs["eventType"] = "login"
        if "properties" not in kwargs:
            kwargs["properties"] = {}
        kwargs["properties"]["method"] = method or Faker(
            "random_element", elements=["password", "google", "apple"]
        )
        return cls(**kwargs)

    @classmethod
    def signup(cls, method: str | None = None, **kwargs):
        """Create a signup event."""
        kwargs["eventType"] = "signup"
        if "properties" not in kwargs:
            kwargs["properties"] = {}
        kwargs["properties"]["method"] = method or Faker(
            "random_element", elements=["email", "google", "apple"]
        )
        return cls(**kwargs)

    @classmethod
    def download(
        cls,
        resource_id: ObjectId | None = None,
        resource_type: str | None = None,
        **kwargs,
    ):
        """Create a download event."""
        kwargs["eventType"] = "download"
        if "properties" not in kwargs:
            kwargs["properties"] = {}
        kwargs["properties"]["resourceId"] = resource_id or object_id_generator()
        kwargs["properties"]["resourceType"] = resource_type or Faker(
            "random_element", elements=["video", "pdf", "audio"]
        )
        return cls(**kwargs)

    @classmethod
    def share(cls, platform: str | None = None, **kwargs):
        """Create a share event."""
        kwargs["eventType"] = "share"
        if "properties" not in kwargs:
            kwargs["properties"] = {}
        kwargs["properties"]["platform"] = platform or Faker(
            "random_element", elements=["facebook", "twitter", "linkedin", "email"]
        )
        return cls(**kwargs)

    @classmethod
    def recent(cls, minutes: int = 5, **kwargs):
        """Create a recent event."""
        kwargs["timestamp"] = Faker(
            "date_time_between",
            start_date=datetime.now(UTC) - timedelta(minutes=minutes),
            end_date="now",
        )
        return cls(**kwargs)

    @classmethod
    def batch_session(
        cls,
        user_id: ObjectId,
        session_id: str | None = None,
        num_events: int = 20,
        **kwargs,
    ):
        """Create a batch of events for a complete user session."""
        if session_id is None:
            session_id = str(uuid.uuid4())

        events = []
        now = datetime.now(UTC)

        # Session start (login)
        events.append(
            cls.login(
                userId=user_id,
                sessionId=session_id,
                timestamp=now - timedelta(minutes=30),
            ).build()
        )

        # Page views and interactions
        for i in range(num_events - 2):
            minutes_ago = 30 - (i * 30 / num_events)
            event_type = Faker(
                "random_element", elements=["page_view", "click", "feature_usage"]
            )

            if event_type == "page_view":
                event = cls.page_view(
                    userId=user_id,
                    sessionId=session_id,
                    timestamp=now - timedelta(minutes=minutes_ago),
                )
            elif event_type == "click":
                event = cls.click(
                    userId=user_id,
                    sessionId=session_id,
                    timestamp=now - timedelta(minutes=minutes_ago),
                )
            else:
                event = cls.feature_usage(
                    userId=user_id,
                    sessionId=session_id,
                    timestamp=now - timedelta(minutes=minutes_ago),
                )

            events.append(event.build())

        # Session end (logout)
        events.append(
            cls(
                eventType="logout", userId=user_id, sessionId=session_id, timestamp=now
            ).build()
        )

        return events


class PageViewEventFactory(AnalyticsEventFactory):
    """Factory for page view events."""

    eventType = "page_view"
    properties__page = Faker("uri_path")


class ClickEventFactory(AnalyticsEventFactory):
    """Factory for click events."""

    eventType = "click"
    properties__element = Faker(
        "random_element", elements=["button", "link", "image", "menu"]
    )


class FeatureUsageEventFactory(AnalyticsEventFactory):
    """Factory for feature usage events."""

    eventType = "feature_usage"
    properties__feature = Faker(
        "random_element", elements=["search", "filter", "download", "share"]
    )


class SearchEventFactory(AnalyticsEventFactory):
    """Factory for search events."""

    eventType = "search"
    properties__query = Faker("sentence", nb_words=2)
    properties__resultsCount = Faker("random_int", min=0, max=100)


class PaymentEventFactory(AnalyticsEventFactory):
    """Factory for payment events."""

    @classmethod
    def start(cls, **kwargs):
        """Create a payment start event."""
        return cls.payment_start(**kwargs)

    @classmethod
    def complete(cls, **kwargs):
        """Create a payment complete event."""
        return cls.payment_complete(**kwargs)

    @classmethod
    def failed(cls, **kwargs):
        """Create a payment failed event."""
        return cls.payment_failed(**kwargs)


__all__ = [
    "AnalyticsEventFactory",
    "ClickEventFactory",
    "FeatureUsageEventFactory",
    "PageViewEventFactory",
    "PaymentEventFactory",
    "SearchEventFactory",
]
