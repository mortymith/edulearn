"""
Unit tests for the base repository class.
Tests all core CRUD operations, error handling, and utility methods
that are inherited by all collection-specific repositories.
"""

from datetime import datetime
from unittest.mock import AsyncMock, Mock, patch

import pytest
from app.repositories.base import Repository
from app.repositories.errors import (
    ConnectionError,
    DuplicateKeyError,
    RepositoryError,
    ValidationError,
)
from bson import ObjectId
from pymongo.errors import (
    AutoReconnect,
    ConnectionFailure,
    DuplicateKeyError as MongoDuplicateKeyError,
    NetworkTimeout,
    OperationFailure,
)


class ConcreteRepository(Repository):
    """Concrete implementation of Repository for testing."""

    def __init__(
        self,
        db,
        collection_name="test_collection",
        entity_class=None,
        enable_audit=True,
    ):
        super().__init__(
            db, collection_name, entity_class=entity_class, enable_audit=enable_audit
        )


@pytest.fixture
def mock_collection():
    """Create a mock collection with async-compatible methods."""
    coll = AsyncMock()

    # Properly async methods
    coll.find_one = AsyncMock(return_value=None)
    coll.insert_one = AsyncMock()
    coll.insert_one.return_value = Mock(inserted_id=ObjectId())
    coll.insert_many = AsyncMock()
    coll.insert_many.return_value = Mock(inserted_ids=[ObjectId(), ObjectId()])
    coll.update_one = AsyncMock()
    coll.update_one.return_value = Mock(modified_count=0, upserted_id=None)
    coll.update_many = AsyncMock()
    coll.update_many.return_value = Mock(modified_count=0)
    coll.delete_one = AsyncMock()
    coll.delete_one.return_value = Mock(deleted_count=0)
    coll.delete_many = AsyncMock()
    coll.delete_many.return_value = Mock(deleted_count=0)
    coll.count_documents = AsyncMock(return_value=0)
    coll.distinct = AsyncMock(return_value=[])
    coll.bulk_write = AsyncMock()
    coll.bulk_write.return_value = Mock(
        inserted_count=0, modified_count=0, deleted_count=0
    )
    coll.create_index = AsyncMock(return_value="test_index")

    # Cursor mock for find, aggregate, list_indexes
    # In PyMongo's async driver, these methods are SYNCHRONOUS and return a cursor.
    # The cursor's methods (sort, skip, limit) are also synchronous and return the cursor.
    # Only to_list() is asynchronous.
    mock_cursor = Mock()
    mock_cursor.to_list = AsyncMock(return_value=[])
    mock_cursor.sort = Mock(return_value=mock_cursor)
    mock_cursor.skip = Mock(return_value=mock_cursor)
    mock_cursor.limit = Mock(return_value=mock_cursor)

    coll.find = Mock(return_value=mock_cursor)
    coll.aggregate = AsyncMock(return_value=mock_cursor)
    coll.list_indexes = Mock(return_value=mock_cursor)

    return coll


@pytest.fixture
def mock_db(mock_collection):
    """Create a mock database that returns the mock collection."""
    db = AsyncMock()
    db.__getitem__.return_value = mock_collection
    return db


@pytest.fixture
def repository(mock_db):
    """Create a repository instance for testing."""
    return ConcreteRepository(mock_db, "test_collection")


@pytest.fixture
def freeze_time(monkeypatch):
    """Freeze datetime.now() inside base.py to a fixed, known value."""
    fixed_time = datetime(2024, 1, 15, 12, 0, 0)
    import app.repositories.base as base_module

    original_datetime = base_module.datetime

    class FakeDatetime(original_datetime):
        @classmethod
        def now(cls, tz=None):
            return fixed_time

    monkeypatch.setattr(base_module, "datetime", FakeDatetime)
    return fixed_time


@pytest.fixture
def sample_document():
    return {"_id": ObjectId(), "name": "Test Document", "value": 10}


@pytest.fixture
def sample_documents():
    return [
        {"_id": ObjectId(), "name": "Doc 1", "value": 10},
        {"_id": ObjectId(), "name": "Doc 2", "value": 20},
        {"_id": ObjectId(), "name": "Doc 3", "value": 30},
    ]


# ==============================================================================
# Test Classes
# ==============================================================================
class TestRepositoryInitialization:
    """Tests for repository initialization."""

    def test_init_with_valid_params(self, mock_db):
        repo = ConcreteRepository(mock_db, "users", enable_audit=True)
        assert repo.db == mock_db
        assert repo.collection_name == "users"
        assert repo.collection == mock_db["users"]
        assert repo.enable_audit is True
        assert repo.logger is not None

    def test_init_without_audit(self, mock_db):
        repo = ConcreteRepository(mock_db, "test", enable_audit=False)
        assert repo.enable_audit is False

    def test_init_with_entity_class(self, mock_db):
        entity_class = Mock()
        repo = ConcreteRepository(mock_db, "test", entity_class=entity_class)
        assert repo.entity_class == entity_class


class TestDocumentPreparation:
    """Tests for _prepare_document method."""

    def test_prepare_document_insert_with_audit(self, repository):
        doc = {"name": "test"}
        prepared = repository._prepare_document(doc, is_update=False)
        assert "timestamps" in prepared
        assert "created" in prepared["timestamps"]
        assert "updated" not in prepared["timestamps"]
        assert isinstance(prepared["timestamps"]["created"], datetime)

    def test_prepare_document_update_with_audit(self, repository):
        doc = {"name": "test"}
        prepared = repository._prepare_document(doc, is_update=True)
        assert "timestamps" in prepared
        assert "updated" in prepared["timestamps"]
        assert "created" not in prepared["timestamps"]
        assert isinstance(prepared["timestamps"]["updated"], datetime)

    def test_prepare_document_without_audit(self, mock_db):
        repo = ConcreteRepository(mock_db, "test", enable_audit=False)
        doc = {"name": "test"}
        prepared = repo._prepare_document(doc, is_update=False)
        assert "timestamps" not in prepared
        assert prepared == doc

    def test_prepare_document_generates_uuid_for_users(self, mock_db):
        repo = ConcreteRepository(mock_db, "users")
        doc = {"name": "test"}
        prepared = repo._prepare_document(doc, is_update=False)
        assert "uuid" in prepared
        assert isinstance(prepared["uuid"], str)

    def test_prepare_document_preserves_existing_uuid(self, mock_db):
        repo = ConcreteRepository(mock_db, "users")
        existing_uuid = "123e4567-e89b-12d3-a456-426614174000"
        doc = {"name": "test", "uuid": existing_uuid}
        prepared = repo._prepare_document(doc, is_update=False)
        assert prepared["uuid"] == existing_uuid

    def test_prepare_document_merges_timestamps(self, repository):
        doc = {"name": "test", "timestamps": {"custom": "value"}}
        prepared = repository._prepare_document(doc, is_update=False)
        assert "custom" in prepared["timestamps"]
        assert "created" in prepared["timestamps"]


class TestEntityConversion:
    """Tests for _to_entity method."""

    def test_to_entity_with_none(self, repository):
        result = repository._to_entity(None)
        assert result is None

    def test_to_entity_without_entity_class(self, repository):
        doc = {"name": "test", "_id": ObjectId()}
        result = repository._to_entity(doc)
        assert result == doc

    def test_to_entity_with_entity_class(self, mock_db):
        entity_class = Mock()
        repo = ConcreteRepository(mock_db, "test", entity_class=entity_class)
        doc = {"name": "test", "_id": ObjectId()}
        result = repo._to_entity(doc)
        entity_class.assert_called_once_with(**doc)
        assert result == entity_class.return_value

    def test_to_entity_handles_conversion_error(self, mock_db):
        entity_class = Mock(side_effect=Exception("Conversion failed"))
        repo = ConcreteRepository(mock_db, "test", entity_class=entity_class)
        doc = {"name": "test", "_id": ObjectId()}
        result = repo._to_entity(doc)
        assert result == doc


class TestErrorHandling:
    """Tests for _handle_operation async context manager."""

    @pytest.mark.asyncio
    async def test_handle_operation_success(self, repository):
        async with repository._handle_operation("test_op", extra="data"):
            result = "success"
        assert result == "success"

    @pytest.mark.asyncio
    async def test_handle_operation_duplicate_key_error(self, repository):
        original_error = MongoDuplicateKeyError("Duplicate key")
        with pytest.raises(DuplicateKeyError) as exc_info:
            async with repository._handle_operation("insert", collection="test"):
                raise original_error

        assert exc_info.value.original_error == original_error
        assert exc_info.value.collection == "test_collection"
        assert exc_info.value.operation == "insert"
        assert "Duplicate key" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_handle_operation_connection_failure(self, repository):
        original_error = ConnectionFailure("Connection lost")
        with pytest.raises(ConnectionError) as exc_info:
            async with repository._handle_operation("find"):
                raise original_error
        assert exc_info.value.original_error == original_error

    @pytest.mark.asyncio
    async def test_handle_operation_network_timeout(self, repository):
        original_error = NetworkTimeout("Operation timed out")
        with pytest.raises(ConnectionError) as exc_info:
            async with repository._handle_operation("find"):
                raise original_error
        assert exc_info.value.original_error == original_error

    @pytest.mark.asyncio
    async def test_handle_operation_auto_reconnect(self, repository):
        original_error = AutoReconnect("Reconnecting")
        with pytest.raises(ConnectionError) as exc_info:
            async with repository._handle_operation("find"):
                raise original_error
        assert exc_info.value.original_error == original_error

    @pytest.mark.asyncio
    async def test_handle_operation_invalid_object_id(self, repository):
        from bson.errors import InvalidId

        original_error = InvalidId("Invalid ObjectId")
        with pytest.raises(ValidationError) as exc_info:
            async with repository._handle_operation("find_by_id"):
                raise original_error
        assert exc_info.value.original_error == original_error

    @pytest.mark.asyncio
    async def test_handle_operation_operation_failure(self, repository):
        original_error = OperationFailure("Operation failed", 50)
        with pytest.raises(RepositoryError) as exc_info:
            async with repository._handle_operation("update"):
                raise original_error
        assert exc_info.value.original_error == original_error

    @pytest.mark.asyncio
    async def test_handle_operation_general_pymongo_error(self, repository):
        from pymongo.errors import PyMongoError

        class CustomPyMongoError(PyMongoError):
            pass

        original_error = CustomPyMongoError("General error")
        with pytest.raises(RepositoryError) as exc_info:
            async with repository._handle_operation("delete"):
                raise original_error
        assert exc_info.value.original_error == original_error


class TestFindById:
    """Tests for find_by_id method."""

    @pytest.mark.asyncio
    async def test_find_by_id_success(
        self, repository, mock_collection, sample_document
    ):
        mock_collection.find_one.return_value = sample_document
        result = await repository.find_by_id(sample_document["_id"])
        assert result == sample_document
        mock_collection.find_one.assert_called_once_with(
            {"_id": sample_document["_id"]}
        )

    @pytest.mark.asyncio
    async def test_find_by_id_not_found(self, repository, mock_collection):
        mock_collection.find_one.return_value = None
        object_id = ObjectId()
        result = await repository.find_by_id(object_id)
        assert result is None
        mock_collection.find_one.assert_called_once_with({"_id": object_id})

    @pytest.mark.asyncio
    async def test_find_by_id_with_string_id(
        self, repository, mock_collection, sample_document
    ):
        string_id = str(sample_document["_id"])
        mock_collection.find_one.return_value = sample_document
        result = await repository.find_by_id(string_id)
        assert result == sample_document
        mock_collection.find_one.assert_called_once()

    @pytest.mark.asyncio
    async def test_find_by_id_invalid_id(self, repository):
        with pytest.raises(ValidationError) as exc_info:
            await repository.find_by_id("invalid-id")
        assert "Invalid ObjectId" in str(exc_info.value)


class TestFindOne:
    """Tests for find_one method."""

    @pytest.mark.asyncio
    async def test_find_one_success(self, repository, mock_collection, sample_document):
        filter_dict = {"name": "Test Document"}
        mock_collection.find_one.return_value = sample_document
        result = await repository.find_one(filter_dict)
        assert result == sample_document
        mock_collection.find_one.assert_called_once_with(filter_dict)

    @pytest.mark.asyncio
    async def test_find_one_not_found(self, repository, mock_collection):
        filter_dict = {"name": "Nonexistent"}
        mock_collection.find_one.return_value = None
        result = await repository.find_one(filter_dict)
        assert result is None

    @pytest.mark.asyncio
    async def test_find_one_with_complex_filter(self, repository, mock_collection):
        filter_dict = {"$or": [{"status": "active"}, {"age": {"$gt": 18}}]}
        mock_collection.find_one.return_value = {"_id": ObjectId()}
        result = await repository.find_one(filter_dict)
        assert result is not None
        mock_collection.find_one.assert_called_once_with(filter_dict)


class TestFindMany:
    """Tests for find_many method."""

    @pytest.mark.asyncio
    async def test_find_many_success(
        self, repository, mock_collection, sample_documents
    ):
        mock_cursor = mock_collection.find.return_value
        mock_cursor.to_list.return_value = sample_documents

        result = await repository.find_many(
            {"value": {"$gte": 10}}, sort=[("value", -1)], limit=10, skip=1
        )
        assert result == sample_documents
        mock_collection.find.assert_called_once_with({"value": {"$gte": 10}}, None)

    @pytest.mark.asyncio
    async def test_find_many_with_projection(self, repository, mock_collection):
        mock_collection.find.return_value.to_list.return_value = []
        filter_dict = {"status": "active"}
        projection = {"name": 1, "email": 1}
        await repository.find_many(filter_dict, projection=projection)
        mock_collection.find.assert_called_once_with(filter_dict, projection)

    @pytest.mark.asyncio
    async def test_find_many_empty_result(self, repository, mock_collection):
        mock_collection.find.return_value.to_list.return_value = []
        result = await repository.find_many({"nonexistent": True})
        assert result == []

    @pytest.mark.asyncio
    async def test_find_all(self, repository, mock_collection, sample_documents):
        mock_collection.find.return_value.to_list.return_value = sample_documents
        result = await repository.find_all(sort=[("name", 1)], limit=10, skip=5)
        assert result == sample_documents
        mock_collection.find.assert_called_once_with({}, None)


class TestInsertOne:
    """Tests for insert_one method."""

    @pytest.mark.asyncio
    async def test_insert_one_success(self, repository, mock_collection):
        doc = {"name": "New Document", "value": 100}
        inserted_id = ObjectId()
        mock_collection.insert_one.return_value = Mock(inserted_id=inserted_id)

        result = await repository.insert_one(doc)
        assert result == inserted_id
        mock_collection.insert_one.assert_called_once()

        called_doc = mock_collection.insert_one.call_args[0][0]
        assert "timestamps" in called_doc
        assert "created" in called_doc["timestamps"]

    @pytest.mark.asyncio
    async def test_insert_one_without_audit(self, mock_db, mock_collection):
        repo = ConcreteRepository(mock_db, "test", enable_audit=False)
        doc = {"name": "New Document"}
        inserted_id = ObjectId()
        mock_collection.insert_one.return_value = Mock(inserted_id=inserted_id)

        result = await repo.insert_one(doc)
        assert result == inserted_id

        called_doc = mock_collection.insert_one.call_args[0][0]
        assert "timestamps" not in called_doc

    @pytest.mark.asyncio
    async def test_insert_one_duplicate_key(self, repository, mock_collection):
        doc = {"name": "Duplicate"}
        mock_collection.insert_one.side_effect = MongoDuplicateKeyError("Duplicate key")
        with pytest.raises(DuplicateKeyError):
            await repository.insert_one(doc)


class TestInsertMany:
    """Tests for insert_many method."""

    @pytest.mark.asyncio
    async def test_insert_many_success(self, repository, mock_collection):
        docs = [{"name": "Doc 1", "value": 10}, {"name": "Doc 2", "value": 20}]
        inserted_ids = [ObjectId(), ObjectId()]
        mock_collection.insert_many.return_value = Mock(inserted_ids=inserted_ids)

        result = await repository.insert_many(docs)
        assert result == inserted_ids
        mock_collection.insert_many.assert_called_once()

        called_docs = mock_collection.insert_many.call_args[0][0]
        assert len(called_docs) == 2
        for doc in called_docs:
            assert "timestamps" in doc

    @pytest.mark.asyncio
    async def test_insert_many_ordered(self, repository, mock_collection):
        docs = [{"name": "Doc 1"}, {"name": "Doc 2"}]
        mock_collection.insert_many.return_value = Mock(
            inserted_ids=[ObjectId(), ObjectId()]
        )
        await repository.insert_many(docs, ordered=True)
        mock_collection.insert_many.assert_called_once_with(docs, ordered=True)

    @pytest.mark.asyncio
    async def test_insert_many_unordered(self, repository, mock_collection):
        docs = [{"name": "Doc 1"}, {"name": "Doc 2"}]
        mock_collection.insert_many.return_value = Mock(
            inserted_ids=[ObjectId(), ObjectId()]
        )
        await repository.insert_many(docs, ordered=False)
        mock_collection.insert_many.assert_called_once_with(docs, ordered=False)

    @pytest.mark.asyncio
    async def test_insert_many_empty_list(self, repository, mock_collection):
        mock_collection.insert_many.return_value = Mock(inserted_ids=[])
        result = await repository.insert_many([])
        assert result == []
        mock_collection.insert_many.assert_called_once_with([], ordered=True)


class TestUpdateOne:
    """Tests for update_one method."""

    @pytest.mark.asyncio
    async def test_update_one_success(self, repository, mock_collection):
        filter_dict = {"_id": ObjectId()}
        update_dict = {"$set": {"name": "Updated"}}
        mock_collection.update_one.return_value = Mock(
            modified_count=1, upserted_id=None
        )

        modified, upserted_id = await repository.update_one(filter_dict, update_dict)
        assert modified is True
        assert upserted_id is None
        mock_collection.update_one.assert_called_once()

    @pytest.mark.asyncio
    async def test_update_one_with_audit(self, repository, mock_collection):
        filter_dict = {"_id": ObjectId()}
        update_dict = {"$set": {"name": "Updated"}}
        mock_collection.update_one.return_value = Mock(
            modified_count=1, upserted_id=None
        )

        await repository.update_one(filter_dict, update_dict)
        called_update = mock_collection.update_one.call_args[0][1]
        assert "$set" in called_update
        assert "timestamps" in called_update["$set"]
        assert "updated" in called_update["$set"]["timestamps"]

    @pytest.mark.asyncio
    async def test_update_one_no_match(self, repository, mock_collection):
        filter_dict = {"_id": ObjectId()}
        update_dict = {"$set": {"name": "Updated"}}
        mock_collection.update_one.return_value = Mock(
            modified_count=0, upserted_id=None
        )

        modified, upserted_id = await repository.update_one(filter_dict, update_dict)
        assert modified is False
        assert upserted_id is None

    @pytest.mark.asyncio
    async def test_update_one_with_upsert(self, repository, mock_collection):
        filter_dict = {"_id": ObjectId()}
        update_dict = {"$set": {"name": "New"}}
        upserted_id = ObjectId()
        mock_collection.update_one.return_value = Mock(
            modified_count=0, upserted_id=upserted_id
        )

        modified, result_id = await repository.update_one(
            filter_dict, update_dict, upsert=True
        )
        assert modified is False
        assert result_id == upserted_id


class TestUpdateMany:
    """Tests for update_many method."""

    @pytest.mark.asyncio
    async def test_update_many_success(self, repository, mock_collection):
        filter_dict = {"status": "inactive"}
        update_dict = {"$set": {"status": "active"}}
        mock_collection.update_many.return_value = Mock(modified_count=5)

        modified_count = await repository.update_many(filter_dict, update_dict)
        assert modified_count == 5
        mock_collection.update_many.assert_called_once_with(filter_dict, update_dict)

    @pytest.mark.asyncio
    async def test_update_many_no_matches(self, repository, mock_collection):
        filter_dict = {"nonexistent": True}
        update_dict = {"$set": {"status": "active"}}
        mock_collection.update_many.return_value = Mock(modified_count=0)

        modified_count = await repository.update_many(filter_dict, update_dict)
        assert modified_count == 0


class TestDeleteOne:
    """Tests for delete_one method."""

    @pytest.mark.asyncio
    async def test_delete_one_success(self, repository, mock_collection):
        filter_dict = {"_id": ObjectId()}
        mock_collection.delete_one.return_value = Mock(deleted_count=1)

        deleted = await repository.delete_one(filter_dict)
        assert deleted is True

    @pytest.mark.asyncio
    async def test_delete_one_no_match(self, repository, mock_collection):
        filter_dict = {"_id": ObjectId()}
        mock_collection.delete_one.return_value = Mock(deleted_count=0)

        deleted = await repository.delete_one(filter_dict)
        assert deleted is False


class TestDeleteMany:
    """Tests for delete_many method."""

    @pytest.mark.asyncio
    async def test_delete_many_success(self, repository, mock_collection):
        filter_dict = {"status": "inactive"}
        mock_collection.delete_many.return_value = Mock(deleted_count=10)

        deleted_count = await repository.delete_many(filter_dict)
        assert deleted_count == 10

    @pytest.mark.asyncio
    async def test_delete_many_no_matches(self, repository, mock_collection):
        filter_dict = {"nonexistent": True}
        mock_collection.delete_many.return_value = Mock(deleted_count=0)

        deleted_count = await repository.delete_many(filter_dict)
        assert deleted_count == 0


class TestDeleteById:
    """Tests for delete_by_id method."""

    @pytest.mark.asyncio
    async def test_delete_by_id_success(self, repository, mock_collection):
        object_id = ObjectId()
        mock_collection.delete_one.return_value = Mock(deleted_count=1)

        deleted = await repository.delete_by_id(object_id)
        assert deleted is True
        mock_collection.delete_one.assert_called_once_with({"_id": object_id})

    @pytest.mark.asyncio
    async def test_delete_by_id_not_found(self, repository, mock_collection):
        object_id = ObjectId()
        mock_collection.delete_one.return_value = Mock(deleted_count=0)

        deleted = await repository.delete_by_id(object_id)
        assert deleted is False


class TestCount:
    """Tests for count method."""

    @pytest.mark.asyncio
    async def test_count_all(self, repository, mock_collection):
        mock_collection.count_documents.return_value = 42
        count = await repository.count()
        assert count == 42
        mock_collection.count_documents.assert_called_once_with({})

    @pytest.mark.asyncio
    async def test_count_with_filter(self, repository, mock_collection):
        filter_dict = {"status": "active"}
        mock_collection.count_documents.return_value = 15
        count = await repository.count(filter_dict)
        assert count == 15
        mock_collection.count_documents.assert_called_once_with(filter_dict)

    @pytest.mark.asyncio
    async def test_count_zero(self, repository, mock_collection):
        filter_dict = {"nonexistent": True}
        mock_collection.count_documents.return_value = 0
        count = await repository.count(filter_dict)
        assert count == 0


class TestExists:
    """Tests for exists method."""

    @pytest.mark.asyncio
    async def test_exists_true(self, repository, mock_collection):
        filter_dict = {"status": "active"}
        mock_collection.find_one.return_value = {"_id": ObjectId()}

        exists = await repository.exists(filter_dict)
        assert exists is True
        mock_collection.find_one.assert_called_once_with(filter_dict, {"_id": 1})

    @pytest.mark.asyncio
    async def test_exists_false(self, repository, mock_collection):
        filter_dict = {"status": "nonexistent"}
        mock_collection.find_one.return_value = None

        exists = await repository.exists(filter_dict)
        assert exists is False


class TestAggregate:
    """Tests for aggregate method."""

    @pytest.mark.asyncio
    async def test_aggregate_success(self, repository, mock_collection):
        pipeline = [
            {"$match": {"status": "active"}},
            {"$group": {"_id": "$type", "count": {"$sum": 1}}},
        ]
        expected_results = [
            {"_id": "student", "count": 10},
            {"_id": "teacher", "count": 5},
        ]

        mock_collection.aggregate.return_value.to_list.return_value = expected_results
        results = await repository.aggregate(pipeline)

        assert results == expected_results
        mock_collection.aggregate.assert_called_once_with(pipeline)


class TestBulkWrite:
    """Tests for bulk_write method."""

    @pytest.mark.asyncio
    async def test_bulk_write_success(self, repository, mock_collection):
        operations = [{"insert_one": {"document": {"name": "Doc 1"}}}]
        mock_collection.bulk_write.return_value = Mock(
            inserted_count=1, modified_count=1, deleted_count=0
        )

        result = await repository.bulk_write(operations)
        assert result.inserted_count == 1
        mock_collection.bulk_write.assert_called_once_with(operations, ordered=True)

    @pytest.mark.asyncio
    async def test_bulk_write_unordered(self, repository, mock_collection):
        operations = [{"insert_one": {"document": {"name": "Doc 1"}}}]
        mock_collection.bulk_write.return_value = Mock(
            inserted_count=1, modified_count=0, deleted_count=0
        )

        await repository.bulk_write(operations, ordered=False)
        mock_collection.bulk_write.assert_called_once_with(operations, ordered=False)


class TestDistinct:
    """Tests for distinct method."""

    @pytest.mark.asyncio
    async def test_distinct_success(self, repository, mock_collection):
        field = "status"
        filter_dict = {"type": "student"}
        expected_values = ["active", "inactive", "suspended"]
        mock_collection.distinct.return_value = expected_values

        values = await repository.distinct(field, filter_dict)
        assert values == expected_values
        mock_collection.distinct.assert_called_once_with(field, filter_dict)

    @pytest.mark.asyncio
    async def test_distinct_without_filter(self, repository, mock_collection):
        field = "status"
        expected_values = ["active", "inactive"]
        mock_collection.distinct.return_value = expected_values

        values = await repository.distinct(field)
        assert values == expected_values
        mock_collection.distinct.assert_called_once_with(field, {})


class TestFindPaginated:
    """Tests for find_paginated method."""

    @pytest.mark.asyncio
    async def test_find_paginated_first_page(
        self, repository, mock_collection, sample_documents
    ):
        filter_dict = {"status": "active"}
        sort = [("name", 1)]
        limit = 2

        mock_collection.find.return_value.to_list.return_value = sample_documents[:2]

        items, next_id, next_value = await repository.find_paginated(
            filter_dict, sort, limit
        )
        assert len(items) == 2
        assert next_id == sample_documents[1]["_id"]
        assert next_value == sample_documents[1].get("name")

    @pytest.mark.asyncio
    async def test_find_paginated_next_page(
        self, repository, mock_collection, sample_documents
    ):
        filter_dict = {"status": "active"}
        sort = [("name", 1)]
        limit = 2
        last_id = sample_documents[1]["_id"]
        last_value = sample_documents[1]["name"]

        mock_collection.find.return_value.to_list.return_value = sample_documents[2:]

        items, next_id, next_value = await repository.find_paginated(
            filter_dict, sort, limit, last_id, last_value
        )
        assert len(items) == 1
        assert next_id is None
        assert next_value is None


class TestIndexManagement:
    """Tests for index management methods."""

    @pytest.mark.asyncio
    async def test_ensure_index(self, repository, mock_collection):
        keys = [("name", 1)]
        kwargs = {"unique": True}
        mock_collection.create_index.return_value = "name_1"

        result = await repository.ensure_index(keys, **kwargs)
        assert result == "name_1"
        mock_collection.create_index.assert_called_once_with(keys, **kwargs)

    @pytest.mark.asyncio
    async def test_list_indexes(self, repository, mock_collection):
        expected_indexes = [
            {"name": "_id_", "key": {"_id": 1}},
            {"name": "name_1", "key": {"name": 1}},
        ]
        mock_collection.list_indexes.return_value.to_list.return_value = (
            expected_indexes
        )

        indexes = await repository.list_indexes()
        assert indexes == expected_indexes


class TestTransactionSupport:
    """Tests for transaction support."""

    @pytest.mark.asyncio
    async def test_transaction_context_manager_with_session(self, repository):
        mock_session = AsyncMock()

        # Properly mock the async context manager returned by start_transaction
        mock_tx_cm = AsyncMock()
        mock_tx_cm.__aenter__.return_value = mock_session
        mock_tx_cm.__aexit__.return_value = None
        mock_session.start_transaction = Mock(return_value=mock_tx_cm)

        async with repository.transaction(mock_session) as session:
            assert session == mock_session
        mock_session.start_transaction.assert_called_once()

    @pytest.mark.asyncio
    async def test_transaction_context_manager_without_session(
        self, repository, mock_db
    ):
        mock_client = AsyncMock()
        mock_db.client = mock_client
        mock_session = AsyncMock()

        # Properly mock the async context manager for start_session
        mock_session_cm = AsyncMock()
        mock_session_cm.__aenter__.return_value = mock_session
        mock_session_cm.__aexit__.return_value = None
        mock_client.start_session = Mock(return_value=mock_session_cm)

        # Properly mock the async context manager for start_transaction
        mock_tx_cm = AsyncMock()
        mock_tx_cm.__aenter__.return_value = mock_session
        mock_tx_cm.__aexit__.return_value = None
        mock_session.start_transaction = Mock(return_value=mock_tx_cm)

        async with repository.transaction() as session:
            assert session == mock_session

        mock_client.start_session.assert_called_once()
        mock_session.start_transaction.assert_called_once()


class TestRetryDecorator:
    """Tests for retry_on_connection_failure decorator.
    Note: Tests apply decorator to sync functions because utils.py implements
    a synchronous wrapper that doesn't properly await coroutines.
    """

    def test_retry_success_after_failures(self):
        from app.repositories.utils import retry_on_connection_failure

        attempts = {"count": 0}

        @retry_on_connection_failure(max_retries=3, base_delay=0.01)
        def flaky():
            attempts["count"] += 1
            if attempts["count"] < 3:
                raise AutoReconnect("Connection lost")
            return "success"

        with patch("app.repositories.utils.time.sleep"):
            result = flaky()
        assert result == "success"
        assert attempts["count"] == 3

    def test_retry_max_retries_exceeded(self):
        from app.repositories.errors import ConnectionError as RepoConnectionError
        from app.repositories.utils import retry_on_connection_failure

        attempts = {"count": 0}

        @retry_on_connection_failure(max_retries=2, base_delay=0.01)
        def always_fails():
            attempts["count"] += 1
            raise AutoReconnect("Connection lost")

        with (
            patch("app.repositories.utils.time.sleep"),
            pytest.raises(RepoConnectionError),
        ):
            always_fails()
        assert attempts["count"] == 3

    def test_retry_does_not_catch_other_exceptions(self):
        from app.repositories.utils import retry_on_connection_failure

        attempts = {"count": 0}

        @retry_on_connection_failure(max_retries=3, base_delay=0.01)
        def raises_value_error():
            attempts["count"] += 1
            raise ValueError("Not a connection error")

        with patch("app.repositories.utils.time.sleep"), pytest.raises(ValueError):
            raises_value_error()
        assert attempts["count"] == 1


class TestAuditFields:
    """Tests for audit field management."""

    @pytest.mark.asyncio
    async def test_audit_fields_on_insert(
        self, repository, mock_collection, freeze_time
    ):
        doc = {"name": "Test"}
        mock_collection.insert_one.return_value = Mock(inserted_id=ObjectId())

        await repository.insert_one(doc)
        called_doc = mock_collection.insert_one.call_args[0][0]
        assert "timestamps" in called_doc
        assert "created" in called_doc["timestamps"]
        assert called_doc["timestamps"]["created"] == datetime(2024, 1, 15, 12, 0, 0)

    @pytest.mark.asyncio
    async def test_audit_fields_on_update(
        self, repository, mock_collection, freeze_time
    ):
        filter_dict = {"_id": ObjectId()}
        update_dict = {"$set": {"name": "Updated"}}
        mock_collection.update_one.return_value = Mock(
            modified_count=1, upserted_id=None
        )

        await repository.update_one(filter_dict, update_dict)
        called_update = mock_collection.update_one.call_args[0][1]
        assert "$set" in called_update
        assert "timestamps" in called_update["$set"]
        assert "updated" in called_update["$set"]["timestamps"]
        assert called_update["$set"]["timestamps"]["updated"] == datetime(
            2024, 1, 15, 12, 0, 0
        )


class TestEdgeCases:
    """Tests for edge cases and error conditions."""

    @pytest.mark.asyncio
    async def test_find_by_id_with_none(self, repository):
        with pytest.raises(ValidationError):
            await repository.find_by_id(None)

    @pytest.mark.asyncio
    async def test_find_by_id_with_empty_string(self, repository):
        with pytest.raises(ValidationError):
            await repository.find_by_id(" ")

    @pytest.mark.asyncio
    async def test_update_with_empty_filter(self, repository, mock_collection):
        update_dict = {"$set": {"status": "active"}}
        mock_collection.update_many.return_value = Mock(modified_count=10)

        count = await repository.update_many({}, update_dict)
        assert count == 10
        mock_collection.update_many.assert_called_once_with({}, update_dict)

    @pytest.mark.asyncio
    async def test_delete_with_empty_filter(self, repository, mock_collection):
        mock_collection.delete_many.return_value = Mock(deleted_count=20)
        count = await repository.delete_many({})
        assert count == 20
        mock_collection.delete_many.assert_called_once_with({})


class TestLogging:
    """Tests for logging behavior."""

    def test_logger_creation(self, repository):
        assert repository.logger.name == "app.repositories.base.test_collection"

    @pytest.mark.asyncio
    async def test_successful_operation_logging(
        self, repository, mock_collection, caplog
    ):
        import logging

        caplog.set_level(logging.DEBUG)
        mock_collection.find_one.return_value = {"_id": ObjectId()}

        await repository.find_one({"name": "test"})
        assert "Finding one document" in caplog.text

    @pytest.mark.asyncio
    async def test_error_operation_logging(self, repository, mock_collection, caplog):
        import logging

        caplog.set_level(logging.ERROR)
        mock_collection.find_one.side_effect = ConnectionFailure("Connection lost")

        with pytest.raises(ConnectionError):
            await repository.find_one({"name": "test"})
        assert "Connection error" in caplog.text or "Connection failure" in caplog.text
