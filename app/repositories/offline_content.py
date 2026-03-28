"""
Offline content repository for managing downloaded resources.
"""

from datetime import datetime, timedelta
from typing import Any

from bson import ObjectId

from .base import Repository


class OfflineContentRepository(Repository):
    """
    Repository for offline_content collection.

    Tracks content downloaded by users for offline access.
    """

    def __init__(self, db):
        super().__init__(db, "offline_content")

    # ==================== Create Methods ====================

    async def track_download(
        self,
        user_id: ObjectId,
        resource_id: ObjectId,
        device_info: dict[str, Any],
        file_info: dict[str, Any] | None = None,
        expires_in_days: int = 30,
    ) -> ObjectId:
        """
        Track a new content download.

        Args:
            user_id: User ID
            resource_id: Resource ID
            device_info: Device information (deviceId, type, model)
            file_info: File information (path, size, checksum)
            expires_in_days: Days until download expires

        Returns:
            Download record ID
        """
        now = datetime.now()

        document = {
            "userId": user_id,
            "resourceId": resource_id,
            "deviceInfo": {
                "deviceId": device_info["deviceId"],
                "type": device_info.get("type"),
                "model": device_info.get("model"),
            },
            "status": "completed" if file_info else "pending",
            "timestamps": {
                "downloaded": now,
                "expires": now + timedelta(days=expires_in_days),
            },
        }

        if file_info:
            document["file"] = {
                "path": file_info.get("path"),
                "size": file_info.get("size"),
                "checksum": file_info.get("checksum"),
            }

        return await self.insert_one(document)

    # ==================== Find Methods ====================

    async def find_by_user(
        self,
        user_id: ObjectId,
        device_id: str | None = None,
        status: str | None = None,
        **kwargs,
    ) -> list[dict]:
        """Find downloads for a user."""
        filter = {"userId": user_id}

        if device_id:
            filter["deviceInfo.deviceId"] = device_id

        if status:
            filter["status"] = status

        return await self.find_many(filter, **kwargs)

    async def find_by_user_and_resource(
        self, user_id: ObjectId, resource_id: ObjectId, device_id: str | None = None
    ) -> dict | None:
        """Find specific download by user and resource."""
        filter = {"userId": user_id, "resourceId": resource_id}

        if device_id:
            filter["deviceInfo.deviceId"] = device_id

        return await self.find_one(filter)

    async def find_by_device(
        self, device_id: str, status: str | None = None
    ) -> list[dict]:
        """Find downloads by device."""
        filter = {"deviceInfo.deviceId": device_id}

        if status:
            filter["status"] = status

        return await self.find_many(filter)

    async def find_expired(self) -> list[dict]:
        """Find expired downloads."""
        return await self.find_many(
            {"status": "completed", "timestamps.expires": {"$lt": datetime.now()}}
        )

    async def find_expiring_soon(
        self, days_threshold: int = 3, limit: int = 100
    ) -> list[dict]:
        """Find downloads that will expire soon."""
        now = datetime.now()
        threshold = now + timedelta(days=days_threshold)

        return await self.find_many(
            {
                "status": "completed",
                "timestamps.expires": {"$gte": now, "$lte": threshold},
            },
            limit=limit,
        )

    # ==================== Update Methods ====================

    async def update_status(
        self, download_id: ObjectId, status: str, file_info: dict | None = None
    ) -> bool:
        """Update download status."""
        update = {"status": status}

        if file_info:
            update["file"] = {
                "path": file_info.get("path"),
                "size": file_info.get("size"),
                "checksum": file_info.get("checksum"),
            }

        updated, _ = await self.update_one({"_id": download_id}, {"$set": update})
        return updated

    async def mark_as_failed(self, download_id: ObjectId, error: str) -> bool:
        """Mark a download as failed."""
        updated, _ = await self.update_one(
            {"_id": download_id}, {"$set": {"status": "failed", "error": error}}
        )
        return updated

    async def update_last_accessed(self, download_id: ObjectId) -> bool:
        """Update last accessed timestamp."""
        updated, _ = await self.update_one(
            {"_id": download_id},
            {"$set": {"timestamps.lastAccessed": datetime.now()}},
        )
        return updated

    async def refresh_expiry(
        self, download_id: ObjectId, additional_days: int = 30
    ) -> bool:
        """Extend expiry date for a download."""
        doc = await self.find_by_id(download_id)
        if not doc:
            return False

        current_expiry = doc.get("timestamps", {}).get("expires", datetime.now())
        new_expiry = max(current_expiry, datetime.now()) + timedelta(
            days=additional_days
        )

        updated, _ = await self.update_one(
            {"_id": download_id}, {"$set": {"timestamps.expires": new_expiry}}
        )
        return updated

    # ==================== Delete Methods ====================

    async def remove_download(
        self, user_id: ObjectId, resource_id: ObjectId, device_id: str | None = None
    ) -> bool:
        """Remove a download record."""
        filter = {"userId": user_id, "resourceId": resource_id}

        if device_id:
            filter["deviceInfo.deviceId"] = device_id

        return await self.delete_one(filter)

    async def remove_by_device(
        self, device_id: str, user_id: ObjectId | None = None
    ) -> int:
        """Remove all downloads for a device."""
        filter = {"deviceInfo.deviceId": device_id}
        if user_id:
            filter["userId"] = user_id

        return await self.delete_many(filter)

    async def cleanup_expired(self) -> int:
        """Remove expired download records."""
        return await self.delete_many({"timestamps.expires": {"$lt": datetime.now()}})

    # ==================== Stats Methods ====================

    async def get_user_stats(self, user_id: ObjectId) -> dict[str, Any]:
        """Get offline content statistics for a user."""
        pipeline = [
            {"$match": {"userId": user_id}},
            {
                "$group": {
                    "_id": "$status",
                    "count": {"$sum": 1},
                    "total_size": {"$sum": "$file.size"},
                }
            },
        ]

        results = await self.aggregate(pipeline)

        stats = {
            "completed": 0,
            "pending": 0,
            "failed": 0,
            "expired": 0,
            "total_size_bytes": 0,
            "total_items": 0,
        }

        for r in results:
            status = r["_id"]
            stats[status] = r["count"]
            if status == "completed":
                stats["total_size_bytes"] = r.get("total_size", 0)
            stats["total_items"] += r["count"]

        # Get breakdown by device
        device_pipeline = [
            {"$match": {"userId": user_id, "status": "completed"}},
            {
                "$group": {
                    "_id": "$deviceInfo.deviceId",
                    "count": {"$sum": 1},
                    "total_size": {"$sum": "$file.size"},
                }
            },
        ]

        by_device = await self.aggregate(device_pipeline)

        return {**stats, "by_device": by_device}

    async def get_resource_download_stats(
        self, resource_id: ObjectId
    ) -> dict[str, Any]:
        """Get download statistics for a resource."""
        pipeline = [
            {"$match": {"resourceId": resource_id, "status": "completed"}},
            {
                "$group": {
                    "_id": None,
                    "total_downloads": {"$sum": 1},
                    "unique_users": {"$addToSet": "$userId"},
                    "total_size_bytes": {"$sum": "$file.size"},
                }
            },
        ]

        results = await self.aggregate(pipeline)

        if not results:
            return {"total_downloads": 0, "unique_users": 0, "total_size_bytes": 0}

        r = results[0]
        return {
            "total_downloads": r.get("total_downloads", 0),
            "unique_users": len(r.get("unique_users", [])),
            "total_size_bytes": r.get("total_size_bytes", 0),
        }
