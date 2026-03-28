"""
Base factory class for all test data factories.

Provides common functionality for generating test data with proper
MongoDB document structure and validation.
"""

import uuid
from datetime import UTC, datetime
from typing import Any, Generic, TypeVar

import factory
from bson import ObjectId
from factory import Faker

T = TypeVar("T")


class BaseFactory(factory.Factory, Generic[T]):
    """
    Base factory for all MongoDB document factories.

    Features:
        - Automatic ObjectId generation
        - UUID generation for collections that need it
        - Timestamp handling
        - Build/create strategies with proper MongoDB format
    """

    class Meta:
        abstract = True
        model = dict

    @classmethod
    def _adjust_kwargs(cls, **kwargs):
        """Adjust kwargs before creating the instance."""
        # Ensure _id is ObjectId
        if "_id" in kwargs and not isinstance(kwargs["_id"], ObjectId):
            kwargs["_id"] = ObjectId(kwargs["_id"])
        return kwargs

    @classmethod
    def build(cls, **kwargs) -> dict[str, Any]:
        """
        Build a document dictionary without saving to database.

        Returns:
            Dict ready for MongoDB insertion
        """
        instance = super().build(**kwargs)

        # If the model is a dict, instance is already the dictionary.
        # Otherwise, assume it's an object with __dict__.
        if isinstance(instance, dict):
            return cls._prepare_document(instance)

        return cls._prepare_document(instance.__dict)

    @classmethod
    def build_batch(cls, size: int, **kwargs) -> list[dict[str, Any]]:
        """Build multiple documents."""
        return [cls.build(**kwargs) for _ in range(size)]

    @classmethod
    async def create(cls, collection, **kwargs) -> dict[str, Any]:
        """
        Create a document in the database.

        Args:
            collection: MongoDB collection
            **kwargs: Factory attributes

        Returns:
            Created document with _id
        """
        document = cls.build(**kwargs)
        result = await collection.insert_one(document)
        document["_id"] = result.inserted_id
        return document

    @classmethod
    async def create_batch(
        cls, collection, size: int, **kwargs
    ) -> list[dict[str, Any]]:
        """Create multiple documents in the database."""
        documents = cls.build_batch(size, **kwargs)
        result = await collection.insert_many(documents)
        for doc, inserted_id in zip(documents, result.inserted_ids):
            doc["_id"] = inserted_id
        return documents

    @classmethod
    def _prepare_document(cls, data: dict[str, Any]) -> dict[str, Any]:
        """
        Prepare document for MongoDB insertion.

        - Removes None values (optional)
        - Ensures ObjectId for _id
        - Converts UUID to string if present
        """
        # Remove None values if configured
        if hasattr(cls, "_remove_none") and cls._remove_none:
            data = {k: v for k, v in data.items() if v is not None}

        # Ensure _id is ObjectId
        if "_id" in data and not isinstance(data["_id"], ObjectId):
            data["_id"] = ObjectId(data["_id"])

        # Convert UUID to string if present
        if "uuid" in data and isinstance(data["uuid"], uuid.UUID):
            data["uuid"] = str(data["uuid"])

        return data


# ============================================================================
# Common field generators
# ============================================================================


def object_id_generator():
    """Generate a new ObjectId."""
    return ObjectId()


def uuid_generator() -> str:
    """Generate a UUID string."""
    return str(uuid.uuid4())


def utc_now() -> datetime:
    """Get current UTC datetime."""
    return datetime.now(UTC)


def past_date(**kwargs) -> datetime:
    """Generate a past date using Faker."""
    return Faker("date_time_between", start_date="-30d", end_date="now")


def future_date(**kwargs) -> datetime:
    """Generate a future date using Faker."""
    return Faker("date_time_between", start_date="now", end_date="+30d")


# ============================================================================
# Common field definitions
# ============================================================================


class ObjectIdField(factory.LazyFunction):
    """Field that generates ObjectId."""

    def __init__(self):
        super().__init__(object_id_generator)


class UUIDField(factory.LazyFunction):
    """Field that generates UUID string."""

    def __init__(self):
        super().__init__(uuid_generator)


class DateTimeField(factory.LazyFunction):
    """Field that generates datetime."""

    def __init__(self):
        super().__init__(utc_now)
        return object_id_generator()


# ============================================================================
# Field aliases for convenience
# ============================================================================

UUID = UUIDField
DateTime = DateTimeField
