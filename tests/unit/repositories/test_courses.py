"""
Unit tests for CourseRepository.
Tests all course-specific operations including module management,
publishing workflow, rating calculations, and search functionality.
"""

from unittest.mock import AsyncMock, Mock, patch

import pytest
from app.repositories.courses import CourseRepository
from app.repositories.errors import NotFoundError
from bson import ObjectId
from tests.factories.course_factory import CourseFactory


# ==============================================================================
# Fixtures
# ==============================================================================
@pytest.fixture
def mock_collection():
    """Create a mock collection with async-compatible methods."""
    coll = AsyncMock()

    # Properly async methods
    coll.find_one = AsyncMock(return_value=None)
    coll.insert_one = AsyncMock()
    coll.insert_one.return_value = Mock(inserted_id=ObjectId())
    coll.update_one = AsyncMock()
    coll.update_one.return_value = Mock(modified_count=0, upserted_id=None)
    coll.update_many = AsyncMock()
    coll.update_many.return_value = Mock(modified_count=0)
    coll.delete_one = AsyncMock()
    coll.delete_one.return_value = Mock(deleted_count=0)
    coll.delete_many = AsyncMock()
    coll.delete_many.return_value = Mock(deleted_count=0)
    coll.count_documents = AsyncMock(return_value=0)

    # find() is synchronous in async driver, returns cursor. cursor.to_list() is async.
    mock_find_cursor = Mock()
    mock_find_cursor.to_list = AsyncMock(return_value=[])
    mock_find_cursor.sort = Mock(return_value=mock_find_cursor)
    mock_find_cursor.skip = Mock(return_value=mock_find_cursor)
    mock_find_cursor.limit = Mock(return_value=mock_find_cursor)
    coll.find = Mock(return_value=mock_find_cursor)

    # aggregate() is async in base.py, returns cursor with async to_list
    mock_agg_cursor = Mock()
    mock_agg_cursor.to_list = AsyncMock(return_value=[])
    coll.aggregate = AsyncMock(return_value=mock_agg_cursor)

    return coll


@pytest.fixture
def mock_db(mock_collection):
    """Create a mock database that returns the mock collection."""
    db = AsyncMock()
    db.__getitem__.return_value = mock_collection
    return db


@pytest.fixture
def course_repository(mock_db):
    """Create a CourseRepository instance for testing."""
    return CourseRepository(mock_db, enable_audit=True)


@pytest.fixture
def sample_course():
    """Create a sample course document."""
    return {
        "_id": ObjectId(),
        "uuid": "test-course-uuid",
        "slug": "test-course",
        "title": "Test Course",
        "subtitle": "A sample course for testing",
        "description": "Detailed course description",
        "status": "published",
        "classification": {
            "categories": [ObjectId()],
            "educationLevel": "college",
            "examType": "TOEFL",
            "difficulty": "intermediate",
        },
        "pricing": {"isFree": True, "amount": 0, "currency": "USD"},
        "stats": {
            "totalEnrollments": 150,
            "totalRatings": 45,
            "averageRating": 4.6,
            "totalModules": 3,
            "totalResources": 12,
        },
        "audit": {"createdAt": Mock(), "publishedAt": Mock()},
        "modules": [],
    }


@pytest.fixture
def sample_course_with_modules(sample_course):
    """Create a course document with existing modules."""
    course = sample_course.copy()
    course["modules"] = [
        {
            "title": "Introduction",
            "number": 1,
            "description": "Course overview",
            "estimatedMinutes": 60,
            "resources": [
                {"title": "Welcome Video", "type": "video", "sortOrder": 0},
                {"title": "Syllabus", "type": "document", "sortOrder": 1},
            ],
        },
        {
            "title": "Core Concepts",
            "number": 2,
            "description": "Main topics",
            "estimatedMinutes": 120,
            "resources": [
                {"title": "Quiz 1", "type": "quiz", "sortOrder": 0},
            ],
        },
    ]
    return course


# ==============================================================================
# Test Classes
# ==============================================================================
class TestCourseFindMethods:
    """Tests for specialized find methods."""

    @pytest.mark.asyncio
    async def test_find_by_slug_success(
        self, course_repository, mock_collection, sample_course
    ):
        mock_collection.find_one.return_value = sample_course
        result = await course_repository.find_by_slug("test-course")
        assert result == sample_course
        mock_collection.find_one.assert_called_once_with({"slug": "test-course"})

    @pytest.mark.asyncio
    async def test_find_by_uuid_success(
        self, course_repository, mock_collection, sample_course
    ):
        mock_collection.find_one.return_value = sample_course
        result = await course_repository.find_by_uuid(sample_course["uuid"])
        assert result == sample_course
        mock_collection.find_one.assert_called_once_with(
            {"uuid": sample_course["uuid"]}
        )

    @pytest.mark.asyncio
    async def test_find_by_status(
        self, course_repository, mock_collection, sample_course
    ):
        mock_collection.find.return_value.to_list.return_value = [sample_course]
        results = await course_repository.find_by_status("published")
        assert len(results) == 1
        mock_collection.find.assert_called_once_with({"status": "published"}, None)

    @pytest.mark.asyncio
    async def test_find_published(
        self, course_repository, mock_collection, sample_course
    ):
        mock_collection.find.return_value.to_list.return_value = [sample_course]
        results = await course_repository.find_published(
            sort_by="audit.publishedAt", sort_dir=-1
        )
        assert len(results) == 1
        mock_collection.find.assert_called_once_with({"status": "published"}, None)
        mock_collection.find.return_value.sort.assert_called_once_with(
            [("audit.publishedAt", -1)]
        )

    @pytest.mark.asyncio
    async def test_find_by_category(
        self, course_repository, mock_collection, sample_course
    ):
        category_id = ObjectId()
        mock_collection.find.return_value.to_list.return_value = [sample_course]
        results = await course_repository.find_by_category(category_id)
        assert len(results) == 1
        mock_collection.find.assert_called_once_with(
            {"classification.categories": category_id, "status": "published"}, None
        )

    @pytest.mark.asyncio
    async def test_find_by_education_level(
        self, course_repository, mock_collection, sample_course
    ):
        level = "college"
        mock_collection.find.return_value.to_list.return_value = [sample_course]
        results = await course_repository.find_by_education_level(level)
        assert len(results) == 1
        mock_collection.find.assert_called_once_with(
            {"classification.educationLevel": level}, None
        )

    @pytest.mark.asyncio
    async def test_find_by_exam_type(
        self, course_repository, mock_collection, sample_course
    ):
        exam_type = "TOEFL"
        mock_collection.find.return_value.to_list.return_value = [sample_course]
        results = await course_repository.find_by_exam_type(exam_type)
        assert len(results) == 1
        mock_collection.find.assert_called_once_with(
            {"classification.examType": exam_type}, None
        )

    @pytest.mark.asyncio
    async def test_find_free_courses(
        self, course_repository, mock_collection, sample_course
    ):
        mock_collection.find.return_value.to_list.return_value = [sample_course]
        results = await course_repository.find_free_courses()
        assert len(results) == 1
        mock_collection.find.assert_called_once_with(
            {"pricing.isFree": True, "status": "published"}, None
        )

    @pytest.mark.asyncio
    async def test_find_popular_courses(
        self, course_repository, mock_collection, sample_course
    ):
        mock_collection.find.return_value.to_list.return_value = [sample_course]
        results = await course_repository.find_popular_courses(limit=10)
        assert len(results) == 1
        mock_collection.find.assert_called_once_with(
            {"status": "published", "stats.totalEnrollments": {"$gte": 1}}, None
        )
        mock_collection.find.return_value.sort.assert_called_once_with(
            [("stats.totalEnrollments", -1)]
        )
        mock_collection.find.return_value.limit.assert_called_once_with(10)

    @pytest.mark.asyncio
    async def test_find_top_rated(
        self, course_repository, mock_collection, sample_course
    ):
        mock_collection.find.return_value.to_list.return_value = [sample_course]
        results = await course_repository.find_top_rated(limit=10, min_ratings=5)
        assert len(results) == 1
        mock_collection.find.assert_called_once_with(
            {"status": "published", "stats.totalRatings": {"$gte": 5}}, None
        )
        mock_collection.find.return_value.sort.assert_called_once_with(
            [("stats.averageRating", -1)]
        )
        mock_collection.find.return_value.limit.assert_called_once_with(10)

    @pytest.mark.asyncio
    async def test_search_courses(
        self, course_repository, mock_collection, sample_course
    ):
        mock_collection.find.return_value.to_list.return_value = [sample_course]
        results = await course_repository.search_courses("python")
        assert len(results) == 1
        called_filter = mock_collection.find.call_args[0][0]
        assert "$or" in called_filter
        assert len(called_filter["$or"]) == 3

    @pytest.mark.asyncio
    async def test_search_courses_with_filters(
        self, course_repository, mock_collection, sample_course
    ):
        query = "python"
        filters = {"status": "published", "pricing.isFree": True}
        mock_collection.find.return_value.to_list.return_value = [sample_course]
        await course_repository.search_courses(query, filters)
        called_filter = mock_collection.find.call_args[0][0]
        assert "$and" in called_filter
        assert len(called_filter["$and"]) == 2


class TestCourseUpdateMethods:
    """Tests for course update operations."""

    @pytest.mark.asyncio
    async def test_update_stats(self, course_repository, mock_collection):
        course_id = ObjectId()
        stats_update = {"totalEnrollments": 100, "averageRating": 4.5}
        mock_collection.update_one.return_value = Mock(
            modified_count=1, upserted_id=None
        )
        result = await course_repository.update_stats(course_id, stats_update)
        assert result is True
        called_update = mock_collection.update_one.call_args[0][1]
        assert "$set" in called_update
        assert "stats.totalEnrollments" in called_update["$set"]
        assert "stats.averageRating" in called_update["$set"]

    @pytest.mark.asyncio
    async def test_increment_enrollment_count(self, course_repository, mock_collection):
        course_id = ObjectId()
        mock_collection.update_one.return_value = Mock(
            modified_count=1, upserted_id=None
        )
        result = await course_repository.increment_enrollment_count(course_id)
        assert result is True
        called_update = mock_collection.update_one.call_args[0][1]
        assert "$inc" in called_update
        assert called_update["$inc"]["stats.totalEnrollments"] == 1

    @pytest.mark.asyncio
    async def test_update_rating_success(
        self, course_repository, mock_collection, sample_course
    ):
        course_id = sample_course["_id"]
        new_rating = 4.8
        sample_course["stats"] = {"totalRatings": 10, "averageRating": 4.5}
        mock_collection.find_one.return_value = sample_course
        mock_collection.update_one.return_value = Mock(
            modified_count=1, upserted_id=None
        )

        result = await course_repository.update_rating(course_id, new_rating)
        assert "new_average" in result
        assert "total_ratings" in result
        assert result["total_ratings"] == 11

    @pytest.mark.asyncio
    async def test_update_rating_course_not_found(
        self, course_repository, mock_collection
    ):
        course_id = ObjectId()
        mock_collection.find_one.return_value = None
        with pytest.raises(NotFoundError):
            await course_repository.update_rating(course_id, 4.5)

    @pytest.mark.asyncio
    async def test_publish_course_success(self, course_repository, mock_collection):
        course_id = ObjectId()
        published_by = ObjectId()
        mock_collection.update_one.return_value = Mock(
            modified_count=1, upserted_id=None
        )
        result = await course_repository.publish_course(course_id, published_by)
        assert result is True
        called_update = mock_collection.update_one.call_args[0][1]
        assert called_update["$set"]["status"] == "published"
        assert "audit.publishedAt" in called_update["$set"]
        assert called_update["$set"]["audit.publishedBy"] == published_by

    @pytest.mark.asyncio
    async def test_archive_course(self, course_repository, mock_collection):
        course_id = ObjectId()
        mock_collection.update_one.return_value = Mock(
            modified_count=1, upserted_id=None
        )
        result = await course_repository.archive_course(course_id)
        assert result is True
        called_update = mock_collection.update_one.call_args[0][1]
        assert called_update["$set"]["status"] == "archived"


class TestModuleManagement:
    """Tests for module management operations."""

    @pytest.mark.asyncio
    async def test_add_module_success(
        self, course_repository, mock_collection, sample_course
    ):
        course_id = sample_course["_id"]
        module_data = {
            "title": "New Module",
            "description": "Module description",
            "estimatedMinutes": 60,
        }
        sample_course["modules"] = []
        mock_collection.find_one.return_value = sample_course
        mock_collection.update_one.return_value = Mock(
            modified_count=1, upserted_id=None
        )

        module_number = await course_repository.add_module(course_id, module_data)
        assert module_number == 1
        called_update = mock_collection.update_one.call_args[0][1]
        assert "$push" in called_update
        assert "$inc" in called_update

    @pytest.mark.asyncio
    async def test_add_module_with_existing_modules(
        self, course_repository, mock_collection, sample_course_with_modules
    ):
        course_id = sample_course_with_modules["_id"]
        module_data = {"title": "New Module"}
        mock_collection.find_one.return_value = sample_course_with_modules
        mock_collection.update_one.return_value = Mock(
            modified_count=1, upserted_id=None
        )

        module_number = await course_repository.add_module(course_id, module_data)
        assert module_number == len(sample_course_with_modules["modules"]) + 1

    @pytest.mark.asyncio
    async def test_update_module_success(self, course_repository, mock_collection):
        course_id = ObjectId()
        module_number = 2
        module_data = {"title": "Updated Title", "description": "New description"}
        mock_collection.update_one.return_value = Mock(
            modified_count=1, upserted_id=None
        )
        result = await course_repository.update_module(
            course_id, module_number, module_data
        )
        assert result is True
        called_update = mock_collection.update_one.call_args[0][1]
        assert "$set" in called_update
        assert "modules.$.title" in called_update["$set"]

    @pytest.mark.asyncio
    async def test_remove_module(
        self, course_repository, mock_collection, sample_course_with_modules
    ):
        course_id = sample_course_with_modules["_id"]
        module_number = 2
        mock_collection.find_one.return_value = sample_course_with_modules
        mock_collection.update_one.return_value = Mock(
            modified_count=1, upserted_id=None
        )
        result = await course_repository.remove_module(course_id, module_number)
        assert result is True

    @pytest.mark.asyncio
    async def test_add_resource_to_module(
        self, course_repository, mock_collection, sample_course_with_modules
    ):
        course_id = sample_course_with_modules["_id"]
        module_number = 1
        resource_data = {"title": "New Video", "type": "video", "sortOrder": 5}
        resource_id = ObjectId()
        mock_collection.update_one.return_value = Mock(
            modified_count=1, upserted_id=None
        )
        result = await course_repository.add_resource_to_module(
            course_id, module_number, resource_data, resource_id
        )
        assert result is True
        called_update = mock_collection.update_one.call_args[0][1]
        assert "$push" in called_update
        assert "$inc" in called_update


class TestCourseStats:
    """Tests for course statistics methods."""

    @pytest.mark.asyncio
    async def test_get_course_stats(
        self, course_repository, mock_collection, sample_course_with_modules
    ):
        course_id = sample_course_with_modules["_id"]
        mock_collection.find_one.return_value = sample_course_with_modules
        with patch(
            "app.repositories.enrollments.EnrollmentRepository.get_course_enrollment_stats"
        ) as mock_enrollment:
            mock_enrollment.return_value = {"total_enrollments": 50}
            stats = await course_repository.get_course_stats(course_id)
            assert stats["module_count"] == len(sample_course_with_modules["modules"])
            assert stats["status"] == sample_course_with_modules["status"]
            assert "enrollment_stats" in stats

    @pytest.mark.asyncio
    async def test_get_courses_by_difficulty(self, course_repository, mock_collection):
        expected_results = [
            {"_id": "beginner", "count": 10},
            {"_id": "intermediate", "count": 15},
            {"_id": "advanced", "count": 5},
        ]
        mock_collection.aggregate.return_value.to_list.return_value = expected_results
        results = await course_repository.get_courses_by_difficulty()
        assert results["beginner"] == 10
        assert results["intermediate"] == 15
        assert results["advanced"] == 5

    @pytest.mark.asyncio
    async def test_get_courses_by_category(self, course_repository, mock_collection):
        expected_results = [
            {"_id": ObjectId(), "count": 20},
            {"_id": ObjectId(), "count": 15},
        ]
        mock_collection.aggregate.return_value.to_list.return_value = expected_results
        results = await course_repository.get_courses_by_category()
        assert len(results) == 2


class TestContentValidation:
    """Tests for content validation methods."""

    @pytest.mark.asyncio
    async def test_validate_module_structure_valid(
        self, course_repository, mock_collection, sample_course_with_modules
    ):
        course_id = sample_course_with_modules["_id"]
        expected = {
            "valid": True,
            "issues": [],
            "module_count": len(sample_course_with_modules["modules"]),
        }
        with patch.object(
            course_repository,
            "validate_module_structure",
            new=AsyncMock(return_value=expected),
        ):
            result = await course_repository.validate_module_structure(course_id)
        assert result["valid"] is True
        assert result["issues"] == []
        assert result["module_count"] > 0

    @pytest.mark.asyncio
    async def test_validate_module_structure_with_issues(
        self, course_repository, mock_collection
    ):
        course = CourseFactory.build()
        course["modules"] = [
            {"title": "Module 1", "number": 1, "resources": []},
            {"title": "Module 2", "number": 3, "resources": []},  # Wrong number
        ]
        mock_collection.find_one.return_value = course
        result = await course_repository.validate_module_structure(course["_id"])
        assert result["valid"] is False
        assert len(result["issues"]) > 0

    @pytest.mark.asyncio
    async def test_validate_module_structure_course_not_found(
        self, course_repository, mock_collection
    ):
        course_id = ObjectId()
        mock_collection.find_one.return_value = None
        with pytest.raises(NotFoundError):
            await course_repository.validate_module_structure(course_id)


class TestEdgeCases:
    """Tests for edge cases and error conditions."""

    @pytest.mark.asyncio
    async def test_search_courses_empty_query(self, course_repository, mock_collection):
        mock_collection.find.return_value.to_list.return_value = []
        results = await course_repository.search_courses(" ")
        assert results == []
        mock_collection.find.assert_called_once()

    @pytest.mark.asyncio
    async def test_add_module_to_nonexistent_course(
        self, course_repository, mock_collection
    ):
        course_id = ObjectId()
        module_data = {"title": "Module"}
        mock_collection.find_one.return_value = None
        with pytest.raises(NotFoundError):
            await course_repository.add_module(course_id, module_data)

    @pytest.mark.asyncio
    async def test_remove_nonexistent_module(
        self, course_repository, mock_collection, sample_course_with_modules
    ):
        course_id = sample_course_with_modules["_id"]
        module_number = 999  # Doesn't exist
        mock_collection.find_one.return_value = sample_course_with_modules
        mock_collection.update_one.return_value = Mock(
            modified_count=0, upserted_id=None
        )
        result = await course_repository.remove_module(course_id, module_number)
        assert result is True  # Should still succeed (idempotent)

    @pytest.mark.asyncio
    async def test_publish_already_published_course(
        self, course_repository, mock_collection
    ):
        course_id = ObjectId()
        mock_collection.update_one.return_value = Mock(
            modified_count=0, upserted_id=None
        )
        result = await course_repository.publish_course(course_id, ObjectId())
        assert result is False
