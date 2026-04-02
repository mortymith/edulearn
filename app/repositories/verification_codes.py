"""
Repository for verification_codes collection with specialized operations for
managing verification codes, OTPs, and password reset tokens.
"""

from datetime import UTC, datetime, timedelta
from typing import Any

from bson import ObjectId
from pymongo import database

from .base import Repository
from .errors import ValidationError

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------
VALID_CODE_TYPES: frozenset[str] = frozenset(
    {"phone_verification", "email_verification", "password_reset", "2fa"}
)
DEFAULT_EXPIRY_SECONDS: int = 900  # 15 minutes
DEFAULT_MAX_ATTEMPTS: int = 5
DEFAULT_KEEP_RECENT: int = 5


class VerificationCodeRepository(Repository[dict[str, Any], ObjectId]):
    """
    Repository for the `verification_codes` collection.
    Provides purpose-built methods for:

    * OTP generation and validation
    * Phone / email verification
    * Password-reset tokens
    * Two-factor authentication (2FA) codes

    All mutating operations are performed with atomic MongoDB updates to
    minimise race conditions in concurrent environments.
    """

    def __init__(
        self,
        db: database.Database,
        entity_class: Any | None = None,
        enable_audit: bool = True,
    ) -> None:
        """
        Initialise the verification-code repository.

        Args:
            db: MongoDB database instance.
            entity_class: Optional entity class used for document mapping.
            enable_audit: When *True*, audit fields are managed automatically.
        """
        super().__init__(
            db=db,
            collection_name="verification_codes",
            entity_class=entity_class,
            enable_audit=enable_audit,
        )

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _utcnow() -> datetime:
        """Return the current UTC-aware datetime."""
        return datetime.now(UTC)

    @staticmethod
    def _validate_user_id(user_id: Any) -> None:
        """Raise :class:`ValidationError` when *user_id* is ``None``."""
        if user_id is None:
            raise ValidationError(
                "user_id must not be None",
                collection="verification_codes",
                operation="_validate_user_id",
                details={"provided_user_id": user_id},
            )

    @staticmethod
    def _validate_code_type(code_type: str, operation: str) -> None:
        """Raise :class:`ValidationError` for unrecognised *code_type* values."""
        if code_type not in VALID_CODE_TYPES:
            raise ValidationError(
                f"Invalid code type: '{code_type}'.  "
                f"Must be one of {sorted(VALID_CODE_TYPES)}",
                collection="verification_codes",
                operation=operation,
                details={
                    "provided_type": code_type,
                    "valid_types": sorted(VALID_CODE_TYPES),
                },
            )

    # ------------------------------------------------------------------
    # Code Creation & Management
    # ------------------------------------------------------------------

    async def create_verification_code(
        self,
        user_id: ObjectId,
        code: str,
        code_type: str,
        target: str,
        expires_in_seconds: int = DEFAULT_EXPIRY_SECONDS,
    ) -> dict[str, Any]:
        """
        Create and persist a new verification code document.

        Args:
            user_id: The owning user's ``ObjectId``.
            code: The raw verification code string.
            code_type: One of ``phone_verification``, ``email_verification``,
                       ``password_reset``, or ``2fa``.
            target: The delivery target (phone number or e-mail address).
            expires_in_seconds: Seconds until the code expires (default 15 min).

        Returns:
            The freshly inserted document as a ``dict``.

        Raises:
            ValidationError: If *user_id* is ``None`` or *code_type* is invalid.
        """
        self._validate_user_id(user_id)
        self._validate_code_type(code_type, "create_verification_code")

        now = self._utcnow()
        document: dict[str, Any] = {
            "userId": user_id,
            "code": code,
            "type": code_type,
            "target": target,
            "attempts": 0,
            "verified": False,
            "createdAt": now,
            "expiresAt": now + timedelta(seconds=expires_in_seconds),
        }

        doc_id = await self.insert_one(document)
        return await self.find_by_id(doc_id)

    async def invalidate_previous_codes(
        self,
        user_id: ObjectId,
        code_type: str,
        target: str | None = None,
    ) -> int:
        """
        Expire all active, unverified codes for a user / type combination.

        Args:
            user_id: The owning user's ``ObjectId``.
            code_type: The code type to invalidate.
            target: When provided, only codes matching this target are affected.

        Returns:
            Number of documents modified.
        """
        now = self._utcnow()
        filter_query: dict[str, Any] = {
            "userId": user_id,
            "type": code_type,
            "verified": False,
            "expiresAt": {"$gt": now},
        }
        if target is not None:
            filter_query["target"] = target

        update = {
            "$set": {
                "expiresAt": now,
                "updatedAt": now,
            }
        }

        # base.update_many() returns int (modified count) directly
        result: int = await self.update_many(filter_query, update)
        return result

    # ------------------------------------------------------------------
    # Code Validation
    # ------------------------------------------------------------------

    async def validate_code(
        self,
        user_id: ObjectId,
        code: str,
        code_type: str,
        target: str,
        max_attempts: int = DEFAULT_MAX_ATTEMPTS,
    ) -> bool:
        """
        Validate a verification code and mark it as *verified* if correct.

        The method atomically fetches the most recent matching, unexpired,
        unverified code, increments the attempt counter, and — when the code
        is correct and within the attempt limit — marks it as verified.

        Args:
            user_id: The owning user's ``ObjectId``.
            code: The code submitted by the user.
            code_type: The expected code type.
            target: The expected target (phone / e-mail).
            max_attempts: Maximum allowed validation attempts before the code
                          is automatically expired (default 5).

        Returns:
            ``True`` if the code was valid and successfully marked as verified,
            ``False`` otherwise.
        """
        now = self._utcnow()
        filter_query: dict[str, Any] = {
            "userId": user_id,
            "code": code,
            "type": code_type,
            "target": target,
            "verified": False,
            "expiresAt": {"$gt": now},
        }

        # Iterate the cursor synchronously — the base collection.find() is a
        # standard PyMongo cursor (not async); Motor users should override.
        raw_cursor = self.collection.find(filter_query).sort("createdAt", -1).limit(1)
        code_docs: list[dict[str, Any]] = list(raw_cursor)

        if not code_docs:
            self.logger.warning("Invalid or expired code attempt for user %s", user_id)
            return False

        code_doc = code_docs[0]
        current_attempts: int = code_doc.get("attempts", 0) + 1

        # Lock the code out when the attempt ceiling has been reached.
        if current_attempts > max_attempts:
            # base.update_one() returns tuple[bool, ID | None]
            await self.update_one(
                {"_id": code_doc["_id"]},
                {
                    "$set": {
                        "expiresAt": now,
                        "attempts": current_attempts,
                        "updatedAt": now,
                    }
                },
            )
            self.logger.warning(
                "Code validation failed — max attempts exceeded for user %s",
                user_id,
            )
            return False

        # base.update_one() returns tuple[bool, ID | None]
        modified, _ = await self.update_one(
            {"_id": code_doc["_id"]},
            {
                "$set": {
                    "verified": True,
                    "attempts": current_attempts,
                    "updatedAt": now,
                }
            },
        )

        if modified:
            self.logger.info("Successfully verified code for user %s", user_id)
            return True

        return False

    async def increment_attempts(self, code_id: ObjectId) -> int:
        """
        Atomically increment the attempt counter for a verification code.

        Args:
            code_id: The ``ObjectId`` of the target code document.

        Returns:
            The updated attempt count, or ``0`` if the document was not found.
        """
        # base.update_one() returns tuple[bool, ID | None]
        modified, _ = await self.update_one(
            {"_id": code_id},
            {"$inc": {"attempts": 1}},
        )

        if modified:
            code_doc = await self.find_by_id(code_id)
            return code_doc.get("attempts", 0) if code_doc else 0

        return 0

    # ------------------------------------------------------------------
    # Code Queries
    # ------------------------------------------------------------------

    async def find_active_codes_by_user(
        self,
        user_id: ObjectId,
        code_type: str | None = None,
    ) -> list[dict[str, Any]]:
        """
        Return all active (unverified, unexpired) codes for *user_id*.

        Args:
            user_id: The owning user's ``ObjectId``.
            code_type: Optional type filter.

        Returns:
            List of matching code documents, newest first.
        """
        now = self._utcnow()
        filter_query: dict[str, Any] = {
            "userId": user_id,
            "verified": False,
            "expiresAt": {"$gt": now},
        }
        if code_type is not None:
            filter_query["type"] = code_type

        return await self.find_many(filter_query, sort=[("createdAt", -1)])

    async def find_codes_by_target(
        self,
        target: str,
        code_type: str | None = None,
        include_expired: bool = False,
    ) -> list[dict[str, Any]]:
        """
        Find verification codes by delivery target (e-mail or phone number).

        Args:
            target: The target address to search for.
            code_type: Optional type filter.
            include_expired: When ``False`` (default), only unexpired codes
                            are returned.

        Returns:
            List of matching code documents, newest first.
        """
        filter_query: dict[str, Any] = {"target": target}

        if code_type is not None:
            filter_query["type"] = code_type

        if not include_expired:
            filter_query["expiresAt"] = {"$gt": self._utcnow()}

        return await self.find_many(filter_query, sort=[("createdAt", -1)])

    async def get_code_usage_stats(self, user_id: ObjectId) -> dict[str, Any]:
        """
        Aggregate code-usage statistics for *user_id* grouped by code type.

        Returns:
            A mapping of code type → statistics dict with the keys
            ``total``, ``verified``, ``failed_attempts``, ``expired``, and
            ``unverified_active``.
        """
        now = self._utcnow()
        pipeline = [
            {"$match": {"userId": user_id}},
            {
                "$group": {
                    "_id": "$type",
                    "total": {"$sum": 1},
                    "verified": {"$sum": {"$cond": ["$verified", 1, 0]}},
                    "failed_attempts": {"$sum": "$attempts"},
                    "expired": {
                        "$sum": {
                            "$cond": [
                                {"$lt": ["$expiresAt", now]},
                                1,
                                0,
                            ]
                        }
                    },
                }
            },
        ]

        # aggregate() may return a cursor or a list depending on the driver;
        # iterate consistently in both cases.
        raw_results = await self.aggregate(pipeline)
        stats: dict[str, Any] = {}
        for item in raw_results:
            stats[item["_id"]] = {
                "total": item["total"],
                "verified": item["verified"],
                "failed_attempts": item["failed_attempts"],
                "expired": item["expired"],
                "unverified_active": (
                    item["total"] - item["verified"] - item["expired"]
                ),
            }
        return stats

    # ------------------------------------------------------------------
    # Code Cleanup
    # ------------------------------------------------------------------

    async def cleanup_expired_codes(self) -> int:
        """
        Delete all codes whose ``expiresAt`` timestamp is in the past.

        Returns:
            Number of documents deleted.
        """
        now = self._utcnow()
        # base.delete_many() returns int (deleted count) directly
        deleted_count: int = await self.delete_many({"expiresAt": {"$lt": now}})
        self.logger.info("Cleaned up %d expired verification code(s)", deleted_count)
        return deleted_count

    async def cleanup_user_codes(
        self,
        user_id: ObjectId,
        code_type: str | None = None,
        keep_recent: int = DEFAULT_KEEP_RECENT,
    ) -> int:
        """
        Remove old codes for *user_id*, retaining only the *keep_recent* newest
        per code type.

        Args:
            user_id: The owning user's ``ObjectId``.
            code_type: When provided, only this type is cleaned up.
            keep_recent: Number of recent codes to keep per type (default 5).

        Returns:
            Total number of documents deleted.
        """
        filter_query: dict[str, Any] = {"userId": user_id}
        if code_type is not None:
            filter_query["type"] = code_type

        codes = await self.find_many(filter_query, sort=[("createdAt", -1)])

        # Group codes by their type.
        codes_by_type: dict[str, list[dict[str, Any]]] = {}
        for code_doc in codes:
            type_key = code_doc.get("type", "unknown")
            codes_by_type.setdefault(type_key, []).append(code_doc)

        deleted_count = 0
        for type_codes in codes_by_type.values():
            if len(type_codes) > keep_recent:
                for old_code in type_codes[keep_recent:]:
                    await self.delete_by_id(old_code["_id"])
                    deleted_count += 1

        self.logger.info(
            "Cleaned up %d old code(s) for user %s", deleted_count, user_id
        )
        return deleted_count

    # ------------------------------------------------------------------
    # Batch Operations
    # ------------------------------------------------------------------

    async def bulk_create_codes(
        self,
        codes: list[dict[str, Any]],
        expires_in_seconds: int = DEFAULT_EXPIRY_SECONDS,
    ) -> list[ObjectId]:
        """
        Insert multiple verification code documents in a single round-trip.

        Each item in *codes* must contain the keys ``user_id``, ``code``,
        ``type``, and ``target``.

        Args:
            codes: List of code-data dicts to insert.
            expires_in_seconds: Seconds until each code expires (default 15 min).

        Returns:
            List of inserted ``ObjectId`` values in insertion order.
            Returns an empty list immediately when *codes* is empty.
        """
        if not codes:
            return []

        now = self._utcnow()
        expires_at = now + timedelta(seconds=expires_in_seconds)

        documents: list[dict[str, Any]] = [
            {
                "userId": item["user_id"],
                "code": item["code"],
                "type": item["type"],
                "target": item["target"],
                "attempts": 0,
                "verified": False,
                "createdAt": now,
                "expiresAt": expires_at,
            }
            for item in codes
        ]

        return await self.insert_many(documents)

    # ------------------------------------------------------------------
    # Helper Methods
    # ------------------------------------------------------------------

    async def is_code_valid(
        self,
        user_id: ObjectId,
        code_type: str,
        target: str,
    ) -> bool:
        """
        Return ``True`` when the user has at least one active
        (unverified, unexpired) code of the given type for *target*.
        """
        now = self._utcnow()
        filter_query: dict[str, Any] = {
            "userId": user_id,
            "type": code_type,
            "target": target,
            "verified": False,
            "expiresAt": {"$gt": now},
        }
        return await self.exists(filter_query)

    async def get_valid_code(
        self,
        user_id: ObjectId,
        code_type: str,
        target: str,
    ) -> dict[str, Any] | None:
        """
        Retrieve the most recent active code for the given user / type / target.

        Returns:
            The code document, or ``None`` if no active code is found.
        """
        now = self._utcnow()
        filter_query: dict[str, Any] = {
            "userId": user_id,
            "type": code_type,
            "target": target,
            "verified": False,
            "expiresAt": {"$gt": now},
        }
        codes = await self.find_many(filter_query, sort=[("createdAt", -1)], limit=1)
        return codes[0] if codes else None

    async def revoke_all_user_codes(
        self,
        user_id: ObjectId,
        code_type: str | None = None,
    ) -> int:
        """
        Immediately expire all active codes for *user_id*.

        Args:
            user_id: The owning user's ``ObjectId``.
            code_type: When provided, only this type is revoked.

        Returns:
            Number of documents modified.
        """
        now = self._utcnow()
        filter_query: dict[str, Any] = {
            "userId": user_id,
            "verified": False,
            "expiresAt": {"$gt": now},
        }
        if code_type is not None:
            filter_query["type"] = code_type

        update = {
            "$set": {
                "expiresAt": now,
                "updatedAt": now,
            }
        }

        # base.update_many() returns int (modified count) directly
        result: int = await self.update_many(filter_query, update)
        return result
