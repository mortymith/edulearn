"""
User repository with specialized queries for user management.
"""

from datetime import datetime, timedelta
from typing import Any

from bson import ObjectId

from .base import Repository
from .errors import NotFoundError
from .utils import validate_object_id


class UserRepository(Repository):
    """
    Repository for users collection with user-specific operations.
    """

    def __init__(self, db, enable_audit=True):
        super().__init__(db, "users", enable_audit=enable_audit)

    # ==================== Find Methods ====================

    async def find_by_phone(self, phone_number: str) -> dict | None:
        """Find user by phone number."""
        return await self.find_one({"phoneNumber": phone_number})

    async def find_by_email(self, email: str) -> dict | None:
        """Find user by email."""
        return await self.find_one({"email": email})

    async def find_by_uuid(self, uuid: str) -> dict | None:
        """Find user by UUID."""
        return await self.find_one({"uuid": uuid})

    async def find_by_role(self, role: str, **kwargs) -> list[dict]:
        """Find users by role."""
        return await self.find_many({"role": role}, **kwargs)

    async def find_by_status(self, status: str, **kwargs) -> list[dict]:
        """Find users by status."""
        return await self.find_many({"status": status}, **kwargs)

    async def find_active_since(self, since: datetime, **kwargs) -> list[dict]:
        """Find users active since given date."""
        return await self.find_many({"timestamps.updated": {"$gte": since}}, **kwargs)

    async def find_pending_verification(self) -> list[dict]:
        """Find users pending verification."""
        return await self.find_by_status("pending_verification")

    # ==================== Update Methods ====================

    async def update_profile(
        self, user_id: ObjectId, profile_data: dict[str, Any]
    ) -> bool:
        """Update user profile."""
        updated, _ = await self.update_one(
            {"_id": user_id}, {"$set": {"profile": profile_data}}
        )
        return updated

    async def update_status(
        self, user_id: ObjectId, status: str, reason: str | None = None
    ) -> bool:
        """Update user status."""
        update = {"status": status}
        if reason:
            update["statusReason"] = reason

        updated, _ = await self.update_one({"_id": user_id}, {"$set": update})
        return updated

    async def update_last_login(
        self, user_id: ObjectId, ip_address: str, device_id: str | None = None
    ) -> None:
        """Update user's last login information."""
        validate_object_id(user_id)  # raises ValidationError for invalid IDs
        now = datetime.now()

        # $set and $inc must be top-level operators; base.update_one does not
        # support array_filters so device lastActive goes in the $set dict.
        set_fields = {
            "loginStats.lastLogin": now,
            "loginStats.lastIp": ip_address,
        }
        if device_id:
            set_fields["activeDevices.$[device].lastActive"] = now

        update = {
            "$set": set_fields,
            "$inc": {"loginStats.count": 1},
        }

        await self.update_one({"_id": user_id}, update)

    async def register_device(
        self, user_id: ObjectId, device_info: dict[str, Any]
    ) -> bool:
        """
        Register a new device for a user.

        This handles the 5-device limit by removing oldest inactive device if needed.
        """
        # Check current device count
        user = await self.find_by_id(user_id)
        if not user:
            raise NotFoundError(f"User {user_id} not found")

        current_devices = user.get("activeDevices", [])
        device_id = device_info.get("deviceId")

        # Check if device already exists
        for i, device in enumerate(current_devices):
            if device.get("deviceId") == device_id:
                # Update existing device
                device.update(device_info)
                device["lastActive"] = datetime.now()
                device["isActive"] = True

                await self.update_one(
                    {"_id": user_id}, {"$set": {f"activeDevices.{i}": device}}
                )
                return True

        # New device - check limit
        if len(current_devices) >= 5:
            # Remove oldest inactive device or oldest overall
            inactive_devices = [
                d for d in current_devices if not d.get("isActive", True)
            ]
            if inactive_devices:
                # Remove oldest inactive
                oldest = min(
                    inactive_devices, key=lambda d: d.get("lastActive", datetime.min)
                )
                current_devices = [
                    d
                    for d in current_devices
                    if d.get("deviceId") != oldest["deviceId"]
                ]
            else:
                # Remove oldest overall
                current_devices = sorted(
                    current_devices, key=lambda d: d.get("lastActive", datetime.min)
                )[1:]

        # Add new device
        new_device = {**device_info, "lastActive": datetime.now(), "isActive": True}
        current_devices.append(new_device)

        updated, _ = await self.update_one(
            {"_id": user_id}, {"$set": {"activeDevices": current_devices}}
        )
        return updated

    async def remove_device(self, user_id: ObjectId, device_id: str) -> bool:
        """Remove a device from user's active devices."""
        updated, _ = await self.update_one(
            {"_id": user_id}, {"$pull": {"activeDevices": {"deviceId": device_id}}}
        )
        return updated

    async def add_session(
        self,
        user_id: ObjectId,
        session_data: dict[str, Any],
        device_id: str | None = None,
    ) -> bool:
        """Add a session to user's recent sessions."""
        session = {
            **session_data,
            "startedAt": datetime.now(),
            "lastActivity": datetime.now(),
        }

        if device_id:
            session["deviceId"] = device_id

        # Add to recent sessions, maintaining max 10
        updated, _ = await self.update_one(
            {"_id": user_id},
            {
                "$push": {
                    "recentSessions": {
                        "$each": [session],
                        "$slice": -10,  # Keep only last 10
                    }
                }
            },
        )
        return updated

    async def update_session_activity(
        self, user_id: ObjectId, session_token: str
    ) -> bool:
        """Update last activity time for a session."""
        updated, _ = await self.update_one(
            {"_id": user_id, "recentSessions.token": session_token},
            {"$set": {"recentSessions.$.lastActivity": datetime.now()}},
        )
        return updated

    async def remove_expired_sessions(self, user_id: ObjectId) -> int:
        """Remove expired sessions for a user."""
        now = datetime.now()
        result = await self.update_one(
            {"_id": user_id},
            {"$pull": {"recentSessions": {"expiresAt": {"$lte": now}}}},
        )
        # This returns modified count, but we need to parse from result
        # For simplicity, returning 1 if any were removed
        return 1 if result[0] else 0

    # ==================== Consent Management ====================

    async def update_consents(
        self,
        user_id: ObjectId,
        marketing: bool | None = None,
        data_processing: bool | None = None,
    ) -> bool:
        """Update user consents."""
        consents = {}
        if marketing is not None:
            consents["marketing"] = marketing
        if data_processing is not None:
            consents["dataProcessing"] = data_processing

        if not consents:
            return False

        consents["grantedAt"] = datetime.now()
        updated, _ = await self.update_one(
            {"_id": user_id}, {"$set": {"consents": consents}}
        )
        return updated

    # ==================== Stats Methods ====================

    async def get_user_stats(self, user_id: ObjectId) -> dict[str, Any]:
        """Get aggregated user statistics."""
        user = await self.find_by_id(user_id)
        if not user:
            raise NotFoundError(f"User {user_id} not found")

        return {
            "loginCount": user.get("loginStats", {}).get("count", 0),
            "lastLogin": user.get("loginStats", {}).get("lastLogin"),
            "activeDevices": len(user.get("activeDevices", [])),
            "recentSessions": len(user.get("recentSessions", [])),
            "profileCompleted": user.get("profile", {}).get("profileCompleted", False),
            "accountAge": (
                datetime.now()
                - user.get("timestamps", {}).get("created", datetime.now())
            ).days,
            "status": user.get("status"),
            "role": user.get("role"),
        }

    async def get_users_by_activity(
        self, days: int = 30, limit: int = 100
    ) -> list[dict]:
        """Get users sorted by recent activity."""
        cutoff = datetime.now() - timedelta(days=days)

        pipeline = [
            {"$match": {"timestamps.updated": {"$gte": cutoff}}},
            {"$sort": {"timestamps.updated": -1}},
            {"$limit": limit},
            {
                "$project": {
                    "_id": 1,
                    "phoneNumber": 1,
                    "email": 1,
                    "name": 1,
                    "role": 1,
                    "lastActive": "$timestamps.updated",
                    "loginCount": "$loginStats.count",
                }
            },
        ]

        return await self.aggregate(pipeline)

    # ==================== Soft Delete ====================

    async def soft_delete(self, user_id: ObjectId) -> bool:
        """Soft delete a user."""
        updated, _ = await self.update_one(
            {"_id": user_id},
            {"$set": {"status": "inactive", "timestamps.deleted": datetime.now()}},
        )
        return updated

    async def restore(self, user_id: ObjectId) -> bool:
        """Restore a soft-deleted user."""
        updated, _ = await self.update_one(
            {"_id": user_id, "timestamps.deleted": {"$ne": None}},
            {"$set": {"status": "active", "timestamps.deleted": None}},
        )
        return updated

    async def find_deleted_users(self, **kwargs) -> list[dict]:
        """Find soft-deleted users."""
        return await self.find_many({"timestamps.deleted": {"$ne": None}}, **kwargs)

    # ==================== Batch Operations ====================

    async def bulk_status_update(
        self, user_ids: list[ObjectId], status: str, reason: str | None = None
    ) -> int:
        """Update status for multiple users."""
        update = {"status": status}
        if reason:
            update["statusReason"] = reason

        return await self.update_many({"_id": {"$in": user_ids}}, {"$set": update})

    async def find_inactive_users(
        self, inactive_days: int = 90, limit: int = 1000
    ) -> list[dict]:
        """Find users inactive for specified days."""
        cutoff = datetime.now() - timedelta(days=inactive_days)

        return await self.find_many(
            {"status": "active", "timestamps.updated": {"$lt": cutoff}}, limit=limit
        )
