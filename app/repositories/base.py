"""
Abstract base repository with common CRUD operations and connection management.
"""

import logging
import uuid
from abc import ABC
from collections.abc import Callable
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Any, Generic, TypeVar

import pymongo
from bson import errors as bson_errors
from pymongo import results
from pymongo.asynchronous.collection import AsyncCollection
from pymongo.asynchronous.database import AsyncDatabase
from pymongo.errors import (
    AutoReconnect,
    BulkWriteError,
    ConnectionFailure,
    DuplicateKeyError as MongoDuplicateKeyError,
    NetworkTimeout,
    OperationFailure,
    PyMongoError,
    ServerSelectionTimeoutError,
)

from .errors import (
    BulkOperationError,
    ConnectionError,
    DuplicateKeyError,
    RepositoryError,
    TransactionError,
    ValidationError,
)
from .utils import retry_on_connection_failure, validate_object_id

# Type variables for generic repository
T = TypeVar("T")  # Entity type
ID = TypeVar("ID")  # ID type (ObjectId, str, etc.)
logger = logging.getLogger(__name__)


class Repository(ABC, Generic[T, ID]):
    """
    Abstract base repository with common database operations.
    This class provides a foundation for all collection-specific repositories
    with built-in error handling, logging, and connection management.
    """

    def __init__(
        self,
        db: AsyncDatabase,
        collection_name: str,
        entity_class: Callable | None = None,
        enable_audit: bool = True,
    ):
        """
        Initialize repository with database connection.

        Args:
            db: MongoDB database instance
            collection_name: Name of the collection
            entity_class: Optional class for document mapping
            enable_audit: Enable automatic audit field management
        """
        self.db: AsyncDatabase = db
        self.collection_name = collection_name
        self.collection: AsyncCollection = db[collection_name]
        self.entity_class = entity_class
        self.enable_audit = enable_audit
        self.logger = logging.getLogger(f"{__name__}.{collection_name}")

        # Cache indexes for validation
        self._indexes = None

    @asynccontextmanager
    async def _handle_operation(self, operation: str, **context):
        """
        Context manager for consistent error handling across operations.

        Args:
            operation: Name of the operation being performed
            **context: Additional context for error reporting
        """
        try:
            yield
        except MongoDuplicateKeyError as e:
            self.logger.error(f"Duplicate key error in {operation}: {e}", exc_info=True)
            raise DuplicateKeyError(
                f"Duplicate key violation in {self.collection_name}",
                original_error=e,
                collection=self.collection_name,
                operation=operation,
                details=context,
            ) from e
        except (
            ConnectionFailure,
            AutoReconnect,
            NetworkTimeout,
            ServerSelectionTimeoutError,
        ) as e:
            self.logger.error(f"Connection error in {operation}: {e}", exc_info=True)
            raise ConnectionError(
                f"Database connection failed during {operation}",
                original_error=e,
                collection=self.collection_name,
                operation=operation,
                details=context,
            ) from e
        except OperationFailure as e:
            self.logger.error(f"Operation failed in {operation}: {e}", exc_info=True)
            raise RepositoryError(
                f"Operation failed in {self.collection_name}",
                original_error=e,
                collection=self.collection_name,
                operation=operation,
                details=context,
            ) from e
        except bson_errors.InvalidId as e:
            self.logger.error(f"Invalid ObjectId in {operation}: {e}", exc_info=True)
            raise ValidationError(
                "Invalid ObjectId format",
                original_error=e,
                collection=self.collection_name,
                operation=operation,
                details=context,
            ) from e
        except PyMongoError as e:
            self.logger.error(
                f"Unexpected MongoDB error in {operation}: {e}", exc_info=True
            )
            raise RepositoryError(
                f"Unexpected database error in {self.collection_name}",
                original_error=e,
                collection=self.collection_name,
                operation=operation,
                details=context,
            ) from e

    def _prepare_document(
        self, document: dict[str, Any], is_update: bool = False
    ) -> dict[str, Any]:
        """
        Prepare document for insertion/update with audit fields.

        Args:
            document: Raw document data
            is_update: Whether this is an update operation

        Returns:
            Prepared document
        """
        if not self.enable_audit:
            return document

        now = datetime.now()

        if is_update:
            # For updates, ensure timestamps.updated is set
            if "timestamps" not in document:
                document["timestamps"] = {}
            document["timestamps"]["updated"] = now
        else:
            # For inserts, ensure required audit fields
            if "timestamps" not in document:
                document["timestamps"] = {}
            document["timestamps"]["created"] = now

            # Generate UUID if not present and collection typically uses it
            if "uuid" not in document and self.collection_name in [
                "users",
                "courses",
                "resources",
            ]:
                document["uuid"] = str(uuid.uuid4())

        return document

    def _to_entity(self, document: dict[str, Any] | None) -> T | None:
        """
        Convert MongoDB document to entity object.

        Args:
            document: Raw MongoDB document

        Returns:
            Entity instance or None
        """
        if document is None:
            return None

        if self.entity_class:
            try:
                return self.entity_class(**document)
            except Exception as e:
                self.logger.error(f"Failed to convert document to entity: {e}")
                # Return raw document as fallback
                return document  # type: ignore

        return document  # type: ignore

    # ==================== Core CRUD Operations ====================

    @retry_on_connection_failure(max_retries=3)
    async def find_by_id(self, id: ID) -> T | None:
        """
        Find a document by its ID.

        Args:
            id: Document ID (ObjectId, string, or UUID)

        Returns:
            Entity or None if not found
        """
        async with self._handle_operation("find_by_id", id=id):
            object_id = validate_object_id(id)

            self.logger.debug(f"Finding document by ID: {id}")
            document = await self.collection.find_one({"_id": object_id})

            if document:
                self.logger.debug(f"Found document with ID: {id}")
            else:
                self.logger.debug(f"No document found with ID: {id}")

            return self._to_entity(document)

    @retry_on_connection_failure(max_retries=3)
    async def find_one(self, filter: dict[str, Any]) -> T | None:
        """
        Find a single document matching the filter.

        Args:
            filter: MongoDB filter query

        Returns:
            Entity or None if not found
        """
        async with self._handle_operation("find_one", filter=filter):
            self.logger.debug(f"Finding one document with filter: {filter}")
            document = await self.collection.find_one(filter)
            return self._to_entity(document)

    @retry_on_connection_failure(max_retries=3)
    async def find_many(
        self,
        filter: dict[str, Any],
        sort: list[tuple[str, int]] | None = None,
        limit: int | None = None,
        skip: int = 0,
        projection: dict[str, Any] | None = None,
    ) -> list[T]:
        """
        Find multiple documents matching the filter.

        Args:
            filter: MongoDB filter query
            sort: Sort specification [(field, direction), ...]
            limit: Maximum number of documents to return
            skip: Number of documents to skip
            projection: Fields to include/exclude

        Returns:
            List of entities
        """
        async with self._handle_operation("find_many", filter=filter):
            self.logger.debug(
                f"Finding documents with filter: {filter}, "
                f"sort={sort}, limit={limit}, skip={skip}"
            )

            cursor = self.collection.find(filter, projection)

            if sort:
                cursor = cursor.sort(sort)
            if skip:
                cursor = cursor.skip(skip)
            if limit:
                cursor = cursor.limit(limit)

            documents = await cursor.to_list(None)
            self.logger.debug(f"Found {len(documents)} documents")

            return [self._to_entity(doc) for doc in documents]

    @retry_on_connection_failure(max_retries=3)
    async def find_all(
        self,
        sort: list[tuple[str, int]] | None = None,
        limit: int | None = None,
        skip: int = 0,
    ) -> list[T]:
        """Find all documents in the collection."""
        return await self.find_many({}, sort=sort, limit=limit, skip=skip)

    @retry_on_connection_failure(max_retries=3)
    async def insert_one(self, document: dict[str, Any]) -> ID:
        """
        Insert a single document.

        Args:
            document: Document to insert

        Returns:
            ID of inserted document
        """
        async with self._handle_operation("insert_one", document=document):
            prepared = self._prepare_document(document, is_update=False)

            self.logger.debug(f"Inserting document: {prepared.get('_id')}")
            result = await self.collection.insert_one(prepared)

            self.logger.info(f"Inserted document with ID: {result.inserted_id}")
            return result.inserted_id  # type: ignore

    @retry_on_connection_failure(max_retries=3)
    async def insert_many(
        self, documents: list[dict[str, Any]], ordered: bool = True
    ) -> list[ID]:
        """
        Insert multiple documents.

        Args:
            documents: List of documents to insert
            ordered: Whether inserts should be ordered

        Returns:
            List of inserted IDs
        """
        async with self._handle_operation("insert_many", count=len(documents)):
            prepared = [
                self._prepare_document(doc, is_update=False) for doc in documents
            ]

            self.logger.debug(f"Inserting {len(prepared)} documents")
            result = await self.collection.insert_many(prepared, ordered=ordered)

            self.logger.info(f"Inserted {len(result.inserted_ids)} documents")
            return result.inserted_ids  # type: ignore

    @retry_on_connection_failure(max_retries=3)
    async def update_one(
        self, filter: dict[str, Any], update: dict[str, Any], upsert: bool = False
    ) -> tuple[bool, ID | None]:
        """
        Update a single document.

        Args:
            filter: Filter to find document
            update: Update operations
            upsert: Create document if it doesn't exist

        Returns:
            Tuple of (is_modified, upserted_id)
        """
        async with self._handle_operation("update_one", filter=filter):
            # Add audit fields for update
            if self.enable_audit:
                if "$set" in update:
                    audit_update = self._prepare_document(
                        update["$set"], is_update=True
                    )
                    update["$set"] = audit_update
                else:
                    # Create $set with audit fields
                    audit_update = self._prepare_document({}, is_update=True)
                    if audit_update:
                        update["$set"] = audit_update

            self.logger.debug(f"Updating document with filter: {filter}")
            result = await self.collection.update_one(filter, update, upsert=upsert)

            if result.modified_count:
                self.logger.info(f"Updated {result.modified_count} document(s)")
            elif result.upserted_id:
                self.logger.info(f"Upserted document with ID: {result.upserted_id}")

            return result.modified_count > 0, result.upserted_id

    @retry_on_connection_failure(max_retries=3)
    async def update_many(self, filter: dict[str, Any], update: dict[str, Any]) -> int:
        """
        Update multiple documents.

        Args:
            filter: Filter to find documents
            update: Update operations

        Returns:
            Number of documents modified
        """
        async with self._handle_operation("update_many", filter=filter):
            self.logger.debug(f"Updating documents with filter: {filter}")
            result = await self.collection.update_many(filter, update)

            self.logger.info(f"Updated {result.modified_count} document(s)")
            return result.modified_count

    @retry_on_connection_failure(max_retries=3)
    async def delete_one(self, filter: dict[str, Any]) -> bool:
        """
        Delete a single document.

        Args:
            filter: Filter to find document

        Returns:
            True if document was deleted
        """
        async with self._handle_operation("delete_one", filter=filter):
            self.logger.debug(f"Deleting document with filter: {filter}")
            result = await self.collection.delete_one(filter)

            if result.deleted_count:
                self.logger.info(f"Deleted {result.deleted_count} document(s)")

            return result.deleted_count > 0

    @retry_on_connection_failure(max_retries=3)
    async def delete_many(self, filter: dict[str, Any]) -> int:
        """
        Delete multiple documents.

        Args:
            filter: Filter to find documents

        Returns:
            Number of documents deleted
        """
        async with self._handle_operation("delete_many", filter=filter):
            self.logger.debug(f"Deleting documents with filter: {filter}")
            result = await self.collection.delete_many(filter)

            self.logger.info(f"Deleted {result.deleted_count} document(s)")
            return result.deleted_count

    @retry_on_connection_failure(max_retries=3)
    async def delete_by_id(self, id: ID) -> bool:
        """
        Delete a document by its ID.

        Args:
            id: Document ID

        Returns:
            True if document was deleted
        """
        object_id = validate_object_id(id)
        return await self.delete_one({"_id": object_id})

    @retry_on_connection_failure(max_retries=3)
    async def count(self, filter: dict[str, Any] | None = None) -> int:
        """
        Count documents matching filter.

        Args:
            filter: MongoDB filter query

        Returns:
            Number of documents
        """
        async with self._handle_operation("count", filter=filter):
            filter = filter or {}
            count = await self.collection.count_documents(filter)
            self.logger.debug(f"Count for filter {filter}: {count}")
            return count

    @retry_on_connection_failure(max_retries=3)
    async def exists(self, filter: dict[str, Any]) -> bool:
        """
        Check if any document matches the filter.

        Args:
            filter: MongoDB filter query

        Returns:
            True if at least one document exists
        """
        async with self._handle_operation("exists", filter=filter):
            # Optimized: find one with just _id projection
            doc = await self.collection.find_one(filter, {"_id": 1})
            return doc is not None

    # ==================== Aggregation Operations ====================

    @retry_on_connection_failure(max_retries=3)
    async def aggregate(self, pipeline: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """
        Execute an aggregation pipeline.

        Args:
            pipeline: MongoDB aggregation pipeline

        Returns:
            Aggregation results
        """
        async with self._handle_operation("aggregate", pipeline=pipeline):
            self.logger.debug("Executing aggregation pipeline")
            cursor = await self.collection.aggregate(pipeline)
            result = await cursor.to_list(None)
            self.logger.debug(f"Aggregation returned {len(result)} results")
            return result

    # ==================== Bulk Operations ====================

    @retry_on_connection_failure(max_retries=3)
    async def bulk_write(
        self, operations: list[dict[str, Any]], ordered: bool = True
    ) -> results.BulkWriteResult:
        """
        Execute bulk write operations.

        Args:
            operations: List of write operations
            ordered: Whether operations should be ordered

        Returns:
            BulkWriteResult
        """
        async with self._handle_operation("bulk_write", count=len(operations)):
            self.logger.debug(f"Executing {len(operations)} bulk operations")

            try:
                result = await self.collection.bulk_write(operations, ordered=ordered)
                self.logger.info(
                    f"Bulk write completed: "
                    f"inserted={result.inserted_count}, "
                    f"updated={result.modified_count}, "
                    f"deleted={result.deleted_count}"
                )
                return result
            except BulkWriteError as e:
                self.logger.error(f"Bulk write partial failure: {e.details}")
                raise BulkOperationError(
                    "Bulk write operation partially failed",
                    successful=e.details.get("nInserted", 0)
                    + e.details.get("nModified", 0)
                    + e.details.get("nRemoved", 0),
                    failed=len(operations)
                    - e.details.get("nInserted", 0)
                    - e.details.get("nModified", 0)
                    - e.details.get("nRemoved", 0),
                    errors=e.details.get("writeErrors", []),
                    collection=self.collection_name,
                    operation="bulk_write",
                ) from e

    # ==================== Index Management ====================

    async def ensure_index(self, keys, **kwargs):
        """Ensure an index exists."""
        async with self._handle_operation("ensure_index"):
            return await self.collection.create_index(keys, **kwargs)

    async def list_indexes(self):
        """List all indexes in the collection."""
        async with self._handle_operation("list_indexes"):
            return await self.collection.list_indexes().to_list(None)

    # ==================== Transaction Support ====================

    @asynccontextmanager
    async def transaction(self, session=None):
        """
        Context manager for transactions.

        Args:
            session: Optional existing session

        Yields:
            Session object
        """
        if session:
            # Use existing session
            async with session.start_transaction():
                yield session
        else:
            # Create new session and transaction
            async with self.db.client.start_session() as session:
                async with session.start_transaction():
                    try:
                        yield session
                    except Exception as e:
                        # Transaction will be aborted automatically
                        self.logger.error(f"Transaction failed: {e}")
                        raise TransactionError(
                            "Transaction failed",
                            original_error=e,
                            collection=self.collection_name,
                        ) from e

    # ==================== Cursor-based Pagination ====================

    async def find_paginated(
        self,
        filter: dict[str, Any],
        sort: list[tuple[str, int]],
        limit: int,
        last_id: ID | None = None,
        last_sort_value: Any | None = None,
    ) -> tuple[list[T], ID | None, Any | None]:
        """
        Paginated query using cursor-based pagination.

        Args:
            filter: MongoDB filter query
            sort: Sort specification [(field, direction), ...]
            limit: Number of items per page
            last_id: Last document ID from previous page
            last_sort_value: Last sort field value from previous page

        Returns:
            Tuple of (items, next_last_id, next_last_sort_value)
        """
        async with self._handle_operation("find_paginated"):
            # Build pagination filter
            if last_id and last_sort_value is not None:
                sort_field, sort_direction = sort[0]

                if sort_direction == pymongo.ASCENDING:
                    pagination_filter = {
                        "$or": [
                            {sort_field: {"$gt": last_sort_value}},
                            {
                                sort_field: last_sort_value,
                                "_id": {"$gt": validate_object_id(last_id)},
                            },
                        ]
                    }
                else:
                    pagination_filter = {
                        "$or": [
                            {sort_field: {"$lt": last_sort_value}},
                            {
                                sort_field: last_sort_value,
                                "_id": {"$gt": validate_object_id(last_id)},
                            },
                        ]
                    }

                # Combine with original filter
                combined_filter = {"$and": [filter, pagination_filter]}
            else:
                combined_filter = filter

            # Execute query
            items = (
                await self.collection.find(combined_filter)
                .sort(sort)
                .limit(limit)
                .to_list(None)
            )

            # Get next pagination values
            next_last_id = None
            next_last_value = None
            if items and len(items) == limit:
                last_item = items[-1]
                next_last_id = last_item["_id"]
                next_last_value = last_item.get(sort[0][0])

            return items, next_last_id, next_last_value

    # ==================== Distinct Values ====================

    @retry_on_connection_failure(max_retries=3)
    async def distinct(
        self, field: str, filter: dict[str, Any] | None = None
    ) -> list[Any]:
        """Get distinct values for a field."""
        async with self._handle_operation("distinct", field=field):
            return await self.collection.distinct(field, filter or {})
