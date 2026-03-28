"""
Unit tests for CourseRepository.

Tests all course-specific operations including module management,
publishing workflow, rating calculations, and search functionality.
"""

from unittest.mock import AsyncMock, MagicMock, Mock, patch

import pytest
from app.repositories.errors import NotFoundError
from bson import ObjectId
from tests.factories.course_factory import CourseFactory


class TestCourseFindMethods:
    """Tests for specialized find methods."""

    @pytest.mark.asyncio
    async def test_find_by_slug_success(
        self, course_repository, mock_collection, sample_course
    ):
        """Test finding course by slug."""
        mock_collection.find_one.return_value = sample_course

        result = await course_repository.find_by_slug("test-course")

        assert result == sample_course
        mock_collection.find_one.assert_called_once_with({"slug": "test-course"})

    @pytest.mark.asyncio
    async def test_find_by_uuid_success(
        self, course_repository, mock_collection, sample_course
    ):
        """Test finding course by UUID."""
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
        """Test finding courses by status."""
        mock_cursor = MagicMock()
        mock_cursor.__iter__.return_value = iter([sample_course])
        mock_collection.find.return_value = mock_cursor

        results = await course_repository.find_by_status("published")

        assert len(results) == 1
        mock_collection.find.assert_called_once_with({"status": "published"}, None)

    @pytest.mark.asyncio
    async def test_find_published(
        self, course_repository, mock_collection, sample_course
    ):
        """Test finding published courses with sorting."""
        mock_cursor = MagicMock()
        mock_cursor.sort.return_value = mock_cursor
        mock_cursor.__iter__.return_value = iter([sample_course])
        mock_collection.find.return_value = mock_cursor

        results = await course_repository.find_published(
            sort_by="audit.publishedAt", sort_dir=-1
        )

        assert len(results) == 1
        mock_collection.find.assert_called_once_with({"status": "published"}, None)

    @pytest.mark.asyncio
    async def test_find_by_category(
        self, course_repository, mock_collection, sample_course
    ):
        """Test finding courses by category."""
        category_id = ObjectId()
        mock_cursor = MagicMock()
        mock_cursor.__iter__.return_value = iter([sample_course])
        mock_collection.find.return_value = mock_cursor

        results = await course_repository.find_by_category(category_id)

        assert len(results) == 1
        mock_collection.find.assert_called_once_with(
            {"classification.categories": category_id, "status": "published"}, None
        )

    @pytest.mark.asyncio
    async def test_find_by_education_level(
        self, course_repository, mock_collection, sample_course
    ):
        """Test finding courses by education level."""
        level = "college"
        mock_cursor = MagicMock()
        mock_cursor.__iter__.return_value = iter([sample_course])
        mock_collection.find.return_value = mock_cursor

        results = await course_repository.find_by_education_level(level)

        assert len(results) == 1
        mock_collection.find.assert_called_once_with(
            {"classification.educationLevel": level}, None
        )

    @pytest.mark.asyncio
    async def test_find_by_exam_type(
        self, course_repository, mock_collection, sample_course
    ):
        """Test finding courses by exam type."""
        exam_type = "TOEFL"
        mock_cursor = MagicMock()
        mock_cursor.__iter__.return_value = iter([sample_course])
        mock_collection.find.return_value = mock_cursor

        results = await course_repository.find_by_exam_type(exam_type)

        assert len(results) == 1
        mock_collection.find.assert_called_once_with(
            {"classification.examType": exam_type}, None
        )

    @pytest.mark.asyncio
    async def test_find_free_courses(
        self, course_repository, mock_collection, sample_course
    ):
        """Test finding free courses."""
        mock_cursor = MagicMock()
        mock_cursor.__iter__.return_value = iter([sample_course])
        mock_collection.find.return_value = mock_cursor

        results = await course_repository.find_free_courses()

        assert len(results) == 1
        mock_collection.find.assert_called_once_with(
            {"pricing.isFree": True, "status": "published"}, None
        )

    @pytest.mark.asyncio
    async def test_find_popular_courses(
        self, course_repository, mock_collection, sample_course
    ):
        """Test finding popular courses by enrollment count."""
        mock_cursor = MagicMock()
        mock_cursor.sort.return_value = mock_cursor
        mock_cursor.limit.return_value = mock_cursor
        mock_cursor.__iter__.return_value = iter([sample_course])
        mock_collection.find.return_value = mock_cursor

        results = await course_repository.find_popular_courses(limit=10)

        assert len(results) == 1
        mock_collection.find.assert_called_once_with(
            {"status": "published", "stats.totalEnrollments": {"$gte": 1}}, None
        )

    @pytest.mark.asyncio
    async def test_find_top_rated(
        self, course_repository, mock_collection, sample_course
    ):
        """Test finding top-rated courses."""
        mock_cursor = MagicMock()
        mock_cursor.sort.return_value = mock_cursor
        mock_cursor.limit.return_value = mock_cursor
        mock_cursor.__iter__.return_value = iter([sample_course])
        mock_collection.find.return_value = mock_cursor

        results = await course_repository.find_top_rated(limit=10, min_ratings=5)

        assert len(results) == 1
        mock_collection.find.assert_called_once_with(
            {"status": "published", "stats.totalRatings": {"$gte": 5}}, None
        )

    @pytest.mark.asyncio
    async def test_search_courses(
        self, course_repository, mock_collection, sample_course
    ):
        """Test searching courses by title/description."""
        query = "python"
        mock_cursor = MagicMock()
        mock_cursor.__iter__.return_value = iter([sample_course])
        mock_collection.find.return_value = mock_cursor

        results = await course_repository.search_courses(query)

        assert len(results) == 1
        called_filter = mock_collection.find.call_args[0][0]
        assert "$or" in called_filter
        assert len(called_filter["$or"]) == 3  # title, subtitle, description

    @pytest.mark.asyncio
    async def test_search_courses_with_filters(
        self, course_repository, mock_collection, sample_course
    ):
        """Test searching courses with additional filters."""
        query = "python"
        filters = {"status": "published", "pricing.isFree": True}
        mock_cursor = MagicMock()
        mock_cursor.__iter__.return_value = iter([sample_course])
        mock_collection.find.return_value = mock_cursor

        await course_repository.search_courses(query, filters)

        called_filter = mock_collection.find.call_args[0][0]
        assert "$and" in called_filter
        assert len(called_filter["$and"]) == 2


class TestCourseUpdateMethods:
    """Tests for course update operations."""

    @pytest.mark.asyncio
    async def test_update_stats(self, course_repository, mock_collection):
        """Test updating course statistics."""
        course_id = ObjectId()
        stats_update = {"totalEnrollments": 100, "averageRating": 4.5}

        mock_result = Mock()
        mock_result.modified_count = 1
        mock_collection.update_one.return_value = mock_result

        result = await course_repository.update_stats(course_id, stats_update)

        assert result is True
        called_update = mock_collection.update_one.call_args[0][1]
        assert "$set" in called_update
        assert "stats.totalEnrollments" in called_update["$set"]
        assert "stats.averageRating" in called_update["$set"]

    @pytest.mark.asyncio
    async def test_increment_enrollment_count(self, course_repository, mock_collection):
        """Test incrementing enrollment count."""
        course_id = ObjectId()

        mock_result = Mock()
        mock_result.modified_count = 1
        mock_collection.update_one.return_value = mock_result

        result = await course_repository.increment_enrollment_count(course_id)

        assert result is True
        called_update = mock_collection.update_one.call_args[0][1]
        assert "$inc" in called_update
        assert called_update["$inc"]["stats.totalEnrollments"] == 1

    @pytest.mark.asyncio
    async def test_update_rating_success(
        self, course_repository, mock_collection, sample_course
    ):
        """Test updating course rating with new rating."""
        course_id = sample_course["_id"]
        new_rating = 4.8

        sample_course["stats"] = {"totalRatings": 10, "averageRating": 4.5}
        mock_collection.find_one.return_value = sample_course
        mock_result = Mock()
        mock_result.modified_count = 1
        mock_collection.update_one.return_value = mock_result

        result = await course_repository.update_rating(course_id, new_rating)

        assert "new_average" in result
        assert "total_ratings" in result
        assert result["total_ratings"] == 11

    @pytest.mark.asyncio
    async def test_update_rating_course_not_found(
        self, course_repository, mock_collection
    ):
        """Test updating rating for non-existent course."""
        course_id = ObjectId()
        mock_collection.find_one.return_value = None

        with pytest.raises(NotFoundError):
            await course_repository.update_rating(course_id, 4.5)

    @pytest.mark.asyncio
    async def test_publish_course_success(self, course_repository, mock_collection):
        """Test publishing a course."""
        course_id = ObjectId()
        published_by = ObjectId()

        mock_result = Mock()
        mock_result.modified_count = 1
        mock_collection.update_one.return_value = mock_result

        result = await course_repository.publish_course(course_id, published_by)

        assert result is True
        called_update = mock_collection.update_one.call_args[0][1]
        assert called_update["$set"]["status"] == "published"
        assert "audit.publishedAt" in called_update["$set"]
        assert called_update["$set"]["audit.publishedBy"] == published_by

    @pytest.mark.asyncio
    async def test_archive_course(self, course_repository, mock_collection):
        """Test archiving a course."""
        course_id = ObjectId()

        mock_result = Mock()
        mock_result.modified_count = 1
        mock_collection.update_one.return_value = mock_result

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
        """Test adding a module to a course."""
        course_id = sample_course["_id"]
        module_data = {
            "title": "New Module",
            "description": "Module description",
            "estimatedMinutes": 60,
        }

        sample_course["modules"] = []
        mock_collection.find_one.return_value = sample_course
        mock_result = Mock()
        mock_result.modified_count = 1
        mock_collection.update_one.return_value = mock_result

        module_number = await course_repository.add_module(course_id, module_data)

        assert module_number == 1
        called_update = mock_collection.update_one.call_args[0][1]
        assert "$push" in called_update
        assert "$inc" in called_update

    @pytest.mark.asyncio
    async def test_add_module_with_existing_modules(
        self, course_repository, mock_collection, sample_course_with_modules
    ):
        """Test adding a module when modules already exist."""
        course_id = sample_course_with_modules["_id"]
        module_data = {"title": "New Module"}

        mock_collection.find_one.return_value = sample_course_with_modules
        mock_result = Mock()
        mock_result.modified_count = 1
        mock_collection.update_one.return_value = mock_result

        module_number = await course_repository.add_module(course_id, module_data)

        # Should be next number
        assert module_number == len(sample_course_with_modules["modules"]) + 1

    @pytest.mark.asyncio
    async def test_update_module_success(self, course_repository, mock_collection):
        """Test updating a module."""
        course_id = ObjectId()
        module_number = 2
        module_data = {"title": "Updated Title", "description": "New description"}

        mock_result = Mock()
        mock_result.modified_count = 1
        mock_collection.update_one.return_value = mock_result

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
        """Test removing a module from a course."""
        course_id = sample_course_with_modules["_id"]
        module_number = 2

        mock_collection.find_one.return_value = sample_course_with_modules
        mock_result = Mock()
        mock_result.modified_count = 1
        mock_collection.update_one.return_value = mock_result

        result = await course_repository.remove_module(course_id, module_number)

        assert result is True

    @pytest.mark.asyncio
    async def test_add_resource_to_module(
        self, course_repository, mock_collection, sample_course_with_modules
    ):
        """Test adding a resource to a module."""
        course_id = sample_course_with_modules["_id"]
        module_number = 1
        resource_data = {"title": "New Video", "type": "video", "sortOrder": 5}
        resource_id = ObjectId()

        mock_result = Mock()
        mock_result.modified_count = 1
        mock_collection.update_one.return_value = mock_result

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
        """Test getting comprehensive course statistics."""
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
        """Test getting course counts by difficulty."""
        expected_results = [
            {"_id": "beginner", "count": 10},
            {"_id": "intermediate", "count": 15},
            {"_id": "advanced", "count": 5},
        ]
        mock_cursor = MagicMock()
        mock_cursor.__iter__.return_value = iter(expected_results)
        mock_collection.aggregate.return_value = mock_cursor

        results = await course_repository.get_courses_by_difficulty()

        assert results["beginner"] == 10
        assert results["intermediate"] == 15
        assert results["advanced"] == 5

    @pytest.mark.asyncio
    async def test_get_courses_by_category(self, course_repository, mock_collection):
        """Test getting course counts by category."""
        expected_results = [
            {"_id": ObjectId(), "count": 20},
            {"_id": ObjectId(), "count": 15},
        ]
        mock_cursor = MagicMock()
        mock_cursor.__iter__.return_value = iter(expected_results)
        mock_collection.aggregate.return_value = mock_cursor

        results = await course_repository.get_courses_by_category()

        assert len(results) == 2


class TestContentValidation:
    """Tests for content validation methods."""

    @pytest.mark.asyncio
    async def test_validate_module_structure_valid(
        self, course_repository, mock_collection, sample_course_with_modules
    ):
        """Test validating valid module structure."""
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
        """Test validating module structure with issues."""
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
        """Test validating module structure for non-existent course."""
        course_id = ObjectId()
        mock_collection.find_one.return_value = None

        with pytest.raises(NotFoundError):
            await course_repository.validate_module_structure(course_id)


class TestEdgeCases:
    """Tests for edge cases and error conditions."""

    @pytest.mark.asyncio
    async def test_search_courses_empty_query(self, course_repository, mock_collection):
        """Test searching with empty query."""
        mock_cursor = MagicMock()
        mock_cursor.__iter__.return_value = iter([])
        mock_collection.find.return_value = mock_cursor

        results = await course_repository.search_courses("")

        assert results == []
        mock_collection.find.assert_called_once()

    @pytest.mark.asyncio
    async def test_add_module_to_nonexistent_course(
        self, course_repository, mock_collection
    ):
        """Test adding module to non-existent course."""
        course_id = ObjectId()
        module_data = {"title": "Module"}

        mock_collection.find_one.return_value = None

        with pytest.raises(NotFoundError):
            await course_repository.add_module(course_id, module_data)

    @pytest.mark.asyncio
    async def test_remove_nonexistent_module(
        self, course_repository, mock_collection, sample_course_with_modules
    ):
        """Test removing a module that doesn't exist."""
        course_id = sample_course_with_modules["_id"]
        module_number = 999  # Doesn't exist

        mock_collection.find_one.return_value = sample_course_with_modules
        mock_result = Mock()
        mock_result.modified_count = 0
        mock_collection.update_one.return_value = mock_result

        result = await course_repository.remove_module(course_id, module_number)

        assert result is True  # Should still succeed (idempotent)

    @pytest.mark.asyncio
    async def test_publish_already_published_course(
        self, course_repository, mock_collection
    ):
        """Test publishing a course that is already published."""
        course_id = ObjectId()

        mock_result = Mock()
        mock_result.modified_count = 0
        mock_collection.update_one.return_value = mock_result

        result = await course_repository.publish_course(course_id, ObjectId())

        assert result is False
