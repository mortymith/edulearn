"""
Enrollment repository for managing user course enrollments and progress tracking.
"""

from datetime import datetime, timedelta
from typing import Any

from bson import ObjectId

from .base import Repository
from .errors import NotFoundError, ValidationError


class EnrollmentRepository(Repository):
    """
    Repository for enrollments collection with progress tracking.
    """

    def __init__(self, db, enable_audit=True):
        super().__init__(db, "enrollments", enable_audit=enable_audit)

    # ==================== Find Methods ====================

    async def find_by_user_and_course(
        self, user_id: ObjectId, course_id: ObjectId
    ) -> dict | None:
        """Find enrollment by user and course."""
        return await self.find_one({"userId": user_id, "courseId": course_id})

    async def find_by_user(
        self, user_id: ObjectId, status: str | None = None, **kwargs
    ) -> list[dict]:
        """Find enrollments by user."""
        filter = {"userId": user_id}
        if status:
            filter["purchase.status"] = status

        return await self.find_many(
            filter, sort=[("timestamps.lastAccessed", -1)], **kwargs
        )

    async def find_by_course(
        self, course_id: ObjectId, status: str | None = None, **kwargs
    ) -> list[dict]:
        """Find enrollments by course."""
        filter = {"courseId": course_id}
        if status:
            filter["purchase.status"] = status

        return await self.find_many(filter, **kwargs)

    async def find_active_enrollments(
        self, user_id: ObjectId | None = None, **kwargs
    ) -> list[dict]:
        """Find active enrollments."""
        filter = {
            "purchase.status": "completed",
            "$or": [
                {"purchase.expiresAt": {"$exists": False}},
                {"purchase.expiresAt": {"$gt": datetime.now()}},
            ],
        }

        if user_id:
            filter["userId"] = user_id

        return await self.find_many(filter, **kwargs)

    async def find_completed_enrollments(
        self, user_id: ObjectId | None = None, **kwargs
    ) -> list[dict]:
        """Find completed enrollments."""
        filter = {"progress.isCompleted": True, "purchase.status": "completed"}

        if user_id:
            filter["userId"] = user_id

        return await self.find_many(
            filter, sort=[("timestamps.completed", -1)], **kwargs
        )

    async def find_expiring_soon(
        self, days_threshold: int = 7, limit: int = 100
    ) -> list[dict]:
        """Find enrollments expiring soon."""
        now = datetime.now()
        threshold = now + timedelta(days=days_threshold)

        return await self.find_many(
            {
                "purchase.status": "completed",
                "purchase.expiresAt": {"$gt": now, "$lte": threshold},
            },
            limit=limit,
        )

    async def find_expired(self) -> list[dict]:
        """Find expired enrollments."""
        return await self.find_many(
            {
                "purchase.status": "completed",
                "purchase.expiresAt": {"$lte": datetime.now()},
            }
        )

    # ==================== Create/Update Methods ====================

    async def enroll_user(
        self,
        user_id: ObjectId,
        course_id: ObjectId,
        purchase_data: dict[str, Any] | None = None,
    ) -> ObjectId:
        """Enroll a user in a course."""
        # Check if already enrolled
        existing = await self.find_by_user_and_course(user_id, course_id)
        if existing:
            raise ValidationError(
                f"User {user_id} already enrolled in course {course_id}",
                details={"enrollment_id": str(existing["_id"])},
            )

        enrollment = {
            "userId": user_id,
            "courseId": course_id,
            "purchase": {
                "type": purchase_data.get("type", "one_time")
                if purchase_data
                else "one_time",
                "amount": purchase_data.get("amount") if purchase_data else None,
                "currency": purchase_data.get("currency") if purchase_data else None,
                "status": purchase_data.get("status", "completed")
                if purchase_data
                else "completed",
                "expiresAt": purchase_data.get("expiresAt") if purchase_data else None,
            },
            "progress": {
                "percentage": 0.0,
                "completedResources": [],
                "lastAccessed": datetime.now(),
                "totalStudyTime": 0,
                "isCompleted": False,
            },
            "certificate": {"generated": False},
            "timestamps": {"enrolled": datetime.now()},
        }

        if purchase_data and "purchaseId" in purchase_data:
            enrollment["purchase"]["purchaseId"] = purchase_data["purchaseId"]

        return await self.insert_one(enrollment)

    async def update_progress(
        self, enrollment_id: ObjectId, resource_id: ObjectId, study_time_seconds: int
    ) -> dict[str, Any]:
        """Update enrollment progress when a resource is completed."""
        enrollment = await self.find_by_id(enrollment_id)
        if not enrollment:
            raise NotFoundError(f"Enrollment {enrollment_id} not found")

        progress = enrollment.get("progress", {})
        completed = progress.get("completedResources", [])
        resource_id_str = str(resource_id)  # Ensure consistent string comparison

        # Check if resource already completed
        if resource_id_str not in [str(r) for r in completed]:
            completed.append(resource_id)

        # Calculate new percentage
        from .courses import CourseRepository

        course_repo = CourseRepository(self.db)
        course = await course_repo.find_by_id(enrollment["courseId"])

        if not course:
            raise NotFoundError(f"Course {enrollment['courseId']} not found")

        total_resources = course.get("stats", {}).get("totalResources", 1)
        percentage = (len(completed) / total_resources) * 100
        is_completed = len(completed) >= total_resources

        now = datetime.now()

        # Build update dictionary with dot notation to avoid path conflicts
        update_dict = {
            "progress.completedResources": completed,
            "progress.percentage": percentage,
            "progress.lastAccessed": now,
            "progress.totalStudyTime": progress.get("totalStudyTime", 0)
            + study_time_seconds,
            "timestamps.lastAccessed": now,  # Use dot notation, not nested dict
        }

        if is_completed and not progress.get("isCompleted"):
            update_dict["progress.isCompleted"] = True
            update_dict["timestamps.completed"] = now  # Use dot notation

        # Use $set with dot notation - this won't conflict with base repository audit
        await self.update_one({"_id": enrollment_id}, {"$set": update_dict})

        return {
            "enrollment_id": enrollment_id,
            "percentage": percentage,
            "completed_resources": len(completed),
            "total_resources": total_resources,
            "is_completed": is_completed,
        }

    async def update_last_accessed(self, enrollment_id: ObjectId) -> bool:
        """Update last accessed timestamp."""
        updated, _ = await self.update_one(
            {"_id": enrollment_id},
            {
                "$set": {
                    "progress.lastAccessed": datetime.now(),
                    "timestamps.lastAccessed": datetime.now(),
                }
            },
        )
        return updated

    async def mark_completed(self, enrollment_id: ObjectId) -> bool:
        """Mark enrollment as completed."""
        updated, _ = await self.update_one(
            {"_id": enrollment_id, "progress.isCompleted": {"$ne": True}},
            {
                "$set": {
                    "progress.isCompleted": True,
                    "timestamps.completed": datetime.now(),
                    "progress.percentage": 100.0,
                }
            },
        )
        return updated

    async def update_purchase_status(
        self, enrollment_id: ObjectId, status: str, purchase_id: ObjectId | None = None
    ) -> bool:
        """Update purchase status."""
        update = {"purchase.status": status}
        if purchase_id:
            update["purchase.purchaseId"] = purchase_id

        updated, _ = await self.update_one({"_id": enrollment_id}, {"$set": update})
        return updated

    async def generate_certificate(
        self, enrollment_id: ObjectId, certificate_url: str
    ) -> bool:
        """Generate certificate for completed enrollment."""
        enrollment = await self.find_by_id(enrollment_id)
        if not enrollment:
            raise NotFoundError(f"Enrollment {enrollment_id} not found")

        if not enrollment.get("progress", {}).get("isCompleted"):
            raise ValidationError("Cannot generate certificate for incomplete course")

        updated, _ = await self.update_one(
            {"_id": enrollment_id},
            {"$set": {"certificate": {"generated": True, "url": certificate_url}}},
        )
        return updated

    # ==================== Stats Methods ====================

    async def get_user_enrollment_stats(self, user_id: ObjectId) -> dict[str, Any]:
        """Get enrollment statistics for a user."""
        pipeline = [
            {"$match": {"userId": user_id, "purchase.status": "completed"}},
            {
                "$group": {
                    "_id": None,
                    "total_enrollments": {"$sum": 1},
                    "completed_enrollments": {
                        "$sum": {
                            "$cond": [{"$eq": ["$progress.isCompleted", True]}, 1, 0]
                        }
                    },
                    "total_study_time": {"$sum": "$progress.totalStudyTime"},
                    "avg_progress": {"$avg": "$progress.percentage"},
                }
            },
        ]

        results = await self.aggregate(pipeline)
        stats = results[0] if results else {}

        # Get recent enrollments
        recent = await self.find_by_user(
            user_id, limit=5, sort=[("timestamps.lastAccessed", -1)]
        )

        return {
            "total_enrollments": stats.get("total_enrollments", 0),
            "completed_enrollments": stats.get("completed_enrollments", 0),
            "completion_rate": (
                stats.get("completed_enrollments", 0)
                / stats.get("total_enrollments", 1)
                * 100
            )
            if stats.get("total_enrollments", 0) > 0
            else 0,
            "total_study_time_hours": stats.get("total_study_time", 0) / 3600,
            "avg_progress": stats.get("avg_progress", 0),
            "recent_enrollments": recent,
        }

    async def get_course_enrollment_stats(self, course_id: ObjectId) -> dict[str, Any]:
        """Get enrollment statistics for a course."""
        pipeline = [
            {"$match": {"courseId": course_id, "purchase.status": "completed"}},
            {
                "$group": {
                    "_id": None,
                    "total_enrollments": {"$sum": 1},
                    "completed_enrollments": {
                        "$sum": {
                            "$cond": [{"$eq": ["$progress.isCompleted", True]}, 1, 0]
                        }
                    },
                    "avg_progress": {"$avg": "$progress.percentage"},
                    "total_study_time": {"$sum": "$progress.totalStudyTime"},
                }
            },
        ]

        results = await self.aggregate(pipeline)
        stats = results[0] if results else {}

        return {
            "total_enrollments": stats.get("total_enrollments", 0),
            "completed_enrollments": stats.get("completed_enrollments", 0),
            "completion_rate": (
                stats.get("completed_enrollments", 0)
                / stats.get("total_enrollments", 1)
                * 100
            )
            if stats.get("total_enrollments", 0) > 0
            else 0,
            "avg_progress": stats.get("avg_progress", 0),
            "total_study_time_hours": stats.get("total_study_time", 0) / 3600,
        }

    async def get_enrollment_trends(self, days: int = 30) -> list[dict]:
        """Get enrollment trends over time."""
        cutoff = datetime.now() - timedelta(days=days)

        pipeline = [
            {"$match": {"timestamps.enrolled": {"$gte": cutoff}}},
            {
                "$group": {
                    "_id": {
                        "year": {"$year": "$timestamps.enrolled"},
                        "month": {"$month": "$timestamps.enrolled"},
                        "day": {"$dayOfMonth": "$timestamps.enrolled"},
                    },
                    "count": {"$sum": 1},
                }
            },
            {"$sort": {"_id.year": 1, "_id.month": 1, "_id.day": 1}},
        ]

        return await self.aggregate(pipeline)

    # ==================== Progress Analytics ====================

    async def get_users_at_risk(
        self, days_inactive: int = 14, min_progress: float = 30.0, limit: int = 100
    ) -> list[dict]:
        """
        Find users at risk of dropping out.

        Users who haven't accessed the course in X days
        and have made less than Y% progress.
        """
        cutoff = datetime.now() - timedelta(days=days_inactive)

        pipeline = [
            {
                "$match": {
                    "purchase.status": "completed",
                    "progress.isCompleted": False,
                    "progress.percentage": {"$lt": min_progress},
                    "timestamps.lastAccessed": {"$lt": cutoff},
                }
            },
            {
                "$lookup": {
                    "from": "users",
                    "localField": "userId",
                    "foreignField": "_id",
                    "as": "user",
                }
            },
            {
                "$lookup": {
                    "from": "courses",
                    "localField": "courseId",
                    "foreignField": "_id",
                    "as": "course",
                }
            },
            {"$unwind": "$user"},
            {"$unwind": "$course"},
            {
                "$project": {
                    "user_id": "$userId",
                    "user_name": "$user.name.display",
                    "user_email": "$user.email",
                    "course_id": "$courseId",
                    "course_title": "$course.title",
                    "progress": "$progress.percentage",
                    "last_accessed": "$timestamps.lastAccessed",
                    "days_inactive": {
                        "$floor": {
                            "$divide": [
                                {
                                    "$subtract": [
                                        datetime.now(),
                                        "$timestamps.lastAccessed",
                                    ]
                                },
                                86400000,  # milliseconds in a day
                            ]
                        }
                    },
                }
            },
            {"$sort": {"last_accessed": 1}},
            {"$limit": limit},
        ]

        return await self.aggregate(pipeline)

    async def get_completion_times(self, course_id: ObjectId) -> dict[str, Any]:
        """Get statistics about course completion times."""
        pipeline = [
            {
                "$match": {
                    "courseId": course_id,
                    "progress.isCompleted": True,
                    "timestamps.completed": {"$exists": True},
                }
            },
            {
                "$project": {
                    "completion_days": {
                        "$floor": {
                            "$divide": [
                                {
                                    "$subtract": [
                                        "$timestamps.completed",
                                        "$timestamps.enrolled",
                                    ]
                                },
                                86400000,
                            ]
                        }
                    }
                }
            },
            {
                "$group": {
                    "_id": None,
                    "avg_days": {"$avg": "$completion_days"},
                    "min_days": {"$min": "$completion_days"},
                    "max_days": {"$max": "$completion_days"},
                    "count": {"$sum": 1},
                }
            },
        ]

        results = await self.aggregate(pipeline)
        stats = results[0] if results else {}

        return {
            "average_completion_days": stats.get("avg_days", 0),
            "min_completion_days": stats.get("min_days", 0),
            "max_completion_days": stats.get("max_days", 0),
            "total_completions": stats.get("count", 0),
        }

    # ==================== Notes Management ====================

    async def add_note(self, enrollment_id: ObjectId, note: str) -> bool:
        """Add or update note for enrollment."""
        updated, _ = await self.update_one(
            {"_id": enrollment_id}, {"$set": {"notes": note}}
        )
        return updated

    # ==================== Batch Operations ====================

    async def expire_enrollments(self) -> int:
        """Mark expired enrollments as failed."""
        now = datetime.now()
        return await self.update_many(
            {"purchase.status": "completed", "purchase.expiresAt": {"$lte": now}},
            {"$set": {"purchase.status": "expired"}},
        )

    async def bulk_enroll(
        self,
        user_ids: list[ObjectId],
        course_id: ObjectId,
        purchase_data: dict | None = None,
    ) -> tuple[int, list[ObjectId]]:
        """Enroll multiple users in a course."""
        enrollments = []
        for user_id in user_ids:
            # Check if already enrolled
            existing = await self.find_by_user_and_course(user_id, course_id)
            if not existing:
                enrollment = {
                    "userId": user_id,
                    "courseId": course_id,
                    "purchase": {
                        "type": purchase_data.get("type", "one_time")
                        if purchase_data
                        else "one_time",
                        "status": purchase_data.get("status", "completed")
                        if purchase_data
                        else "completed",
                        "expiresAt": purchase_data.get("expiresAt")
                        if purchase_data
                        else None,
                    },
                    "progress": {
                        "percentage": 0.0,
                        "completedResources": [],
                        "lastAccessed": datetime.now(),
                        "totalStudyTime": 0,
                        "isCompleted": False,
                    },
                    "timestamps": {"enrolled": datetime.now()},
                }
                enrollments.append(enrollment)

        if enrollments:
            ids = await self.insert_many(enrollments)
            return len(ids), ids

        return 0, []
