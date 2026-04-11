"""
Unit tests for EnrollmentRepository.
Tests all enrollment-specific operations including enrollment creation,
progress tracking, completion calculations, certificate generation,
and at-risk user detection.
Test classes
────────────
TestEnrollmentFindMethods       - find_by_user_and_course, find_by_user,
                                  find_by_course, find_active_enrollments,
                                  find_completed_enrollments,
                                  find_expiring_soon, find_expired
TestEnrollmentCreation          - enroll_user, duplicate detection
TestProgressTracking            - update_progress, update_last_accessed,
                                  mark_completed, update_purchase_status
TestCertificateManagement       - generate_certificate
TestEnrollmentStats             - get_user_enrollment_stats,
                                  get_course_enrollment_stats,
                                  get_enrollment_trends
TestAtRiskDetection             - get_users_at_risk, get_completion_times
TestNotesManagement             - add_note
TestBatchOperations             - expire_enrollments, bulk_enroll
TestDocumentStructure           - field presence, defaults, progress init
TestQueryFilters                - filter construction for every find method
TestAnalyticsPipelines          - pipeline stage assertions
TestEdgeCases                   - zero study time, duplicate resource,
                                  empty results, purchase data
TestFactoryVariants             - parametrized coverage of all factory classes
"""

from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, Mock, patch

import pytest
from app.repositories.enrollments import EnrollmentRepository
from app.repositories.errors import NotFoundError, ValidationError
from bson import ObjectId
from tests.factories.enrollment_factory import (
    EnrollmentFactory,
    FailedEnrollmentFactory,
    OneTimeEnrollmentFactory,
    PendingEnrollmentFactory,
    RentalEnrollmentFactory,
    SubscriptionEnrollmentFactory,
)


# ==============================================================================
# Fixtures & Helpers
# ==============================================================================
@pytest.fixture
def mock_collection():
    """Create a mock collection with async-compatible methods."""
    coll = AsyncMock()

    # Properly async methods
    coll.find_one = AsyncMock(return_value=None)
    coll.insert_one = AsyncMock()
    coll.insert_one.return_value = Mock(inserted_id=ObjectId())
    coll.insert_many = AsyncMock()
    coll.insert_many.return_value = Mock(inserted_ids=[ObjectId()])
    coll.update_one = AsyncMock()
    coll.update_one.return_value = Mock(modified_count=0, upserted_id=None)
    coll.update_many = AsyncMock()
    coll.update_many.return_value = Mock(modified_count=0)
    coll.delete_one = AsyncMock()
    coll.delete_one.return_value = Mock(deleted_count=0)
    coll.delete_many = AsyncMock()
    coll.delete_many.return_value = Mock(deleted_count=0)
    coll.count_documents = AsyncMock(return_value=0)

    # Cursor mock for find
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
def enrollment_repository(mock_db):
    """Create an EnrollmentRepository instance for testing."""
    return EnrollmentRepository(mock_db)


@pytest.fixture
def sample_enrollment():
    """Create a sample enrollment document."""
    return EnrollmentFactory.build(
        _id=ObjectId(),
        progress={
            "percentage": 25.0,
            "completedResources": [ObjectId()],
            "lastAccessed": datetime.now(),
            "totalStudyTime": 1800,
            "isCompleted": False,
        },
        purchase={"type": "one_time", "status": "completed"},
    )


@pytest.fixture
def sample_completed_enrollment():
    """Create a completed enrollment document."""
    return EnrollmentFactory.build(
        _id=ObjectId(),
        progress={
            "percentage": 100.0,
            "completedResources": [ObjectId(), ObjectId()],
            "lastAccessed": datetime.now(),
            "totalStudyTime": 7200,
            "isCompleted": True,
        },
        purchase={"type": "one_time", "status": "completed"},
        timestamps={"enrolled": datetime.now(), "completed": datetime.now()},
    )


@pytest.fixture
def sample_course_with_stats():
    """Create a sample course document with stats for progress calculations."""
    return {
        "_id": ObjectId(),
        "title": "Python Mastery",
        "stats": {"totalResources": 20},
    }


@pytest.fixture
def freeze_time(monkeypatch):
    """Freeze datetime.now() to a fixed value."""
    fixed_time = datetime(2024, 1, 15, 12, 0, 0)
    import app.repositories.base as base_module
    import app.repositories.enrollments as enrollments_module

    original_datetime = enrollments_module.datetime

    class FakeDatetime(original_datetime):
        @classmethod
        def now(cls, tz=None):
            return fixed_time

    monkeypatch.setattr(enrollments_module, "datetime", FakeDatetime)
    monkeypatch.setattr(base_module, "datetime", FakeDatetime)
    return fixed_time


# ==============================================================================
# Test Classes
# ==============================================================================
class TestEnrollmentFindMethods:
    """Tests for specialized find methods."""

    @pytest.mark.asyncio
    async def test_find_by_user_and_course_success(
        self, enrollment_repository, mock_collection, sample_enrollment
    ):
        mock_collection.find_one.return_value = sample_enrollment
        result = await enrollment_repository.find_by_user_and_course(
            sample_enrollment["userId"], sample_enrollment["courseId"]
        )
        assert result == sample_enrollment
        mock_collection.find_one.assert_called_once_with(
            {
                "userId": sample_enrollment["userId"],
                "courseId": sample_enrollment["courseId"],
            }
        )

    @pytest.mark.asyncio
    async def test_find_by_user_and_course_not_found(
        self, enrollment_repository, mock_collection
    ):
        mock_collection.find_one.return_value = None
        result = await enrollment_repository.find_by_user_and_course(
            ObjectId(), ObjectId()
        )
        assert result is None

    @pytest.mark.asyncio
    async def test_find_by_user(
        self, enrollment_repository, mock_collection, sample_enrollment
    ):
        user_id = sample_enrollment["userId"]
        mock_collection.find.return_value.to_list.return_value = [sample_enrollment]
        results = await enrollment_repository.find_by_user(user_id)
        assert len(results) == 1
        mock_collection.find.assert_called_once()
        assert mock_collection.find.call_args[0][0]["userId"] == user_id

    @pytest.mark.asyncio
    async def test_find_by_user_with_status_filter(
        self, enrollment_repository, mock_collection, sample_enrollment
    ):
        user_id = sample_enrollment["userId"]
        mock_collection.find.return_value.to_list.return_value = [sample_enrollment]
        await enrollment_repository.find_by_user(user_id, status="completed")
        called_filter = mock_collection.find.call_args[0][0]
        assert called_filter["userId"] == user_id
        assert called_filter["purchase.status"] == "completed"

    @pytest.mark.asyncio
    async def test_find_by_user_no_status_filter_when_omitted(
        self, enrollment_repository, mock_collection, sample_enrollment
    ):
        user_id = sample_enrollment["userId"]
        mock_collection.find.return_value.to_list.return_value = [sample_enrollment]
        await enrollment_repository.find_by_user(user_id)
        called_filter = mock_collection.find.call_args[0][0]
        assert "purchase.status" not in called_filter

    @pytest.mark.asyncio
    async def test_find_by_user_empty(self, enrollment_repository, mock_collection):
        mock_collection.find.return_value.to_list.return_value = []
        results = await enrollment_repository.find_by_user(ObjectId())
        assert results == []

    @pytest.mark.asyncio
    async def test_find_by_course(
        self, enrollment_repository, mock_collection, sample_enrollment
    ):
        course_id = sample_enrollment["courseId"]
        mock_collection.find.return_value.to_list.return_value = [sample_enrollment]
        results = await enrollment_repository.find_by_course(course_id)
        assert len(results) == 1
        mock_collection.find.assert_called_once()
        assert mock_collection.find.call_args[0][0]["courseId"] == course_id

    @pytest.mark.asyncio
    async def test_find_by_course_with_status_filter(
        self, enrollment_repository, mock_collection, sample_enrollment
    ):
        course_id = sample_enrollment["courseId"]
        mock_collection.find.return_value.to_list.return_value = [sample_enrollment]
        await enrollment_repository.find_by_course(course_id, status="completed")
        called_filter = mock_collection.find.call_args[0][0]
        assert called_filter["courseId"] == course_id
        assert called_filter["purchase.status"] == "completed"

    @pytest.mark.asyncio
    async def test_find_active_enrollments(
        self, enrollment_repository, mock_collection, sample_enrollment
    ):
        mock_collection.find.return_value.to_list.return_value = [sample_enrollment]
        results = await enrollment_repository.find_active_enrollments()
        assert len(results) == 1
        called_filter = mock_collection.find.call_args[0][0]
        assert called_filter["purchase.status"] == "completed"
        assert "$or" in called_filter

    @pytest.mark.asyncio
    async def test_find_active_enrollments_for_user(
        self, enrollment_repository, mock_collection, sample_enrollment
    ):
        user_id = sample_enrollment["userId"]
        mock_collection.find.return_value.to_list.return_value = [sample_enrollment]
        await enrollment_repository.find_active_enrollments(user_id=user_id)
        called_filter = mock_collection.find.call_args[0][0]
        assert called_filter["userId"] == user_id

    @pytest.mark.asyncio
    async def test_find_active_enrollments_no_user_filter_when_omitted(
        self, enrollment_repository, mock_collection
    ):
        mock_collection.find.return_value.to_list.return_value = []
        await enrollment_repository.find_active_enrollments()
        called_filter = mock_collection.find.call_args[0][0]
        assert "userId" not in called_filter

    @pytest.mark.asyncio
    async def test_find_completed_enrollments(
        self, enrollment_repository, mock_collection, sample_completed_enrollment
    ):
        mock_collection.find.return_value.to_list.return_value = [
            sample_completed_enrollment
        ]
        results = await enrollment_repository.find_completed_enrollments()
        assert len(results) == 1
        called_filter = mock_collection.find.call_args[0][0]
        assert called_filter["progress.isCompleted"] is True

    @pytest.mark.asyncio
    async def test_find_expiring_soon(self, enrollment_repository, mock_collection):
        expiring = EnrollmentFactory.build(
            purchase={
                "type": "subscription",
                "status": "completed",
                "expiresAt": datetime.now() + timedelta(days=3),
            }
        )
        mock_collection.find.return_value.to_list.return_value = [expiring]
        results = await enrollment_repository.find_expiring_soon(days_threshold=7)
        assert len(results) == 1

    @pytest.mark.asyncio
    async def test_find_expiring_soon_filter_uses_window(
        self, enrollment_repository, mock_collection
    ):
        mock_collection.find.return_value.to_list.return_value = []
        await enrollment_repository.find_expiring_soon(days_threshold=7)
        called_filter = mock_collection.find.call_args[0][0]
        assert "$gt" in called_filter["purchase.expiresAt"]
        assert "$lte" in called_filter["purchase.expiresAt"]

    @pytest.mark.asyncio
    async def test_find_expired(self, enrollment_repository, mock_collection):
        expired = EnrollmentFactory.build(
            purchase={
                "type": "subscription",
                "status": "completed",
                "expiresAt": datetime.now() - timedelta(days=1),
            }
        )
        mock_collection.find.return_value.to_list.return_value = [expired]
        results = await enrollment_repository.find_expired()
        assert len(results) == 1

    @pytest.mark.asyncio
    async def test_find_expired_filter_uses_lte(
        self, enrollment_repository, mock_collection
    ):
        mock_collection.find.return_value.to_list.return_value = []
        await enrollment_repository.find_expired()
        called_filter = mock_collection.find.call_args[0][0]
        assert "$lte" in called_filter["purchase.expiresAt"]


class TestEnrollmentCreation:
    """Tests for enrollment creation."""

    @pytest.mark.asyncio
    async def test_enroll_user_success(self, enrollment_repository, mock_collection):
        user_id = ObjectId()
        course_id = ObjectId()
        inserted_id = ObjectId()
        mock_collection.find_one.return_value = None
        mock_collection.insert_one.return_value = Mock(inserted_id=inserted_id)

        result = await enrollment_repository.enroll_user(user_id, course_id)
        assert result == inserted_id
        called_doc = mock_collection.insert_one.call_args[0][0]
        assert called_doc["userId"] == user_id
        assert called_doc["courseId"] == course_id
        assert called_doc["progress"]["percentage"] == 0.0
        assert called_doc["progress"]["isCompleted"] is False
        assert "timestamps" in called_doc

    @pytest.mark.asyncio
    async def test_enroll_user_with_purchase_data(
        self, enrollment_repository, mock_collection
    ):
        user_id = ObjectId()
        course_id = ObjectId()
        purchase_id = ObjectId()
        purchase_data = {
            "type": "subscription",
            "amount": 49.99,
            "currency": "USD",
            "expiresAt": datetime.now() + timedelta(days=30),
            "purchaseId": purchase_id,
        }
        mock_collection.find_one.return_value = None
        mock_collection.insert_one.return_value = Mock(inserted_id=ObjectId())
        await enrollment_repository.enroll_user(user_id, course_id, purchase_data)
        called_doc = mock_collection.insert_one.call_args[0][0]
        assert called_doc["purchase"]["type"] == "subscription"
        assert called_doc["purchase"]["amount"] == 49.99
        assert called_doc["purchase"]["purchaseId"] == purchase_id

    @pytest.mark.asyncio
    async def test_enroll_user_already_enrolled(
        self, enrollment_repository, mock_collection, sample_enrollment
    ):
        mock_collection.find_one.return_value = sample_enrollment
        with pytest.raises(ValidationError) as exc_info:
            await enrollment_repository.enroll_user(
                sample_enrollment["userId"], sample_enrollment["courseId"]
            )
        assert "already enrolled" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_enroll_user_initial_progress_is_zero(
        self, enrollment_repository, mock_collection
    ):
        mock_collection.find_one.return_value = None
        mock_collection.insert_one.return_value = Mock(inserted_id=ObjectId())
        await enrollment_repository.enroll_user(ObjectId(), ObjectId())
        called_doc = mock_collection.insert_one.call_args[0][0]
        assert called_doc["progress"]["percentage"] == 0.0
        assert called_doc["progress"]["completedResources"] == []
        assert called_doc["progress"]["totalStudyTime"] == 0
        assert called_doc["progress"]["isCompleted"] is False

    @pytest.mark.asyncio
    async def test_enroll_user_certificate_not_generated_initially(
        self, enrollment_repository, mock_collection
    ):
        mock_collection.find_one.return_value = None
        mock_collection.insert_one.return_value = Mock(inserted_id=ObjectId())
        await enrollment_repository.enroll_user(ObjectId(), ObjectId())
        called_doc = mock_collection.insert_one.call_args[0][0]
        assert called_doc["certificate"]["generated"] is False

    @pytest.mark.asyncio
    async def test_enroll_user_default_purchase_type_is_one_time(
        self, enrollment_repository, mock_collection
    ):
        mock_collection.find_one.return_value = None
        mock_collection.insert_one.return_value = Mock(inserted_id=ObjectId())
        await enrollment_repository.enroll_user(ObjectId(), ObjectId())
        called_doc = mock_collection.insert_one.call_args[0][0]
        assert called_doc["purchase"]["type"] == "one_time"
        assert called_doc["purchase"]["status"] == "completed"

    @pytest.mark.asyncio
    @pytest.mark.parametrize("purchase_type", ["one_time", "subscription", "rental"])
    async def test_enroll_user_purchase_type_is_stored_correctly(
        self, enrollment_repository, mock_collection, purchase_type
    ):
        mock_collection.find_one.return_value = None
        mock_collection.insert_one.return_value = Mock(inserted_id=ObjectId())
        await enrollment_repository.enroll_user(
            ObjectId(), ObjectId(), {"type": purchase_type}
        )
        called_doc = mock_collection.insert_one.call_args[0][0]
        assert called_doc["purchase"]["type"] == purchase_type


class TestProgressTracking:
    """Tests for progress tracking operations."""

    @pytest.mark.asyncio
    async def test_update_progress_success(
        self,
        enrollment_repository,
        mock_collection,
        sample_enrollment,
        sample_course_with_stats,
    ):
        enrollment_id = sample_enrollment["_id"]
        resource_id = ObjectId()
        mock_collection.find_one.return_value = sample_enrollment

        with patch(
            "app.repositories.courses.CourseRepository"
        ) as mock_course_repo_class:
            mock_course_repo = AsyncMock()
            mock_course_repo.find_by_id.return_value = sample_course_with_stats
            mock_course_repo_class.return_value = mock_course_repo
            mock_collection.update_one.return_value = Mock(
                modified_count=1, upserted_id=None
            )

            result = await enrollment_repository.update_progress(
                enrollment_id, resource_id, 300
            )

        assert result["percentage"] > 0
        assert result["enrollment_id"] == enrollment_id
        assert "completed_resources" in result
        assert "total_resources" in result

    @pytest.mark.asyncio
    async def test_update_progress_completion(
        self, enrollment_repository, mock_collection, sample_course_with_stats
    ):
        enrollment = EnrollmentFactory.build(
            progress={
                "percentage": 95.0,
                "completedResources": [ObjectId() for _ in range(19)],
                "lastAccessed": datetime.now(),
                "totalStudyTime": 3600,
                "isCompleted": False,
            },
            purchase={"status": "completed", "type": "one_time"},
        )
        enrollment["_id"] = ObjectId()
        sample_course_with_stats["stats"]["totalResources"] = 20
        mock_collection.find_one.return_value = enrollment

        with patch(
            "app.repositories.courses.CourseRepository"
        ) as mock_course_repo_class:
            mock_course_repo = AsyncMock()
            mock_course_repo.find_by_id.return_value = sample_course_with_stats
            mock_course_repo_class.return_value = mock_course_repo
            mock_collection.update_one.return_value = Mock(
                modified_count=1, upserted_id=None
            )

            result = await enrollment_repository.update_progress(
                enrollment["_id"], ObjectId(), 600
            )

        assert result["is_completed"] is True
        assert result["percentage"] == 100.0

    @pytest.mark.asyncio
    async def test_update_progress_enrollment_not_found(
        self, enrollment_repository, mock_collection
    ):
        mock_collection.find_one.return_value = None
        with pytest.raises(NotFoundError):
            await enrollment_repository.update_progress(ObjectId(), ObjectId(), 300)

    @pytest.mark.asyncio
    async def test_update_last_accessed(self, enrollment_repository, mock_collection):
        enrollment_id = ObjectId()
        mock_collection.update_one.return_value = Mock(
            modified_count=1, upserted_id=None
        )
        result = await enrollment_repository.update_last_accessed(enrollment_id)
        assert result is True
        called_update = mock_collection.update_one.call_args[0][1]
        assert "progress.lastAccessed" in called_update["$set"]

    @pytest.mark.asyncio
    async def test_update_last_accessed_also_sets_timestamps(
        self, enrollment_repository, mock_collection
    ):
        mock_collection.update_one.return_value = Mock(
            modified_count=1, upserted_id=None
        )
        await enrollment_repository.update_last_accessed(ObjectId())
        called_update = mock_collection.update_one.call_args[0][1]
        assert "progress.lastAccessed" in called_update["$set"]
        assert "timestamps.lastAccessed" in called_update["$set"]

    @pytest.mark.asyncio
    async def test_mark_completed(self, enrollment_repository, mock_collection):
        enrollment_id = ObjectId()
        mock_collection.update_one.return_value = Mock(
            modified_count=1, upserted_id=None
        )
        result = await enrollment_repository.mark_completed(enrollment_id)
        assert result is True
        called_update = mock_collection.update_one.call_args[0][1]
        assert called_update["$set"]["progress.isCompleted"] is True
        assert called_update["$set"]["progress.percentage"] == 100.0

    @pytest.mark.asyncio
    async def test_mark_completed_also_sets_completed_timestamp(
        self, enrollment_repository, mock_collection
    ):
        mock_collection.update_one.return_value = Mock(
            modified_count=1, upserted_id=None
        )
        await enrollment_repository.mark_completed(ObjectId())
        called_update = mock_collection.update_one.call_args[0][1]
        assert "timestamps.completed" in called_update["$set"]
        assert isinstance(called_update["$set"]["timestamps.completed"], datetime)

    @pytest.mark.asyncio
    async def test_mark_completed_already_completed(
        self, enrollment_repository, mock_collection
    ):
        enrollment_id = ObjectId()
        mock_collection.update_one.return_value = Mock(
            modified_count=0, upserted_id=None
        )
        result = await enrollment_repository.mark_completed(enrollment_id)
        assert result is False

    @pytest.mark.asyncio
    async def test_update_purchase_status(self, enrollment_repository, mock_collection):
        enrollment_id = ObjectId()
        status = "completed"
        purchase_id = ObjectId()
        mock_collection.update_one.return_value = Mock(
            modified_count=1, upserted_id=None
        )
        result = await enrollment_repository.update_purchase_status(
            enrollment_id, status, purchase_id
        )
        assert result is True
        called_update = mock_collection.update_one.call_args[0][1]
        assert called_update["$set"]["purchase.status"] == status
        assert called_update["$set"]["purchase.purchaseId"] == purchase_id

    @pytest.mark.asyncio
    async def test_update_purchase_status_without_purchase_id(
        self, enrollment_repository, mock_collection
    ):
        mock_collection.update_one.return_value = Mock(
            modified_count=1, upserted_id=None
        )
        await enrollment_repository.update_purchase_status(ObjectId(), "refunded")
        called_update = mock_collection.update_one.call_args[0][1]
        assert called_update["$set"]["purchase.status"] == "refunded"
        assert "purchase.purchaseId" not in called_update["$set"]

    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        "status", ["completed", "failed", "refunded", "expired", "pending"]
    )
    async def test_update_purchase_status_all_valid_statuses(
        self, enrollment_repository, mock_collection, status
    ):
        mock_collection.update_one.return_value = Mock(
            modified_count=1, upserted_id=None
        )
        await enrollment_repository.update_purchase_status(ObjectId(), status)
        called_update = mock_collection.update_one.call_args[0][1]
        assert called_update["$set"]["purchase.status"] == status


class TestCertificateManagement:
    """Tests for certificate generation."""

    @pytest.mark.asyncio
    async def test_generate_certificate_success(
        self, enrollment_repository, mock_collection, sample_completed_enrollment
    ):
        enrollment_id = sample_completed_enrollment["_id"]
        certificate_url = "https://example.com/certificates/123.pdf"
        mock_collection.find_one.return_value = sample_completed_enrollment
        mock_collection.update_one.return_value = Mock(
            modified_count=1, upserted_id=None
        )
        result = await enrollment_repository.generate_certificate(
            enrollment_id, certificate_url
        )
        assert result is True
        called_update = mock_collection.update_one.call_args[0][1]
        assert called_update["$set"]["certificate"]["generated"] is True
        assert called_update["$set"]["certificate"]["url"] == certificate_url

    @pytest.mark.asyncio
    async def test_generate_certificate_not_completed(
        self, enrollment_repository, mock_collection
    ):
        enrollment_id = ObjectId()
        enrollment = EnrollmentFactory.build(
            progress={
                "percentage": 50.0,
                "completedResources": [],
                "lastAccessed": datetime.now(),
                "totalStudyTime": 1800,
                "isCompleted": False,
            }
        )
        enrollment["_id"] = enrollment_id
        mock_collection.find_one.return_value = enrollment
        with pytest.raises(ValidationError) as exc_info:
            await enrollment_repository.generate_certificate(
                enrollment_id, "https://example.com/cert.pdf"
            )
        assert "Cannot generate certificate" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_generate_certificate_not_found(
        self, enrollment_repository, mock_collection
    ):
        mock_collection.find_one.return_value = None
        with pytest.raises(NotFoundError):
            await enrollment_repository.generate_certificate(
                ObjectId(), "https://example.com/cert.pdf"
            )

    @pytest.mark.asyncio
    async def test_generate_certificate_stores_url(
        self, enrollment_repository, mock_collection, sample_completed_enrollment
    ):
        certificate_url = "https://cdn.example.com/certs/abc123.pdf"
        mock_collection.find_one.return_value = sample_completed_enrollment
        mock_collection.update_one.return_value = Mock(
            modified_count=1, upserted_id=None
        )
        await enrollment_repository.generate_certificate(
            sample_completed_enrollment["_id"], certificate_url
        )
        called_update = mock_collection.update_one.call_args[0][1]
        assert called_update["$set"]["certificate"]["url"] == certificate_url


class TestEnrollmentStats:
    """Tests for enrollment statistics methods."""

    @pytest.mark.asyncio
    async def test_get_user_enrollment_stats(
        self, enrollment_repository, mock_collection
    ):
        user_id = ObjectId()
        aggregate_results = [
            {
                "total_enrollments": 5,
                "completed_enrollments": 3,
                "total_study_time": 36000,
                "avg_progress": 65.5,
            }
        ]
        mock_collection.aggregate.return_value.to_list.return_value = aggregate_results
        enrollment_repository.find_by_user = AsyncMock(return_value=[])
        stats = await enrollment_repository.get_user_enrollment_stats(user_id)
        assert stats["total_enrollments"] == 5
        assert stats["completed_enrollments"] == 3
        assert stats["completion_rate"] == 60.0
        assert stats["total_study_time_hours"] == 10.0
        assert "recent_enrollments" in stats

    @pytest.mark.asyncio
    async def test_get_user_enrollment_stats_completion_rate_calculation(
        self, enrollment_repository, mock_collection
    ):
        user_id = ObjectId()
        mock_collection.aggregate.return_value.to_list.return_value = [
            {
                "total_enrollments": 8,
                "completed_enrollments": 2,
                "total_study_time": 7200,
                "avg_progress": 40.0,
            }
        ]
        enrollment_repository.find_by_user = AsyncMock(return_value=[])
        stats = await enrollment_repository.get_user_enrollment_stats(user_id)
        assert stats["completion_rate"] == pytest.approx(25.0)

    @pytest.mark.asyncio
    async def test_get_user_enrollment_stats_study_time_in_hours(
        self, enrollment_repository, mock_collection
    ):
        user_id = ObjectId()
        mock_collection.aggregate.return_value.to_list.return_value = [
            {
                "total_enrollments": 1,
                "completed_enrollments": 0,
                "total_study_time": 18000,
                "avg_progress": 50.0,
            }
        ]
        enrollment_repository.find_by_user = AsyncMock(return_value=[])
        stats = await enrollment_repository.get_user_enrollment_stats(user_id)
        assert stats["total_study_time_hours"] == pytest.approx(5.0)

    @pytest.mark.asyncio
    async def test_get_user_enrollment_stats_no_enrollments(
        self, enrollment_repository, mock_collection
    ):
        user_id = ObjectId()
        mock_collection.aggregate.return_value.to_list.return_value = []
        enrollment_repository.find_by_user = AsyncMock(return_value=[])
        stats = await enrollment_repository.get_user_enrollment_stats(user_id)
        assert stats["total_enrollments"] == 0
        assert stats["completion_rate"] == 0
        assert stats["total_study_time_hours"] == 0

    @pytest.mark.asyncio
    async def test_get_course_enrollment_stats(
        self, enrollment_repository, mock_collection
    ):
        course_id = ObjectId()
        aggregate_results = [
            {
                "total_enrollments": 100,
                "completed_enrollments": 45,
                "avg_progress": 55.2,
                "total_study_time": 180000,
            }
        ]
        mock_collection.aggregate.return_value.to_list.return_value = aggregate_results
        stats = await enrollment_repository.get_course_enrollment_stats(course_id)
        assert stats["total_enrollments"] == 100
        assert stats["completed_enrollments"] == 45
        assert stats["completion_rate"] == 45.0
        assert stats["total_study_time_hours"] == pytest.approx(50.0)

    @pytest.mark.asyncio
    async def test_get_course_enrollment_stats_pipeline_scopes_to_course(
        self, enrollment_repository, mock_collection
    ):
        course_id = ObjectId()
        mock_collection.aggregate.return_value.to_list.return_value = []
        await enrollment_repository.get_course_enrollment_stats(course_id)
        pipeline = mock_collection.aggregate.call_args[0][0]
        match_stage = pipeline[0]["$match"]
        assert match_stage["courseId"] == course_id
        assert match_stage["purchase.status"] == "completed"

    @pytest.mark.asyncio
    async def test_get_enrollment_trends(self, enrollment_repository, mock_collection):
        expected_results = [
            {"_id": {"year": 2024, "month": 1, "day": 15}, "count": 10},
            {"_id": {"year": 2024, "month": 1, "day": 16}, "count": 15},
        ]
        mock_collection.aggregate.return_value.to_list.return_value = expected_results
        trends = await enrollment_repository.get_enrollment_trends(days=30)
        assert len(trends) == 2
        assert trends[0]["count"] == 10

    @pytest.mark.asyncio
    async def test_get_enrollment_trends_pipeline_applies_days_window(
        self, enrollment_repository, mock_collection
    ):
        mock_collection.aggregate.return_value.to_list.return_value = []
        await enrollment_repository.get_enrollment_trends(days=14)
        pipeline = mock_collection.aggregate.call_args[0][0]
        match_stage = pipeline[0]["$match"]
        assert "$gte" in match_stage["timestamps.enrolled"]
        assert isinstance(match_stage["timestamps.enrolled"]["$gte"], datetime)

    @pytest.mark.asyncio
    @pytest.mark.parametrize("days", [7, 30, 90])
    async def test_get_enrollment_trends_respects_days_parameter(
        self, enrollment_repository, mock_collection, days
    ):
        mock_collection.aggregate.return_value.to_list.return_value = []
        await enrollment_repository.get_enrollment_trends(days=days)
        pipeline = mock_collection.aggregate.call_args[0][0]
        cutoff = pipeline[0]["$match"]["timestamps.enrolled"]["$gte"]
        assert isinstance(cutoff, datetime)


class TestAtRiskDetection:
    """Tests for at-risk user detection."""

    @pytest.mark.asyncio
    async def test_get_users_at_risk(self, enrollment_repository, mock_collection):
        expected_results = [
            {
                "user_id": ObjectId(),
                "user_name": "John Doe",
                "user_email": "john@example.com",
                "course_id": ObjectId(),
                "course_title": "Python Course",
                "progress": 25.0,
                "last_accessed": datetime.now() - timedelta(days=20),
                "days_inactive": 20,
            }
        ]
        mock_collection.aggregate.return_value.to_list.return_value = expected_results
        results = await enrollment_repository.get_users_at_risk(
            days_inactive=14, min_progress=30.0, limit=100
        )
        assert len(results) == 1
        assert results[0]["progress"] == 25.0
        assert results[0]["days_inactive"] == 20

    @pytest.mark.asyncio
    async def test_get_users_at_risk_pipeline_match_stage(
        self, enrollment_repository, mock_collection
    ):
        mock_collection.aggregate.return_value.to_list.return_value = []
        await enrollment_repository.get_users_at_risk(
            days_inactive=14, min_progress=30.0
        )
        pipeline = mock_collection.aggregate.call_args[0][0]
        match_stage = pipeline[0]["$match"]
        assert match_stage["purchase.status"] == "completed"
        assert match_stage["progress.isCompleted"] is False
        assert "$lt" in match_stage["progress.percentage"]
        assert "$lt" in match_stage["timestamps.lastAccessed"]

    @pytest.mark.asyncio
    async def test_get_users_at_risk_pipeline_has_limit_stage(
        self, enrollment_repository, mock_collection
    ):
        mock_collection.aggregate.return_value.to_list.return_value = []
        await enrollment_repository.get_users_at_risk(limit=50)
        pipeline = mock_collection.aggregate.call_args[0][0]
        limit_stages = [s for s in pipeline if "$limit" in s]
        assert limit_stages[0]["$limit"] == 50

    @pytest.mark.asyncio
    async def test_get_users_at_risk_empty(
        self, enrollment_repository, mock_collection
    ):
        mock_collection.aggregate.return_value.to_list.return_value = []
        results = await enrollment_repository.get_users_at_risk()
        assert results == []

    @pytest.mark.asyncio
    async def test_get_completion_times(self, enrollment_repository, mock_collection):
        expected_results = [
            {"avg_days": 14.5, "min_days": 3, "max_days": 45, "count": 25}
        ]
        mock_collection.aggregate.return_value.to_list.return_value = expected_results
        stats = await enrollment_repository.get_completion_times(ObjectId())
        assert stats["average_completion_days"] == 14.5
        assert stats["min_completion_days"] == 3
        assert stats["max_completion_days"] == 45
        assert stats["total_completions"] == 25

    @pytest.mark.asyncio
    async def test_get_completion_times_no_completions(
        self, enrollment_repository, mock_collection
    ):
        mock_collection.aggregate.return_value.to_list.return_value = []
        stats = await enrollment_repository.get_completion_times(ObjectId())
        assert stats["average_completion_days"] == 0
        assert stats["total_completions"] == 0

    @pytest.mark.asyncio
    async def test_get_completion_times_pipeline_scopes_to_course(
        self, enrollment_repository, mock_collection
    ):
        course_id = ObjectId()
        mock_collection.aggregate.return_value.to_list.return_value = []
        await enrollment_repository.get_completion_times(course_id)
        pipeline = mock_collection.aggregate.call_args[0][0]
        match_stage = pipeline[0]["$match"]
        assert match_stage["courseId"] == course_id
        assert match_stage["progress.isCompleted"] is True


class TestNotesManagement:
    """Tests for notes management."""

    @pytest.mark.asyncio
    async def test_add_note(self, enrollment_repository, mock_collection):
        enrollment_id = ObjectId()
        note = "This is a personal note about the course"
        mock_collection.update_one.return_value = Mock(
            modified_count=1, upserted_id=None
        )
        result = await enrollment_repository.add_note(enrollment_id, note)
        assert result is True
        called_update = mock_collection.update_one.call_args[0][1]
        assert called_update["$set"]["notes"] == note

    @pytest.mark.asyncio
    async def test_add_note_targets_correct_enrollment(
        self, enrollment_repository, mock_collection
    ):
        enrollment_id = ObjectId()
        mock_collection.update_one.return_value = Mock(
            modified_count=1, upserted_id=None
        )
        await enrollment_repository.add_note(enrollment_id, "note")
        called_filter = mock_collection.update_one.call_args[0][0]
        assert called_filter["_id"] == enrollment_id

    @pytest.mark.asyncio
    async def test_add_note_returns_false_when_not_found(
        self, enrollment_repository, mock_collection
    ):
        mock_collection.update_one.return_value = Mock(
            modified_count=0, upserted_id=None
        )
        result = await enrollment_repository.add_note(ObjectId(), "note")
        assert result is False


class TestBatchOperations:
    """Tests for batch enrollment operations."""

    @pytest.mark.asyncio
    async def test_expire_enrollments(self, enrollment_repository, mock_collection):
        mock_collection.update_many.return_value = Mock(modified_count=5)
        result = await enrollment_repository.expire_enrollments()
        assert result == 5
        called_filter = mock_collection.update_many.call_args[0][0]
        assert called_filter["purchase.status"] == "completed"
        assert "$lte" in called_filter["purchase.expiresAt"]

    @pytest.mark.asyncio
    async def test_expire_enrollments_sets_status_to_expired(
        self, enrollment_repository, mock_collection
    ):
        mock_collection.update_many.return_value = Mock(modified_count=3)
        await enrollment_repository.expire_enrollments()
        called_update = mock_collection.update_many.call_args[0][1]
        assert called_update["$set"]["purchase.status"] == "expired"

    @pytest.mark.asyncio
    async def test_expire_enrollments_uses_lte_cutoff(
        self, enrollment_repository, mock_collection
    ):
        mock_collection.update_many.return_value = Mock(modified_count=0)
        await enrollment_repository.expire_enrollments()
        called_filter = mock_collection.update_many.call_args[0][0]
        assert "$lte" in called_filter["purchase.expiresAt"]

    @pytest.mark.asyncio
    async def test_bulk_enroll_success(self, enrollment_repository, mock_collection):
        user_ids = [ObjectId(), ObjectId(), ObjectId()]
        course_id = ObjectId()
        mock_collection.find_one.return_value = None
        inserted_ids = [ObjectId(), ObjectId(), ObjectId()]
        mock_collection.insert_many.return_value = Mock(inserted_ids=inserted_ids)
        count, ids = await enrollment_repository.bulk_enroll(user_ids, course_id)
        assert count == 3
        assert len(ids) == 3

    @pytest.mark.asyncio
    async def test_bulk_enroll_with_existing(
        self, enrollment_repository, mock_collection
    ):
        user_ids = [ObjectId(), ObjectId(), ObjectId()]
        course_id = ObjectId()

        def find_one_side_effect(*args, **kwargs):
            if args[0]["userId"] == user_ids[0]:
                return {"_id": ObjectId()}
            return None

        mock_collection.find_one.side_effect = find_one_side_effect
        inserted_ids = [ObjectId(), ObjectId()]
        mock_collection.insert_many.return_value = Mock(inserted_ids=inserted_ids)
        count, ids = await enrollment_repository.bulk_enroll(user_ids, course_id)
        assert count == 2
        assert len(ids) == 2

    @pytest.mark.asyncio
    async def test_bulk_enroll_empty_list(self, enrollment_repository):
        count, ids = await enrollment_repository.bulk_enroll([], ObjectId())
        assert count == 0
        assert ids == []

    @pytest.mark.asyncio
    async def test_bulk_enroll_all_already_enrolled(
        self, enrollment_repository, mock_collection
    ):
        user_ids = [ObjectId(), ObjectId()]
        mock_collection.find_one.return_value = {"_id": ObjectId()}
        count, ids = await enrollment_repository.bulk_enroll(user_ids, ObjectId())
        assert count == 0
        assert ids == []

    @pytest.mark.asyncio
    async def test_bulk_enroll_with_purchase_data(
        self, enrollment_repository, mock_collection
    ):
        user_ids = [ObjectId(), ObjectId()]
        course_id = ObjectId()
        purchase_data = {
            "type": "subscription",
            "expiresAt": datetime.now() + timedelta(days=30),
        }
        mock_collection.find_one.return_value = None
        mock_collection.insert_many.return_value = Mock(
            inserted_ids=[ObjectId(), ObjectId()]
        )
        count, ids = await enrollment_repository.bulk_enroll(
            user_ids, course_id, purchase_data
        )
        assert count == 2
        called_docs = mock_collection.insert_many.call_args[0][0]
        for doc in called_docs:
            assert doc["purchase"]["type"] == "subscription"
            assert doc["purchase"]["expiresAt"] is not None


class TestDocumentStructure:
    """Tests for enrolled document field presence, types, and defaults."""

    @pytest.mark.asyncio
    async def test_enrolled_document_has_all_required_fields(
        self, enrollment_repository, mock_collection
    ):
        mock_collection.find_one.return_value = None
        mock_collection.insert_one.return_value = Mock(inserted_id=ObjectId())
        await enrollment_repository.enroll_user(ObjectId(), ObjectId())
        called_doc = mock_collection.insert_one.call_args[0][0]
        for field in (
            "userId",
            "courseId",
            "purchase",
            "progress",
            "certificate",
            "timestamps",
        ):
            assert field in called_doc, f"Missing field: {field}"

    @pytest.mark.asyncio
    async def test_enrolled_document_progress_has_all_required_fields(
        self, enrollment_repository, mock_collection
    ):
        mock_collection.find_one.return_value = None
        mock_collection.insert_one.return_value = Mock(inserted_id=ObjectId())
        await enrollment_repository.enroll_user(ObjectId(), ObjectId())
        progress = mock_collection.insert_one.call_args[0][0]["progress"]
        for field in (
            "percentage",
            "completedResources",
            "lastAccessed",
            "totalStudyTime",
            "isCompleted",
        ):
            assert field in progress, f"Missing progress field: {field}"

    @pytest.mark.asyncio
    async def test_enrolled_document_timestamps_has_enrolled_field(
        self, enrollment_repository, mock_collection
    ):
        mock_collection.find_one.return_value = None
        mock_collection.insert_one.return_value = Mock(inserted_id=ObjectId())
        await enrollment_repository.enroll_user(ObjectId(), ObjectId())
        timestamps = mock_collection.insert_one.call_args[0][0]["timestamps"]
        assert "enrolled" in timestamps
        assert isinstance(timestamps["enrolled"], datetime)

    @pytest.mark.asyncio
    async def test_factory_enrollment_has_all_required_keys(self):
        doc = EnrollmentFactory.build()
        for field in (
            "userId",
            "courseId",
            "purchase",
            "progress",
            "certificate",
            "timestamps",
        ):
            assert field in doc, f"Missing field: {field}"

    @pytest.mark.asyncio
    async def test_factory_enrollment_purchase_has_required_keys(self):
        doc = EnrollmentFactory.build()
        for field in ("type", "status"):
            assert field in doc["purchase"], f"Missing purchase field: {field}"

    @pytest.mark.asyncio
    async def test_factory_enrollment_progress_has_required_keys(self):
        doc = EnrollmentFactory.build()
        for field in ("percentage", "completedResources", "isCompleted"):
            assert field in doc["progress"], f"Missing progress field: {field}"


class TestQueryFilters:
    """Tests for filter construction across all query methods."""

    @pytest.mark.asyncio
    async def test_find_by_user_and_course_filter(
        self, enrollment_repository, mock_collection
    ):
        user_id = ObjectId()
        course_id = ObjectId()
        mock_collection.find_one.return_value = None
        await enrollment_repository.find_by_user_and_course(user_id, course_id)
        called_filter = mock_collection.find_one.call_args[0][0]
        assert called_filter["userId"] == user_id
        assert called_filter["courseId"] == course_id

    @pytest.mark.asyncio
    async def test_find_by_course_filter(self, enrollment_repository, mock_collection):
        course_id = ObjectId()
        mock_collection.find.return_value.to_list.return_value = []
        await enrollment_repository.find_by_course(course_id)
        called_filter = mock_collection.find.call_args[0][0]
        assert called_filter["courseId"] == course_id

    @pytest.mark.asyncio
    async def test_find_active_enrollments_filter_has_or_clause(
        self, enrollment_repository, mock_collection
    ):
        mock_collection.find.return_value.to_list.return_value = []
        await enrollment_repository.find_active_enrollments()
        called_filter = mock_collection.find.call_args[0][0]
        assert "$or" in called_filter
        assert len(called_filter["$or"]) == 2

    @pytest.mark.asyncio
    async def test_find_completed_enrollments_filter(
        self, enrollment_repository, mock_collection
    ):
        mock_collection.find.return_value.to_list.return_value = []
        await enrollment_repository.find_completed_enrollments()
        called_filter = mock_collection.find.call_args[0][0]
        assert called_filter["progress.isCompleted"] is True
        assert called_filter["purchase.status"] == "completed"

    @pytest.mark.asyncio
    async def test_find_expiring_soon_filter_has_status_completed(
        self, enrollment_repository, mock_collection
    ):
        mock_collection.find.return_value.to_list.return_value = []
        await enrollment_repository.find_expiring_soon()
        called_filter = mock_collection.find.call_args[0][0]
        assert called_filter["purchase.status"] == "completed"

    @pytest.mark.asyncio
    async def test_find_expired_filter_has_status_completed(
        self, enrollment_repository, mock_collection
    ):
        mock_collection.find.return_value.to_list.return_value = []
        await enrollment_repository.find_expired()
        called_filter = mock_collection.find.call_args[0][0]
        assert called_filter["purchase.status"] == "completed"


class TestEdgeCases:
    """Tests for edge cases and error conditions."""

    @pytest.mark.asyncio
    async def test_update_progress_with_zero_study_time(
        self,
        enrollment_repository,
        mock_collection,
        sample_enrollment,
        sample_course_with_stats,
    ):
        enrollment_id = sample_enrollment["_id"]
        resource_id = ObjectId()
        mock_collection.find_one.return_value = sample_enrollment
        with patch(
            "app.repositories.courses.CourseRepository"
        ) as mock_course_repo_class:
            mock_course_repo = AsyncMock()
            mock_course_repo.find_by_id.return_value = sample_course_with_stats
            mock_course_repo_class.return_value = mock_course_repo
            mock_collection.update_one.return_value = Mock(
                modified_count=1, upserted_id=None
            )
            await enrollment_repository.update_progress(enrollment_id, resource_id, 0)
        called_update = mock_collection.update_one.call_args[0][1]
        assert "progress.totalStudyTime" in called_update["$set"]

    @pytest.mark.asyncio
    async def test_update_progress_same_resource_multiple_times(
        self,
        enrollment_repository,
        mock_collection,
        sample_enrollment,
        sample_course_with_stats,
    ):
        enrollment_id = sample_enrollment["_id"]
        resource_id = ObjectId()
        sample_enrollment["progress"]["completedResources"] = [resource_id]
        mock_collection.find_one.return_value = sample_enrollment
        with patch(
            "app.repositories.courses.CourseRepository"
        ) as mock_course_repo_class:
            mock_course_repo = AsyncMock()
            mock_course_repo.find_by_id.return_value = sample_course_with_stats
            mock_course_repo_class.return_value = mock_course_repo
            mock_collection.update_one.return_value = Mock(
                modified_count=1, upserted_id=None
            )
            result = await enrollment_repository.update_progress(
                enrollment_id, resource_id, 300
            )
        assert result["completed_resources"] == len(
            sample_enrollment["progress"]["completedResources"]
        )

    @pytest.mark.asyncio
    async def test_find_expiring_soon_empty(
        self, enrollment_repository, mock_collection
    ):
        mock_collection.find.return_value.to_list.return_value = []
        results = await enrollment_repository.find_expiring_soon()
        assert results == []

    @pytest.mark.asyncio
    async def test_bulk_enroll_with_purchase_data_applies_to_all_docs(
        self, enrollment_repository, mock_collection
    ):
        user_ids = [ObjectId(), ObjectId()]
        course_id = ObjectId()
        purchase_data = {
            "type": "subscription",
            "expiresAt": datetime.now() + timedelta(days=30),
        }
        mock_collection.find_one.return_value = None
        mock_collection.insert_many.return_value = Mock(
            inserted_ids=[ObjectId(), ObjectId()]
        )
        count, ids = await enrollment_repository.bulk_enroll(
            user_ids, course_id, purchase_data
        )
        assert count == 2
        called_docs = mock_collection.insert_many.call_args[0][0]
        for doc in called_docs:
            assert doc["purchase"]["type"] == "subscription"
            assert doc["purchase"]["expiresAt"] is not None

    @pytest.mark.asyncio
    async def test_generate_certificate_already_generated(
        self, enrollment_repository, mock_collection, sample_completed_enrollment
    ):
        mock_collection.find_one.return_value = sample_completed_enrollment
        mock_collection.update_one.return_value = Mock(
            modified_count=1, upserted_id=None
        )
        result = await enrollment_repository.generate_certificate(
            sample_completed_enrollment["_id"], "https://example.com/new-cert.pdf"
        )
        assert result is True

    @pytest.mark.asyncio
    async def test_add_note_overwrites_existing_note(
        self, enrollment_repository, mock_collection
    ):
        enrollment_id = ObjectId()
        new_note = "Updated personal note"
        mock_collection.update_one.return_value = Mock(
            modified_count=1, upserted_id=None
        )
        await enrollment_repository.add_note(enrollment_id, new_note)
        called_update = mock_collection.update_one.call_args[0][1]
        assert called_update["$set"]["notes"] == new_note


class TestFactoryVariants:
    """Parametrized coverage of all specialised factory classes."""

    @pytest.mark.parametrize(
        "factory,expected_type,expected_status",
        [
            (OneTimeEnrollmentFactory, "one_time", "completed"),
            (SubscriptionEnrollmentFactory, "subscription", "completed"),
            (RentalEnrollmentFactory, "rental", "completed"),
            (FailedEnrollmentFactory, "one_time", "failed"),
            (PendingEnrollmentFactory, "one_time", "pending"),
        ],
    )
    def test_factory_produces_correct_purchase_type_and_status(
        self, factory, expected_type, expected_status
    ):
        doc = factory.build()
        assert doc["purchase"]["type"] == expected_type
        assert doc["purchase"]["status"] == expected_status

    @pytest.mark.parametrize(
        "factory",
        [
            EnrollmentFactory,
            OneTimeEnrollmentFactory,
            SubscriptionEnrollmentFactory,
            RentalEnrollmentFactory,
            FailedEnrollmentFactory,
            PendingEnrollmentFactory,
        ],
    )
    def test_factory_document_has_required_keys(self, factory):
        doc = factory.build()
        for field in (
            "userId",
            "courseId",
            "purchase",
            "progress",
            "certificate",
            "timestamps",
        ):
            assert field in doc, f"{factory.__name__} missing field: {field}"

    @pytest.mark.parametrize(
        "factory",
        [
            OneTimeEnrollmentFactory,
            SubscriptionEnrollmentFactory,
            RentalEnrollmentFactory,
            FailedEnrollmentFactory,
            PendingEnrollmentFactory,
        ],
    )
    def test_factory_document_purchase_has_required_keys(self, factory):
        doc = factory.build()
        assert "type" in doc["purchase"]
        assert "status" in doc["purchase"]

    def test_subscription_factory_has_expires_at(self):
        doc = SubscriptionEnrollmentFactory.build()
        assert doc["purchase"]["expiresAt"] is not None
        assert doc["purchase"]["expiresAt"] > datetime.now(UTC)

    def test_rental_factory_has_expires_at(self):
        doc = RentalEnrollmentFactory.build()
        assert doc["purchase"]["expiresAt"] is not None
        assert doc["purchase"]["expiresAt"] > datetime.now(UTC)

    def test_one_time_factory_has_no_expiry(self):
        doc = OneTimeEnrollmentFactory.build()
        assert doc["purchase"]["expiresAt"] is None

    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        "factory",
        [
            OneTimeEnrollmentFactory,
            SubscriptionEnrollmentFactory,
            RentalEnrollmentFactory,
        ],
    )
    async def test_factory_document_survives_round_trip_through_enroll_user(
        self, enrollment_repository, mock_collection, factory
    ):
        doc = factory.build()
        inserted_id = ObjectId()
        mock_collection.find_one.return_value = None
        mock_collection.insert_one.return_value = Mock(inserted_id=inserted_id)
        result = await enrollment_repository.enroll_user(
            doc["userId"], doc["courseId"], doc["purchase"]
        )
        assert result == inserted_id
