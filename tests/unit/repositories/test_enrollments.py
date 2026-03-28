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
from decimal import Decimal
from unittest.mock import AsyncMock, Mock, patch

import pytest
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

# ──────────────────────────────────────────────────────────────────────────────
# Helpers
# ──────────────────────────────────────────────────────────────────────────────


def _cursor(*docs):
    """
    Return a synchronous cursor mock that supports sort/limit/skip chaining
    and is consumable by list().
    """
    cursor = Mock()
    cursor.sort.return_value = cursor
    cursor.limit.return_value = cursor
    cursor.skip.return_value = cursor
    cursor.__iter__ = Mock(return_value=iter(list(docs)))
    return cursor


def _update_mock(modified_count=1):
    """Return a mock pymongo UpdateResult."""
    result = Mock()
    result.modified_count = modified_count
    result.upserted_id = None
    return result


def _insert_mock(inserted_id=None):
    """Return a mock pymongo InsertOneResult."""
    result = Mock()
    result.inserted_id = inserted_id or ObjectId()
    return result


def _insert_many_mock(inserted_ids=None):
    """Return a mock pymongo InsertManyResult."""
    result = Mock()
    result.inserted_ids = inserted_ids or [ObjectId()]
    return result


def _delete_mock(deleted_count=0):
    """Return a mock pymongo DeleteResult."""
    result = Mock()
    result.deleted_count = deleted_count
    return result


def _make_enrollment(**kwargs):
    """Build an enrollment dict with a pre-assigned _id."""
    doc = EnrollmentFactory.build(**kwargs)
    doc["_id"] = ObjectId()
    return doc


# ──────────────────────────────────────────────────────────────────────────────
# TestEnrollmentFindMethods
# ──────────────────────────────────────────────────────────────────────────────


class TestEnrollmentFindMethods:
    """Tests for specialized find methods."""

    @pytest.mark.asyncio
    async def test_find_by_user_and_course_success(
        self, enrollment_repository, mock_collection, sample_enrollment
    ):
        """Test finding enrollment by user and course."""
        mock_collection.find_one.return_value = sample_enrollment

        result = await enrollment_repository.find_by_user_and_course(
            sample_enrollment["userId"],
            sample_enrollment["courseId"],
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
        """Test finding enrollment when not found."""
        mock_collection.find_one.return_value = None

        result = await enrollment_repository.find_by_user_and_course(
            ObjectId(), ObjectId()
        )

        assert result is None

    @pytest.mark.asyncio
    async def test_find_by_user(
        self, enrollment_repository, mock_collection, sample_enrollment
    ):
        """Test finding enrollments by user."""
        user_id = sample_enrollment["userId"]
        mock_collection.find.return_value = _cursor(sample_enrollment)

        results = await enrollment_repository.find_by_user(user_id)

        assert len(results) == 1
        called_filter = mock_collection.find.call_args[0][0]
        assert called_filter["userId"] == user_id

    @pytest.mark.asyncio
    async def test_find_by_user_with_status_filter(
        self, enrollment_repository, mock_collection, sample_enrollment
    ):
        """Test finding enrollments by user with status filter."""
        user_id = sample_enrollment["userId"]
        status = "completed"
        mock_collection.find.return_value = _cursor(sample_enrollment)

        await enrollment_repository.find_by_user(user_id, status=status)

        called_filter = mock_collection.find.call_args[0][0]
        assert called_filter["userId"] == user_id
        assert called_filter["purchase.status"] == status

    @pytest.mark.asyncio
    async def test_find_by_user_no_status_filter_when_omitted(
        self, enrollment_repository, mock_collection, sample_enrollment
    ):
        """Test that omitting status does not add purchase.status to the filter."""
        user_id = sample_enrollment["userId"]
        mock_collection.find.return_value = _cursor(sample_enrollment)

        await enrollment_repository.find_by_user(user_id)

        called_filter = mock_collection.find.call_args[0][0]
        assert "purchase.status" not in called_filter

    @pytest.mark.asyncio
    async def test_find_by_user_empty(self, enrollment_repository, mock_collection):
        """Test finding enrollments for a user with none."""
        mock_collection.find.return_value = _cursor()

        results = await enrollment_repository.find_by_user(ObjectId())

        assert results == []

    @pytest.mark.asyncio
    async def test_find_by_course(
        self, enrollment_repository, mock_collection, sample_enrollment
    ):
        """Test finding enrollments by course."""
        course_id = sample_enrollment["courseId"]
        mock_collection.find.return_value = _cursor(sample_enrollment)

        results = await enrollment_repository.find_by_course(course_id)

        assert len(results) == 1
        called_filter = mock_collection.find.call_args[0][0]
        assert called_filter["courseId"] == course_id

    @pytest.mark.asyncio
    async def test_find_by_course_with_status_filter(
        self, enrollment_repository, mock_collection, sample_enrollment
    ):
        """Test finding enrollments by course with status filter."""
        course_id = sample_enrollment["courseId"]
        mock_collection.find.return_value = _cursor(sample_enrollment)

        await enrollment_repository.find_by_course(course_id, status="completed")

        called_filter = mock_collection.find.call_args[0][0]
        assert called_filter["courseId"] == course_id
        assert called_filter["purchase.status"] == "completed"

    @pytest.mark.asyncio
    async def test_find_active_enrollments(
        self, enrollment_repository, mock_collection, sample_enrollment
    ):
        """Test finding active enrollments."""
        mock_collection.find.return_value = _cursor(sample_enrollment)

        results = await enrollment_repository.find_active_enrollments()

        assert len(results) == 1
        called_filter = mock_collection.find.call_args[0][0]
        assert called_filter["purchase.status"] == "completed"
        assert "$or" in called_filter

    @pytest.mark.asyncio
    async def test_find_active_enrollments_for_user(
        self, enrollment_repository, mock_collection, sample_enrollment
    ):
        """Test finding active enrollments for specific user."""
        user_id = sample_enrollment["userId"]
        mock_collection.find.return_value = _cursor(sample_enrollment)

        await enrollment_repository.find_active_enrollments(user_id=user_id)

        called_filter = mock_collection.find.call_args[0][0]
        assert called_filter["userId"] == user_id

    @pytest.mark.asyncio
    async def test_find_active_enrollments_no_user_filter_when_omitted(
        self, enrollment_repository, mock_collection
    ):
        """Test that omitting user_id does not add userId to the active filter."""
        mock_collection.find.return_value = _cursor()

        await enrollment_repository.find_active_enrollments()

        called_filter = mock_collection.find.call_args[0][0]
        assert "userId" not in called_filter

    @pytest.mark.asyncio
    async def test_find_completed_enrollments(
        self, enrollment_repository, mock_collection, sample_completed_enrollment
    ):
        """Test finding completed enrollments."""
        mock_collection.find.return_value = _cursor(sample_completed_enrollment)

        results = await enrollment_repository.find_completed_enrollments()

        assert len(results) == 1
        called_filter = mock_collection.find.call_args[0][0]
        assert called_filter["progress.isCompleted"] is True

    @pytest.mark.asyncio
    async def test_find_expiring_soon(self, enrollment_repository, mock_collection):
        """Test finding enrollments expiring soon."""
        expiring_enrollment = EnrollmentFactory.build(
            purchase={
                "type": "subscription",
                "status": "completed",
                "expiresAt": datetime.now(UTC) + timedelta(days=3),
            }
        )
        mock_collection.find.return_value = _cursor(expiring_enrollment)

        results = await enrollment_repository.find_expiring_soon(days_threshold=7)

        assert len(results) == 1

    @pytest.mark.asyncio
    async def test_find_expiring_soon_filter_uses_window(
        self, enrollment_repository, mock_collection
    ):
        """Test that find_expiring_soon uses a $gt/$lte window on purchase.expiresAt."""
        mock_collection.find.return_value = _cursor()

        await enrollment_repository.find_expiring_soon(days_threshold=7)

        called_filter = mock_collection.find.call_args[0][0]
        assert "$gt" in called_filter["purchase.expiresAt"]
        assert "$lte" in called_filter["purchase.expiresAt"]

    @pytest.mark.asyncio
    async def test_find_expired(self, enrollment_repository, mock_collection):
        """Test finding expired enrollments."""
        expired_enrollment = EnrollmentFactory.build(
            purchase={
                "type": "subscription",
                "status": "completed",
                "expiresAt": datetime.now(UTC) - timedelta(days=1),
            }
        )
        mock_collection.find.return_value = _cursor(expired_enrollment)

        results = await enrollment_repository.find_expired()

        assert len(results) == 1

    @pytest.mark.asyncio
    async def test_find_expired_filter_uses_lte(
        self, enrollment_repository, mock_collection
    ):
        """Test that find_expired uses $lte for the expiry cutoff."""
        mock_collection.find.return_value = _cursor()

        await enrollment_repository.find_expired()

        called_filter = mock_collection.find.call_args[0][0]
        assert "$lte" in called_filter["purchase.expiresAt"]


# ──────────────────────────────────────────────────────────────────────────────
# TestEnrollmentCreation
# ──────────────────────────────────────────────────────────────────────────────


class TestEnrollmentCreation:
    """Tests for enrollment creation."""

    @pytest.mark.asyncio
    async def test_enroll_user_success(self, enrollment_repository, mock_collection):
        """Test enrolling a user in a course."""
        user_id = ObjectId()
        course_id = ObjectId()
        inserted_id = ObjectId()

        mock_collection.find_one.return_value = None
        mock_collection.insert_one.return_value = _insert_mock(inserted_id)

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
        """Test enrolling with purchase data."""
        user_id = ObjectId()
        course_id = ObjectId()
        purchase_id = ObjectId()
        purchase_data = {
            "type": "subscription",
            "amount": Decimal("49.99"),
            "currency": "USD",
            "expiresAt": datetime.now(UTC) + timedelta(days=30),
            "purchaseId": purchase_id,
        }

        mock_collection.find_one.return_value = None
        mock_collection.insert_one.return_value = _insert_mock()

        await enrollment_repository.enroll_user(user_id, course_id, purchase_data)

        called_doc = mock_collection.insert_one.call_args[0][0]
        assert called_doc["purchase"]["type"] == "subscription"
        assert called_doc["purchase"]["amount"] == Decimal("49.99")
        assert called_doc["purchase"]["purchaseId"] == purchase_id

    @pytest.mark.asyncio
    async def test_enroll_user_already_enrolled(
        self, enrollment_repository, mock_collection, sample_enrollment
    ):
        """Test enrolling user who is already enrolled."""
        mock_collection.find_one.return_value = sample_enrollment

        with pytest.raises(ValidationError) as exc_info:
            await enrollment_repository.enroll_user(
                sample_enrollment["userId"],
                sample_enrollment["courseId"],
            )

        assert "already enrolled" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_enroll_user_initial_progress_is_zero(
        self, enrollment_repository, mock_collection
    ):
        """Test that a freshly enrolled user starts with zero progress."""
        mock_collection.find_one.return_value = None
        mock_collection.insert_one.return_value = _insert_mock()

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
        """Test that certificate.generated is False on a new enrollment."""
        mock_collection.find_one.return_value = None
        mock_collection.insert_one.return_value = _insert_mock()

        await enrollment_repository.enroll_user(ObjectId(), ObjectId())

        called_doc = mock_collection.insert_one.call_args[0][0]
        assert called_doc["certificate"]["generated"] is False

    @pytest.mark.asyncio
    async def test_enroll_user_default_purchase_type_is_one_time(
        self, enrollment_repository, mock_collection
    ):
        """Test that the default purchase type is one_time when no purchase_data is given."""
        mock_collection.find_one.return_value = None
        mock_collection.insert_one.return_value = _insert_mock()

        await enrollment_repository.enroll_user(ObjectId(), ObjectId())

        called_doc = mock_collection.insert_one.call_args[0][0]
        assert called_doc["purchase"]["type"] == "one_time"
        assert called_doc["purchase"]["status"] == "completed"

    @pytest.mark.asyncio
    @pytest.mark.parametrize("purchase_type", ["one_time", "subscription", "rental"])
    async def test_enroll_user_purchase_type_is_stored_correctly(
        self, enrollment_repository, mock_collection, purchase_type
    ):
        """Test that each valid purchase type is stored verbatim."""
        mock_collection.find_one.return_value = None
        mock_collection.insert_one.return_value = _insert_mock()

        await enrollment_repository.enroll_user(
            ObjectId(), ObjectId(), {"type": purchase_type}
        )

        called_doc = mock_collection.insert_one.call_args[0][0]
        assert called_doc["purchase"]["type"] == purchase_type


# ──────────────────────────────────────────────────────────────────────────────
# TestProgressTracking
# ──────────────────────────────────────────────────────────────────────────────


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
        """Test updating enrollment progress."""
        enrollment_id = sample_enrollment["_id"]
        resource_id = ObjectId()

        mock_collection.find_one.return_value = sample_enrollment

        with patch(
            "app.repositories.courses.CourseRepository"
        ) as mock_course_repo_class:
            mock_course_repo = AsyncMock()
            mock_course_repo.find_by_id.return_value = sample_course_with_stats
            mock_course_repo_class.return_value = mock_course_repo

            mock_collection.update_one.return_value = _update_mock()

            result = await enrollment_repository.update_progress(
                enrollment_id, resource_id, 300
            )

        assert result["percentage"] > 0
        assert result["enrollment_id"] == enrollment_id
        assert "completed_resources" in result
        assert "total_resources" in result

    @pytest.mark.asyncio
    async def test_update_progress_completion(
        self,
        enrollment_repository,
        mock_collection,
        sample_course_with_stats,
    ):
        """Test progress update that completes the course."""
        enrollment = EnrollmentFactory.build(
            progress={
                "percentage": 95.0,
                "completedResources": [ObjectId() for _ in range(19)],
                "lastAccessed": datetime.now(UTC),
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

            mock_collection.update_one.return_value = _update_mock()

            result = await enrollment_repository.update_progress(
                enrollment["_id"], ObjectId(), 600
            )

        assert result["is_completed"] is True
        assert result["percentage"] == 100.0

    @pytest.mark.asyncio
    async def test_update_progress_enrollment_not_found(
        self, enrollment_repository, mock_collection
    ):
        """Test updating progress for non-existent enrollment."""
        mock_collection.find_one.return_value = None

        with pytest.raises(NotFoundError):
            await enrollment_repository.update_progress(ObjectId(), ObjectId(), 300)

    @pytest.mark.asyncio
    async def test_update_last_accessed(self, enrollment_repository, mock_collection):
        """Test updating last accessed timestamp."""
        enrollment_id = ObjectId()
        mock_collection.update_one.return_value = _update_mock()

        result = await enrollment_repository.update_last_accessed(enrollment_id)

        assert result is True
        called_update = mock_collection.update_one.call_args[0][1]
        assert "$set" in called_update
        assert "progress.lastAccessed" in called_update["$set"]

    @pytest.mark.asyncio
    async def test_update_last_accessed_also_sets_timestamps(
        self, enrollment_repository, mock_collection
    ):
        """Test that update_last_accessed updates both progress and timestamps fields."""
        mock_collection.update_one.return_value = _update_mock()

        await enrollment_repository.update_last_accessed(ObjectId())

        called_update = mock_collection.update_one.call_args[0][1]
        assert "progress.lastAccessed" in called_update["$set"]
        assert "timestamps.lastAccessed" in called_update["$set"]

    @pytest.mark.asyncio
    async def test_mark_completed(self, enrollment_repository, mock_collection):
        """Test marking enrollment as completed."""
        enrollment_id = ObjectId()
        mock_collection.update_one.return_value = _update_mock()

        result = await enrollment_repository.mark_completed(enrollment_id)

        assert result is True
        called_update = mock_collection.update_one.call_args[0][1]
        assert called_update["$set"]["progress.isCompleted"] is True
        assert called_update["$set"]["progress.percentage"] == 100.0

    @pytest.mark.asyncio
    async def test_mark_completed_also_sets_completed_timestamp(
        self, enrollment_repository, mock_collection
    ):
        """Test that mark_completed writes timestamps.completed."""
        mock_collection.update_one.return_value = _update_mock()

        await enrollment_repository.mark_completed(ObjectId())

        called_update = mock_collection.update_one.call_args[0][1]
        assert "timestamps.completed" in called_update["$set"]
        assert isinstance(called_update["$set"]["timestamps.completed"], datetime)

    @pytest.mark.asyncio
    async def test_mark_completed_already_completed(
        self, enrollment_repository, mock_collection
    ):
        """Test marking enrollment that is already completed."""
        enrollment_id = ObjectId()
        mock_collection.update_one.return_value = _update_mock(modified_count=0)

        result = await enrollment_repository.mark_completed(enrollment_id)

        assert result is False

    @pytest.mark.asyncio
    async def test_update_purchase_status(self, enrollment_repository, mock_collection):
        """Test updating purchase status."""
        enrollment_id = ObjectId()
        status = "completed"
        purchase_id = ObjectId()

        mock_collection.update_one.return_value = _update_mock()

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
        """Test updating purchase status without providing a purchase ID."""
        mock_collection.update_one.return_value = _update_mock()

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
        """Test that all valid purchase statuses are stored verbatim."""
        mock_collection.update_one.return_value = _update_mock()

        await enrollment_repository.update_purchase_status(ObjectId(), status)

        called_update = mock_collection.update_one.call_args[0][1]
        assert called_update["$set"]["purchase.status"] == status


# ──────────────────────────────────────────────────────────────────────────────
# TestCertificateManagement
# ──────────────────────────────────────────────────────────────────────────────


class TestCertificateManagement:
    """Tests for certificate generation."""

    @pytest.mark.asyncio
    async def test_generate_certificate_success(
        self, enrollment_repository, mock_collection, sample_completed_enrollment
    ):
        """Test generating certificate for completed enrollment."""
        enrollment_id = sample_completed_enrollment["_id"]
        certificate_url = "https://example.com/certificates/123.pdf"

        mock_collection.find_one.return_value = sample_completed_enrollment
        mock_collection.update_one.return_value = _update_mock()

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
        """Test generating certificate for incomplete enrollment."""
        enrollment_id = ObjectId()
        enrollment = EnrollmentFactory.build(
            progress={
                "percentage": 50.0,
                "completedResources": [],
                "lastAccessed": datetime.now(UTC),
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
        """Test generating certificate for non-existent enrollment."""
        mock_collection.find_one.return_value = None

        with pytest.raises(NotFoundError):
            await enrollment_repository.generate_certificate(
                ObjectId(), "https://example.com/cert.pdf"
            )

    @pytest.mark.asyncio
    async def test_generate_certificate_stores_url(
        self, enrollment_repository, mock_collection, sample_completed_enrollment
    ):
        """Test that the certificate URL is stored exactly as provided."""
        certificate_url = "https://cdn.example.com/certs/abc123.pdf"
        mock_collection.find_one.return_value = sample_completed_enrollment
        mock_collection.update_one.return_value = _update_mock()

        await enrollment_repository.generate_certificate(
            sample_completed_enrollment["_id"], certificate_url
        )

        called_update = mock_collection.update_one.call_args[0][1]
        assert called_update["$set"]["certificate"]["url"] == certificate_url


# ──────────────────────────────────────────────────────────────────────────────
# TestEnrollmentStats
# ──────────────────────────────────────────────────────────────────────────────


class TestEnrollmentStats:
    """Tests for enrollment statistics methods."""

    @pytest.mark.asyncio
    async def test_get_user_enrollment_stats(
        self, enrollment_repository, mock_collection
    ):
        """Test getting enrollment statistics for a user."""
        user_id = ObjectId()

        aggregate_results = [
            {
                "total_enrollments": 5,
                "completed_enrollments": 3,
                "total_study_time": 36000,
                "avg_progress": 65.5,
            }
        ]
        mock_collection.aggregate.return_value = _cursor(*aggregate_results)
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
        """Test that completion_rate is correctly calculated as (completed/total)*100."""
        user_id = ObjectId()

        mock_collection.aggregate.return_value = _cursor(
            {
                "total_enrollments": 8,
                "completed_enrollments": 2,
                "total_study_time": 7200,
                "avg_progress": 40.0,
            }
        )
        enrollment_repository.find_by_user = AsyncMock(return_value=[])

        stats = await enrollment_repository.get_user_enrollment_stats(user_id)

        assert stats["completion_rate"] == pytest.approx(25.0)

    @pytest.mark.asyncio
    async def test_get_user_enrollment_stats_study_time_in_hours(
        self, enrollment_repository, mock_collection
    ):
        """Test that total_study_time_hours converts seconds to hours correctly."""
        user_id = ObjectId()

        mock_collection.aggregate.return_value = _cursor(
            {
                "total_enrollments": 1,
                "completed_enrollments": 0,
                "total_study_time": 18000,
                "avg_progress": 50.0,
            }
        )
        enrollment_repository.find_by_user = AsyncMock(return_value=[])

        stats = await enrollment_repository.get_user_enrollment_stats(user_id)

        assert stats["total_study_time_hours"] == pytest.approx(5.0)

    @pytest.mark.asyncio
    async def test_get_user_enrollment_stats_no_enrollments(
        self, enrollment_repository, mock_collection
    ):
        """Test getting stats for user with no enrollments."""
        user_id = ObjectId()
        mock_collection.aggregate.return_value = _cursor()
        enrollment_repository.find_by_user = AsyncMock(return_value=[])

        stats = await enrollment_repository.get_user_enrollment_stats(user_id)

        assert stats["total_enrollments"] == 0
        assert stats["completion_rate"] == 0
        assert stats["total_study_time_hours"] == 0

    @pytest.mark.asyncio
    async def test_get_course_enrollment_stats(
        self, enrollment_repository, mock_collection
    ):
        """Test getting enrollment statistics for a course."""
        course_id = ObjectId()

        aggregate_results = [
            {
                "total_enrollments": 100,
                "completed_enrollments": 45,
                "avg_progress": 55.2,
                "total_study_time": 180000,
            }
        ]
        mock_collection.aggregate.return_value = _cursor(*aggregate_results)

        stats = await enrollment_repository.get_course_enrollment_stats(course_id)

        assert stats["total_enrollments"] == 100
        assert stats["completed_enrollments"] == 45
        assert stats["completion_rate"] == 45.0
        assert stats["total_study_time_hours"] == pytest.approx(50.0)

    @pytest.mark.asyncio
    async def test_get_course_enrollment_stats_pipeline_scopes_to_course(
        self, enrollment_repository, mock_collection
    ):
        """Test that the pipeline match stage filters by courseId."""
        course_id = ObjectId()
        mock_collection.aggregate.return_value = _cursor()

        await enrollment_repository.get_course_enrollment_stats(course_id)

        pipeline = mock_collection.aggregate.call_args[0][0]
        match_stage = pipeline[0]["$match"]
        assert match_stage["courseId"] == course_id
        assert match_stage["purchase.status"] == "completed"

    @pytest.mark.asyncio
    async def test_get_enrollment_trends(self, enrollment_repository, mock_collection):
        """Test getting enrollment trends over time."""
        expected_results = [
            {"_id": {"year": 2024, "month": 1, "day": 15}, "count": 10},
            {"_id": {"year": 2024, "month": 1, "day": 16}, "count": 15},
        ]
        mock_collection.aggregate.return_value = _cursor(*expected_results)

        trends = await enrollment_repository.get_enrollment_trends(days=30)

        assert len(trends) == 2
        assert trends[0]["count"] == 10

    @pytest.mark.asyncio
    async def test_get_enrollment_trends_pipeline_applies_days_window(
        self, enrollment_repository, mock_collection
    ):
        """Test that the trends pipeline uses a $gte cutoff on timestamps.enrolled."""
        mock_collection.aggregate.return_value = _cursor()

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
        """Test that different day windows produce a valid cutoff datetime."""
        mock_collection.aggregate.return_value = _cursor()

        await enrollment_repository.get_enrollment_trends(days=days)

        pipeline = mock_collection.aggregate.call_args[0][0]
        cutoff = pipeline[0]["$match"]["timestamps.enrolled"]["$gte"]
        assert isinstance(cutoff, datetime)


# ──────────────────────────────────────────────────────────────────────────────
# TestAtRiskDetection
# ──────────────────────────────────────────────────────────────────────────────


class TestAtRiskDetection:
    """Tests for at-risk user detection."""

    @pytest.mark.asyncio
    async def test_get_users_at_risk(self, enrollment_repository, mock_collection):
        """Test finding users at risk of dropping out."""
        expected_results = [
            {
                "user_id": ObjectId(),
                "user_name": "John Doe",
                "user_email": "john@example.com",
                "course_id": ObjectId(),
                "course_title": "Python Course",
                "progress": 25.0,
                "last_accessed": datetime.now(UTC) - timedelta(days=20),
                "days_inactive": 20,
            }
        ]
        mock_collection.aggregate.return_value = _cursor(*expected_results)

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
        """Test that get_users_at_risk match stage filters inactive incomplete enrollments."""
        mock_collection.aggregate.return_value = _cursor()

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
        """Test that the at-risk pipeline enforces the limit parameter."""
        mock_collection.aggregate.return_value = _cursor()

        await enrollment_repository.get_users_at_risk(limit=50)

        pipeline = mock_collection.aggregate.call_args[0][0]
        limit_stages = [s for s in pipeline if "$limit" in s]
        assert limit_stages[0]["$limit"] == 50

    @pytest.mark.asyncio
    async def test_get_users_at_risk_empty(
        self, enrollment_repository, mock_collection
    ):
        """Test at-risk detection when no users qualify."""
        mock_collection.aggregate.return_value = _cursor()

        results = await enrollment_repository.get_users_at_risk()

        assert results == []

    @pytest.mark.asyncio
    async def test_get_completion_times(self, enrollment_repository, mock_collection):
        """Test getting completion time statistics."""
        expected_results = [
            {
                "avg_days": 14.5,
                "min_days": 3,
                "max_days": 45,
                "count": 25,
            }
        ]
        mock_collection.aggregate.return_value = _cursor(*expected_results)

        stats = await enrollment_repository.get_completion_times(ObjectId())

        assert stats["average_completion_days"] == 14.5
        assert stats["min_completion_days"] == 3
        assert stats["max_completion_days"] == 45
        assert stats["total_completions"] == 25

    @pytest.mark.asyncio
    async def test_get_completion_times_no_completions(
        self, enrollment_repository, mock_collection
    ):
        """Test completion times when no completions exist."""
        mock_collection.aggregate.return_value = _cursor()

        stats = await enrollment_repository.get_completion_times(ObjectId())

        assert stats["average_completion_days"] == 0
        assert stats["total_completions"] == 0

    @pytest.mark.asyncio
    async def test_get_completion_times_pipeline_scopes_to_course(
        self, enrollment_repository, mock_collection
    ):
        """Test that the completion times pipeline matches on courseId."""
        course_id = ObjectId()
        mock_collection.aggregate.return_value = _cursor()

        await enrollment_repository.get_completion_times(course_id)

        pipeline = mock_collection.aggregate.call_args[0][0]
        match_stage = pipeline[0]["$match"]
        assert match_stage["courseId"] == course_id
        assert match_stage["progress.isCompleted"] is True


# ──────────────────────────────────────────────────────────────────────────────
# TestNotesManagement
# ──────────────────────────────────────────────────────────────────────────────


class TestNotesManagement:
    """Tests for notes management."""

    @pytest.mark.asyncio
    async def test_add_note(self, enrollment_repository, mock_collection):
        """Test adding a note to enrollment."""
        enrollment_id = ObjectId()
        note = "This is a personal note about the course"
        mock_collection.update_one.return_value = _update_mock()

        result = await enrollment_repository.add_note(enrollment_id, note)

        assert result is True
        called_update = mock_collection.update_one.call_args[0][1]
        assert called_update["$set"]["notes"] == note

    @pytest.mark.asyncio
    async def test_add_note_targets_correct_enrollment(
        self, enrollment_repository, mock_collection
    ):
        """Test that add_note updates exactly the document with the given _id."""
        enrollment_id = ObjectId()
        mock_collection.update_one.return_value = _update_mock()

        await enrollment_repository.add_note(enrollment_id, "note")

        called_filter = mock_collection.update_one.call_args[0][0]
        assert called_filter["_id"] == enrollment_id

    @pytest.mark.asyncio
    async def test_add_note_returns_false_when_not_found(
        self, enrollment_repository, mock_collection
    ):
        """Test that add_note returns False when no document was updated."""
        mock_collection.update_one.return_value = _update_mock(modified_count=0)

        result = await enrollment_repository.add_note(ObjectId(), "note")

        assert result is False


# ──────────────────────────────────────────────────────────────────────────────
# TestBatchOperations
# ──────────────────────────────────────────────────────────────────────────────


class TestBatchOperations:
    """Tests for batch enrollment operations."""

    @pytest.mark.asyncio
    async def test_expire_enrollments(self, enrollment_repository, mock_collection):
        """Test marking expired enrollments as expired."""
        mock_result = Mock()
        mock_result.modified_count = 5
        mock_collection.update_many.return_value = mock_result

        result = await enrollment_repository.expire_enrollments()

        assert result == 5
        called_filter = mock_collection.update_many.call_args[0][0]
        assert called_filter["purchase.status"] == "completed"
        assert "expiresAt" in called_filter or "purchase.expiresAt" in str(
            called_filter
        )

    @pytest.mark.asyncio
    async def test_expire_enrollments_sets_status_to_expired(
        self, enrollment_repository, mock_collection
    ):
        """Test that expire_enrollments sets purchase.status to expired."""
        mock_result = Mock()
        mock_result.modified_count = 3
        mock_collection.update_many.return_value = mock_result

        await enrollment_repository.expire_enrollments()

        called_update = mock_collection.update_many.call_args[0][1]
        assert called_update["$set"]["purchase.status"] == "expired"

    @pytest.mark.asyncio
    async def test_expire_enrollments_uses_lte_cutoff(
        self, enrollment_repository, mock_collection
    ):
        """Test that expire_enrollments uses $lte to target only already-expired docs."""
        mock_result = Mock()
        mock_result.modified_count = 0
        mock_collection.update_many.return_value = mock_result

        await enrollment_repository.expire_enrollments()

        called_filter = mock_collection.update_many.call_args[0][0]
        assert "$lte" in called_filter["purchase.expiresAt"]

    @pytest.mark.asyncio
    async def test_bulk_enroll_success(self, enrollment_repository, mock_collection):
        """Test enrolling multiple users in a course."""
        user_ids = [ObjectId(), ObjectId(), ObjectId()]
        course_id = ObjectId()

        mock_collection.find_one.return_value = None
        inserted_ids = [ObjectId(), ObjectId(), ObjectId()]
        mock_collection.insert_many.return_value = _insert_many_mock(inserted_ids)

        count, ids = await enrollment_repository.bulk_enroll(user_ids, course_id)

        assert count == 3
        assert len(ids) == 3

    @pytest.mark.asyncio
    async def test_bulk_enroll_with_existing(
        self, enrollment_repository, mock_collection
    ):
        """Test bulk enroll with some users already enrolled."""
        user_ids = [ObjectId(), ObjectId(), ObjectId()]
        course_id = ObjectId()

        def find_one_side_effect(*args, **kwargs):
            if args[0]["userId"] == user_ids[0]:
                return {"_id": ObjectId()}
            return None

        mock_collection.find_one.side_effect = find_one_side_effect
        inserted_ids = [ObjectId(), ObjectId()]
        mock_collection.insert_many.return_value = _insert_many_mock(inserted_ids)

        count, ids = await enrollment_repository.bulk_enroll(user_ids, course_id)

        assert count == 2
        assert len(ids) == 2

    @pytest.mark.asyncio
    async def test_bulk_enroll_empty_list(self, enrollment_repository):
        """Test bulk enroll with empty user list."""
        count, ids = await enrollment_repository.bulk_enroll([], ObjectId())

        assert count == 0
        assert ids == []

    @pytest.mark.asyncio
    async def test_bulk_enroll_all_already_enrolled(
        self, enrollment_repository, mock_collection
    ):
        """Test bulk enroll when all users are already enrolled."""
        user_ids = [ObjectId(), ObjectId()]
        mock_collection.find_one.return_value = {"_id": ObjectId()}

        count, ids = await enrollment_repository.bulk_enroll(user_ids, ObjectId())

        assert count == 0
        assert ids == []

    @pytest.mark.asyncio
    async def test_bulk_enroll_with_purchase_data(
        self, enrollment_repository, mock_collection
    ):
        """Test bulk enroll with purchase data."""
        user_ids = [ObjectId(), ObjectId()]
        course_id = ObjectId()
        purchase_data = {
            "type": "subscription",
            "expiresAt": datetime.now(UTC) + timedelta(days=30),
        }

        mock_collection.find_one.return_value = None
        mock_collection.insert_many.return_value = _insert_many_mock(
            [ObjectId(), ObjectId()]
        )

        count, ids = await enrollment_repository.bulk_enroll(
            user_ids, course_id, purchase_data
        )

        assert count == 2
        called_docs = mock_collection.insert_many.call_args[0][0]
        for doc in called_docs:
            assert doc["purchase"]["type"] == "subscription"
            assert doc["purchase"]["expiresAt"] is not None


# ──────────────────────────────────────────────────────────────────────────────
# TestDocumentStructure
# ──────────────────────────────────────────────────────────────────────────────


class TestDocumentStructure:
    """Tests for enrolled document field presence, types, and defaults."""

    @pytest.mark.asyncio
    async def test_enrolled_document_has_all_required_fields(
        self, enrollment_repository, mock_collection
    ):
        """Test that every required top-level field is present in the enrolled document."""
        mock_collection.find_one.return_value = None
        mock_collection.insert_one.return_value = _insert_mock()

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
        """Test that the progress sub-document contains all required fields."""
        mock_collection.find_one.return_value = None
        mock_collection.insert_one.return_value = _insert_mock()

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
        """Test that timestamps.enrolled is set on a new enrollment."""
        mock_collection.find_one.return_value = None
        mock_collection.insert_one.return_value = _insert_mock()

        await enrollment_repository.enroll_user(ObjectId(), ObjectId())

        timestamps = mock_collection.insert_one.call_args[0][0]["timestamps"]
        assert "enrolled" in timestamps
        assert isinstance(timestamps["enrolled"], datetime)

    @pytest.mark.asyncio
    async def test_factory_enrollment_has_all_required_keys(self):
        """Test that EnrollmentFactory.build() produces a document with all required keys."""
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
        """Test that the factory purchase sub-document has required keys."""
        doc = EnrollmentFactory.build()
        for field in ("type", "status"):
            assert field in doc["purchase"], f"Missing purchase field: {field}"

    @pytest.mark.asyncio
    async def test_factory_enrollment_progress_has_required_keys(self):
        """Test that the factory progress sub-document has required keys."""
        doc = EnrollmentFactory.build()
        for field in ("percentage", "completedResources", "isCompleted"):
            assert field in doc["progress"], f"Missing progress field: {field}"


# ──────────────────────────────────────────────────────────────────────────────
# TestQueryFilters
# ──────────────────────────────────────────────────────────────────────────────


class TestQueryFilters:
    """Tests for filter construction across all query methods."""

    @pytest.mark.asyncio
    async def test_find_by_user_and_course_filter(
        self, enrollment_repository, mock_collection
    ):
        """Test that find_by_user_and_course passes both userId and courseId."""
        user_id = ObjectId()
        course_id = ObjectId()
        mock_collection.find_one.return_value = None

        await enrollment_repository.find_by_user_and_course(user_id, course_id)

        called_filter = mock_collection.find_one.call_args[0][0]
        assert called_filter["userId"] == user_id
        assert called_filter["courseId"] == course_id

    @pytest.mark.asyncio
    async def test_find_by_course_filter(self, enrollment_repository, mock_collection):
        """Test that find_by_course scopes the query to the given courseId."""
        course_id = ObjectId()
        mock_collection.find.return_value = _cursor()

        await enrollment_repository.find_by_course(course_id)

        called_filter = mock_collection.find.call_args[0][0]
        assert called_filter["courseId"] == course_id

    @pytest.mark.asyncio
    async def test_find_active_enrollments_filter_has_or_clause(
        self, enrollment_repository, mock_collection
    ):
        """Test that find_active_enrollments uses $or to handle both expiry cases."""
        mock_collection.find.return_value = _cursor()

        await enrollment_repository.find_active_enrollments()

        called_filter = mock_collection.find.call_args[0][0]
        assert "$or" in called_filter
        assert len(called_filter["$or"]) == 2

    @pytest.mark.asyncio
    async def test_find_completed_enrollments_filter(
        self, enrollment_repository, mock_collection
    ):
        """Test that find_completed_enrollments filters on progress.isCompleted."""
        mock_collection.find.return_value = _cursor()

        await enrollment_repository.find_completed_enrollments()

        called_filter = mock_collection.find.call_args[0][0]
        assert called_filter["progress.isCompleted"] is True
        assert called_filter["purchase.status"] == "completed"

    @pytest.mark.asyncio
    async def test_find_expiring_soon_filter_has_status_completed(
        self, enrollment_repository, mock_collection
    ):
        """Test that find_expiring_soon only targets completed enrollments."""
        mock_collection.find.return_value = _cursor()

        await enrollment_repository.find_expiring_soon()

        called_filter = mock_collection.find.call_args[0][0]
        assert called_filter["purchase.status"] == "completed"

    @pytest.mark.asyncio
    async def test_find_expired_filter_has_status_completed(
        self, enrollment_repository, mock_collection
    ):
        """Test that find_expired only targets completed enrollments."""
        mock_collection.find.return_value = _cursor()

        await enrollment_repository.find_expired()

        called_filter = mock_collection.find.call_args[0][0]
        assert called_filter["purchase.status"] == "completed"


# ──────────────────────────────────────────────────────────────────────────────
# TestEdgeCases
# ──────────────────────────────────────────────────────────────────────────────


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
        """Test updating progress with zero study time."""
        enrollment_id = sample_enrollment["_id"]
        resource_id = ObjectId()

        mock_collection.find_one.return_value = sample_enrollment

        with patch(
            "app.repositories.courses.CourseRepository"
        ) as mock_course_repo_class:
            mock_course_repo = AsyncMock()
            mock_course_repo.find_by_id.return_value = sample_course_with_stats
            mock_course_repo_class.return_value = mock_course_repo

            mock_collection.update_one.return_value = _update_mock()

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
        """Test completing the same resource multiple times."""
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

            mock_collection.update_one.return_value = _update_mock()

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
        """Test finding expiring soon when none exist."""
        mock_collection.find.return_value = _cursor()

        results = await enrollment_repository.find_expiring_soon()

        assert results == []

    @pytest.mark.asyncio
    async def test_bulk_enroll_with_purchase_data_applies_to_all_docs(
        self, enrollment_repository, mock_collection
    ):
        """Test bulk enroll with purchase data applies correctly to every document."""
        user_ids = [ObjectId(), ObjectId()]
        course_id = ObjectId()
        purchase_data = {
            "type": "subscription",
            "expiresAt": datetime.now(UTC) + timedelta(days=30),
        }

        mock_collection.find_one.return_value = None
        mock_collection.insert_many.return_value = _insert_many_mock(
            [ObjectId(), ObjectId()]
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
        """Test generating certificate when one already exists just overwrites it."""
        mock_collection.find_one.return_value = sample_completed_enrollment
        mock_collection.update_one.return_value = _update_mock()

        result = await enrollment_repository.generate_certificate(
            sample_completed_enrollment["_id"],
            "https://example.com/new-cert.pdf",
        )

        assert result is True

    @pytest.mark.asyncio
    async def test_add_note_overwrites_existing_note(
        self, enrollment_repository, mock_collection
    ):
        """Test that add_note replaces any existing note."""
        enrollment_id = ObjectId()
        new_note = "Updated personal note"
        mock_collection.update_one.return_value = _update_mock()

        await enrollment_repository.add_note(enrollment_id, new_note)

        called_update = mock_collection.update_one.call_args[0][1]
        assert called_update["$set"]["notes"] == new_note


# ──────────────────────────────────────────────────────────────────────────────
# TestFactoryVariants
# ──────────────────────────────────────────────────────────────────────────────


class TestFactoryVariants:
    """
    Parametrized coverage of all specialised factory classes.

    Verifies that each factory produces a document with the correct purchase
    type and status, and that every document has the required top-level keys.
    """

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
        """Test that each factory builds a document with the correct purchase type and status."""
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
        """Test that every factory produces a document with all top-level required keys."""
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
        """Test that every factory's purchase sub-document has type and status."""
        doc = factory.build()
        assert "type" in doc["purchase"]
        assert "status" in doc["purchase"]

    def test_subscription_factory_has_expires_at(self):
        """Test that SubscriptionEnrollmentFactory sets a future expiresAt."""
        doc = SubscriptionEnrollmentFactory.build()
        assert doc["purchase"]["expiresAt"] is not None
        assert doc["purchase"]["expiresAt"] > datetime.now(UTC)

    def test_rental_factory_has_expires_at(self):
        """Test that RentalEnrollmentFactory sets a future expiresAt."""
        doc = RentalEnrollmentFactory.build()
        assert doc["purchase"]["expiresAt"] is not None
        assert doc["purchase"]["expiresAt"] > datetime.now(UTC)

    def test_one_time_factory_has_no_expiry(self):
        """Test that OneTimeEnrollmentFactory does not set expiresAt."""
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
        """Test that each factory doc's fields can drive enroll_user without error."""
        doc = factory.build()
        inserted_id = ObjectId()
        mock_collection.find_one.return_value = None
        mock_collection.insert_one.return_value = _insert_mock(inserted_id)

        result = await enrollment_repository.enroll_user(
            doc["userId"],
            doc["courseId"],
            doc["purchase"],
        )

        assert result == inserted_id
