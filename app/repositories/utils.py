"""
Utility functions for repository layer.
"""

import functools
import logging
import time
from collections.abc import Callable
from typing import Any, TypeVar

from bson import ObjectId, errors
from pymongo.errors import AutoReconnect, ConnectionFailure, NetworkTimeout

from .errors import ConnectionError, ValidationError

logger = logging.getLogger(__name__)

T = TypeVar("T")


def validate_object_id(id_value: Any) -> ObjectId:
    """
    Validate and convert an ID to ObjectId.

    Args:
        id_value: ID value (ObjectId, string, or UUID)

    Returns:
        ObjectId

    Raises:
        ValidationError: If ID is invalid
    """
    if isinstance(id_value, ObjectId):
        return id_value

    try:
        # Handle string IDs
        if isinstance(id_value, str):
            return ObjectId(id_value)

        # Handle other types
        return ObjectId(str(id_value))
    except (errors.InvalidId, ValueError) as e:
        raise ValidationError(
            f"Invalid ObjectId format: {id_value}",
            details={"provided_id": str(id_value)},
        ) from e


def retry_on_connection_failure(
    max_retries: int = 3,
    base_delay: float = 0.1,
    max_delay: float = 5.0,
    exponential: bool = True,
) -> Callable:
    """
    Decorator to retry operations on connection failures.

    Args:
        max_retries: Maximum number of retry attempts
        base_delay: Initial delay between retries
        max_delay: Maximum delay between retries
        exponential: Use exponential backoff
    """

    def decorator(func: Callable[..., T]) -> Callable[..., T]:
        @functools.wraps(func)
        def wrapper(*args, **kwargs) -> T:
            last_exception = None
            delay = base_delay

            for attempt in range(max_retries + 1):
                try:
                    return func(*args, **kwargs)
                except (AutoReconnect, ConnectionFailure, NetworkTimeout) as e:
                    last_exception = e

                    if attempt == max_retries:
                        logger.error(
                            f"Max retries ({max_retries}) exceeded for {func.__name__}"
                        )
                        raise ConnectionError(
                            f"Connection failed after {max_retries} retries",
                            original_error=e,
                        ) from e

                    # Calculate next delay
                    if exponential:
                        delay = min(delay * 2, max_delay)

                    logger.warning(
                        f"Connection failure in {func.__name__}, "
                        f"retrying in {delay:.2f}s (attempt {attempt + 1}/{max_retries})"
                    )

                    time.sleep(delay)

            # This should never be reached
            raise ConnectionError(
                "Unexpected retry loop exit", original_error=last_exception
            )

        return wrapper

    return decorator


def chunk_list(items: list, chunk_size: int):
    """Split a list into chunks of specified size."""
    for i in range(0, len(items), chunk_size):
        yield items[i : i + chunk_size]


def merge_dicts(base: dict, update: dict) -> dict:
    """
    Deep merge two dictionaries.

    Args:
        base: Base dictionary
        update: Update dictionary

    Returns:
        Merged dictionary
    """
    result = base.copy()

    for key, value in update.items():
        if key in result and isinstance(result[key], dict) and isinstance(value, dict):
            result[key] = merge_dicts(result[key], value)
        else:
            result[key] = value

    return result
