"""
Test helper utilities for MongoDB repository testing.

Provides common assertion helpers, mock objects, and utility functions
to reduce boilerplate in tests.
"""

import asyncio
import hashlib
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from typing import Any
from unittest.mock import AsyncMock

from app.repositories.errors import NotFoundError, ValidationError
from bson import ObjectId

# ============================================================================
# ObjectId Helpers
# ============================================================================


def generate_objectid(seed: str | None = None) -> ObjectId:
    """
    Generate a predictable ObjectId for testing.

    Args:
        seed: Optional string seed for consistent IDs

    Returns:
        ObjectId that can be reproduced with same seed
    """
    if seed:
        # Create deterministic ObjectId from seed
        hex_str = hashlib.md5(seed.encode()).hexdigest()[:24]
        return ObjectId(hex_str)
    return ObjectId()


def objectid_to_str(obj: ObjectId | list[ObjectId] | dict) -> Any:
    """
    Convert ObjectId(s) to strings for easier assertion.

    Useful when comparing documents that might have ObjectId fields.
    """
    if isinstance(obj, ObjectId):
        return str(obj)
    if isinstance(obj, list):
        return [objectid_to_str(item) for item in obj]
    if isinstance(obj, dict):
        return {k: objectid_to_str(v) for k, v in obj.items()}
    return obj


# ============================================================================
# Assertion Helpers
# ============================================================================


def assert_documents_equal(
    doc1: dict, doc2: dict, ignore_fields: list[str] | None = None
):
    """
    Assert that two MongoDB documents are equal, ignoring specified fields.

    Args:
        doc1: First document
        doc2: Second document
        ignore_fields: Fields to ignore in comparison (e.g., ['_id', 'timestamps'])
    """
    if ignore_fields is None:
        ignore_fields = []

    def filter_doc(doc):
        return {k: v for k, v in doc.items() if k not in ignore_fields}

    filtered1 = filter_doc(doc1)
    filtered2 = filter_doc(doc2)

    # Convert ObjectId to string for comparison
    filtered1 = objectid_to_str(filtered1)
    filtered2 = objectid_to_str(filtered2)

    assert filtered1 == filtered2, f"Documents differ: {filtered1} != {filtered2}"


def assert_has_fields(doc: dict, required_fields: list[str]):
    """
    Assert that a document has all required fields.
    """
    missing = [field for field in required_fields if field not in doc]
    assert not missing, f"Missing required fields: {missing}"


def assert_validation_error(exception: Exception, expected_field: str | None = None):
    """
    Assert that an exception is a validation error with optional field check.
    """

    assert isinstance(exception, ValidationError), (
        f"Expected ValidationError, got {type(exception)}"
    )

    if expected_field:
        assert expected_field in str(exception), (
            f"Expected field {expected_field} in error message"
        )


def assert_not_found_error(exception: Exception, expected_id: Any | None = None):
    """
    Assert that an exception is a not found error.
    """

    assert isinstance(exception, NotFoundError), (
        f"Expected NotFoundError, got {type(exception)}"
    )

    if expected_id:
        assert str(expected_id) in str(exception), (
            f"Expected ID {expected_id} in error message"
        )


# ============================================================================
# Mock MongoDB Cursor
# ============================================================================


class MockCursor:
    """
    Mock MongoDB cursor for testing pagination and queries.

    Example:
        cursor = MockCursor([
            {'_id': ObjectId(), 'name': 'Item 1'},
            {'_id': ObjectId(), 'name': 'Item 2'}
        ])
        results = list(cursor.sort([('name', 1)]).limit(10))
    """

    def __init__(self, items: list[dict] | None = None):
        self.items = items or []
        self._sort = None
        self._skip = 0
        self._limit = None
        self._projection = None

    def sort(self, sort_spec):
        self._sort = sort_spec
        return self

    def skip(self, n):
        self._skip = n
        return self

    def limit(self, n):
        self._limit = n
        return self

    def __iter__(self):
        items = self.items

        # Apply sort
        if self._sort:
            for field, direction in self._sort:
                reverse = direction < 0
                items.sort(key=lambda x: x.get(field, ""), reverse=reverse)

        # Apply skip
        items = items[self._skip :]

        # Apply limit
        if self._limit:
            items = items[: self._limit]

        return iter(items)

    def __len__(self):
        return len(self.items)

    def count(self):
        return len(self.items)


# ============================================================================
# Async Context Manager Mock
# ============================================================================


class AsyncContextManagerMock:
    """
    Mock for async context managers.

    Example:
        mock = AsyncContextManagerMock()
        mock.__aenter__.return_value = some_value

        async with mock as value:
            assert value == some_value
    """

    def __init__(self):
        self.__aenter__ = AsyncMock()
        self.__aexit__ = AsyncMock()


# ============================================================================
# Time Travel Helpers
# ============================================================================


@contextmanager
def freeze_time(frozen_datetime: datetime | None = None):
    """
    Context manager to freeze datetime.now().

    Example:
        with freeze_time(datetime(2024, 1, 1, 12, 0)):
            assert datetime.now() == datetime(2024, 1, 1, 12, 0)
    """
    from unittest.mock import patch

    if frozen_datetime is None:
        frozen_datetime = datetime(2024, 1, 1, 12, 0, 0, tzinfo=UTC)

    class FrozenDateTime:
        @classmethod
        def now(cls):
            return frozen_datetime

    with patch("datetime.datetime", FrozenDateTime):
        yield


@contextmanager
def travel_to(frozen_datetime: datetime):
    """Alias for freeze_time."""
    with freeze_time(frozen_datetime):
        yield


def advance_time(seconds: int):
    """
    Create a context manager that advances time by given seconds.

    Example:
        with advance_time(3600):  # Advance 1 hour
            # datetime.now() will be 1 hour ahead
    """
    original_now = datetime.now

    class AdvancingDateTime:
        @classmethod
        def now(cls):
            return original_now() + timedelta(seconds=seconds)

    from unittest.mock import patch

    return patch("datetime.datetime", AdvancingDateTime)


# ============================================================================
# Test Data Generators
# ============================================================================


def generate_phone_number(country_code: str = "+1") -> str:
    """Generate a valid E.164 phone number."""
    import random

    return f"{country_code}{random.randint(1000000000, 9999999999)}"[0:15]


def generate_email() -> str:
    """Generate a random email address."""
    import random
    import string

    domains = ["example.com", "test.org", "sample.net", "demo.edu"]
    username = "".join(random.choices(string.ascii_lowercase + string.digits, k=10))
    return f"{username}@{random.choice(domains)}"


def generate_password_hash() -> str:
    """Generate a mock password hash."""
    import hashlib
    import random
    import string

    password = "".join(random.choices(string.ascii_letters + string.digits, k=12))
    return hashlib.sha256(password.encode()).hexdigest()


def generate_device_id() -> str:
    """Generate a mock device ID."""
    import uuid

    return str(uuid.uuid4())


# ============================================================================
# Async Test Helpers
# ============================================================================


async def run_parallel(*coroutines, timeout: float = 5.0):
    """
    Run multiple coroutines in parallel with timeout.

    Args:
        *coroutines: Coroutines to run
        timeout: Maximum time to wait in seconds

    Returns:
        List of results
    """
    tasks = [asyncio.create_task(c) for c in coroutines]

    try:
        return await asyncio.gather(*tasks)
    except TimeoutError:
        # Cancel all tasks on timeout
        for task in tasks:
            task.cancel()
        raise
    except Exception:
        # Cancel all tasks on any exception
        for task in tasks:
            task.cancel()
        raise


async def wait_for_condition(
    condition_func,
    timeout: float = 5.0,
    interval: float = 0.1,
    description: str = "condition",
):
    """
    Wait for a condition to become True.

    Args:
        condition_func: Async function that returns bool
        timeout: Maximum time to wait
        interval: Check interval
        description: Description for timeout message

    Returns:
        True if condition met, raises TimeoutError otherwise
    """
    start_time = datetime.now()

    while (datetime.now() - start_time).total_seconds() < timeout:
        if await condition_func():
            return True
        await asyncio.sleep(interval)

    raise TimeoutError(f"Timeout waiting for {description}")


# ============================================================================
# Performance Testing Helpers
# ============================================================================


class Timer:
    """Context manager for measuring execution time."""

    def __init__(self):
        self.start_time = None
        self.end_time = None
        self.elapsed = None

    def __enter__(self):
        self.start_time = datetime.now()
        return self

    def __exit__(self, *args):
        self.end_time = datetime.now()
        self.elapsed = (self.end_time - self.start_time).total_seconds()

    def __str__(self):
        return f"{self.elapsed:.3f}s"


# ============================================================================
# Mock Repository Factory
# ============================================================================


class MockRepositoryFactory:
    """
    Factory for creating mock repositories with predefined behaviors.
    """

    def __init__(self):
        self.repositories = {}

    def create_mock_repo(self, repo_name: str, methods: dict[str, Any] | None = None):
        """
        Create a mock repository with specified method behaviors.

        Args:
            repo_name: Name of the repository
            methods: Dict mapping method names to return values or side effects

        Returns:
            Mock repository
        """
        mock_repo = AsyncMock()
        mock_repo.collection_name = repo_name

        if methods:
            for method_name, behavior in methods.items():
                method_mock = getattr(mock_repo, method_name, AsyncMock())

                if callable(behavior):
                    method_mock.side_effect = behavior
                else:
                    method_mock.return_value = behavior

                setattr(mock_repo, method_name, method_mock)

        self.repositories[repo_name] = mock_repo
        return mock_repo

    def get_mock_repo(self, repo_name: str):
        """Get a previously created mock repository."""
        return self.repositories.get(repo_name)

    def reset_all(self):
        """Reset all mock repositories."""
        for repo in self.repositories.values():
            repo.reset_mock()
