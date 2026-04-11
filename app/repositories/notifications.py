"""
Notifications repository for managing user notifications.
"""

from datetime import datetime, timedelta
from typing import Any

from bson import ObjectId

from .base import Repository


class NotificationRepository(Repository):
    """
    Repository for notifications collection.
    """

    def __init__(self, db):
        super().__init__(db, "notifications")

    # ==================== Create Methods ====================
    async def create_notification(
        self,
        user_id: ObjectId,
        notification_type: str,
        title: str,
        body: str,
        data: dict | None = None,
        expires_in_days: int | None = None,
    ) -> ObjectId:
        """Create a new notification."""
        notification = {
            "userId": user_id,
            "type": notification_type,
            "title": title,
            "body": body,
            "data": data or {},
            "status": {"read": False, "sent": False},
            "createdAt": datetime.now(),
        }

        if expires_in_days:
            notification["expiresAt"] = datetime.now() + timedelta(days=expires_in_days)

        return await self.insert_one(notification)

    async def create_bulk(
        self,
        user_ids: list[ObjectId],
        notification_type: str,
        title: str,
        body: str,
        data: dict | None = None,
        expires_in_days: int | None = None,
    ) -> list[ObjectId]:
        """Create notifications for multiple users."""
        notifications = []
        now = datetime.now()

        for user_id in user_ids:
            notification = {
                "userId": user_id,
                "type": notification_type,
                "title": title,
                "body": body,
                "data": data or {},
                "status": {"read": False, "sent": False},
                "createdAt": now,
            }

            if expires_in_days:
                notification["expiresAt"] = now + timedelta(days=expires_in_days)

            notifications.append(notification)

        if notifications:
            return await self.insert_many(notifications)
        return []

    # ==================== Find Methods ====================

    async def find_by_user(
        self,
        user_id: ObjectId,
        include_read: bool = False,
        limit: int = 50,
        before: datetime | None = None,
    ) -> list[dict]:
        """Find notifications for a user."""
        filter = {"userId": user_id}

        if not include_read:
            filter["status.read"] = False

        if before:
            filter["createdAt"] = {"$lt": before}

        return await self.find_many(filter, sort=[("createdAt", -1)], limit=limit)

    async def find_unread_count(self, user_id: ObjectId) -> int:
        """Get count of unread notifications for a user."""
        return await self.count({"userId": user_id, "status.read": False})

    async def find_unsent(self, limit: int = 100) -> list[dict]:
        """Find notifications that haven't been sent yet."""
        return await self.find_many({"status.sent": False}, limit=limit)

    async def find_expiring_soon(
        self, days_threshold: int = 1, limit: int = 100
    ) -> list[dict]:
        """Find notifications that will expire soon."""
        now = datetime.now()
        threshold = now + timedelta(days=days_threshold)

        return await self.find_many(
            {
                "expiresAt": {"$gte": now, "$lte": threshold},
                "status.read": False,
            },
            limit=limit,
        )

    # ==================== Update Methods ====================

    async def mark_as_read(
        self, notification_id: ObjectId, user_id: ObjectId | None = None
    ) -> bool:
        """Mark a notification as read."""
        filter = {"_id": notification_id}
        if user_id:
            filter["userId"] = user_id

        updated, _ = await self.update_one(
            filter,
            {"$set": {"status.read": True, "status.readAt": datetime.now()}},
        )
        return updated

    async def mark_all_as_read(self, user_id: ObjectId) -> int:
        """Mark all notifications for a user as read."""
        return await self.update_many(
            {"userId": user_id, "status.read": False},
            {"$set": {"status.read": True, "status.readAt": datetime.now()}},
        )

    async def mark_as_sent(self, notification_id: ObjectId) -> bool:
        """Mark a notification as sent."""
        updated, _ = await self.update_one(
            {"_id": notification_id},
            {"$set": {"status.sent": True, "status.sentAt": datetime.now()}},
        )
        return updated

    async def mark_bulk_as_sent(self, notification_ids: list[ObjectId]) -> int:
        """Mark multiple notifications as sent."""
        return await self.update_many(
            {"_id": {"$in": notification_ids}},
            {"$set": {"status.sent": True, "status.sentAt": datetime.now()}},
        )

    # ==================== Delete/Cleanup Methods ====================

    async def delete_read_notifications(
        self, user_id: ObjectId | None = None, older_than_days: int = 30
    ) -> int:
        """Delete read notifications older than specified days."""
        cutoff = datetime.now() - timedelta(days=older_than_days)

        filter = {"status.read": True, "status.readAt": {"$lt": cutoff}}

        if user_id:
            filter["userId"] = user_id

        return await self.delete_many(filter)

    async def cleanup_expired(self) -> int:
        """Delete expired notifications."""
        now = datetime.now()
        return await self.delete_many({"expiresAt": {"$lt": now}})

    # ==================== Analytics Methods ====================

    async def get_notification_stats(
        self, user_id: ObjectId | None = None, days: int = 30
    ) -> dict[str, Any]:
        """Get notification statistics."""
        cutoff = datetime.now() - timedelta(days=days)

        match = {"createdAt": {"$gte": cutoff}}
        if user_id:
            match["userId"] = user_id

        pipeline = [
            {"$match": match},
            {
                "$group": {
                    "_id": "$type",
                    "total": {"$sum": 1},
                    "read": {
                        "$sum": {"$cond": [{"$eq": ["$status.read", True]}, 1, 0]}
                    },
                    "unread": {
                        "$sum": {"$cond": [{"$eq": ["$status.read", False]}, 1, 0]}
                    },
                }
            },
            {
                "$project": {
                    "type": "$_id",
                    "total": 1,
                    "read": 1,
                    "unread": 1,
                    "read_rate": {
                        "$cond": [
                            {"$gt": ["$total", 0]},
                            {"$multiply": [{"$divide": ["$read", "$total"]}, 100]},
                            0,
                        ]
                    },
                }
            },
            {"$sort": {"total": -1}},
        ]

        by_type = await self.aggregate(pipeline)

        # Overall stats
        total = sum(t.get("total", 0) for t in by_type)
        read = sum(t.get("read", 0) for t in by_type)

        return {
            "total_notifications": total,
            "read_notifications": read,
            "unread_notifications": total - read,
            "overall_read_rate": (read / total * 100) if total > 0 else 0,
            "by_type": by_type,
        }

    async def get_daily_breakdown(self, days: int = 30) -> list[dict]:
        """Get daily notification volume breakdown."""
        cutoff = datetime.now() - timedelta(days=days)

        pipeline = [
            {"$match": {"createdAt": {"$gte": cutoff}}},
            {
                "$group": {
                    "_id": {
                        "date": {
                            "$dateToString": {
                                "format": "%Y-%m-%d",
                                "date": "$createdAt",
                            }
                        },
                        "type": "$type",
                    },
                    "count": {"$sum": 1},
                }
            },
            {
                "$group": {
                    "_id": "$_id.date",
                    "total": {"$sum": "$count"},
                    "by_type": {"$push": {"type": "$_id.type", "count": "$count"}},
                }
            },
            {"$sort": {"_id": 1}},
        ]

        return await self.aggregate(pipeline)
