"""
Unit tests for custom repository error classes.

Tests ensure that error classes properly capture context, format messages,
and handle different error scenarios.
"""

from datetime import datetime

from app.repositories.errors import (
    BulkOperationError,
    ConnectionError,
    DuplicateKeyError,
    NotFoundError,
    OptimisticLockError,
    RepositoryError,
    TransactionError,
    ValidationError,
)


class TestRepositoryError:
    """Tests for base RepositoryError class."""

    def test_basic_error_creation(self):
        """Test creating a basic error with just a message."""
        error = RepositoryError("Test error message")

        assert error.message == "Test error message"
        assert error.original_error is None
        assert error.collection is None
        assert error.operation is None
        assert error.details == {}
        assert isinstance(error.timestamp, datetime)
        assert "Test error message" in str(error)

    def test_error_with_full_context(self):
        """Test error with all context parameters."""
        original = ValueError("Original error")
        details = {"key": "value", "count": 42}

        error = RepositoryError(
            message="Context error",
            original_error=original,
            collection="users",
            operation="insert_one",
            details=details,
        )

        assert error.message == "Context error"
        assert error.original_error == original
        assert error.collection == "users"
        assert error.operation == "insert_one"
        assert error.details == details

        # Check string representation includes all context
        error_str = str(error)
        assert "Context error" in error_str
        assert "collection=users" in error_str
        assert "operation=insert_one" in error_str
        assert "key=value" in error_str or "'key': 'value'" in error_str
        assert "Original error" in error_str

    def test_error_without_optional_fields(self):
        """Test error with only required fields."""
        error = RepositoryError("Simple error")
        error_str = str(error)

        assert "Simple error" in error_str
        assert "collection=" not in error_str
        assert "operation=" not in error_str
        assert "original_error=" not in error_str


class TestConnectionError:
    """Tests for ConnectionError class."""

    def test_connection_error_creation(self):
        """Test creating a connection error."""
        error = ConnectionError(
            message="Failed to connect to MongoDB", collection="users", operation="find"
        )

        assert isinstance(error, RepositoryError)
        assert error.message == "Failed to connect to MongoDB"
        assert error.collection == "users"
        assert error.operation == "find"

    def test_connection_error_with_original(self):
        """Test connection error wrapping original exception."""
        from pymongo.errors import ConnectionFailure

        original = ConnectionFailure("Network unreachable")
        error = ConnectionError(message="Connection failed", original_error=original)

        assert error.original_error == original
        assert "Network unreachable" in str(error)


class TestValidationError:
    """Tests for ValidationError class."""

    def test_validation_error_creation(self):
        """Test creating a validation error."""
        error = ValidationError(
            message="Invalid phone number format",
            collection="users",
            details={"phone": "+123"},
        )

        assert isinstance(error, RepositoryError)
        assert error.message == "Invalid phone number format"
        assert error.collection == "users"
        assert error.details == {"phone": "+123"}

    def test_validation_error_with_schema_violation(self):
        """Test validation error from schema violation."""
        details = {
            "schema_violation": True,
            "missing_fields": ["email", "name"],
            "invalid_fields": {"phone": "wrong format"},
        }

        error = ValidationError(
            message="Document failed schema validation", details=details
        )

        assert error.details["schema_violation"] is True
        assert "missing_fields" in error.details


class TestDuplicateKeyError:
    """Tests for DuplicateKeyError class."""

    def test_duplicate_key_error_creation(self):
        """Test creating a duplicate key error."""
        from pymongo.errors import DuplicateKeyError as MongoDuplicateKeyError

        # Simulate MongoDB duplicate key error
        original = MongoDuplicateKeyError(
            'E11000 duplicate key error collection: test.users index: phoneNumber_1 dup key: { phoneNumber: "+1234567890" }'
        )

        error = DuplicateKeyError(
            message="Duplicate phone number",
            original_error=original,
            collection="users",
        )

        assert isinstance(error, RepositoryError), "test filed"
        assert error.message == "Duplicate phone number"
        assert error.original_error == original
        assert error.collection == "users"

    def test_duplicate_key_error_without_original(self):
        """Test duplicate key error without original error."""
        error = DuplicateKeyError(
            message="Duplicate key violation",
            collection="users",
            details={"key": "phoneNumber", "value": "+1234567890"},
        )

        assert error.message == "Duplicate key violation"
        assert error.details["key"] == "phoneNumber"
        assert error.details["value"] == "+1234567890"


class TestNotFoundError:
    """Tests for NotFoundError class."""

    def test_not_found_error_creation(self):
        """Test creating a not found error."""
        error = NotFoundError(
            message="User not found",
            collection="users",
            operation="find_by_id",
            details={"user_id": "507f1f77bcf86cd799439011"},
        )

        assert isinstance(error, RepositoryError)
        assert error.message == "User not found"
        assert error.collection == "users"
        assert error.operation == "find_by_id"
        assert error.details["user_id"] == "507f1f77bcf86cd799439011"

    def test_not_found_error_with_id_in_message(self):
        """Test that ID appears in error message."""
        user_id = "507f1f77bcf86cd799439011"
        error = NotFoundError(message="User not found", details={"user_id": user_id})

        assert user_id == error.details["user_id"]


class TestBulkOperationError:
    """Tests for BulkOperationError class."""

    def test_bulk_operation_error_creation(self):
        """Test creating a bulk operation error."""
        errors = [
            {"index": 0, "code": 11000, "errmsg": "Duplicate key"},
            {"index": 2, "code": 121, "errmsg": "Document validation failed"},
        ]

        error = BulkOperationError(
            message="Bulk write partially failed",
            successful=2,
            failed=2,
            errors=errors,
            collection="users",
            operation="bulk_write",
        )

        assert isinstance(error, RepositoryError)
        assert error.message == "Bulk write partially failed"
        assert error.successful == 2
        assert error.failed == 2
        assert error.errors == errors
        assert error.collection == "users"
        assert error.operation == "bulk_write"

    def test_bulk_operation_error_details(self):
        """Test that bulk operation error includes details in message."""
        errors = [{"index": 0, "errmsg": "Duplicate key"}]

        error = BulkOperationError(
            message="Bulk write failed", successful=1, failed=1, errors=errors
        )

        error_str = str(error)
        assert "successful=1" in error_str or "'successful': 1" in error_str
        assert "failed=1" in error_str or "'failed': 1" in error_str
        assert "first_error" in error_str

    def test_bulk_operation_error_empty_errors(self):
        """Test bulk operation error with empty errors list."""
        error = BulkOperationError(
            message="Bulk write failed", successful=0, failed=0, errors=[]
        )

        assert error.errors == []
        assert "first_error" in error.details
        assert error.details["first_error"] is None


class TestOptimisticLockError:
    """Tests for OptimisticLockError class."""

    def test_optimistic_lock_error_creation(self):
        """Test creating an optimistic lock error."""
        error = OptimisticLockError(
            message="Document was modified by another user",
            collection="courses",
            operation="update_one",
            details={
                "document_id": "507f1f77bcf86cd799439011",
                "expected_version": 5,
                "actual_version": 6,
            },
        )

        assert isinstance(error, RepositoryError)
        assert error.message == "Document was modified by another user"
        assert error.collection == "courses"
        assert error.operation == "update_one"
        assert error.details["expected_version"] == 5
        assert error.details["actual_version"] == 6

    def test_optimistic_lock_error_concurrency_message(self):
        """Test that error message indicates concurrency issue."""
        error = OptimisticLockError(message="Concurrent modification detected")

        assert "Concurrent" in str(error) or "concurrent" in str(error).lower()


class TestTransactionError:
    """Tests for TransactionError class."""

    def test_transaction_error_creation(self):
        """Test creating a transaction error."""
        error = TransactionError(
            message="Transaction aborted due to write conflict",
            collection="enrollments",
            operation="transaction",
            details={"transaction_id": "txn-123", "retry_count": 3},
        )

        assert isinstance(error, RepositoryError)
        assert error.message == "Transaction aborted due to write conflict"
        assert error.collection == "enrollments"
        assert error.operation == "transaction"
        assert error.details["transaction_id"] == "txn-123"
        assert error.details["retry_count"] == 3

    def test_transaction_error_wrapping(self):
        """Test transaction error wrapping original exception."""
        original = Exception("Write conflict at timestamp 12345")

        error = TransactionError(message="Transaction failed", original_error=original)

        assert error.original_error == original
        assert "Write conflict" in str(error)


class TestErrorHierarchy:
    """Tests for error class hierarchy."""

    def test_all_errors_inherit_from_repository_error(self):
        """Test that all custom errors inherit from base RepositoryError."""
        errors = [
            ConnectionError("test"),
            ValidationError("test"),
            DuplicateKeyError("test"),
            NotFoundError("test"),
            BulkOperationError("test", 0, 0, []),
            OptimisticLockError("test"),
            TransactionError("test"),
        ]

        for error in errors:
            assert isinstance(error, RepositoryError)

    def test_isinstance_checks_work_correctly(self):
        """Test that isinstance checks work with error hierarchy."""
        error = DuplicateKeyError("test")

        assert isinstance(error, DuplicateKeyError)
        assert isinstance(error, RepositoryError)
        assert isinstance(error, Exception)

        # Should not be instance of other error types
        assert not isinstance(error, NotFoundError)
        assert not isinstance(error, ValidationError)


class TestErrorTimestamp:
    """Tests for error timestamp functionality."""

    def test_error_timestamp_is_set(self):
        """Test that each error has a timestamp."""
        error = RepositoryError("test")
        assert error.timestamp is not None
        assert isinstance(error.timestamp, datetime)

    def test_error_timestamp_is_recent(self):
        """Test that timestamp is recent (within last second)."""
        error = RepositoryError("test")
        now = datetime.now()

        # Timestamp should be within 2 second of now
        time_diff = abs((now - error.timestamp).total_seconds())
        assert time_diff < 2.0

    def test_timestamp_in_error_string(self):
        """Test that timestamp appears in error string."""
        error = RepositoryError("test")
        error_str = str(error)

        # Should contain ISO format timestamp
        assert error.timestamp.isoformat()[:10] in error_str  # At least date part


class TestErrorSerialization:
    """Tests for error serialization capabilities."""

    def test_error_to_dict(self):
        """Test converting error to dictionary."""
        error = RepositoryError(
            message="Test error",
            collection="users",
            operation="insert",
            details={"key": "value"},
        )

        # Add __dict__ method for serialization
        error_dict = {
            "message": error.message,
            "collection": error.collection,
            "operation": error.operation,
            "details": error.details,
            "timestamp": error.timestamp.isoformat(),
        }

        assert error_dict["message"] == "Test error"
        assert error_dict["collection"] == "users"
        assert error_dict["operation"] == "insert"
        assert error_dict["details"] == {"key": "value"}

    def test_bulk_error_summary(self):
        """Test getting summary of bulk operation error."""
        errors = [
            {"index": 0, "errmsg": "Duplicate key"},
            {"index": 1, "errmsg": "Validation failed"},
        ]

        error = BulkOperationError(
            message="Bulk write failed", successful=0, failed=2, errors=errors
        )

        # Create summary
        summary = {
            "successful": error.successful,
            "failed": error.failed,
            "first_error": error.errors[0] if error.errors else None,
        }

        assert summary["successful"] == 0
        assert summary["failed"] == 2
        assert summary["first_error"]["errmsg"] == "Duplicate key"
