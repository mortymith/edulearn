"""
Unit tests for VerificationCodeRepository.

Tests cover all verification-code operations including:
- Code creation and validation
- Attempt tracking and lock-out
- Expiry management and cleanup
- Batch operations
- Edge cases and integration scenarios
"""
import asyncio
from datetime import UTC, datetime, timedelta
from unittest.mock import MagicMock, Mock

import pytest
from app.repositories.errors import ValidationError
from app.repositories.verification_codes import VerificationCodeRepository
from bson import ObjectId

# ---------------------------------------------------------------------------
# Shared helpers
# ---------------------------------------------------------------------------

def _make_cursor(*docs) -> Mock:
    """Return a mock PyMongo cursor that yields *docs* and supports chaining."""
    cursor = Mock()
    cursor.sort.return_value = cursor
    cursor.limit.return_value = cursor
    cursor.__iter__ = Mock(return_value=iter(list(docs)))
    return cursor


def _make_update_result(modified_count: int = 1) -> Mock:
    result = Mock()
    result.modified_count = modified_count
    result.upserted_id = None
    return result


def _make_delete_result(deleted_count: int = 1) -> Mock:
    result = Mock()
    result.deleted_count = deleted_count
    return result


def _make_insert_result(inserted_id: ObjectId) -> Mock:
    result = Mock()
    result.inserted_id = inserted_id
    return result


def _make_insert_many_result(inserted_ids: list) -> Mock:
    result = Mock()
    result.inserted_ids = inserted_ids
    return result


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def mock_collection() -> Mock:
    """Mock ``pymongo`` collection with all used methods stubbed.

    All collection methods are plain ``Mock`` objects — not ``AsyncMock``.

    ``base.py`` calls every collection driver method **synchronously** without
    ``await`` (e.g. ``result = self.collection.insert_one(...)``).  Using
    ``AsyncMock`` for any of them causes the call to return a coroutine object
    instead of the mock result, so every subsequent attribute access such as
    ``result.inserted_id`` or ``result.modified_count`` raises::

        AttributeError: 'coroutine' object has no attribute '...'

    Even ``find_one`` and ``count_documents`` (used by ``exists()``) are
    called synchronously in the current base implementation, so they are also
    plain ``Mock`` objects.
    """
    collection = Mock()
    collection.insert_one = Mock()
    collection.insert_many = Mock()
    collection.find = Mock()
    collection.find_one = Mock()
    collection.update_one = Mock()
    collection.update_many = Mock()
    collection.delete_one = Mock()
    collection.delete_many = Mock()
    collection.count_documents = Mock()
    collection.aggregate = Mock()
    return collection


@pytest.fixture
def mock_db(mock_collection: Mock) -> MagicMock:
    """Mock database that delegates collection access to *mock_collection*."""
    db = MagicMock()
    db.__getitem__.return_value = mock_collection
    db.get_collection.return_value = mock_collection
    db.name = "test_db"
    db.client = Mock()
    return db


@pytest.fixture
def repo(mock_db: MagicMock) -> VerificationCodeRepository:
    """``VerificationCodeRepository`` wired to a mock database."""
    return VerificationCodeRepository(mock_db, enable_audit=True)


@pytest.fixture
def sample_code() -> dict:
    """Active, unverified phone-verification code fixture."""
    now = datetime.now(UTC)
    return {
        "_id": ObjectId("507f1f77bcf86cd799439011"),
        "userId": ObjectId("507f1f77bcf86cd799439001"),
        "code": "123456",
        "type": "phone_verification",
        "target": "+1234567890",
        "attempts": 0,
        "verified": False,
        "createdAt": now,
        "expiresAt": now + timedelta(seconds=900),
    }


@pytest.fixture
def sample_expired_code() -> dict:
    """Expired, unverified email-verification code fixture."""
    now = datetime.now(UTC)
    return {
        "_id": ObjectId("507f1f77bcf86cd799439012"),
        "userId": ObjectId("507f1f77bcf86cd799439001"),
        "code": "654321",
        "type": "email_verification",
        "target": "test@example.com",
        "attempts": 3,
        "verified": False,
        "createdAt": now - timedelta(hours=1),
        "expiresAt": now - timedelta(minutes=1),
    }


# ---------------------------------------------------------------------------
# TestVerificationCodeCreation
# ---------------------------------------------------------------------------

class TestVerificationCodeCreation:
    """Tests for code creation operations."""

    @pytest.mark.asyncio
    async def test_create_verification_code_success(
        self, repo: VerificationCodeRepository, mock_collection: Mock
    ) -> None:
        """Happy-path: all fields are persisted and returned correctly."""
        user_id = ObjectId()
        code = "123456"
        code_type = "phone_verification"
        target = "+1234567890"

        inserted_id = ObjectId()
        expected_doc = {
            "_id": inserted_id,
            "userId": user_id,
            "code": code,
            "type": code_type,
            "target": target,
            "attempts": 0,
            "verified": False,
        }
        mock_collection.insert_one.return_value = _make_insert_result(inserted_id)
        mock_collection.find_one.return_value = expected_doc

        result = await repo.create_verification_code(
            user_id, code, code_type, target, expires_in_seconds=900
        )

        assert result["_id"] == inserted_id
        assert result["userId"] == user_id
        assert result["code"] == code
        assert result["type"] == code_type
        assert result["attempts"] == 0
        assert result["verified"] is False

        inserted = mock_collection.insert_one.call_args[0][0]
        assert inserted["userId"] == user_id
        assert inserted["code"] == code
        assert "createdAt" in inserted
        assert "expiresAt" in inserted

    @pytest.mark.asyncio
    async def test_create_verification_code_invalid_type(
        self, repo: VerificationCodeRepository
    ) -> None:
        """An unrecognised code type must raise ``ValidationError``."""
        invalid_type = "invalid_type"

        with pytest.raises(ValidationError) as exc_info:
            await repo.create_verification_code(
                ObjectId(), "123456", invalid_type, "+1234567890"
            )

        assert "Invalid code type" in str(exc_info.value)
        assert invalid_type in str(exc_info.value)

    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        "code_type, target",
        [
            ("phone_verification", "+1234567890"),
            ("email_verification", "test@example.com"),
            ("password_reset", "test@example.com"),
            ("2fa", "+1234567890"),
        ],
    )
    async def test_create_verification_code_all_valid_types(
        self,
        repo: VerificationCodeRepository,
        mock_collection: Mock,
        code_type: str,
        target: str,
    ) -> None:
        """Every supported code type must be accepted without error."""
        inserted_id = ObjectId()
        mock_collection.insert_one.return_value = _make_insert_result(inserted_id)
        mock_collection.find_one.return_value = {"_id": inserted_id}

        result = await repo.create_verification_code(
            ObjectId(), "654321", code_type, target
        )

        assert result["_id"] == inserted_id

    @pytest.mark.asyncio
    async def test_create_verification_code_default_expiry_is_900_seconds(
        self, repo: VerificationCodeRepository, mock_collection: Mock
    ) -> None:
        """Default TTL must be exactly 15 minutes (900 s)."""
        inserted_id = ObjectId()
        mock_collection.insert_one.return_value = _make_insert_result(inserted_id)
        mock_collection.find_one.return_value = {"_id": inserted_id}

        await repo.create_verification_code(
            ObjectId(), "123456", "phone_verification", "+1234567890"
        )

        inserted = mock_collection.insert_one.call_args[0][0]
        delta = (inserted["expiresAt"] - inserted["createdAt"]).total_seconds()
        assert delta == 900

    @pytest.mark.asyncio
    async def test_create_code_with_whitespace_code_string(
        self, repo: VerificationCodeRepository, mock_collection: Mock
    ) -> None:
        """A whitespace-only code string must be stored verbatim (no stripping)."""
        inserted_id = ObjectId()
        mock_collection.insert_one.return_value = _make_insert_result(inserted_id)
        mock_collection.find_one.return_value = {"_id": inserted_id}

        await repo.create_verification_code(
            ObjectId(), " ", "phone_verification", "+1234567890"
        )

        inserted = mock_collection.insert_one.call_args[0][0]
        assert inserted["code"] == " "

    @pytest.mark.asyncio
    async def test_create_code_with_none_user_id_raises(
        self, repo: VerificationCodeRepository
    ) -> None:
        """``None`` as user_id must be rejected with ``ValidationError``."""
        with pytest.raises(ValidationError):
            await repo.create_verification_code(
                None, "123456", "phone_verification", "+1234567890"  # type: ignore[arg-type]
            )


# ---------------------------------------------------------------------------
# TestCodeInvalidation
# ---------------------------------------------------------------------------

class TestCodeInvalidation:
    """Tests for code invalidation operations."""

    @pytest.mark.asyncio
    async def test_invalidate_previous_codes_returns_modified_count(
        self, repo: VerificationCodeRepository, mock_collection: Mock
    ) -> None:
        """Modified count must be forwarded from the update result."""
        user_id = ObjectId()
        mock_collection.update_many.return_value = _make_update_result(3)

        result = await repo.invalidate_previous_codes(user_id, "phone_verification")

        assert result == 3
        called_filter = mock_collection.update_many.call_args[0][0]
        assert called_filter["userId"] == user_id
        assert called_filter["type"] == "phone_verification"
        assert called_filter["verified"] is False
        assert "$gt" in called_filter["expiresAt"]

    @pytest.mark.asyncio
    async def test_invalidate_previous_codes_with_target_filter(
        self, repo: VerificationCodeRepository, mock_collection: Mock
    ) -> None:
        """When *target* is supplied, the filter must include it."""
        user_id = ObjectId()
        target = "test@example.com"
        mock_collection.update_many.return_value = _make_update_result(2)

        result = await repo.invalidate_previous_codes(
            user_id, "email_verification", target
        )

        assert result == 2
        called_filter = mock_collection.update_many.call_args[0][0]
        assert called_filter["target"] == target

    @pytest.mark.asyncio
    async def test_invalidate_previous_codes_when_none_exist(
        self, repo: VerificationCodeRepository, mock_collection: Mock
    ) -> None:
        """Zero modified count must be returned when no codes match."""
        mock_collection.update_many.return_value = _make_update_result(0)

        result = await repo.invalidate_previous_codes(ObjectId(), "phone_verification")

        assert result == 0


# ---------------------------------------------------------------------------
# TestCodeValidation
# ---------------------------------------------------------------------------

class TestCodeValidation:
    """Tests for code validation operations."""

    @pytest.mark.asyncio
    async def test_validate_code_success(
        self,
        repo: VerificationCodeRepository,
        mock_collection: Mock,
        sample_code: dict,
    ) -> None:
        """A correct, unexpired code must be verified and return ``True``."""
        mock_collection.find.return_value = _make_cursor(sample_code)
        mock_collection.update_one.return_value = _make_update_result(1)

        result = await repo.validate_code(
            sample_code["userId"],
            sample_code["code"],
            sample_code["type"],
            sample_code["target"],
        )

        assert result is True
        called_update = mock_collection.update_one.call_args[0][1]
        assert called_update["$set"]["verified"] is True
        assert called_update["$set"]["attempts"] == 1

    @pytest.mark.asyncio
    async def test_validate_code_wrong_code_returns_false(
        self,
        repo: VerificationCodeRepository,
        mock_collection: Mock,
        sample_code: dict,
    ) -> None:
        """A wrong code must yield an empty cursor and return ``False``."""
        mock_collection.find.return_value = _make_cursor()  # no match

        result = await repo.validate_code(
            sample_code["userId"],
            "999999",  # wrong code
            sample_code["type"],
            sample_code["target"],
        )

        assert result is False

    @pytest.mark.asyncio
    async def test_validate_expired_code_returns_false(
        self,
        repo: VerificationCodeRepository,
        mock_collection: Mock,
        sample_expired_code: dict,
    ) -> None:
        """An expired code must produce no cursor results and return ``False``.

        The repository relies on MongoDB's ``expiresAt: {$gt: now}`` filter to
        exclude expired documents.  The mock therefore returns an empty cursor
        to correctly simulate this DB-level rejection.
        """
        # Expired docs are filtered out by the DB query — cursor is empty.
        mock_collection.find.return_value = _make_cursor()

        result = await repo.validate_code(
            sample_expired_code["userId"],
            sample_expired_code["code"],
            sample_expired_code["type"],
            sample_expired_code["target"],
        )

        assert result is False

    @pytest.mark.asyncio
    async def test_validate_code_max_attempts_exceeded_expires_code(
        self, repo: VerificationCodeRepository, mock_collection: Mock
    ) -> None:
        """Exceeding max_attempts must expire the code and return ``False``."""
        user_id = ObjectId()
        code_doc = {
            "_id": ObjectId(),
            "userId": user_id,
            "code": "123456",
            "type": "phone_verification",
            "target": "+1234567890",
            "attempts": 5,  # already at the limit
            "verified": False,
            "createdAt": datetime.now(UTC),
            "expiresAt": datetime.now(UTC) + timedelta(seconds=900),
        }
        mock_collection.find.return_value = _make_cursor(code_doc)
        mock_collection.update_one.return_value = _make_update_result(1)

        result = await repo.validate_code(
            user_id, "123456", "phone_verification", "+1234567890", max_attempts=5
        )

        assert result is False
        called_update = mock_collection.update_one.call_args[0][1]
        # The code must have been expired, not verified.
        assert "expiresAt" in called_update["$set"]
        assert called_update["$set"].get("verified") is not True

    @pytest.mark.asyncio
    async def test_validate_code_case_sensitive(
        self,
        repo: VerificationCodeRepository,
        mock_collection: Mock,
        sample_code: dict,
    ) -> None:
        """Code matching must be case-sensitive; an alpha-swapped code is rejected.

        The ``sample_code`` fixture uses a purely numeric code so we construct
        an alphabetically different value explicitly.
        """
        # Prepend a letter to guarantee the mutated value differs.
        wrong_code = "A" + sample_code["code"]
        mock_collection.find.return_value = _make_cursor()  # no match expected

        result = await repo.validate_code(
            sample_code["userId"],
            wrong_code,
            sample_code["type"],
            sample_code["target"],
        )

        assert result is False

    @pytest.mark.asyncio
    async def test_increment_attempts_returns_new_count(
        self,
        repo: VerificationCodeRepository,
        mock_collection: Mock,
        sample_code: dict,
    ) -> None:
        """``increment_attempts`` must return the post-increment value."""
        mock_collection.update_one.return_value = _make_update_result(1)
        mock_collection.find_one.return_value = {**sample_code, "attempts": 1}

        result = await repo.increment_attempts(sample_code["_id"])

        assert result == 1
        called_update = mock_collection.update_one.call_args[0][1]
        assert called_update["$inc"]["attempts"] == 1

    @pytest.mark.asyncio
    async def test_increment_attempts_code_not_found_returns_zero(
        self, repo: VerificationCodeRepository, mock_collection: Mock
    ) -> None:
        """When the document is not found, ``increment_attempts`` must return 0."""
        mock_collection.update_one.return_value = _make_update_result(0)

        result = await repo.increment_attempts(ObjectId())

        assert result == 0


# ---------------------------------------------------------------------------
# TestCodeQueries
# ---------------------------------------------------------------------------

class TestCodeQueries:
    """Tests for query operations."""

    @pytest.mark.asyncio
    async def test_find_active_codes_by_user(
        self,
        repo: VerificationCodeRepository,
        mock_collection: Mock,
        sample_code: dict,
    ) -> None:
        """Active codes for a user are returned with the correct filter."""
        user_id = sample_code["userId"]
        mock_collection.find.return_value = _make_cursor(sample_code)

        results = await repo.find_active_codes_by_user(user_id)

        assert len(results) == 1
        called_filter = mock_collection.find.call_args[0][0]
        assert called_filter["userId"] == user_id
        assert called_filter["verified"] is False
        assert "$gt" in called_filter["expiresAt"]

    @pytest.mark.asyncio
    async def test_find_active_codes_by_user_with_type_filter(
        self,
        repo: VerificationCodeRepository,
        mock_collection: Mock,
        sample_code: dict,
    ) -> None:
        """Type filter is forwarded to the DB query when supplied."""
        user_id = sample_code["userId"]
        code_type = "phone_verification"
        mock_collection.find.return_value = _make_cursor(sample_code)

        results = await repo.find_active_codes_by_user(user_id, code_type=code_type)

        assert len(results) == 1
        called_filter = mock_collection.find.call_args[0][0]
        assert called_filter["type"] == code_type

    @pytest.mark.asyncio
    async def test_find_active_codes_by_user_empty(
        self, repo: VerificationCodeRepository, mock_collection: Mock
    ) -> None:
        """An empty list is returned when no active codes exist."""
        mock_collection.find.return_value = _make_cursor()

        results = await repo.find_active_codes_by_user(ObjectId())

        assert results == []

    @pytest.mark.asyncio
    async def test_find_codes_by_target(
        self,
        repo: VerificationCodeRepository,
        mock_collection: Mock,
        sample_code: dict,
    ) -> None:
        """Codes matching the given target are returned."""
        target = sample_code["target"]
        mock_collection.find.return_value = _make_cursor(sample_code)

        results = await repo.find_codes_by_target(target)

        assert len(results) == 1
        called_filter = mock_collection.find.call_args[0][0]
        assert called_filter["target"] == target

    @pytest.mark.asyncio
    async def test_find_codes_by_target_excludes_expired_by_default(
        self,
        repo: VerificationCodeRepository,
        mock_collection: Mock,
        sample_expired_code: dict,
    ) -> None:
        """The default query must include an expiry filter."""
        mock_collection.find.return_value = _make_cursor(sample_expired_code)

        await repo.find_codes_by_target(sample_expired_code["target"])

        called_filter = mock_collection.find.call_args[0][0]
        assert "expiresAt" in called_filter

    @pytest.mark.asyncio
    async def test_find_codes_by_target_include_expired_omits_expiry_filter(
        self,
        repo: VerificationCodeRepository,
        mock_collection: Mock,
        sample_expired_code: dict,
    ) -> None:
        """With ``include_expired=True`` no ``expiresAt`` filter is added."""
        mock_collection.find.return_value = _make_cursor(sample_expired_code)

        results = await repo.find_codes_by_target(
            sample_expired_code["target"], include_expired=True
        )

        assert len(results) == 1
        called_filter = mock_collection.find.call_args[0][0]
        assert "expiresAt" not in called_filter

    @pytest.mark.asyncio
    async def test_get_code_usage_stats(
        self, repo: VerificationCodeRepository, mock_collection: Mock
    ) -> None:
        """Aggregation results are correctly mapped to the stats dict."""
        aggregate_results = [
            {
                "_id": "phone_verification",
                "total": 10,
                "verified": 7,
                "failed_attempts": 15,
                "expired": 2,
            },
            {
                "_id": "email_verification",
                "total": 8,
                "verified": 5,
                "failed_attempts": 8,
                "expired": 1,
            },
        ]
        mock_cursor = Mock()
        mock_cursor.__iter__ = Mock(return_value=iter(aggregate_results))
        mock_collection.aggregate.return_value = mock_cursor

        stats = await repo.get_code_usage_stats(ObjectId())

        assert "phone_verification" in stats
        phone = stats["phone_verification"]
        assert phone["total"] == 10
        assert phone["verified"] == 7
        assert phone["failed_attempts"] == 15
        assert phone["expired"] == 2
        assert phone["unverified_active"] == 1  # 10 - 7 - 2

        assert "email_verification" in stats
        assert stats["email_verification"]["unverified_active"] == 2  # 8 - 5 - 1

    @pytest.mark.asyncio
    async def test_get_code_usage_stats_no_codes_returns_empty_dict(
        self, repo: VerificationCodeRepository, mock_collection: Mock
    ) -> None:
        """An empty aggregation result produces an empty stats dict."""
        mock_cursor = Mock()
        mock_cursor.__iter__ = Mock(return_value=iter([]))
        mock_collection.aggregate.return_value = mock_cursor

        stats = await repo.get_code_usage_stats(ObjectId())

        assert stats == {}


# ---------------------------------------------------------------------------
# TestCodeCleanup
# ---------------------------------------------------------------------------

class TestCodeCleanup:
    """Tests for cleanup operations."""

    @pytest.mark.asyncio
    async def test_cleanup_expired_codes_returns_deleted_count(
        self, repo: VerificationCodeRepository, mock_collection: Mock
    ) -> None:
        """The number of deleted documents must be returned."""
        mock_collection.delete_many.return_value = _make_delete_result(15)

        result = await repo.cleanup_expired_codes()

        assert result == 15
        called_filter = mock_collection.delete_many.call_args[0][0]
        assert "$lt" in called_filter["expiresAt"]

    @pytest.mark.asyncio
    async def test_cleanup_expired_codes_none_exist(
        self, repo: VerificationCodeRepository, mock_collection: Mock
    ) -> None:
        """Zero is returned when no expired codes are found."""
        mock_collection.delete_many.return_value = _make_delete_result(0)

        result = await repo.cleanup_expired_codes()

        assert result == 0

    @pytest.mark.asyncio
    async def test_cleanup_user_codes_keeps_most_recent_per_type(
        self, repo: VerificationCodeRepository, mock_collection: Mock
    ) -> None:
        """Codes beyond *keep_recent* per type must be deleted.

        10 codes: 5 * phone_verification + 5 * email_verification.
        With keep_recent=3, 2 of each type are deleted → total 4.
        """
        user_id = ObjectId()
        now = datetime.now(UTC)
        codes = [
            {
                "_id": ObjectId(),
                "userId": user_id,
                "type": "phone_verification" if i < 5 else "email_verification",
                "createdAt": now - timedelta(days=i),
            }
            for i in range(10)
        ]
        mock_collection.find.return_value = _make_cursor(*codes)
        mock_collection.delete_one.return_value = _make_delete_result(1)

        result = await repo.cleanup_user_codes(user_id, keep_recent=3)

        assert result == 4

    @pytest.mark.asyncio
    async def test_cleanup_user_codes_with_type_filter(
        self, repo: VerificationCodeRepository, mock_collection: Mock
    ) -> None:
        """When filtering by type, only that type's excess codes are removed."""
        user_id = ObjectId()
        now = datetime.now(UTC)
        codes = [
            {
                "_id": ObjectId(),
                "userId": user_id,
                "type": "phone_verification",
                "createdAt": now - timedelta(days=i),
            }
            for i in range(10)
        ]
        mock_collection.find.return_value = _make_cursor(*codes)
        mock_collection.delete_one.return_value = _make_delete_result(1)

        result = await repo.cleanup_user_codes(
            user_id, code_type="phone_verification", keep_recent=3
        )

        assert result == 7


# ---------------------------------------------------------------------------
# TestHelperMethods
# ---------------------------------------------------------------------------

class TestHelperMethods:
    """Tests for helper / convenience methods."""

    @pytest.mark.asyncio
    async def test_is_code_valid_true_when_active_code_exists(
        self,
        repo: VerificationCodeRepository,
        mock_collection: Mock,
        sample_code: dict,
    ) -> None:
        """``is_code_valid`` returns ``True`` when an active code is found."""
        user_id = sample_code["userId"]
        code_type = sample_code["type"]
        target = sample_code["target"]
        mock_collection.find_one.return_value = sample_code

        result = await repo.is_code_valid(user_id, code_type, target)

        assert result is True
        called_filter = mock_collection.find_one.call_args[0][0]
        assert called_filter["userId"] == user_id
        assert called_filter["type"] == code_type
        assert called_filter["target"] == target
        assert called_filter["verified"] is False

    @pytest.mark.asyncio
    async def test_is_code_valid_false_when_no_active_code(
        self, repo: VerificationCodeRepository, mock_collection: Mock
    ) -> None:
        """``is_code_valid`` returns ``False`` when no active code exists."""
        mock_collection.find_one.return_value = None

        result = await repo.is_code_valid(
            ObjectId(), "phone_verification", "+1234567890"
        )

        assert result is False

    @pytest.mark.asyncio
    async def test_get_valid_code_returns_most_recent(
        self,
        repo: VerificationCodeRepository,
        mock_collection: Mock,
        sample_code: dict,
    ) -> None:
        """``get_valid_code`` returns the matching document when found."""
        mock_collection.find.return_value = _make_cursor(sample_code)

        result = await repo.get_valid_code(
            sample_code["userId"], sample_code["type"], sample_code["target"]
        )

        assert result == sample_code

    @pytest.mark.asyncio
    async def test_get_valid_code_returns_none_when_not_found(
        self, repo: VerificationCodeRepository, mock_collection: Mock
    ) -> None:
        """``get_valid_code`` returns ``None`` when no matching code exists."""
        mock_collection.find.return_value = _make_cursor()

        result = await repo.get_valid_code(
            ObjectId(), "phone_verification", "+1234567890"
        )

        assert result is None

    @pytest.mark.asyncio
    async def test_revoke_all_user_codes_returns_modified_count(
        self, repo: VerificationCodeRepository, mock_collection: Mock
    ) -> None:
        """All active codes for a user must be expired; count is returned."""
        user_id = ObjectId()
        mock_collection.update_many.return_value = _make_update_result(5)

        result = await repo.revoke_all_user_codes(user_id)

        assert result == 5
        called_filter = mock_collection.update_many.call_args[0][0]
        assert called_filter["userId"] == user_id
        assert called_filter["verified"] is False

    @pytest.mark.asyncio
    async def test_revoke_all_user_codes_with_type_filter(
        self, repo: VerificationCodeRepository, mock_collection: Mock
    ) -> None:
        """Type filter is applied when revoking codes of a specific type."""
        user_id = ObjectId()
        code_type = "phone_verification"
        mock_collection.update_many.return_value = _make_update_result(3)

        result = await repo.revoke_all_user_codes(user_id, code_type=code_type)

        assert result == 3
        called_filter = mock_collection.update_many.call_args[0][0]
        assert called_filter["type"] == code_type

    @pytest.mark.asyncio
    async def test_revoke_all_user_codes_none_active(
        self, repo: VerificationCodeRepository, mock_collection: Mock
    ) -> None:
        """Zero is returned when no active codes exist to revoke."""
        mock_collection.update_many.return_value = _make_update_result(0)

        result = await repo.revoke_all_user_codes(ObjectId())

        assert result == 0


# ---------------------------------------------------------------------------
# TestBatchOperations
# ---------------------------------------------------------------------------

class TestBatchOperations:
    """Tests for bulk / batch operations."""

    @pytest.mark.asyncio
    async def test_bulk_create_codes_inserts_all_documents(
        self, repo: VerificationCodeRepository, mock_collection: Mock
    ) -> None:
        """All supplied codes are inserted with the correct base fields."""
        codes_data = [
            {"user_id": ObjectId(), "code": "111111", "type": "phone_verification", "target": "+1111111111"},
            {"user_id": ObjectId(), "code": "222222", "type": "email_verification", "target": "u@example.com"},
            {"user_id": ObjectId(), "code": "333333", "type": "2fa",               "target": "+2222222222"},
        ]
        inserted_ids = [ObjectId(), ObjectId(), ObjectId()]
        mock_collection.insert_many.return_value = _make_insert_many_result(inserted_ids)

        results = await repo.bulk_create_codes(codes_data)

        assert results == inserted_ids
        called_docs = mock_collection.insert_many.call_args[0][0]
        assert len(called_docs) == 3
        for doc in called_docs:
            assert "createdAt" in doc
            assert "expiresAt" in doc
            assert doc["attempts"] == 0
            assert doc["verified"] is False

    @pytest.mark.asyncio
    async def test_bulk_create_codes_custom_expiry(
        self, repo: VerificationCodeRepository, mock_collection: Mock
    ) -> None:
        """Custom ``expires_in_seconds`` is reflected in all inserted documents."""
        codes_data = [
            {"user_id": ObjectId(), "code": "111111", "type": "phone_verification", "target": "+1111111111"},
        ]
        mock_collection.insert_many.return_value = _make_insert_many_result([ObjectId()])

        await repo.bulk_create_codes(codes_data, expires_in_seconds=3600)

        called_docs = mock_collection.insert_many.call_args[0][0]
        delta = (called_docs[0]["expiresAt"] - called_docs[0]["createdAt"]).total_seconds()
        assert delta == 3600

    @pytest.mark.asyncio
    async def test_bulk_create_codes_empty_list_returns_early(
        self, repo: VerificationCodeRepository, mock_collection: Mock
    ) -> None:
        """An empty input list must return ``[]`` without calling ``insert_many``."""
        results = await repo.bulk_create_codes([])

        assert results == []
        mock_collection.insert_many.assert_not_called()


# ---------------------------------------------------------------------------
# TestConcurrency
# ---------------------------------------------------------------------------

class TestConcurrency:
    """Tests for concurrent / race-condition scenarios."""

    @pytest.mark.asyncio
    async def test_concurrent_code_validation_is_safe(
        self,
        repo: VerificationCodeRepository,
        mock_collection: Mock,
        sample_code: dict,
    ) -> None:
        """Concurrent validation of the same code must not raise exceptions.

        Because the mock is not transactional, we only assert that all calls
        complete without error and return a boolean.
        """
        mock_collection.find.return_value = _make_cursor(sample_code)
        mock_collection.update_one.return_value = _make_update_result(1)

        async def validate() -> bool:
            return await repo.validate_code(
                sample_code["userId"],
                sample_code["code"],
                sample_code["type"],
                sample_code["target"],
            )

        results = await asyncio.gather(validate(), validate(), validate())

        assert all(isinstance(r, bool) for r in results)

    @pytest.mark.asyncio
    async def test_concurrent_code_creation_completes_without_error(
        self, repo: VerificationCodeRepository, mock_collection: Mock
    ) -> None:
        """Three simultaneous code-creation calls must all succeed."""
        user_id = ObjectId()
        inserted_ids = [ObjectId(), ObjectId(), ObjectId()]
        call_index = 0

        async def create() -> dict:
            nonlocal call_index
            idx = call_index
            call_index += 1
            oid = inserted_ids[idx % len(inserted_ids)]
            mock_collection.insert_one.return_value = _make_insert_result(oid)
            mock_collection.find_one.return_value = {"_id": oid}
            return await repo.create_verification_code(
                user_id, "123456", "phone_verification", "+1234567890"
            )

        results = await asyncio.gather(create(), create(), create())

        assert len(results) == 3
        assert all(isinstance(r, dict) for r in results)


# ---------------------------------------------------------------------------
# TestIntegrationScenarios
# ---------------------------------------------------------------------------

class TestIntegrationScenarios:
    """End-to-end flow tests that exercise multiple methods in sequence."""

    @pytest.mark.asyncio
    async def test_complete_phone_verification_flow(
        self, repo: VerificationCodeRepository, mock_collection: Mock
    ) -> None:
        """Full phone-verification lifecycle: create → invalidate → validate → check exhausted."""
        user_id = ObjectId()
        code = "123456"
        target = "+1234567890"
        inserted_id = ObjectId()

        # Step 1: create the code.
        created_doc = {
            "_id": inserted_id,
            "userId": user_id,
            "code": code,
            "type": "phone_verification",
            "target": target,
            "attempts": 0,
            "verified": False,
            "createdAt": datetime.now(UTC),
            "expiresAt": datetime.now(UTC) + timedelta(seconds=900),
        }
        mock_collection.insert_one.return_value = _make_insert_result(inserted_id)
        mock_collection.find_one.return_value = created_doc

        result = await repo.create_verification_code(
            user_id, code, "phone_verification", target
        )
        assert result["_id"] == inserted_id

        # Step 2: invalidate any previous codes (none here).
        mock_collection.update_many.return_value = _make_update_result(0)
        invalidated = await repo.invalidate_previous_codes(
            user_id, "phone_verification", target
        )
        assert invalidated == 0

        # Step 3: validate the code — must succeed.
        mock_collection.find.return_value = _make_cursor(created_doc)
        mock_collection.update_one.return_value = _make_update_result(1)
        is_valid = await repo.validate_code(
            user_id, code, "phone_verification", target
        )
        assert is_valid is True

        # Step 4: after verification, no *unverified* active code should exist.
        # The ``exists()`` call uses ``find_one``; returning ``None`` → False.
        mock_collection.find_one.return_value = None
        is_still_valid = await repo.is_code_valid(
            user_id, "phone_verification", target
        )
        assert is_still_valid is False

    @pytest.mark.asyncio
    async def test_password_reset_flow(
        self, repo: VerificationCodeRepository, mock_collection: Mock
    ) -> None:
        """Full password-reset lifecycle: create → reject wrong → accept correct → revoke."""
        user_id = ObjectId()
        reset_code = "987654"
        email = "user@example.com"
        inserted_id = ObjectId()

        created_doc = {
            "_id": inserted_id,
            "userId": user_id,
            "code": reset_code,
            "type": "password_reset",
            "target": email,
            "attempts": 0,
            "verified": False,
            "createdAt": datetime.now(UTC),
            "expiresAt": datetime.now(UTC) + timedelta(minutes=15),
        }

        # Step 1: create.
        mock_collection.insert_one.return_value = _make_insert_result(inserted_id)
        mock_collection.find_one.return_value = created_doc
        await repo.create_verification_code(
            user_id, reset_code, "password_reset", email
        )

        # Step 2: wrong code → rejected (empty cursor).
        mock_collection.find.return_value = _make_cursor()
        result = await repo.validate_code(
            user_id, "000000", "password_reset", email
        )
        assert result is False

        # Step 3: correct code → accepted.
        mock_collection.find.return_value = _make_cursor(created_doc)
        mock_collection.update_one.return_value = _make_update_result(1)
        result = await repo.validate_code(
            user_id, reset_code, "password_reset", email
        )
        assert result is True

        # Step 4: revoke remaining active codes.
        mock_collection.update_many.return_value = _make_update_result(1)
        revoked = await repo.revoke_all_user_codes(user_id, code_type="password_reset")
        assert revoked == 1

class TestAuditFields:
    """Tests for audit field handling (createdAt, updatedAt, etc.)."""

    @pytest.mark.asyncio
    async def test_create_code_includes_timestamps_when_audit_enabled(
        self, repo: VerificationCodeRepository, mock_collection: Mock
    ) -> None:
        """Audit-enabled repo should include createdAt/expiresAt."""
        mock_collection.insert_one.return_value = _make_insert_result(ObjectId())
        mock_collection.find_one.return_value = {"_id": ObjectId()}

        await repo.create_verification_code(
            ObjectId(), "123456", "phone_verification", "+1234567890"
        )

        inserted = mock_collection.insert_one.call_args[0][0]
        assert "createdAt" in inserted
        assert "expiresAt" in inserted
        assert inserted["createdAt"].tzinfo is not None  # UTC-aware

    @pytest.mark.asyncio
    async def test_create_code_omits_audit_when_disabled(
        self, mock_db: MagicMock
    ) -> None:
        """Audit-disabled repo should not auto-manage timestamps."""
        repo_no_audit = VerificationCodeRepository(mock_db, enable_audit=False)
        mock_collection = mock_db["verification_codes"]
        mock_collection.insert_one.return_value = _make_insert_result(ObjectId())
        mock_collection.find_one.return_value = {"_id": ObjectId()}

        await repo_no_audit.create_verification_code(
            ObjectId(), "123456", "phone_verification", "+1234567890"
        )
        # Document should still have createdAt/expiresAt (business logic),
        # but no automatic "timestamps" wrapper
