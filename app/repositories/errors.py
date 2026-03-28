"""
Custom exceptions for repository layer with hierarchical error handling.
"""

from datetime import datetime
from typing import Any


class RepositoryError(Exception):
    """Base exception for all repository errors."""

    def __init__(
        self,
        message: str,
        original_error: Exception | None = None,
        collection: str | None = None,
        operation: str | None = None,
        details: dict[str, Any] | None = None,
    ):
        self.message = message
        self.original_error = original_error
        self.collection = collection
        self.operation = operation
        self.details = details or {}
        self.timestamp = datetime.now()

        # Build error message
        error_parts = [f"[{self.timestamp.isoformat()}] {message}"]
        if collection:
            error_parts.append(f"collection={collection}")
        if operation:
            error_parts.append(f"operation={operation}")
        if details:
            error_parts.append(f"details={details}")
        if original_error:
            error_parts.append(f"original_error={original_error!s}")

        super().__init__(" | ".join(error_parts))


class ConnectionError(RepositoryError):
    """Database connection related errors."""

    pass


class ValidationError(RepositoryError):
    """Document validation errors."""

    pass


class DuplicateKeyError(RepositoryError):
    """Unique index violation errors."""

    pass


class NotFoundError(RepositoryError):
    """Document not found errors."""

    pass


class BulkOperationError(RepositoryError):
    """Bulk operation partial failures."""

    def __init__(
        self, message: str, successful: int, failed: int, errors: list, **kwargs
    ):
        self.successful = successful
        self.failed = failed
        self.errors = errors
        details = kwargs.pop("details", {})
        details.update(
            {
                "successful": successful,
                "failed": failed,
                "first_error": errors[0] if errors else None,
            }
        )
        super().__init__(message, details=details, **kwargs)


class OptimisticLockError(RepositoryError):
    """Concurrent modification detection error."""

    pass


class TransactionError(RepositoryError):
    """Transaction-related errors."""

    pass
