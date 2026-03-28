"""
AI Interactions factory for generating AI assistant conversation data.

Matches the ai_interactions_ts time-series collection schema with
token usage, response times, and feedback tracking.
"""

import uuid
from datetime import UTC, datetime, timedelta

import factory
from bson import ObjectId
from factory import Faker

from tests.factories.base import BaseFactory, object_id_generator


class AIInteractionFactory(BaseFactory):
    """
    Factory for creating AI interaction documents.

    Tracks all AI assistant interactions for analytics and improvement.
    Example:
        interaction = AIInteractionFactory.build()
        session = AIInteractionFactory.conversation_session(turns=5)
    """

    class Meta:
        model = dict

    # Time-series field
    timestamp = Faker("date_time_this_month")

    # Metadata (metaField in time-series)
    metadata = factory.SubFactory(
        "tests.factories.base.BaseFactory",
        userId=factory.LazyFunction(object_id_generator),
        sessionId=factory.LazyFunction(lambda: str(uuid.uuid4())),
        model=Faker(
            "random_element",
            elements=["gpt-4", "gpt-3.5-turbo", "claude-2", "llama-2", "custom"],
        ),
    )

    # Interaction content
    query = Faker("paragraph", nb_sentences=3)
    response = Faker("paragraph", nb_sentences=5)

    # Usage metrics
    tokens = Faker("random_int", min=50, max=2000)
    responseTimeMs = Faker("random_int", min=100, max=5000)

    # Additional data
    data = factory.SubFactory(
        "tests.factories.base.BaseFactory",
        temperature=Faker("pyfloat", min_value=0, max_value=2, right_digits=1),
        top_p=Faker("pyfloat", min_value=0, max_value=1, right_digits=2),
        finish_reason=Faker(
            "random_element", elements=["stop", "length", "content_filter"]
        ),
    )

    # Feedback (optional)
    feedback = None

    @factory.post_generation
    def feedbackGen(self, create, extracted, **kwargs):
        """Add feedback to the interaction."""
        if extracted is not None:
            self["feedback"] = extracted
        elif kwargs.get("with_feedback", False):
            self["feedback"] = {
                "rating": Faker("random_int", min=1, max=5),
                "text": Faker("paragraph") if Faker("boolean") else None,
                "timestamp": Faker("date_time_this_month"),
            }
        return self["feedback"]

    @classmethod
    def for_user(cls, user_id: ObjectId, **kwargs):
        """Create interactions for a specific user."""
        if "metadata" not in kwargs:
            kwargs["metadata"] = {}
        kwargs["metadata"]["userId"] = user_id
        return cls(**kwargs)

    @classmethod
    def with_model(cls, model: str, **kwargs):
        """Create interactions with a specific AI model."""
        if "metadata" not in kwargs:
            kwargs["metadata"] = {}
        kwargs["metadata"]["model"] = model
        return cls(**kwargs)

    @classmethod
    def with_feedback(cls, rating: int = 5, **kwargs):
        """Create an interaction with feedback."""
        kwargs["with_feedback"] = True
        kwargs["feedback"] = {
            "rating": rating,
            "text": Faker("paragraph") if rating < 4 else None,
            "timestamp": datetime.now(UTC),
        }
        return cls(**kwargs)

    @classmethod
    def high_tokens(cls, **kwargs):
        """Create an interaction with high token usage."""
        kwargs["tokens"] = Faker("random_int", min=1500, max=4000)
        return cls(**kwargs)

    @classmethod
    def slow_response(cls, **kwargs):
        """Create an interaction with slow response time."""
        kwargs["responseTimeMs"] = Faker("random_int", min=3000, max=10000)
        return cls(**kwargs)

    @classmethod
    def conversation_session(
        cls,
        session_id: str | None = None,
        turns: int = 5,
        user_id: ObjectId | None = None,
        **kwargs,
    ):
        """
        Create a complete conversation session with multiple turns.

        Returns a list of interactions in chronological order.
        """
        if session_id is None:
            session_id = str(uuid.uuid4())

        if user_id is None:
            user_id = object_id_generator()

        interactions = []
        now = datetime.now(UTC)

        for i in range(turns):
            # Alternate between user and AI (but we store both in same doc)
            is_user_turn = i % 2 == 0

            interaction = cls.build(
                timestamp=now - timedelta(minutes=(turns - i) * 2),
                metadata={
                    "userId": user_id,
                    "sessionId": session_id,
                    "model": "gpt-4" if not is_user_turn else None,
                },
                query=Faker("question") if is_user_turn else "",
                response="" if is_user_turn else Faker("paragraph", nb_sentences=5),
                tokens=Faker("random_int", min=50, max=500) if not is_user_turn else 0,
                responseTimeMs=(
                    Faker("random_int", min=200, max=2000) if not is_user_turn else 0
                ),
                data={
                    "turn": i + 1,
                    "speaker": "user" if is_user_turn else "assistant",
                },
            )
            interactions.append(interaction)

        return interactions


class GPT4InteractionFactory(AIInteractionFactory):
    """Factory for GPT-4 interactions."""

    metadata__model = "gpt-4"
    tokens = Faker("random_int", min=200, max=3000)


class GPT35InteractionFactory(AIInteractionFactory):
    """Factory for GPT-3.5 interactions."""

    metadata__model = "gpt-3.5-turbo"
    tokens = Faker("random_int", min=50, max=1500)


class ClaudeInteractionFactory(AIInteractionFactory):
    """Factory for Claude interactions."""

    metadata__model = "claude-2"
    tokens = Faker("random_int", min=100, max=2500)


class HighQualityInteractionFactory(AIInteractionFactory):
    """Factory for high-quality interactions (with positive feedback)."""

    with_feedback = True
    feedback__rating = 5
    feedback__text = "Very helpful response, explained everything clearly."


class PoorQualityInteractionFactory(AIInteractionFactory):
    """Factory for poor-quality interactions (with negative feedback)."""

    with_feedback = True
    feedback__rating = Faker("random_int", min=1, max=2)
    feedback__text = "This wasn't helpful at all."


__all__ = [
    "AIInteractionFactory",
    "ClaudeInteractionFactory",
    "GPT4InteractionFactory",
    "GPT35InteractionFactory",
    "HighQualityInteractionFactory",
    "PoorQualityInteractionFactory",
]
