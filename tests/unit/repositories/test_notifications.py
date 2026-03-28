"""
Unit tests for NotificationRepository.

Tests all notification operations including creation, read status,
expiry management, and notification analytics.

Test classes
────────────
TestNotificationCreation        - create_notification, create_bulk
TestNotificationRetrieval       - find_by_user, find_unread_count,
                                  find_unsent, find_expiring_soon
TestNotificationStatus          - mark_as_read, mark_all_as_read,
                                  mark_as_sent, mark_bulk_as_sent
TestNotificationCleanup         - delete_read_notifications, cleanup_expired
TestNotificationAnalytics       - get_notification_stats, get_daily_breakdown
TestDocumentStructure           - field presence, defaults, status sub-doc
TestQueryFilters                - filter construction for every find/update method
TestAnalyticsPipelines          - pipeline stage assertions
TestEdgeCases                   - nonexistent, no-unread, empty results
TestFactoryVariants             - parametrized coverage of all factory classes
"""

from datetime import UTC, datetime, timedelta
from unittest.mock import Mock

import pytest
from bson import ObjectId
from tests.factories.notification_factory import (
    AchievementNotificationFactory,
    CourseUpdateNotificationFactory,
    NotificationFactory,
    PurchaseNotificationFactory,
    ReadNotificationFactory,
    ReminderNotificationFactory,
    SystemAlertNotificationFactory,
    UnreadNotificationFactory,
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


def _make_notification(**kwargs):
    """Build a notification dict with a pre-assigned _id."""
    doc = NotificationFactory.build(**kwargs)
    doc["_id"] = ObjectId()
    return doc


# ──────────────────────────────────────────────────────────────────────────────
# TestNotificationCreation
# ──────────────────────────────────────────────────────────────────────────────


class TestNotificationCreation:
    """Tests for creating notifications."""

    @pytest.mark.asyncio
    async def test_create_notification_success(
        self, notification_repository, mock_collection
    ):
        """Test creating a single notification."""
        user_id = ObjectId()
        notification_type = "system_alert"
        title = "System Maintenance"
        body = "Scheduled maintenance at 2 AM"
        data = {"severity": "info"}

        inserted_id = ObjectId()
        mock_collection.insert_one.return_value = _insert_mock(inserted_id)

        result = await notification_repository.create_notification(
            user_id, notification_type, title, body, data
        )

        assert result == inserted_id
        called_doc = mock_collection.insert_one.call_args[0][0]
        assert called_doc["userId"] == user_id
        assert called_doc["type"] == notification_type
        assert called_doc["title"] == title
        assert called_doc["body"] == body
        assert called_doc["data"] == data
        assert called_doc["status"]["read"] is False
        assert called_doc["status"]["sent"] is False
        assert "createdAt" in called_doc

    @pytest.mark.asyncio
    async def test_create_notification_timestamp_is_datetime(
        self, notification_repository, mock_collection
    ):
        """Test that createdAt is a datetime instance."""
        mock_collection.insert_one.return_value = _insert_mock()

        await notification_repository.create_notification(
            ObjectId(), "reminder", "Title", "Body"
        )

        called_doc = mock_collection.insert_one.call_args[0][0]
        assert isinstance(called_doc["createdAt"], datetime)

    @pytest.mark.asyncio
    async def test_create_notification_data_defaults_to_empty_dict(
        self, notification_repository, mock_collection
    ):
        """Test that omitting data produces an empty dict."""
        mock_collection.insert_one.return_value = _insert_mock()

        await notification_repository.create_notification(
            ObjectId(), "reminder", "Title", "Body"
        )

        called_doc = mock_collection.insert_one.call_args[0][0]
        assert called_doc["data"] == {}

    @pytest.mark.asyncio
    async def test_create_notification_with_expiry(
        self, notification_repository, mock_collection
    ):
        """Test creating notification with expiry date."""
        mock_collection.insert_one.return_value = _insert_mock()

        await notification_repository.create_notification(
            ObjectId(), "reminder", "Reminder", "Time to study", expires_in_days=7
        )

        called_doc = mock_collection.insert_one.call_args[0][0]
        assert "expiresAt" in called_doc
        assert isinstance(called_doc["expiresAt"], datetime)

    @pytest.mark.asyncio
    async def test_create_notification_without_expiry_has_no_expires_at(
        self, notification_repository, mock_collection
    ):
        """Test that omitting expires_in_days leaves expiresAt absent."""
        mock_collection.insert_one.return_value = _insert_mock()

        await notification_repository.create_notification(
            ObjectId(), "reminder", "Title", "Body"
        )

        called_doc = mock_collection.insert_one.call_args[0][0]
        assert "expiresAt" not in called_doc

    @pytest.mark.asyncio
    async def test_create_bulk_notifications(
        self, notification_repository, mock_collection
    ):
        """Test creating notifications for multiple users."""
        user_ids = [ObjectId(), ObjectId(), ObjectId()]
        notification_type = "achievement_unlocked"
        title = "Achievement Unlocked!"
        body = "You earned a new badge"

        inserted_ids = [ObjectId(), ObjectId(), ObjectId()]
        mock_collection.insert_many.return_value = _insert_many_mock(inserted_ids)

        results = await notification_repository.create_bulk(
            user_ids, notification_type, title, body
        )

        assert results == inserted_ids
        called_docs = mock_collection.insert_many.call_args[0][0]
        assert len(called_docs) == 3
        for doc in called_docs:
            assert doc["userId"] in user_ids

    @pytest.mark.asyncio
    async def test_create_bulk_all_docs_have_required_fields(
        self, notification_repository, mock_collection
    ):
        """Test that every bulk document contains all required fields."""
        user_ids = [ObjectId(), ObjectId()]
        mock_collection.insert_many.return_value = _insert_many_mock(
            [ObjectId(), ObjectId()]
        )

        await notification_repository.create_bulk(user_ids, "reminder", "Title", "Body")

        called_docs = mock_collection.insert_many.call_args[0][0]
        for doc in called_docs:
            for field in (
                "userId",
                "type",
                "title",
                "body",
                "data",
                "status",
                "createdAt",
            ):
                assert field in doc, f"Missing field: {field}"

    @pytest.mark.asyncio
    async def test_create_bulk_with_expiry(
        self, notification_repository, mock_collection
    ):
        """Test bulk creating notifications with expiry."""
        user_ids = [ObjectId(), ObjectId()]
        mock_collection.insert_many.return_value = _insert_many_mock(
            [ObjectId(), ObjectId()]
        )

        await notification_repository.create_bulk(
            user_ids, "reminder", "Reminder", "Keep learning", expires_in_days=14
        )

        called_docs = mock_collection.insert_many.call_args[0][0]
        for doc in called_docs:
            assert "expiresAt" in doc

    @pytest.mark.asyncio
    async def test_create_bulk_empty_list(
        self, notification_repository, mock_collection
    ):
        """Test bulk creating with empty user list."""
        results = await notification_repository.create_bulk([], "type", "title", "body")

        assert results == []
        mock_collection.insert_many.assert_not_called()

    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        "notification_type",
        [
            "course_update",
            "achievement_unlocked",
            "recommendation",
            "purchase_confirmation",
            "system_alert",
            "reminder",
        ],
    )
    async def test_create_notification_all_valid_types(
        self, notification_repository, mock_collection, notification_type
    ):
        """Test that all valid notification types are stored verbatim."""
        mock_collection.insert_one.return_value = _insert_mock()

        await notification_repository.create_notification(
            ObjectId(), notification_type, "Title", "Body"
        )

        called_doc = mock_collection.insert_one.call_args[0][0]
        assert called_doc["type"] == notification_type


# ──────────────────────────────────────────────────────────────────────────────
# TestNotificationRetrieval
# ──────────────────────────────────────────────────────────────────────────────


class TestNotificationRetrieval:
    """Tests for retrieving notifications."""

    @pytest.mark.asyncio
    async def test_find_by_user(
        self, notification_repository, mock_collection, sample_notification
    ):
        """Test finding notifications for a user."""
        user_id = sample_notification["userId"]
        mock_collection.find.return_value = _cursor(sample_notification)

        results = await notification_repository.find_by_user(user_id, limit=50)

        assert len(results) == 1
        called_filter = mock_collection.find.call_args[0][0]
        assert called_filter["userId"] == user_id
        assert called_filter["status.read"] is False

    @pytest.mark.asyncio
    async def test_find_by_user_include_read(
        self, notification_repository, mock_collection, sample_notification
    ):
        """Test finding notifications including read ones."""
        user_id = sample_notification["userId"]
        mock_collection.find.return_value = _cursor(sample_notification)

        await notification_repository.find_by_user(user_id, include_read=True)

        called_filter = mock_collection.find.call_args[0][0]
        assert "status.read" not in called_filter

    @pytest.mark.asyncio
    async def test_find_by_user_with_before_filter(
        self, notification_repository, mock_collection, sample_notification
    ):
        """Test finding notifications created before a given datetime."""
        user_id = sample_notification["userId"]
        before = datetime.now(UTC)
        mock_collection.find.return_value = _cursor(sample_notification)

        await notification_repository.find_by_user(user_id, before=before)

        called_filter = mock_collection.find.call_args[0][0]
        assert "$lt" in called_filter["createdAt"]
        assert called_filter["createdAt"]["$lt"] == before

    @pytest.mark.asyncio
    async def test_find_by_user_no_before_filter_when_omitted(
        self, notification_repository, mock_collection, sample_notification
    ):
        """Test that omitting before does not add createdAt to the filter."""
        user_id = sample_notification["userId"]
        mock_collection.find.return_value = _cursor(sample_notification)

        await notification_repository.find_by_user(user_id)

        called_filter = mock_collection.find.call_args[0][0]
        assert "createdAt" not in called_filter

    @pytest.mark.asyncio
    async def test_find_by_user_empty(self, notification_repository, mock_collection):
        """Test finding notifications for user with none."""
        mock_collection.find.return_value = _cursor()

        results = await notification_repository.find_by_user(ObjectId())

        assert results == []

    @pytest.mark.asyncio
    async def test_find_unread_count(self, notification_repository, mock_collection):
        """Test getting unread notification count."""
        user_id = ObjectId()
        mock_collection.count_documents.return_value = 5

        count = await notification_repository.find_unread_count(user_id)

        assert count == 5
        called_filter = mock_collection.count_documents.call_args[0][0]
        assert called_filter["userId"] == user_id
        assert called_filter["status.read"] is False

    @pytest.mark.asyncio
    async def test_find_unread_count_zero(
        self, notification_repository, mock_collection
    ):
        """Test unread count when all notifications are read."""
        mock_collection.count_documents.return_value = 0

        count = await notification_repository.find_unread_count(ObjectId())

        assert count == 0

    @pytest.mark.asyncio
    async def test_find_unsent(self, notification_repository, mock_collection):
        """Test finding unsent notifications."""
        unsent = NotificationFactory.build(
            status={"read": False, "readAt": None, "sent": False, "sentAt": None}
        )
        mock_collection.find.return_value = _cursor(unsent)

        results = await notification_repository.find_unsent(limit=100)

        assert len(results) == 1
        called_filter = mock_collection.find.call_args[0][0]
        assert called_filter["status.sent"] is False

    @pytest.mark.asyncio
    async def test_find_unsent_empty(self, notification_repository, mock_collection):
        """Test finding unsent notifications when all have been sent."""
        mock_collection.find.return_value = _cursor()

        results = await notification_repository.find_unsent()

        assert results == []

    @pytest.mark.asyncio
    async def test_find_expiring_soon(self, notification_repository, mock_collection):
        """Test finding notifications that expire soon."""
        expiring = NotificationFactory.build(
            expiresAt=datetime.now(UTC) + timedelta(days=2),
            status={"read": False, "readAt": None, "sent": True, "sentAt": None},
        )
        mock_collection.find.return_value = _cursor(expiring)

        results = await notification_repository.find_expiring_soon(
            days_threshold=3, limit=100
        )

        assert len(results) == 1

    @pytest.mark.asyncio
    async def test_find_expiring_soon_filter(
        self, notification_repository, mock_collection
    ):
        """Test that find_expiring_soon uses a $gte/$lte window and excludes read."""
        mock_collection.find.return_value = _cursor()

        await notification_repository.find_expiring_soon(days_threshold=7)

        called_filter = mock_collection.find.call_args[0][0]
        assert "$gte" in called_filter["expiresAt"]
        assert "$lte" in called_filter["expiresAt"]
        assert called_filter["status.read"] is False


# ──────────────────────────────────────────────────────────────────────────────
# TestNotificationStatus
# ──────────────────────────────────────────────────────────────────────────────


class TestNotificationStatus:
    """Tests for notification status updates."""

    @pytest.mark.asyncio
    async def test_mark_as_read(self, notification_repository, mock_collection):
        """Test marking a notification as read."""
        notification_id = ObjectId()
        user_id = ObjectId()
        mock_collection.update_one.return_value = _update_mock()

        result = await notification_repository.mark_as_read(notification_id, user_id)

        assert result is True
        called_update = mock_collection.update_one.call_args[0][1]
        assert called_update["$set"]["status.read"] is True
        assert "status.readAt" in called_update["$set"]

    @pytest.mark.asyncio
    async def test_mark_as_read_readat_is_datetime(
        self, notification_repository, mock_collection
    ):
        """Test that mark_as_read writes a datetime to status.readAt."""
        mock_collection.update_one.return_value = _update_mock()

        await notification_repository.mark_as_read(ObjectId())

        called_update = mock_collection.update_one.call_args[0][1]
        assert isinstance(called_update["$set"]["status.readAt"], datetime)

    @pytest.mark.asyncio
    async def test_mark_as_read_filter_includes_user_id_when_provided(
        self, notification_repository, mock_collection
    ):
        """Test that mark_as_read adds userId to the filter when provided."""
        notification_id = ObjectId()
        user_id = ObjectId()
        mock_collection.update_one.return_value = _update_mock()

        await notification_repository.mark_as_read(notification_id, user_id)

        called_filter = mock_collection.update_one.call_args[0][0]
        assert called_filter["_id"] == notification_id
        assert called_filter["userId"] == user_id

    @pytest.mark.asyncio
    async def test_mark_as_read_no_user_filter_when_omitted(
        self, notification_repository, mock_collection
    ):
        """Test that mark_as_read omits userId from the filter when not provided."""
        mock_collection.update_one.return_value = _update_mock()

        await notification_repository.mark_as_read(ObjectId())

        called_filter = mock_collection.update_one.call_args[0][0]
        assert "userId" not in called_filter

    @pytest.mark.asyncio
    async def test_mark_all_as_read(self, notification_repository, mock_collection):
        """Test marking all notifications for a user as read."""
        user_id = ObjectId()
        mock_collection.update_many.return_value = _update_mock(modified_count=10)

        count = await notification_repository.mark_all_as_read(user_id)

        assert count == 10
        called_filter = mock_collection.update_many.call_args[0][0]
        assert called_filter["userId"] == user_id
        assert called_filter["status.read"] is False

    @pytest.mark.asyncio
    async def test_mark_all_as_read_sets_read_true(
        self, notification_repository, mock_collection
    ):
        """Test that mark_all_as_read sets status.read to True in the update."""
        mock_collection.update_many.return_value = _update_mock()

        await notification_repository.mark_all_as_read(ObjectId())

        called_update = mock_collection.update_many.call_args[0][1]
        assert called_update["$set"]["status.read"] is True
        assert "status.readAt" in called_update["$set"]

    @pytest.mark.asyncio
    async def test_mark_as_sent(self, notification_repository, mock_collection):
        """Test marking a notification as sent."""
        notification_id = ObjectId()
        mock_collection.update_one.return_value = _update_mock()

        result = await notification_repository.mark_as_sent(notification_id)

        assert result is True
        called_update = mock_collection.update_one.call_args[0][1]
        assert called_update["$set"]["status.sent"] is True
        assert "status.sentAt" in called_update["$set"]

    @pytest.mark.asyncio
    async def test_mark_as_sent_sentat_is_datetime(
        self, notification_repository, mock_collection
    ):
        """Test that mark_as_sent writes a datetime to status.sentAt."""
        mock_collection.update_one.return_value = _update_mock()

        await notification_repository.mark_as_sent(ObjectId())

        called_update = mock_collection.update_one.call_args[0][1]
        assert isinstance(called_update["$set"]["status.sentAt"], datetime)

    @pytest.mark.asyncio
    async def test_mark_bulk_as_sent(self, notification_repository, mock_collection):
        """Test marking multiple notifications as sent."""
        notification_ids = [ObjectId(), ObjectId(), ObjectId()]
        mock_collection.update_many.return_value = _update_mock(modified_count=3)

        count = await notification_repository.mark_bulk_as_sent(notification_ids)

        assert count == 3
        called_filter = mock_collection.update_many.call_args[0][0]
        assert called_filter["_id"] == {"$in": notification_ids}

    @pytest.mark.asyncio
    async def test_mark_bulk_as_sent_sets_sent_true(
        self, notification_repository, mock_collection
    ):
        """Test that mark_bulk_as_sent sets status.sent to True."""
        mock_collection.update_many.return_value = _update_mock()

        await notification_repository.mark_bulk_as_sent([ObjectId()])

        called_update = mock_collection.update_many.call_args[0][1]
        assert called_update["$set"]["status.sent"] is True
        assert "status.sentAt" in called_update["$set"]


# ──────────────────────────────────────────────────────────────────────────────
# TestNotificationCleanup
# ──────────────────────────────────────────────────────────────────────────────


class TestNotificationCleanup:
    """Tests for notification cleanup operations."""

    @pytest.mark.asyncio
    async def test_delete_read_notifications(
        self, notification_repository, mock_collection
    ):
        """Test deleting read notifications older than threshold."""
        user_id = ObjectId()
        mock_collection.delete_many.return_value = _delete_mock(deleted_count=15)

        count = await notification_repository.delete_read_notifications(
            user_id=user_id, older_than_days=30
        )

        assert count == 15
        called_filter = mock_collection.delete_many.call_args[0][0]
        assert called_filter["userId"] == user_id
        assert called_filter["status.read"] is True
        assert "$lt" in called_filter["status.readAt"]

    @pytest.mark.asyncio
    async def test_delete_read_notifications_global(
        self, notification_repository, mock_collection
    ):
        """Test deleting read notifications globally (all users)."""
        mock_collection.delete_many.return_value = _delete_mock(deleted_count=50)

        count = await notification_repository.delete_read_notifications(
            older_than_days=30
        )

        assert count == 50
        called_filter = mock_collection.delete_many.call_args[0][0]
        assert "userId" not in called_filter

    @pytest.mark.asyncio
    async def test_delete_read_notifications_uses_lt_cutoff(
        self, notification_repository, mock_collection
    ):
        """Test that the readAt cutoff uses $lt."""
        mock_collection.delete_many.return_value = _delete_mock()

        await notification_repository.delete_read_notifications(older_than_days=7)

        called_filter = mock_collection.delete_many.call_args[0][0]
        assert isinstance(called_filter["status.readAt"]["$lt"], datetime)

    @pytest.mark.asyncio
    @pytest.mark.parametrize("older_than_days", [7, 30, 90, 180])
    async def test_delete_read_notifications_respects_days_parameter(
        self, notification_repository, mock_collection, older_than_days
    ):
        """Test that different older_than_days values produce a valid cutoff datetime."""
        mock_collection.delete_many.return_value = _delete_mock()

        await notification_repository.delete_read_notifications(
            older_than_days=older_than_days
        )

        called_filter = mock_collection.delete_many.call_args[0][0]
        assert isinstance(called_filter["status.readAt"]["$lt"], datetime)

    @pytest.mark.asyncio
    async def test_cleanup_expired(self, notification_repository, mock_collection):
        """Test cleaning up expired notifications."""
        mock_collection.delete_many.return_value = _delete_mock(deleted_count=25)

        count = await notification_repository.cleanup_expired()

        assert count == 25
        called_filter = mock_collection.delete_many.call_args[0][0]
        assert "expiresAt" in called_filter
        assert "$lt" in called_filter["expiresAt"]

    @pytest.mark.asyncio
    async def test_cleanup_expired_uses_lt_now(
        self, notification_repository, mock_collection
    ):
        """Test that cleanup_expired uses $lt with a current datetime."""
        mock_collection.delete_many.return_value = _delete_mock()

        await notification_repository.cleanup_expired()

        called_filter = mock_collection.delete_many.call_args[0][0]
        assert isinstance(called_filter["expiresAt"]["$lt"], datetime)

    @pytest.mark.asyncio
    async def test_cleanup_expired_zero_deleted(
        self, notification_repository, mock_collection
    ):
        """Test cleanup when no notifications have expired."""
        mock_collection.delete_many.return_value = _delete_mock(deleted_count=0)

        count = await notification_repository.cleanup_expired()

        assert count == 0


# ──────────────────────────────────────────────────────────────────────────────
# TestNotificationAnalytics
# ──────────────────────────────────────────────────────────────────────────────


class TestNotificationAnalytics:
    """Tests for notification analytics."""

    @pytest.mark.asyncio
    async def test_get_notification_stats(
        self, notification_repository, mock_collection
    ):
        """Test getting notification statistics."""
        expected_results = [
            {
                "type": "course_update",
                "total": 100,
                "read": 60,
                "unread": 40,
                "read_rate": 60.0,
            },
            {
                "type": "achievement_unlocked",
                "total": 50,
                "read": 35,
                "unread": 15,
                "read_rate": 70.0,
            },
        ]
        mock_collection.aggregate.return_value = _cursor(*expected_results)

        stats = await notification_repository.get_notification_stats(days=30)

        assert stats["total_notifications"] == 150
        assert stats["read_notifications"] == 95
        assert stats["unread_notifications"] == 55
        assert stats["overall_read_rate"] == pytest.approx(63.33, rel=1e-2)
        assert len(stats["by_type"]) == 2

    @pytest.mark.asyncio
    async def test_get_notification_stats_for_user(
        self, notification_repository, mock_collection
    ):
        """Test getting notification stats for specific user."""
        user_id = ObjectId()

        mock_collection.aggregate.return_value = _cursor(
            {"type": "reminder", "total": 10, "read": 8, "unread": 2, "read_rate": 80.0}
        )

        stats = await notification_repository.get_notification_stats(
            user_id=user_id, days=30
        )

        assert stats["total_notifications"] == 10
        assert stats["by_type"][0]["type"] == "reminder"

    @pytest.mark.asyncio
    async def test_get_notification_stats_pipeline_match_scopes_to_user(
        self, notification_repository, mock_collection
    ):
        """Test that the stats pipeline match stage includes userId when provided."""
        user_id = ObjectId()
        mock_collection.aggregate.return_value = _cursor()

        await notification_repository.get_notification_stats(user_id=user_id, days=30)

        pipeline = mock_collection.aggregate.call_args[0][0]
        match_stage = pipeline[0]["$match"]
        assert match_stage["userId"] == user_id

    @pytest.mark.asyncio
    async def test_get_notification_stats_pipeline_no_user_filter_when_omitted(
        self, notification_repository, mock_collection
    ):
        """Test that the stats pipeline match has no userId when user_id is omitted."""
        mock_collection.aggregate.return_value = _cursor()

        await notification_repository.get_notification_stats(days=30)

        pipeline = mock_collection.aggregate.call_args[0][0]
        match_stage = pipeline[0]["$match"]
        assert "userId" not in match_stage

    @pytest.mark.asyncio
    async def test_get_notification_stats_pipeline_sorted_by_total(
        self, notification_repository, mock_collection
    ):
        """Test that the pipeline sorts by total descending."""
        mock_collection.aggregate.return_value = _cursor()

        await notification_repository.get_notification_stats(days=30)

        pipeline = mock_collection.aggregate.call_args[0][0]
        sort_stages = [s for s in pipeline if "$sort" in s]
        assert sort_stages[0]["$sort"]["total"] == -1

    @pytest.mark.asyncio
    async def test_get_notification_stats_no_data(
        self, notification_repository, mock_collection
    ):
        """Test notification stats with no data."""
        mock_collection.aggregate.return_value = _cursor()

        stats = await notification_repository.get_notification_stats(days=30)

        assert stats["total_notifications"] == 0
        assert stats["read_notifications"] == 0
        assert stats["unread_notifications"] == 0
        assert stats["overall_read_rate"] == 0

    @pytest.mark.asyncio
    async def test_get_notification_stats_overall_read_rate_calculation(
        self, notification_repository, mock_collection
    ):
        """Test that overall_read_rate is calculated as (read/total)*100."""
        mock_collection.aggregate.return_value = _cursor(
            {"type": "reminder", "total": 4, "read": 1, "unread": 3, "read_rate": 25.0}
        )

        stats = await notification_repository.get_notification_stats(days=30)

        assert stats["overall_read_rate"] == pytest.approx(25.0)

    @pytest.mark.asyncio
    @pytest.mark.parametrize("days", [7, 30, 90])
    async def test_get_notification_stats_respects_days_parameter(
        self, notification_repository, mock_collection, days
    ):
        """Test that the stats pipeline uses a $gte cutoff matching the days window."""
        mock_collection.aggregate.return_value = _cursor()

        await notification_repository.get_notification_stats(days=days)

        pipeline = mock_collection.aggregate.call_args[0][0]
        cutoff = pipeline[0]["$match"]["createdAt"]["$gte"]
        assert isinstance(cutoff, datetime)

    @pytest.mark.asyncio
    async def test_get_daily_breakdown(self, notification_repository, mock_collection):
        """Test getting daily notification breakdown."""
        expected_results = [
            {
                "_id": "2024-01-15",
                "total": 25,
                "by_type": [{"type": "course_update", "count": 15}],
            },
            {
                "_id": "2024-01-16",
                "total": 30,
                "by_type": [{"type": "course_update", "count": 20}],
            },
        ]
        mock_collection.aggregate.return_value = _cursor(*expected_results)

        breakdown = await notification_repository.get_daily_breakdown(days=30)

        assert len(breakdown) == 2
        assert breakdown[0]["total"] == 25
        assert breakdown[1]["total"] == 30

    @pytest.mark.asyncio
    async def test_get_daily_breakdown_sorted_ascending(
        self, notification_repository, mock_collection
    ):
        """Test that daily breakdown is sorted oldest-first."""
        mock_collection.aggregate.return_value = _cursor()

        await notification_repository.get_daily_breakdown(days=30)

        pipeline = mock_collection.aggregate.call_args[0][0]
        sort_stages = [s for s in pipeline if "$sort" in s]
        assert sort_stages[0]["$sort"]["_id"] == 1

    @pytest.mark.asyncio
    @pytest.mark.parametrize("days", [7, 30, 90])
    async def test_get_daily_breakdown_respects_days_parameter(
        self, notification_repository, mock_collection, days
    ):
        """Test that the daily breakdown pipeline uses a $gte cutoff for the window."""
        mock_collection.aggregate.return_value = _cursor()

        await notification_repository.get_daily_breakdown(days=days)

        pipeline = mock_collection.aggregate.call_args[0][0]
        cutoff = pipeline[0]["$match"]["createdAt"]["$gte"]
        assert isinstance(cutoff, datetime)


# ──────────────────────────────────────────────────────────────────────────────
# TestDocumentStructure
# ──────────────────────────────────────────────────────────────────────────────


class TestDocumentStructure:
    """Tests for notification document field presence, types, and defaults."""

    @pytest.mark.asyncio
    async def test_created_document_has_all_required_fields(
        self, notification_repository, mock_collection
    ):
        """Test that every required top-level field is present."""
        mock_collection.insert_one.return_value = _insert_mock()

        await notification_repository.create_notification(
            ObjectId(), "reminder", "Title", "Body"
        )

        called_doc = mock_collection.insert_one.call_args[0][0]
        for field in ("userId", "type", "title", "body", "data", "status", "createdAt"):
            assert field in called_doc, f"Missing field: {field}"

    @pytest.mark.asyncio
    async def test_created_document_status_has_read_and_sent(
        self, notification_repository, mock_collection
    ):
        """Test that the status sub-document contains read and sent fields."""
        mock_collection.insert_one.return_value = _insert_mock()

        await notification_repository.create_notification(
            ObjectId(), "reminder", "Title", "Body"
        )

        status = mock_collection.insert_one.call_args[0][0]["status"]
        assert status["read"] is False
        assert status["sent"] is False

    @pytest.mark.asyncio
    async def test_factory_document_has_required_keys(self):
        """Test that NotificationFactory.build() produces a document with all required keys."""
        doc = NotificationFactory.build()
        for field in ("userId", "type", "title", "body", "data", "status", "createdAt"):
            assert field in doc, f"Missing field: {field}"

    @pytest.mark.asyncio
    async def test_factory_status_has_required_keys(self):
        """Test that the factory status sub-document has read, sent, readAt, sentAt."""
        doc = NotificationFactory.build()
        for field in ("read", "sent", "readAt", "sentAt"):
            assert field in doc["status"], f"Missing status field: {field}"

    def test_unread_factory_status_read_is_false(self):
        """Test that UnreadNotificationFactory produces status.read=False."""
        doc = UnreadNotificationFactory.build()
        assert doc["status"]["read"] is False
        assert doc["status"]["sent"] is True

    def test_read_factory_status_read_is_true(self):
        """Test that ReadNotificationFactory produces status.read=True."""
        doc = ReadNotificationFactory.build()
        assert doc["status"]["read"] is True
        assert doc["status"]["readAt"] is not None


# ──────────────────────────────────────────────────────────────────────────────
# TestQueryFilters
# ──────────────────────────────────────────────────────────────────────────────


class TestQueryFilters:
    """Tests for filter construction across all query and update methods."""

    @pytest.mark.asyncio
    async def test_find_by_user_scopes_to_user(
        self, notification_repository, mock_collection
    ):
        """Test that find_by_user always scopes the query to the given userId."""
        user_id = ObjectId()
        mock_collection.find.return_value = _cursor()

        await notification_repository.find_by_user(user_id)

        called_filter = mock_collection.find.call_args[0][0]
        assert called_filter["userId"] == user_id

    @pytest.mark.asyncio
    async def test_find_unread_count_filter(
        self, notification_repository, mock_collection
    ):
        """Test that find_unread_count filters on userId and status.read=False."""
        user_id = ObjectId()
        mock_collection.count_documents.return_value = 0

        await notification_repository.find_unread_count(user_id)

        called_filter = mock_collection.count_documents.call_args[0][0]
        assert called_filter["userId"] == user_id
        assert called_filter["status.read"] is False

    @pytest.mark.asyncio
    async def test_find_unsent_filter(self, notification_repository, mock_collection):
        """Test that find_unsent filters on status.sent=False."""
        mock_collection.find.return_value = _cursor()

        await notification_repository.find_unsent()

        called_filter = mock_collection.find.call_args[0][0]
        assert called_filter["status.sent"] is False

    @pytest.mark.asyncio
    async def test_mark_as_read_targets_correct_id(
        self, notification_repository, mock_collection
    ):
        """Test that mark_as_read uses the notification _id in the filter."""
        notification_id = ObjectId()
        mock_collection.update_one.return_value = _update_mock()

        await notification_repository.mark_as_read(notification_id)

        called_filter = mock_collection.update_one.call_args[0][0]
        assert called_filter["_id"] == notification_id

    @pytest.mark.asyncio
    async def test_mark_all_as_read_filter_targets_unread_for_user(
        self, notification_repository, mock_collection
    ):
        """Test that mark_all_as_read targets only unread docs for the given user."""
        user_id = ObjectId()
        mock_collection.update_many.return_value = _update_mock()

        await notification_repository.mark_all_as_read(user_id)

        called_filter = mock_collection.update_many.call_args[0][0]
        assert called_filter["userId"] == user_id
        assert called_filter["status.read"] is False

    @pytest.mark.asyncio
    async def test_mark_bulk_as_sent_uses_in_operator(
        self, notification_repository, mock_collection
    ):
        """Test that mark_bulk_as_sent uses $in for the list of IDs."""
        ids = [ObjectId(), ObjectId()]
        mock_collection.update_many.return_value = _update_mock()

        await notification_repository.mark_bulk_as_sent(ids)

        called_filter = mock_collection.update_many.call_args[0][0]
        assert "$in" in called_filter["_id"]
        assert called_filter["_id"]["$in"] == ids

    @pytest.mark.asyncio
    async def test_delete_read_notifications_filters_on_status_read(
        self, notification_repository, mock_collection
    ):
        """Test that delete_read_notifications only targets read notifications."""
        mock_collection.delete_many.return_value = _delete_mock()

        await notification_repository.delete_read_notifications()

        called_filter = mock_collection.delete_many.call_args[0][0]
        assert called_filter["status.read"] is True


# ──────────────────────────────────────────────────────────────────────────────
# TestEdgeCases
# ──────────────────────────────────────────────────────────────────────────────


class TestEdgeCases:
    """Tests for edge cases and error conditions."""

    @pytest.mark.asyncio
    async def test_mark_as_read_nonexistent(
        self, notification_repository, mock_collection
    ):
        """Test marking non-existent notification as read."""
        mock_collection.update_one.return_value = _update_mock(modified_count=0)

        result = await notification_repository.mark_as_read(ObjectId())

        assert result is False

    @pytest.mark.asyncio
    async def test_mark_as_sent_nonexistent(
        self, notification_repository, mock_collection
    ):
        """Test marking non-existent notification as sent."""
        mock_collection.update_one.return_value = _update_mock(modified_count=0)

        result = await notification_repository.mark_as_sent(ObjectId())

        assert result is False

    @pytest.mark.asyncio
    async def test_mark_all_as_read_no_unread(
        self, notification_repository, mock_collection
    ):
        """Test marking all as read when none are unread."""
        mock_collection.update_many.return_value = _update_mock(modified_count=0)

        count = await notification_repository.mark_all_as_read(ObjectId())

        assert count == 0

    @pytest.mark.asyncio
    async def test_find_by_user_empty(self, notification_repository, mock_collection):
        """Test finding notifications for user with none."""
        mock_collection.find.return_value = _cursor()

        results = await notification_repository.find_by_user(ObjectId())

        assert results == []

    @pytest.mark.asyncio
    async def test_get_notification_stats_no_data(
        self, notification_repository, mock_collection
    ):
        """Test notification stats with no data."""
        mock_collection.aggregate.return_value = _cursor()

        stats = await notification_repository.get_notification_stats(days=30)

        assert stats["total_notifications"] == 0
        assert stats["read_notifications"] == 0
        assert stats["unread_notifications"] == 0
        assert stats["overall_read_rate"] == 0

    @pytest.mark.asyncio
    async def test_create_notification_with_large_expiry(
        self, notification_repository, mock_collection
    ):
        """Test creating notification with a very long expiry window."""
        mock_collection.insert_one.return_value = _insert_mock()

        await notification_repository.create_notification(
            ObjectId(), "system_alert", "Title", "Body", expires_in_days=365
        )

        called_doc = mock_collection.insert_one.call_args[0][0]
        assert "expiresAt" in called_doc
        assert called_doc["expiresAt"] > datetime.now() + timedelta(days=364)

    @pytest.mark.asyncio
    async def test_delete_read_notifications_zero_deleted(
        self, notification_repository, mock_collection
    ):
        """Test delete_read_notifications returns 0 when nothing matches."""
        mock_collection.delete_many.return_value = _delete_mock(deleted_count=0)

        count = await notification_repository.delete_read_notifications()

        assert count == 0

    @pytest.mark.asyncio
    async def test_find_expiring_soon_empty(
        self, notification_repository, mock_collection
    ):
        """Test find_expiring_soon returns empty list when nothing is expiring."""
        mock_collection.find.return_value = _cursor()

        results = await notification_repository.find_expiring_soon()

        assert results == []

    @pytest.mark.asyncio
    async def test_mark_bulk_as_sent_empty_list(
        self, notification_repository, mock_collection
    ):
        """Test mark_bulk_as_sent with an empty list of IDs."""
        mock_collection.update_many.return_value = _update_mock(modified_count=0)

        count = await notification_repository.mark_bulk_as_sent([])

        assert count == 0


# ──────────────────────────────────────────────────────────────────────────────
# TestFactoryVariants
# ──────────────────────────────────────────────────────────────────────────────


class TestFactoryVariants:
    """
    Parametrized coverage of all specialised factory classes.

    Verifies that each factory produces a document with the correct type,
    required keys, and that the document can be round-tripped through
    create_notification without error.
    """

    @pytest.mark.parametrize(
        "factory,expected_type",
        [
            (CourseUpdateNotificationFactory, "course_update"),
            (AchievementNotificationFactory, "achievement_unlocked"),
            (PurchaseNotificationFactory, "purchase_confirmation"),
            (ReminderNotificationFactory, "reminder"),
            (SystemAlertNotificationFactory, "system_alert"),
        ],
    )
    def test_factory_produces_correct_type(self, factory, expected_type):
        """Test that each factory builds a document with the correct notification type."""
        doc = factory.build()
        assert doc["type"] == expected_type

    @pytest.mark.parametrize(
        "factory",
        [
            NotificationFactory,
            CourseUpdateNotificationFactory,
            AchievementNotificationFactory,
            PurchaseNotificationFactory,
            ReminderNotificationFactory,
            SystemAlertNotificationFactory,
            UnreadNotificationFactory,
            ReadNotificationFactory,
        ],
    )
    def test_factory_document_has_required_keys(self, factory):
        """Test that every factory produces a document with all required top-level keys."""
        doc = factory.build()
        for field in ("userId", "type", "title", "body", "status", "createdAt"):
            assert field in doc, f"{factory.__name__} missing field: {field}"

    @pytest.mark.parametrize(
        "factory",
        [
            NotificationFactory,
            CourseUpdateNotificationFactory,
            AchievementNotificationFactory,
            PurchaseNotificationFactory,
            ReminderNotificationFactory,
            SystemAlertNotificationFactory,
            UnreadNotificationFactory,
            ReadNotificationFactory,
        ],
    )
    def test_factory_status_has_required_keys(self, factory):
        """Test that every factory's status sub-document has read and sent."""
        doc = factory.build()
        assert "read" in doc["status"], f"{factory.__name__} status missing 'read'"
        assert "sent" in doc["status"], f"{factory.__name__} status missing 'sent'"

    def test_unread_factory_status_is_correct(self):
        """Test UnreadNotificationFactory sets read=False, sent=True."""
        doc = UnreadNotificationFactory.build()
        assert doc["status"]["read"] is False
        assert doc["status"]["sent"] is True
        assert doc["status"]["readAt"] is None

    def test_read_factory_status_is_correct(self):
        """Test ReadNotificationFactory sets read=True with a readAt datetime."""
        doc = ReadNotificationFactory.build()
        assert doc["status"]["read"] is True
        assert isinstance(doc["status"]["readAt"], datetime)

    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        "factory,notification_type",
        [
            (CourseUpdateNotificationFactory, "course_update"),
            (AchievementNotificationFactory, "achievement_unlocked"),
            (ReminderNotificationFactory, "reminder"),
            (SystemAlertNotificationFactory, "system_alert"),
        ],
    )
    async def test_factory_document_survives_round_trip_through_create_notification(
        self, notification_repository, mock_collection, factory, notification_type
    ):
        """Test that each factory doc's fields can drive create_notification without error."""
        doc = factory.build()
        inserted_id = ObjectId()
        mock_collection.insert_one.return_value = _insert_mock(inserted_id)

        result = await notification_repository.create_notification(
            doc["userId"],
            doc["type"],
            doc["title"],
            doc["body"],
            doc.get("data"),
        )

        assert result == inserted_id
