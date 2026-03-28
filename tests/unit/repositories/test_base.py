"""
Unit tests for the base repository class.

Tests all core CRUD operations, error handling, and utility methods
that are inherited by all collection-specific repositories.
"""

from datetime import datetime
from unittest.mock import MagicMock, Mock, patch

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


# ==============================================================================
# Test Classes
# ==============================================================================


class TestRepositoryInitialization:
    """Tests for repository initialization."""

    def test_init_with_valid_params(self, mock_db):
        """Test repository initialization with valid parameters."""
        repo = ConcreteRepository(mock_db, "users", enable_audit=True)

        assert repo.db == mock_db
        assert repo.collection_name == "users"
        assert repo.collection == mock_db["users"]
        assert repo.enable_audit is True
        assert repo.logger is not None

    def test_init_without_audit(self, mock_db):
        """Test repository initialization with audit disabled."""
        repo = ConcreteRepository(mock_db, "test", enable_audit=False)

        assert repo.enable_audit is False

    def test_init_with_entity_class(self, mock_db):
        """Test repository initialization with entity class."""
        entity_class = Mock()
        # FIX 1 (usage): This now works because ConcreteRepository accepts entity_class.
        repo = ConcreteRepository(mock_db, "test", entity_class=entity_class)

        assert repo.entity_class == entity_class


class TestDocumentPreparation:
    """Tests for _prepare_document method."""

    def test_prepare_document_insert_with_audit(self, repository):
        """Test preparing document for insert with audit enabled."""
        doc = {"name": "test"}
        prepared = repository._prepare_document(doc, is_update=False)

        assert "timestamps" in prepared
        assert "created" in prepared["timestamps"]
        assert "updated" not in prepared["timestamps"]
        assert isinstance(prepared["timestamps"]["created"], datetime)

    def test_prepare_document_update_with_audit(self, repository):
        """Test preparing document for update with audit enabled."""
        doc = {"name": "test"}
        prepared = repository._prepare_document(doc, is_update=True)

        assert "timestamps" in prepared
        assert "updated" in prepared["timestamps"]
        assert "created" not in prepared["timestamps"]
        assert isinstance(prepared["timestamps"]["updated"], datetime)

    def test_prepare_document_without_audit(self, mock_db):
        """Test preparing document with audit disabled."""
        repo = ConcreteRepository(mock_db, "test", enable_audit=False)
        doc = {"name": "test"}
        prepared = repo._prepare_document(doc, is_update=False)

        assert "timestamps" not in prepared
        assert prepared == doc

    def test_prepare_document_generates_uuid_for_users(self, mock_db):
        """Test that UUID is generated for users collection."""
        repo = ConcreteRepository(mock_db, "users")
        doc = {"name": "test"}
        prepared = repo._prepare_document(doc, is_update=False)

        assert "uuid" in prepared
        assert isinstance(prepared["uuid"], str)

    def test_prepare_document_preserves_existing_uuid(self, mock_db):
        """Test that existing UUID is preserved."""
        repo = ConcreteRepository(mock_db, "users")
        existing_uuid = "123e4567-e89b-12d3-a456-426614174000"
        doc = {"name": "test", "uuid": existing_uuid}
        prepared = repo._prepare_document(doc, is_update=False)

        assert prepared["uuid"] == existing_uuid

    def test_prepare_document_merges_timestamps(self, repository):
        """Test that timestamps are merged with existing data."""
        doc = {"name": "test", "timestamps": {"custom": "value"}}
        prepared = repository._prepare_document(doc, is_update=False)

        assert "custom" in prepared["timestamps"]
        assert "created" in prepared["timestamps"]


class TestEntityConversion:
    """Tests for _to_entity method."""

    def test_to_entity_with_none(self, repository):
        """Test converting None to entity."""
        result = repository._to_entity(None)
        assert result is None

    def test_to_entity_without_entity_class(self, repository):
        """Test conversion without entity class."""
        doc = {"name": "test", "_id": ObjectId()}
        result = repository._to_entity(doc)

        assert result == doc

    def test_to_entity_with_entity_class(self, mock_db):
        """Test conversion with entity class."""
        entity_class = Mock()
        repo = ConcreteRepository(mock_db, "test", entity_class=entity_class)

        doc = {"name": "test", "_id": ObjectId()}
        result = repo._to_entity(doc)

        entity_class.assert_called_once_with(**doc)
        assert result == entity_class.return_value

    def test_to_entity_handles_conversion_error(self, mock_db):
        """Test that conversion errors are handled gracefully."""
        entity_class = Mock(side_effect=Exception("Conversion failed"))
        repo = ConcreteRepository(mock_db, "test", entity_class=entity_class)

        doc = {"name": "test", "_id": ObjectId()}
        result = repo._to_entity(doc)

        # Should return raw document as fallback
        assert result == doc


class TestErrorHandling:
    """Tests for _handle_operation context manager."""

    def test_handle_operation_success(self, repository):
        """Test successful operation through context manager."""
        with repository._handle_operation("test_op", extra="data"):
            result = "success"

        assert result == "success"

    def test_handle_operation_duplicate_key_error(self, repository, mock_collection):
        """Test handling of duplicate key error."""
        original_error = MongoDuplicateKeyError("Duplicate key")

        with (
            pytest.raises(DuplicateKeyError) as exc_info,
            repository._handle_operation("insert", collection="test"),
        ):
            raise original_error

        assert exc_info.value.original_error == original_error
        assert exc_info.value.collection == "test_collection"
        assert exc_info.value.operation == "insert"
        assert "Duplicate key" in str(exc_info.value)

    def test_handle_operation_connection_failure(self, repository):
        """Test handling of connection failure."""
        original_error = ConnectionFailure("Connection lost")

        with (
            pytest.raises(ConnectionError) as exc_info,
            repository._handle_operation("find"),
        ):
            raise original_error

        assert exc_info.value.original_error == original_error

    def test_handle_operation_network_timeout(self, repository):
        """Test handling of network timeout."""
        original_error = NetworkTimeout("Operation timed out")

        with (
            pytest.raises(ConnectionError) as exc_info,
            repository._handle_operation("find"),
        ):
            raise original_error

        assert exc_info.value.original_error == original_error

    def test_handle_operation_auto_reconnect(self, repository):
        """Test handling of auto-reconnect."""
        original_error = AutoReconnect("Reconnecting")

        with (
            pytest.raises(ConnectionError) as exc_info,
            repository._handle_operation("find"),
        ):
            raise original_error

        assert exc_info.value.original_error == original_error

    def test_handle_operation_invalid_object_id(self, repository):
        """Test handling of invalid ObjectId."""
        from bson.errors import InvalidId

        original_error = InvalidId("Invalid ObjectId")

        with (
            pytest.raises(ValidationError) as exc_info,
            repository._handle_operation("find_by_id"),
        ):
            raise original_error

        assert exc_info.value.original_error == original_error

    def test_handle_operation_operation_failure(self, repository):
        """Test handling of operation failure."""
        original_error = OperationFailure("Operation failed", 50)

        with (
            pytest.raises(RepositoryError) as exc_info,
            repository._handle_operation("update"),
        ):
            raise original_error

        assert exc_info.value.original_error == original_error

    def test_handle_operation_general_pymongo_error(self, repository):
        """Test handling of general PyMongo error."""
        from pymongo.errors import PyMongoError

        class CustomPyMongoError(PyMongoError):
            pass

        original_error = CustomPyMongoError("General error")

        with (
            pytest.raises(RepositoryError) as exc_info,
            repository._handle_operation("delete"),
        ):
            raise original_error

        assert exc_info.value.original_error == original_error


class TestFindById:
    """Tests for find_by_id method."""

    @pytest.mark.asyncio
    async def test_find_by_id_success(
        self, repository, mock_collection, sample_document
    ):
        """Test successful find by ID."""
        mock_collection.find_one.return_value = sample_document

        result = await repository.find_by_id(sample_document["_id"])

        assert result == sample_document
        mock_collection.find_one.assert_called_once_with(
            {"_id": sample_document["_id"]}
        )

    @pytest.mark.asyncio
    async def test_find_by_id_not_found(self, repository, mock_collection):
        """Test find by ID when document doesn't exist."""
        mock_collection.find_one.return_value = None
        object_id = ObjectId()

        result = await repository.find_by_id(object_id)

        assert result is None
        mock_collection.find_one.assert_called_once_with({"_id": object_id})

    @pytest.mark.asyncio
    async def test_find_by_id_with_string_id(
        self, repository, mock_collection, sample_document
    ):
        """Test find by ID with string ID."""
        string_id = str(sample_document["_id"])
        mock_collection.find_one.return_value = sample_document

        result = await repository.find_by_id(string_id)

        assert result == sample_document
        # Should convert string to ObjectId internally
        mock_collection.find_one.assert_called_once()

    @pytest.mark.asyncio
    async def test_find_by_id_invalid_id(self, repository):
        """Test find by ID with invalid ID format."""
        with pytest.raises(ValidationError) as exc_info:
            await repository.find_by_id("invalid-id")

        assert "Invalid ObjectId" in str(exc_info.value)


class TestFindOne:
    """Tests for find_one method."""

    @pytest.mark.asyncio
    async def test_find_one_success(self, repository, mock_collection, sample_document):
        """Test successful find one."""
        filter_dict = {"name": "Test Document"}
        mock_collection.find_one.return_value = sample_document

        result = await repository.find_one(filter_dict)

        assert result == sample_document
        mock_collection.find_one.assert_called_once_with(filter_dict)

    @pytest.mark.asyncio
    async def test_find_one_not_found(self, repository, mock_collection):
        """Test find one when no document matches."""
        filter_dict = {"name": "Nonexistent"}
        mock_collection.find_one.return_value = None

        result = await repository.find_one(filter_dict)

        assert result is None

    @pytest.mark.asyncio
    async def test_find_one_with_complex_filter(self, repository, mock_collection):
        """Test find one with complex filter."""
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
        """Test successful find many."""
        mock_cursor = MagicMock()
        mock_cursor.sort.return_value = mock_cursor
        mock_cursor.skip.return_value = mock_cursor
        mock_cursor.limit.return_value = mock_cursor
        mock_cursor.__iter__.return_value = iter(sample_documents)

        mock_collection.find.return_value = mock_cursor

        filter_dict = {"value": {"$gte": 10}}
        # FIX 4: limit raised to 10 so all 3 sample docs can be returned,
        # making `assert len(result) == 3` consistent with the mock data.
        result = await repository.find_many(
            filter_dict, sort=[("value", -1)], limit=10, skip=1
        )

        assert len(result) == 3
        assert result == sample_documents
        mock_collection.find.assert_called_once_with(filter_dict, None)

    @pytest.mark.asyncio
    async def test_find_many_with_projection(self, repository, mock_collection):
        """Test find many with projection."""
        mock_cursor = MagicMock()
        mock_cursor.__iter__.return_value = iter([])
        mock_collection.find.return_value = mock_cursor

        filter_dict = {"status": "active"}
        projection = {"name": 1, "email": 1}

        await repository.find_many(filter_dict, projection=projection)

        mock_collection.find.assert_called_once_with(filter_dict, projection)

    @pytest.mark.asyncio
    async def test_find_many_empty_result(self, repository, mock_collection):
        """Test find many with no results."""
        mock_cursor = MagicMock()
        mock_cursor.__iter__.return_value = iter([])
        mock_collection.find.return_value = mock_cursor

        result = await repository.find_many({"nonexistent": True})

        assert result == []

    @pytest.mark.asyncio
    async def test_find_all(self, repository, mock_collection, sample_documents):
        """Test find all method."""
        mock_cursor = MagicMock()
        mock_cursor.sort.return_value = mock_cursor
        mock_cursor.skip.return_value = mock_cursor
        mock_cursor.limit.return_value = mock_cursor
        mock_cursor.__iter__.return_value = iter(sample_documents)

        mock_collection.find.return_value = mock_cursor

        result = await repository.find_all(sort=[("name", 1)], limit=10, skip=5)

        assert len(result) == 3
        mock_collection.find.assert_called_once_with({}, None)


class TestInsertOne:
    """Tests for insert_one method."""

    @pytest.mark.asyncio
    async def test_insert_one_success(self, repository, mock_collection):
        """Test successful insert one."""
        doc = {"name": "New Document", "value": 100}
        inserted_id = ObjectId()
        mock_result = Mock()
        mock_result.inserted_id = inserted_id
        mock_collection.insert_one.return_value = mock_result

        result = await repository.insert_one(doc)

        assert result == inserted_id
        mock_collection.insert_one.assert_called_once()

        # Verify audit fields were added
        called_doc = mock_collection.insert_one.call_args[0][0]
        assert "timestamps" in called_doc
        assert "created" in called_doc["timestamps"]

    @pytest.mark.asyncio
    async def test_insert_one_without_audit(self, mock_db, mock_collection):
        """Test insert one with audit disabled."""
        repo = ConcreteRepository(mock_db, "test", enable_audit=False)
        doc = {"name": "New Document"}
        inserted_id = ObjectId()
        mock_result = Mock()
        mock_result.inserted_id = inserted_id
        mock_collection.insert_one.return_value = mock_result

        result = await repo.insert_one(doc)

        assert result == inserted_id

        # Verify no audit fields were added
        called_doc = mock_collection.insert_one.call_args[0][0]
        assert "timestamps" not in called_doc

    @pytest.mark.asyncio
    async def test_insert_one_duplicate_key(
        self, repository, mock_collection, mock_duplicate_key_error
    ):
        """Test insert one with duplicate key error."""
        doc = {"name": "Duplicate"}
        mock_collection.insert_one.side_effect = mock_duplicate_key_error

        with pytest.raises(DuplicateKeyError):
            await repository.insert_one(doc)


class TestInsertMany:
    """Tests for insert_many method."""

    @pytest.mark.asyncio
    async def test_insert_many_success(self, repository, mock_collection):
        """Test successful insert many."""
        docs = [
            {"name": "Doc 1", "value": 10},
            {"name": "Doc 2", "value": 20},
            {"name": "Doc 3", "value": 30},
        ]
        inserted_ids = [ObjectId(), ObjectId(), ObjectId()]
        mock_result = Mock()
        mock_result.inserted_ids = inserted_ids
        mock_collection.insert_many.return_value = mock_result

        result = await repository.insert_many(docs)

        assert result == inserted_ids
        mock_collection.insert_many.assert_called_once()

        # Verify audit fields were added to each document
        called_docs = mock_collection.insert_many.call_args[0][0]
        assert len(called_docs) == 3
        for doc in called_docs:
            assert "timestamps" in doc
            assert "created" in doc["timestamps"]

    @pytest.mark.asyncio
    async def test_insert_many_ordered(self, repository, mock_collection):
        """Test insert many with ordered=True."""
        docs = [{"name": "Doc 1"}, {"name": "Doc 2"}]
        mock_collection.insert_many.return_value.inserted_ids = [ObjectId(), ObjectId()]

        await repository.insert_many(docs, ordered=True)

        mock_collection.insert_many.assert_called_once_with(docs, ordered=True)

    @pytest.mark.asyncio
    async def test_insert_many_unordered(self, repository, mock_collection):
        """Test insert many with ordered=False."""
        docs = [{"name": "Doc 1"}, {"name": "Doc 2"}]
        mock_collection.insert_many.return_value.inserted_ids = [ObjectId(), ObjectId()]

        await repository.insert_many(docs, ordered=False)

        mock_collection.insert_many.assert_called_once_with(docs, ordered=False)

    @pytest.mark.asyncio
    async def test_insert_many_empty_list(self, repository, mock_collection):
        """Test insert many with empty list.

        base.py does not short-circuit on empty input — it always calls
        collection.insert_many, so we assert it was called with an empty list.
        """
        mock_result = Mock()
        mock_result.inserted_ids = []
        mock_collection.insert_many.return_value = mock_result

        result = await repository.insert_many([])

        assert result == []
        mock_collection.insert_many.assert_called_once_with([], ordered=True)


class TestUpdateOne:
    """Tests for update_one method."""

    @pytest.mark.asyncio
    async def test_update_one_success(self, repository, mock_collection):
        """Test successful update one."""
        filter_dict = {"_id": ObjectId()}
        update_dict = {"$set": {"name": "Updated"}}
        mock_result = Mock()
        mock_result.modified_count = 1
        mock_result.upserted_id = None
        mock_collection.update_one.return_value = mock_result

        modified, upserted_id = await repository.update_one(filter_dict, update_dict)

        assert modified is True
        assert upserted_id is None
        mock_collection.update_one.assert_called_once()

    @pytest.mark.asyncio
    async def test_update_one_with_audit(self, repository, mock_collection):
        """Test update one adds audit timestamp."""
        filter_dict = {"_id": ObjectId()}
        update_dict = {"$set": {"name": "Updated"}}
        mock_result = Mock()
        mock_result.modified_count = 1
        mock_result.upserted_id = None
        mock_collection.update_one.return_value = mock_result

        await repository.update_one(filter_dict, update_dict)

        # Verify audit timestamp was added
        called_update = mock_collection.update_one.call_args[0][1]
        assert "$set" in called_update
        assert "timestamps" in called_update["$set"]
        assert "updated" in called_update["$set"]["timestamps"]

    @pytest.mark.asyncio
    async def test_update_one_no_match(self, repository, mock_collection):
        """Test update one with no matching document."""
        filter_dict = {"_id": ObjectId()}
        update_dict = {"$set": {"name": "Updated"}}
        mock_result = Mock()
        mock_result.modified_count = 0
        mock_result.upserted_id = None
        mock_collection.update_one.return_value = mock_result

        modified, upserted_id = await repository.update_one(filter_dict, update_dict)

        assert modified is False
        assert upserted_id is None

    @pytest.mark.asyncio
    async def test_update_one_with_upsert(self, repository, mock_collection):
        """Test update one with upsert creating new document."""
        filter_dict = {"_id": ObjectId()}
        update_dict = {"$set": {"name": "New"}}
        upserted_id = ObjectId()
        mock_result = Mock()
        mock_result.modified_count = 0
        mock_result.upserted_id = upserted_id
        mock_collection.update_one.return_value = mock_result

        modified, result_id = await repository.update_one(
            filter_dict, update_dict, upsert=True
        )

        assert modified is False
        assert result_id == upserted_id


class TestUpdateMany:
    """Tests for update_many method."""

    @pytest.mark.asyncio
    async def test_update_many_success(self, repository, mock_collection):
        """Test successful update many."""
        filter_dict = {"status": "inactive"}
        update_dict = {"$set": {"status": "active"}}
        mock_result = Mock()
        mock_result.modified_count = 5
        mock_collection.update_many.return_value = mock_result

        modified_count = await repository.update_many(filter_dict, update_dict)

        assert modified_count == 5
        mock_collection.update_many.assert_called_once_with(filter_dict, update_dict)

    @pytest.mark.asyncio
    async def test_update_many_no_matches(self, repository, mock_collection):
        """Test update many with no matching documents."""
        filter_dict = {"nonexistent": True}
        update_dict = {"$set": {"status": "active"}}
        mock_result = Mock()
        mock_result.modified_count = 0
        mock_collection.update_many.return_value = mock_result

        modified_count = await repository.update_many(filter_dict, update_dict)

        assert modified_count == 0


class TestDeleteOne:
    """Tests for delete_one method."""

    @pytest.mark.asyncio
    async def test_delete_one_success(self, repository, mock_collection):
        """Test successful delete one."""
        filter_dict = {"_id": ObjectId()}
        mock_result = Mock()
        mock_result.deleted_count = 1
        mock_collection.delete_one.return_value = mock_result

        deleted = await repository.delete_one(filter_dict)

        assert deleted is True

    @pytest.mark.asyncio
    async def test_delete_one_no_match(self, repository, mock_collection):
        """Test delete one with no matching document."""
        filter_dict = {"_id": ObjectId()}
        mock_result = Mock()
        mock_result.deleted_count = 0
        mock_collection.delete_one.return_value = mock_result

        deleted = await repository.delete_one(filter_dict)

        assert deleted is False


class TestDeleteMany:
    """Tests for delete_many method."""

    @pytest.mark.asyncio
    async def test_delete_many_success(self, repository, mock_collection):
        """Test successful delete many."""
        filter_dict = {"status": "inactive"}
        mock_result = Mock()
        mock_result.deleted_count = 10
        mock_collection.delete_many.return_value = mock_result

        deleted_count = await repository.delete_many(filter_dict)

        assert deleted_count == 10

    @pytest.mark.asyncio
    async def test_delete_many_no_matches(self, repository, mock_collection):
        """Test delete many with no matching documents."""
        filter_dict = {"nonexistent": True}
        mock_result = Mock()
        mock_result.deleted_count = 0
        mock_collection.delete_many.return_value = mock_result

        deleted_count = await repository.delete_many(filter_dict)

        assert deleted_count == 0


class TestDeleteById:
    """Tests for delete_by_id method."""

    @pytest.mark.asyncio
    async def test_delete_by_id_success(self, repository, mock_collection):
        """Test successful delete by ID."""
        object_id = ObjectId()
        mock_result = Mock()
        mock_result.deleted_count = 1
        mock_collection.delete_one.return_value = mock_result

        deleted = await repository.delete_by_id(object_id)

        assert deleted is True
        mock_collection.delete_one.assert_called_once_with({"_id": object_id})

    @pytest.mark.asyncio
    async def test_delete_by_id_not_found(self, repository, mock_collection):
        """Test delete by ID when document doesn't exist."""
        object_id = ObjectId()
        mock_result = Mock()
        mock_result.deleted_count = 0
        mock_collection.delete_one.return_value = mock_result

        deleted = await repository.delete_by_id(object_id)

        assert deleted is False


class TestCount:
    """Tests for count method."""

    @pytest.mark.asyncio
    async def test_count_all(self, repository, mock_collection):
        """Test count all documents."""
        mock_collection.count_documents.return_value = 42

        count = await repository.count()

        assert count == 42
        mock_collection.count_documents.assert_called_once_with({})

    @pytest.mark.asyncio
    # FIX 5: Renamed from `count_with_filter` → `test_count_with_filter`.
    # The missing `test_` prefix meant pytest silently skipped this test entirely.
    async def test_count_with_filter(self, repository, mock_collection):
        """Test count with filter."""
        filter_dict = {"status": "active"}
        mock_collection.count_documents.return_value = 15

        count = await repository.count(filter_dict)

        assert count == 15
        mock_collection.count_documents.assert_called_once_with(filter_dict)

    @pytest.mark.asyncio
    async def test_count_zero(self, repository, mock_collection):
        """Test count when no documents match."""
        filter_dict = {"nonexistent": True}
        mock_collection.count_documents.return_value = 0

        count = await repository.count(filter_dict)

        assert count == 0


class TestExists:
    """Tests for exists method."""

    @pytest.mark.asyncio
    async def test_exists_true(self, repository, mock_collection):
        """Test exists returns True when document exists."""
        filter_dict = {"status": "active"}
        mock_collection.find_one.return_value = {"_id": ObjectId()}

        exists = await repository.exists(filter_dict)

        assert exists is True
        mock_collection.find_one.assert_called_once_with(filter_dict, {"_id": 1})

    @pytest.mark.asyncio
    async def test_exists_false(self, repository, mock_collection):
        """Test exists returns False when no document exists."""
        filter_dict = {"status": "nonexistent"}
        mock_collection.find_one.return_value = None

        exists = await repository.exists(filter_dict)

        assert exists is False


class TestAggregate:
    """Tests for aggregate method."""

    @pytest.mark.asyncio
    async def test_aggregate_success(self, repository, mock_collection):
        """Test successful aggregation."""
        pipeline = [
            {"$match": {"status": "active"}},
            {"$group": {"_id": "$type", "count": {"$sum": 1}}},
        ]
        expected_results = [
            {"_id": "student", "count": 10},
            {"_id": "teacher", "count": 5},
        ]

        mock_cursor = MagicMock()
        mock_cursor.__iter__.return_value = iter(expected_results)
        mock_collection.aggregate.return_value = mock_cursor

        results = await repository.aggregate(pipeline)

        assert results == expected_results
        mock_collection.aggregate.assert_called_once_with(pipeline)


class TestBulkWrite:
    """Tests for bulk_write method."""

    @pytest.mark.asyncio
    async def test_bulk_write_success(self, repository, mock_collection):
        """Test successful bulk write."""
        operations = [
            {"insert_one": {"document": {"name": "Doc 1"}}},
            {
                "update_one": {
                    "filter": {"_id": ObjectId()},
                    "update": {"$set": {"name": "Updated"}},
                }
            },
            {"delete_one": {"filter": {"_id": ObjectId()}}},
        ]

        mock_result = Mock()
        mock_result.inserted_count = 1
        mock_result.modified_count = 1
        mock_result.deleted_count = 1
        mock_collection.bulk_write.return_value = mock_result

        result = await repository.bulk_write(operations)

        assert result.inserted_count == 1
        assert result.modified_count == 1
        assert result.deleted_count == 1
        mock_collection.bulk_write.assert_called_once_with(operations, ordered=True)

    @pytest.mark.asyncio
    async def test_bulk_write_unordered(self, repository, mock_collection):
        """Test bulk write with ordered=False."""
        operations = [{"insert_one": {"document": {"name": "Doc 1"}}}]
        mock_collection.bulk_write.return_value = Mock()

        await repository.bulk_write(operations, ordered=False)

        mock_collection.bulk_write.assert_called_once_with(operations, ordered=False)


class TestDistinct:
    """Tests for distinct method."""

    @pytest.mark.asyncio
    async def test_distinct_success(self, repository, mock_collection):
        """Test distinct values."""
        field = "status"
        filter_dict = {"type": "student"}
        expected_values = ["active", "inactive", "suspended"]
        mock_collection.distinct.return_value = expected_values

        values = await repository.distinct(field, filter_dict)

        assert values == expected_values
        mock_collection.distinct.assert_called_once_with(field, filter_dict)

    @pytest.mark.asyncio
    async def test_distinct_without_filter(self, repository, mock_collection):
        """Test distinct without filter."""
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
        """Test first page of paginated results."""
        filter_dict = {"status": "active"}
        sort = [("name", 1)]
        limit = 2

        mock_cursor = MagicMock()
        mock_cursor.sort.return_value = mock_cursor
        mock_cursor.limit.return_value = mock_cursor
        mock_cursor.__iter__.return_value = iter(sample_documents[:2])
        mock_collection.find.return_value = mock_cursor

        items, next_id, next_value = await repository.find_paginated(
            filter_dict, sort, limit
        )

        assert len(items) == 2
        assert next_id == sample_documents[1]["_id"]
        assert next_value == sample_documents[1].get("name")
        mock_collection.find.assert_called_once_with(filter_dict)

    @pytest.mark.asyncio
    async def test_find_paginated_next_page(
        self, repository, mock_collection, sample_documents
    ):
        """Test next page of paginated results."""
        filter_dict = {"status": "active"}
        sort = [("name", 1)]
        limit = 2
        last_id = sample_documents[1]["_id"]
        last_value = sample_documents[1]["name"]

        mock_cursor = MagicMock()
        mock_cursor.sort.return_value = mock_cursor
        mock_cursor.limit.return_value = mock_cursor
        mock_cursor.__iter__.return_value = iter(sample_documents[2:])
        mock_collection.find.return_value = mock_cursor

        items, next_id, next_value = await repository.find_paginated(
            filter_dict, sort, limit, last_id, last_value
        )

        assert len(items) == 1
        assert next_id is None  # No more items
        assert next_value is None

    @pytest.mark.asyncio
    async def test_find_paginated_last_page(
        self, repository, mock_collection, sample_documents
    ):
        """Test last page of paginated results (fewer items than limit → no next page)."""
        filter_dict = {"status": "active"}
        sort = [("name", 1)]
        limit = 5  # More than available items

        mock_cursor = MagicMock()
        mock_cursor.sort.return_value = mock_cursor
        mock_cursor.limit.return_value = mock_cursor
        mock_cursor.__iter__.return_value = iter(sample_documents)
        mock_collection.find.return_value = mock_cursor

        items, next_id, next_value = await repository.find_paginated(
            filter_dict, sort, limit
        )

        assert len(items) == 3
        assert next_id is None  # items < limit → no next page token
        assert next_value is None


class TestIndexManagement:
    """Tests for index management methods."""

    @pytest.mark.asyncio
    async def test_ensure_index(self, repository, mock_collection):
        """Test ensuring an index."""
        keys = [("name", 1)]
        kwargs = {"unique": True}
        mock_collection.create_index.return_value = "name_1"

        result = await repository.ensure_index(keys, **kwargs)

        assert result == "name_1"
        mock_collection.create_index.assert_called_once_with(keys, **kwargs)

    @pytest.mark.asyncio
    async def test_list_indexes(self, repository, mock_collection):
        """Test listing indexes."""
        expected_indexes = [
            {"name": "_id_", "key": {"_id": 1}},
            {"name": "name_1", "key": {"name": 1}, "unique": True},
        ]
        mock_cursor = MagicMock()
        mock_cursor.__iter__.return_value = iter(expected_indexes)
        mock_collection.list_indexes.return_value = mock_cursor

        indexes = await repository.list_indexes()

        assert indexes == expected_indexes


class TestTransactionSupport:
    """Tests for transaction support."""

    def test_transaction_context_manager_with_session(self, repository):
        """Test transaction with existing session."""
        mock_session = MagicMock()

        with repository.transaction(mock_session) as session:
            assert session == mock_session

        mock_session.start_transaction.assert_called_once()

    def test_transaction_context_manager_without_session(self, repository, mock_db):
        """Test transaction without existing session."""
        mock_client = MagicMock()
        mock_db.client = mock_client
        mock_session = MagicMock()
        mock_client.start_session.return_value.__enter__.return_value = mock_session

        with repository.transaction() as session:
            assert session == mock_session

        mock_client.start_session.assert_called_once()
        mock_session.start_transaction.assert_called_once()


class TestRetryDecorator:
    """Tests for retry_on_connection_failure decorator.

    Key findings from utils.py
    --------------------------
    1. The wrapper is SYNCHRONOUS (`def wrapper`, not `async def wrapper`).
       It calls `func(*args, **kwargs)` without await, so it only works
       correctly with synchronous functions.  When applied to the async
       repository methods it returns a coroutine object without executing it,
       meaning retries never fire through the normal `await repository.method()`
       path.

    2. It catches only raw pymongo errors: AutoReconnect, ConnectionFailure,
       NetworkTimeout.  It does NOT catch RepoConnectionError.

    3. sleep is called as `time.sleep(delay)` (import time, then time.sleep),
       so the correct patch target is "app.repositories.utils.time.sleep".

    4. Delay starts at base_delay and doubles each retry (exponential=True by
       default), capped at max_delay.  The first sleep uses the *doubled* value
       because `delay = min(delay * 2, max_delay)` runs before `time.sleep`.

    Tests therefore apply the decorator to plain synchronous functions so the
    retry loop actually executes.
    """

    def test_retry_success_after_failures(self):
        """Decorator retries a sync function and returns result on success."""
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
        """ConnectionError is raised after max_retries is exhausted."""
        from app.repositories.errors import ConnectionError as RepoConnectionError
        from app.repositories.utils import retry_on_connection_failure

        attempts = {"count": 0}

        @retry_on_connection_failure(max_retries=2, base_delay=0.01)
        def always_fails():
            attempts["count"] += 1
            raise AutoReconnect("Connection lost")

        with (
            patch("app.repositories.utils.time.sleep"),
            pytest.raises(RepoConnectionError) as exc_info,
        ):
            always_fails()

        # 1 initial attempt + 2 retries = 3 total calls
        assert attempts["count"] == 3
        assert "Connection failed after 2 retries" in str(exc_info.value)

    def test_retry_exponential_backoff(self):
        """sleep() is called with exponentially increasing delays."""
        from app.repositories.errors import ConnectionError as RepoConnectionError
        from app.repositories.utils import retry_on_connection_failure

        @retry_on_connection_failure(max_retries=3, base_delay=0.1, exponential=True)
        def always_fails():
            raise AutoReconnect("Connection lost")

        with (
            patch("app.repositories.utils.time.sleep") as mock_sleep,
            pytest.raises(RepoConnectionError),
        ):
            always_fails()

        # delay doubles before each sleep: 0.2, 0.4, 0.8
        assert mock_sleep.call_count == 3
        delays = [call[0][0] for call in mock_sleep.call_args_list]
        assert delays[0] == pytest.approx(0.2)
        assert delays[1] == pytest.approx(0.4)
        assert delays[2] == pytest.approx(0.8)

    def test_retry_no_backoff_when_exponential_false(self):
        """With exponential=False, sleep is called with the same delay each time."""
        from app.repositories.errors import ConnectionError as RepoConnectionError
        from app.repositories.utils import retry_on_connection_failure

        @retry_on_connection_failure(max_retries=3, base_delay=0.5, exponential=False)
        def always_fails():
            raise AutoReconnect("Connection lost")

        with (
            patch("app.repositories.utils.time.sleep") as mock_sleep,
            pytest.raises(RepoConnectionError),
        ):
            always_fails()

        delays = [call[0][0] for call in mock_sleep.call_args_list]
        assert all(d == pytest.approx(0.5) for d in delays)

    def test_retry_max_delay_cap(self):
        """Delay is capped at max_delay even with exponential backoff."""
        from app.repositories.errors import ConnectionError as RepoConnectionError
        from app.repositories.utils import retry_on_connection_failure

        @retry_on_connection_failure(
            max_retries=4, base_delay=1.0, max_delay=2.0, exponential=True
        )
        def always_fails():
            raise AutoReconnect("Connection lost")

        with (
            patch("app.repositories.utils.time.sleep") as mock_sleep,
            pytest.raises(RepoConnectionError),
        ):
            always_fails()

        delays = [call[0][0] for call in mock_sleep.call_args_list]
        assert all(d <= 2.0 for d in delays)

    def test_retry_catches_connection_failure(self):
        """Decorator retries on ConnectionFailure as well as AutoReconnect."""
        from app.repositories.errors import ConnectionError as RepoConnectionError
        from app.repositories.utils import retry_on_connection_failure

        @retry_on_connection_failure(max_retries=1, base_delay=0.01)
        def fails_with_connection_failure():
            raise ConnectionFailure("Lost connection")

        with (
            patch("app.repositories.utils.time.sleep"),
            pytest.raises(RepoConnectionError),
        ):
            fails_with_connection_failure()

    def test_retry_catches_network_timeout(self):
        """Decorator retries on NetworkTimeout."""
        from app.repositories.errors import ConnectionError as RepoConnectionError
        from app.repositories.utils import retry_on_connection_failure

        @retry_on_connection_failure(max_retries=1, base_delay=0.01)
        def fails_with_timeout():
            raise NetworkTimeout("Timed out")

        with (
            patch("app.repositories.utils.time.sleep"),
            pytest.raises(RepoConnectionError),
        ):
            fails_with_timeout()

    def test_retry_does_not_catch_other_exceptions(self):
        """Non-connection exceptions are not caught and propagate immediately."""
        from app.repositories.utils import retry_on_connection_failure

        attempts = {"count": 0}

        @retry_on_connection_failure(max_retries=3, base_delay=0.01)
        def raises_value_error():
            attempts["count"] += 1
            raise ValueError("Not a connection error")

        with patch("app.repositories.utils.time.sleep"), pytest.raises(ValueError):
            raises_value_error()

        # Should fail immediately with no retries
        assert attempts["count"] == 1

    def test_retry_zero_retries(self):
        """With max_retries=0 the function is called once and error is raised."""
        from app.repositories.errors import ConnectionError as RepoConnectionError
        from app.repositories.utils import retry_on_connection_failure

        attempts = {"count": 0}

        @retry_on_connection_failure(max_retries=0, base_delay=0.01)
        def always_fails():
            attempts["count"] += 1
            raise AutoReconnect("Connection lost")

        with (
            patch("app.repositories.utils.time.sleep") as mock_sleep,
            pytest.raises(RepoConnectionError),
        ):
            always_fails()

        assert attempts["count"] == 1
        assert mock_sleep.call_count == 0


class TestAuditFields:
    """Tests for audit field management."""

    @pytest.mark.asyncio
    async def test_audit_fields_on_insert(
        self, repository, mock_collection, freeze_time
    ):
        """Test audit fields are added on insert."""
        doc = {"name": "Test"}
        mock_collection.insert_one.return_value.inserted_id = ObjectId()

        await repository.insert_one(doc)

        called_doc = mock_collection.insert_one.call_args[0][0]
        assert "timestamps" in called_doc
        assert "created" in called_doc["timestamps"]
        # FIX 3b: Assert naive datetime to match base.py's datetime.now() (no tzinfo).
        assert called_doc["timestamps"]["created"] == datetime(2024, 1, 15, 12, 0, 0)

    @pytest.mark.asyncio
    async def test_audit_fields_on_update(
        self, repository, mock_collection, freeze_time
    ):
        """Test audit fields are added on update."""
        filter_dict = {"_id": ObjectId()}
        update_dict = {"$set": {"name": "Updated"}}
        mock_collection.update_one.return_value.modified_count = 1

        await repository.update_one(filter_dict, update_dict)

        called_update = mock_collection.update_one.call_args[0][1]
        assert "$set" in called_update
        assert "timestamps" in called_update["$set"]
        assert "updated" in called_update["$set"]["timestamps"]
        # FIX 3b: Assert naive datetime to match base.py's datetime.now() (no tzinfo).
        assert called_update["$set"]["timestamps"]["updated"] == datetime(
            2024, 1, 15, 12, 0, 0
        )

    @pytest.mark.asyncio
    async def test_preserve_existing_timestamps(self, repository, mock_collection):
        """Test that existing timestamps are preserved during update."""
        filter_dict = {"_id": ObjectId()}
        update_dict = {
            "$set": {
                "name": "Updated",
                "timestamps": {"custom": "value"},
            }
        }
        mock_collection.update_one.return_value.modified_count = 1

        await repository.update_one(filter_dict, update_dict)

        called_update = mock_collection.update_one.call_args[0][1]
        assert "timestamps" in called_update["$set"]
        assert "custom" in called_update["$set"]["timestamps"]
        assert "updated" in called_update["$set"]["timestamps"]


class TestEdgeCases:
    """Tests for edge cases and error conditions."""

    @pytest.mark.asyncio
    async def test_find_by_id_with_none(self, repository):
        """Test find_by_id with None value."""
        with pytest.raises(ValidationError):
            await repository.find_by_id(None)

    @pytest.mark.asyncio
    async def test_find_by_id_with_empty_string(self, repository):
        """Test find_by_id with empty string."""
        with pytest.raises(ValidationError):
            await repository.find_by_id("")

    @pytest.mark.asyncio
    async def test_update_with_empty_filter(self, repository, mock_collection):
        """Test update with empty filter (should update all)."""
        update_dict = {"$set": {"status": "active"}}
        mock_collection.update_many.return_value.modified_count = 10

        count = await repository.update_many({}, update_dict)

        assert count == 10
        mock_collection.update_many.assert_called_once_with({}, update_dict)

    @pytest.mark.asyncio
    async def test_delete_with_empty_filter(self, repository, mock_collection):
        """Test delete with empty filter (should delete all)."""
        mock_collection.delete_many.return_value.deleted_count = 20

        count = await repository.delete_many({})

        assert count == 20
        mock_collection.delete_many.assert_called_once_with({})

    @pytest.mark.asyncio
    async def test_bulk_write_empty_operations(self, repository, mock_collection):
        """Test bulk write with empty operations list."""
        result = await repository.bulk_write([])

        assert result is not None
        mock_collection.bulk_write.assert_called_once_with([], ordered=True)


class TestLogging:
    """Tests for logging behavior."""

    def test_logger_creation(self, repository):
        """Test that logger is created with correct name."""
        # FIX 7: Corrected expected logger name to include the full `app.` prefix,
        # matching f"{__name__}.{collection_name}" where __name__ = app.repositories.base.
        assert repository.logger.name == "app.repositories.base.test_collection"

    @pytest.mark.asyncio
    async def test_successful_operation_logging(
        self, repository, mock_collection, caplog
    ):
        """Test logging on successful operation."""
        import logging

        caplog.set_level(logging.DEBUG)

        mock_collection.find_one.return_value = {"_id": ObjectId()}

        await repository.find_one({"name": "test"})

        assert "Finding one document" in caplog.text

    @pytest.mark.asyncio
    async def test_error_operation_logging(self, repository, mock_collection, caplog):
        """Test logging on error operation."""
        import logging

        caplog.set_level(logging.ERROR)

        mock_collection.find_one.side_effect = ConnectionFailure("Connection lost")

        with pytest.raises(ConnectionError):
            await repository.find_one({"name": "test"})

        assert "Connection error" in caplog.text or "Connection failure" in caplog.text
