"""
User Profile Service Layer
Orchestrates profile retrieval, partial updates, and device management.
Follows Clean Architecture: isolates business rules, handles domain validation,
and transforms repository payloads into typed Pydantic responses.
"""

from __future__ import annotations

import logging
from datetime import UTC, datetime
from typing import Any

from bson import ObjectId

from app.repositories.errors import DuplicateKeyError
from app.repositories.users import UserRepository
from app.schemas.common import SuccessResponse
from app.schemas.users import (
    UserDevice,
    UserDevicesResponse,
    UserPreferences,
    UserProfile,
    UserProfileUpdate,
    UserStats,
)

logger = logging.getLogger(__name__)

# =================================================================================
# Domain Exceptions (Mapped to RFC 7807 ProblemDetail by Global Exception Handlers)
# =================================================================================


class UserServiceError(Exception):
    """Base exception for user service domain errors."""

    def __init__(
        self,
        message: str,
        status_code: int = 400,
        detail: dict[str, Any] | None = None,
    ):
        self.message = message
        self.status_code = status_code
        self.detail = detail or {}
        super().__init__(self.message)


class UserNotFoundError(UserServiceError):
    def __init__(self, user_id: str | None = None):
        msg = f"User not found: {user_id}" if user_id else "User profile not found"
        super().__init__(message=msg, status_code=404)


class EmailConflictError(UserServiceError):
    def __init__(self, email: str):
        super().__init__(
            message="Email address is already associated with another account",
            status_code=409,
            detail={"field": "email", "value": email},
        )


class DeviceNotFoundError(UserServiceError):
    def __init__(self, device_id: str):
        super().__init__(
            message="Device not found or already removed",
            status_code=404,
            detail={"deviceId": device_id},
        )


# ==============================================================================
# Service Implementation
# ==============================================================================


class UserService:
    """
    Orchestrates user profile and device management flows.
    - Retrieves and maps profile data with preferences/stats
    - Handles partial profile updates with conflict resolution
    - Manages registered devices (list/remove)
    """

    def __init__(self, user_repo: UserRepository) -> None:
        self.user_repo = user_repo

    # ------------------------------------------------------------------
    # 1. Get Profile
    # ------------------------------------------------------------------
    async def get_profile(self, user_id: ObjectId) -> UserProfile:
        user = await self.user_repo.find_by_id(user_id)
        if not user:
            raise UserNotFoundError(str(user_id))

        stats_data = await self.user_repo.get_user_stats(user_id)
        return self._map_to_profile(user, stats_data)

    # ------------------------------------------------------------------
    # 2. Update Profile (PATCH) - Atomic, Non-Transactional
    # ------------------------------------------------------------------
    async def update_profile(
        self, user_id: ObjectId, update_data: UserProfileUpdate
    ) -> UserProfile:
        """
        Updates user profile atomically using MongoDB unique index enforcement.
        Replaces multi-document transactions with index-based conflict detection.
        Audit timestamps are automatically injected by the repository.
        """
        # 2.1 Build MongoDB $set payload (only non-None fields)
        set_fields: dict[str, Any] = {}

        if update_data.first_name is not None:
            set_fields["name.first"] = update_data.first_name
            set_fields["name.display"] = (
                f"{update_data.first_name} {update_data.last_name or ''}".strip()
            )
        if update_data.last_name is not None:
            set_fields["name.last"] = update_data.last_name
            set_fields["name.display"] = (
                f"{update_data.first_name or ''} {update_data.last_name}".strip()
            )
        if update_data.email is not None:
            set_fields["email"] = update_data.email.lower()
            set_fields["emailVerified"] = False  # Requires re-verification per spec
        if update_data.education_level is not None:
            set_fields["classification.educationLevel"] = update_data.education_level
        if update_data.exam_type is not None:
            set_fields["classification.examType"] = update_data.exam_type
        if update_data.profile_image_url is not None:
            set_fields["profile.imageUrl"] = update_data.profile_image_url
        if update_data.bio is not None:
            set_fields["profile.bio"] = update_data.bio
        if update_data.display_name is not None:
            set_fields["name.display"] = update_data.display_name

        if update_data.preferences:
            prefs = update_data.preferences
            if prefs.language is not None:
                set_fields["profile.preferredLanguage"] = prefs.language
            if prefs.notifications is not None:
                set_fields["profile.notifications"] = prefs.notifications
            if prefs.offline_downloads is not None:
                set_fields["profile.offlineDownloads"] = prefs.offline_downloads
            if prefs.study_reminders is not None:
                set_fields["profile.studyReminders"] = prefs.study_reminders
            if prefs.daily_goal_minutes is not None:
                set_fields["profile.dailyGoalMinutes"] = prefs.daily_goal_minutes

        if not set_fields:
            # No-op: return current profile without hitting DB
            user = await self.user_repo.find_by_id(user_id)
            if not user:
                raise UserNotFoundError(str(user_id))
            stats_data = await self.user_repo.get_user_stats(user_id)
            return self._map_to_profile(user, stats_data)

        # 2.2 Execute atomic update (relies on unique sparse index: {email: 1, sparse: true})
        try:
            await self.user_repo.update_one({"_id": user_id}, {"$set": set_fields})
        except DuplicateKeyError:
            # Unique index violation caught here -> map to domain error
            raise EmailConflictError(update_data.email)

        # 2.3 Return fresh validated profile
        updated_user = await self.user_repo.find_by_id(user_id)
        if not updated_user:
            raise UserNotFoundError(str(user_id))

        stats_data = await self.user_repo.get_user_stats(user_id)
        return self._map_to_profile(updated_user, stats_data)

    # ------------------------------------------------------------------
    # 3. Device Management
    # ------------------------------------------------------------------
    async def list_devices(self, user_id: ObjectId) -> UserDevicesResponse:
        user = await self.user_repo.find_by_id(user_id)
        if not user:
            raise UserNotFoundError(str(user_id))

        raw_devices = user.get("activeDevices", [])
        devices = [
            UserDevice(
                device_id=dev.get("deviceId", ""),
                platform=dev.get("type"),
                model=dev.get("model"),
                os_version=dev.get("osVersion"),
                app_version=dev.get("appVersion"),
                push_token=dev.get("pushToken"),
                fcm_token=dev.get("fcmToken"),
                last_active=dev.get("lastActive", datetime.now(UTC)),
                is_active=dev.get("isActive", True),
            )
            for dev in raw_devices
        ]

        return UserDevicesResponse(
            success=True, devices=devices, total_devices=len(devices)
        )

    async def remove_device(self, user_id: ObjectId, device_id: str) -> SuccessResponse:
        success = await self.user_repo.remove_device(user_id, device_id)
        if not success:
            raise DeviceNotFoundError(device_id)

        logger.info("Device %s removed for user %s", device_id, user_id)
        return SuccessResponse(success=True, message="Device removed successfully")

    # ==============================================================================
    # Internal Mapping Helpers
    # ==============================================================================
    @staticmethod
    def _map_to_profile(
        user_doc: dict[str, Any], stats_data: dict[str, Any] | None = None
    ) -> UserProfile:
        """Transforms a raw MongoDB user document into a validated UserProfile schema."""
        name = user_doc.get("name", {})
        profile = user_doc.get("profile", {})
        classification = user_doc.get("classification", {})
        timestamps = user_doc.get("timestamps", {})
        login_stats = user_doc.get("loginStats", {})

        # ✅ Provide fallback datetime if created is missing
        created_at = timestamps.get("created")
        if created_at is None:
            created_at = datetime.now()  # or datetime.min for older records
            logger.warning(f"User {user_doc.get('_id')} missing created_at timestamp")

        return UserProfile(
            user_id=f"usr_{user_doc['_id']}",
            phone_number=user_doc.get("phoneNumber", ""),
            phone_verified=user_doc.get("phoneVerified", False),
            email=user_doc.get("email"),
            email_verified=user_doc.get("emailVerified", False),
            first_name=name.get("first"),
            last_name=name.get("last"),
            display_name=name.get("display") or user_doc.get("displayName"),
            education_level=classification.get("educationLevel"),
            exam_type=classification.get("examType"),
            profile_image_url=profile.get("imageUrl"),
            bio=profile.get("bio"),
            created_at=created_at,
            last_login=login_stats.get("lastLogin"),
            preferences=UserPreferences(
                language=profile.get("preferredLanguage", "en"),
                notifications=profile.get("notifications", False),
                offline_downloads=profile.get("offlineDownloads", True),
                study_reminders=profile.get("studyReminders", False),
                daily_goal_minutes=profile.get("dailyGoalMinutes", 60),
            ),
            stats=UserStats(
                courses_enrolled=stats_data.get("loginCount", 0) if stats_data else 0,
                total_study_time=stats_data.get("totalStudyTime", 0)
                if stats_data
                else 0,
                current_streak=stats_data.get("currentStreak", 0) if stats_data else 0,
                total_points=stats_data.get("totalPoints", 0) if stats_data else 0,
                level=stats_data.get("level", 1) if stats_data else 1,
            )
            if stats_data
            else None,
        )
