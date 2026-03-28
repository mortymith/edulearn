"""
Course repository with specialized queries for course management.
"""

from datetime import datetime
from typing import Any

from bson import ObjectId

from .base import Repository
from .errors import NotFoundError


class CourseRepository(Repository):
    """
    Repository for courses collection with course-specific operations.
    """

    def __init__(self, db, enable_audit=True):
        super().__init__(db, "courses", enable_audit=enable_audit)

    # ==================== Find Methods ====================

    async def find_by_slug(self, slug: str) -> dict | None:
        """Find course by slug."""
        return await self.find_one({"slug": slug})

    async def find_by_uuid(self, uuid: str) -> dict | None:
        """Find course by UUID."""
        return await self.find_one({"uuid": uuid})

    async def find_by_status(self, status: str, **kwargs) -> list[dict]:
        """Find courses by status."""
        return await self.find_many({"status": status}, **kwargs)

    async def find_published(
        self, sort_by: str = "audit.publishedAt", sort_dir: int = -1, **kwargs
    ) -> list[dict]:
        """Find published courses with sorting."""
        return await self.find_many(
            {"status": "published"}, sort=[(sort_by, sort_dir)], **kwargs
        )

    async def find_by_category(
        self, category_id: ObjectId, status: str | None = "published", **kwargs
    ) -> list[dict]:
        """Find courses by category."""
        filter = {"classification.categories": category_id}
        if status:
            filter["status"] = status
        return await self.find_many(filter, **kwargs)

    async def find_by_education_level(self, level: str, **kwargs) -> list[dict]:
        """Find courses by education level."""
        return await self.find_many({"classification.educationLevel": level}, **kwargs)

    async def find_by_exam_type(self, exam_type: str, **kwargs) -> list[dict]:
        """Find courses by exam type."""
        return await self.find_many({"classification.examType": exam_type}, **kwargs)

    async def find_free_courses(self, **kwargs) -> list[dict]:
        """Find free courses."""
        return await self.find_many(
            {"pricing.isFree": True, "status": "published"}, **kwargs
        )

    async def find_popular_courses(
        self, limit: int = 10, min_enrollments: int = 1
    ) -> list[dict]:
        """Find most popular courses by enrollment count."""
        return await self.find_many(
            {
                "status": "published",
                "stats.totalEnrollments": {"$gte": min_enrollments},
            },
            sort=[("stats.totalEnrollments", -1)],
            limit=limit,
        )

    async def find_top_rated(self, limit: int = 10, min_ratings: int = 5) -> list[dict]:
        """Find top-rated courses."""
        return await self.find_many(
            {"status": "published", "stats.totalRatings": {"$gte": min_ratings}},
            sort=[("stats.averageRating", -1)],
            limit=limit,
        )

    async def search_courses(
        self, query: str, filters: dict[str, Any] | None = None, **kwargs
    ) -> list[dict]:
        """Search courses by title, subtitle, or description."""
        search_filter = {
            "$or": [
                {"title": {"$regex": query, "$options": "i"}},
                {"subtitle": {"$regex": query, "$options": "i"}},
                {"description": {"$regex": query, "$options": "i"}},
            ]
        }

        if filters:
            search_filter = {"$and": [search_filter, filters]}

        return await self.find_many(search_filter, **kwargs)

    # ==================== Update Methods ====================

    async def update_stats(
        self, course_id: ObjectId, stats_update: dict[str, Any]
    ) -> bool:
        """Update course statistics."""
        # Build update document with $inc for counters
        update_doc = {}
        for key, value in stats_update.items():
            if key in ["totalEnrollments", "totalRatings"]:
                update_doc[f"stats.{key}"] = value
            else:
                update_doc[f"stats.{key}"] = value

        updated, _ = await self.update_one({"_id": course_id}, {"$set": update_doc})
        return updated

    async def increment_enrollment_count(self, course_id: ObjectId) -> bool:
        """Increment total enrollments by 1."""
        updated, _ = await self.update_one(
            {"_id": course_id}, {"$inc": {"stats.totalEnrollments": 1}}
        )
        return updated

    async def update_rating(
        self, course_id: ObjectId, new_rating: float
    ) -> dict[str, float]:
        """Update average rating with new rating value."""
        course = await self.find_by_id(course_id)
        if not course:
            raise NotFoundError(f"Course {course_id} not found")

        stats = course.get("stats", {})
        total_ratings = stats.get("totalRatings", 0)
        current_avg = stats.get("averageRating", 0)

        # Calculate new average
        new_total = total_ratings + 1
        new_avg = (current_avg * total_ratings + new_rating) / new_total

        await self.update_one(
            {"_id": course_id},
            {
                "$set": {"stats.averageRating": new_avg},
                "$inc": {"stats.totalRatings": 1},
            },
        )

        return {"new_average": new_avg, "total_ratings": new_total}

    async def publish_course(self, course_id: ObjectId, published_by: ObjectId) -> bool:
        """Publish a course."""
        updated, _ = await self.update_one(
            {"_id": course_id, "status": {"$in": ["draft", "pending_review"]}},
            {
                "$set": {
                    "status": "published",
                    "audit.publishedAt": datetime.now(),
                    "audit.updatedAt": datetime.now(),
                    "audit.publishedBy": published_by,
                }
            },
        )
        return updated

    async def archive_course(self, course_id: ObjectId) -> bool:
        """Archive a course."""
        updated, _ = await self.update_one(
            {"_id": course_id, "status": "published"}, {"$set": {"status": "archived"}}
        )
        return updated

    # ==================== Module Management ====================

    async def add_module(self, course_id: ObjectId, module_data: dict[str, Any]) -> int:
        """Add a module to a course."""
        # Get current modules to determine next number
        course = await self.find_by_id(course_id)
        if not course:
            raise NotFoundError(f"Course {course_id} not found")

        current_modules = course.get("modules", [])
        next_number = len(current_modules) + 1

        module = {
            **module_data,
            "number": next_number,
            "resources": module_data.get("resources", []),
        }

        await self.update_one(
            {"_id": course_id},
            {"$push": {"modules": module}, "$inc": {"stats.totalModules": 1}},
        )

        return next_number

    async def update_module(
        self, course_id: ObjectId, module_number: int, module_data: dict[str, Any]
    ) -> bool:
        """Update a module in a course."""
        # Remove number from update data if present
        module_data.pop("number", None)

        updated, _ = await self.update_one(
            {"_id": course_id, "modules.number": module_number},
            {"$set": {f"modules.$.{k}": v for k, v in module_data.items()}},
        )
        return updated

    async def remove_module(self, course_id: ObjectId, module_number: int) -> bool:
        """Remove a module from a course."""
        course = await self.find_by_id(course_id)
        if not course:
            raise NotFoundError(f"Course {course_id} not found")

        # Remove the module
        await self.update_one(
            {"_id": course_id},
            {
                "$pull": {"modules": {"number": module_number}},
                "$inc": {"stats.totalModules": -1},
            },
        )

        # Renumber remaining modules
        course = await self.find_by_id(course_id)
        if course:
            modules = course.get("modules", [])
            for i, module in enumerate(modules):
                if module["number"] != i + 1:
                    await self.update_module(
                        course_id, module["number"], {"number": i + 1}
                    )

        return True

    async def add_resource_to_module(
        self,
        course_id: ObjectId,
        module_number: int,
        resource_data: dict[str, Any],
        resource_id: ObjectId,
    ) -> bool:
        """Add a resource to a module."""
        resource = {
            **resource_data,
            "resourceId": resource_id,
            "sortOrder": resource_data.get("sortOrder", 0),
        }

        updated, _ = await self.update_one(
            {"_id": course_id, "modules.number": module_number},
            {
                "$push": {"modules.$.resources": resource},
                "$inc": {"stats.totalResources": 1},
            },
        )

        # Update resource type specific counts
        if resource_data.get("type") == "quiz":
            await self.update_one(
                {"_id": course_id}, {"$inc": {"stats.totalQuizzes": 1}}
            )

        return updated

    # ==================== Stats Methods ====================

    async def get_course_stats(self, course_id: ObjectId) -> dict[str, Any]:
        """Get comprehensive course statistics."""
        course = await self.find_by_id(course_id)
        if not course:
            raise NotFoundError(f"Course {course_id} not found")

        stats = course.get("stats", {})

        # Get additional stats from enrollments
        from .enrollments import EnrollmentRepository

        enrollment_repo = EnrollmentRepository(self.db)

        enrollment_stats = await enrollment_repo.get_course_enrollment_stats(course_id)

        return {
            **stats,
            "enrollment_stats": enrollment_stats,
            "module_count": len(course.get("modules", [])),
            "has_modules": len(course.get("modules", [])) > 0,
            "resource_count": stats.get("totalResources", 0),
            "status": course["status"],
            "created_at": course["audit"]["createdAt"],
            "published_at": course["audit"].get("publishedAt"),
        }

    async def get_courses_by_difficulty(self) -> dict[str, int]:
        """Get count of courses by difficulty level."""
        pipeline = [
            {"$match": {"status": "published"}},
            {"$group": {"_id": "$classification.difficulty", "count": {"$sum": 1}}},
        ]

        results = await self.aggregate(pipeline)
        return {r["_id"]: r["count"] for r in results if r["_id"]}

    async def get_courses_by_category(self) -> list[dict]:
        """Get course counts by category."""
        pipeline = [
            {"$match": {"status": "published"}},
            {"$unwind": "$classification.categories"},
            {"$group": {"_id": "$classification.categories", "count": {"$sum": 1}}},
            {"$sort": {"count": -1}},
        ]

        return await self.aggregate(pipeline)

    # ==================== Content Validation ====================

    async def validate_module_structure(self, course_id: ObjectId) -> dict[str, Any]:
        """Validate module structure for consistency."""
        course = await self.find_by_id(course_id)
        if not course:
            raise NotFoundError(f"Course {course_id} not found")

        issues = []
        modules = course.get("modules", [])

        # Check module numbers are sequential
        for i, module in enumerate(modules, 1):
            if module.get("number") != i:
                issues.append(
                    f"Module {module.get('title')} has incorrect number: {module.get('number')} (should be {i})"
                )

        # Check for empty modules
        for module in modules:
            if not module.get("resources"):
                issues.append(f"Module {module.get('number')} has no resources")

        # Check resource sort orders
        for module in modules:
            resources = module.get("resources", [])
            for j, resource in enumerate(resources):
                if resource.get("sortOrder", j) != j:
                    issues.append(
                        f"Resource {resource.get('title')} has incorrect sort order"
                    )

        return {
            "valid": len(issues) == 0,
            "issues": issues,
            "module_count": len(modules),
            "resource_count": course.get("stats", {}).get("totalResources", 0),
        }
