"""
Recommendations repository for personalized course recommendations.
"""

from datetime import datetime, timedelta
from typing import Any

from bson import ObjectId

from .base import Repository


class RecommendationRepository(Repository):
    """
    Repository for recommendations collection.

    Stores personalized course recommendations for users.
    """

    def __init__(self, db):
        super().__init__(db, "recommendations")

    # ==================== Create/Update Methods ====================

    async def save_recommendations(
        self,
        user_id: ObjectId,
        recommendations: list[dict[str, Any]],
        ttl_days: int = 7,
    ) -> ObjectId:
        """
        Save or update recommendations for a user.

        Args:
            user_id: User ID
            recommendations: List of recommendation objects
            ttl_days: Time-to-live in days

        Returns:
            Document ID
        """
        now = datetime.now()

        # Prepare recommendations with scores
        prepared_recs = []
        for rec in recommendations:
            prepared_recs.append(
                {
                    "courseId": rec["courseId"],
                    "type": rec.get("type", "collaborative"),
                    "score": rec["score"],
                    "reason": rec.get("reason"),
                    "explanation": rec.get("explanation"),
                    "expiresAt": now + timedelta(days=ttl_days),
                }
            )

        # Sort by score descending
        prepared_recs.sort(key=lambda x: x["score"], reverse=True)

        # Upsert recommendations
        result = await self.update_one(
            {"userId": user_id},
            {
                "$set": {
                    "recommendations": prepared_recs,
                    "generatedAt": now,
                    "expiresAt": now + timedelta(days=ttl_days),
                }
            },
            upsert=True,
        )

        # Return the document ID
        if result[1]:  # upserted_id
            return result[1]
        doc = await self.find_one({"userId": user_id})
        return doc["_id"]

    async def get_for_user(
        self,
        user_id: ObjectId,
        limit: int | None = None,
        min_score: float | None = None,
    ) -> dict | None:
        """
        Get current recommendations for a user.

        Args:
            user_id: User ID
            limit: Maximum number of recommendations to return
            min_score: Minimum score threshold

        Returns:
            Recommendations document with filtered recommendations
        """
        doc = await self.find_one(
            {"userId": user_id, "expiresAt": {"$gt": datetime.now()}}
        )

        if not doc:
            return None

        # Filter recommendations
        recommendations = doc.get("recommendations", [])

        if min_score:
            recommendations = [
                r for r in recommendations if r.get("score", 0) >= min_score
            ]

        if limit:
            recommendations = recommendations[:limit]

        doc["recommendations"] = recommendations
        return doc

    async def get_recommendation_scores(
        self, user_id: ObjectId, course_ids: list[ObjectId]
    ) -> dict[str, float]:
        """Get recommendation scores for specific courses."""
        doc = await self.get_for_user(user_id)
        if not doc:
            return {}

        scores = {}
        for rec in doc.get("recommendations", []):
            course_id = rec["courseId"]
            if course_id in course_ids:
                scores[str(course_id)] = rec.get("score", 0)

        return scores

    async def get_top_recommendations(
        self, user_id: ObjectId, limit: int = 10, exclude_enrolled: bool = True
    ) -> list[dict]:
        """
        Get top recommendations for a user.

        Args:
            user_id: User ID
            limit: Maximum number of recommendations
            exclude_enrolled: Exclude courses user is already enrolled in

        Returns:
            List of recommendation objects with course details
        """
        doc = await self.get_for_user(user_id)
        if not doc:
            return []

        recommendations = doc.get("recommendations", [])[:limit]

        if not recommendations:
            return []

        # Get course details
        from .courses import CourseRepository

        course_repo = CourseRepository(self.db)

        course_ids = [r["courseId"] for r in recommendations]
        courses = await course_repo.find_many(
            {"_id": {"$in": course_ids}},
            projection={
                "title": 1,
                "subtitle": 1,
                "slug": 1,
                "media.coverImage": 1,
                "classification": 1,
                "pricing": 1,
                "stats.averageRating": 1,
            },
        )

        # Map courses by ID
        course_map = {str(c["_id"]): c for c in courses}

        # If exclude_enrolled, filter out enrolled courses
        if exclude_enrolled:
            from .enrollments import EnrollmentRepository

            enrollment_repo = EnrollmentRepository(self.db)
            enrollments = await enrollment_repo.find_by_user(
                user_id, projection={"courseId": 1}
            )
            enrolled_ids = {str(e["courseId"]) for e in enrollments}

            recommendations = [
                r for r in recommendations if str(r["courseId"]) not in enrolled_ids
            ]

        # Combine with course details
        result = []
        for rec in recommendations[:limit]:
            course = course_map.get(str(rec["courseId"]))
            if course:
                result.append({**rec, "course": course})

        return result

    async def record_click(self, user_id: ObjectId, course_id: ObjectId) -> bool:
        """Record that a user clicked on a recommended course."""
        updated, _ = await self.update_one(
            {"userId": user_id, "recommendations.courseId": course_id},
            {
                "$inc": {"recommendations.$.clicks": 1},
                "$set": {"recommendations.$.lastClicked": datetime.now()},
            },
        )
        return updated

    async def get_recommendation_effectiveness(self, days: int = 30) -> dict[str, Any]:
        """Get metrics on recommendation effectiveness."""
        cutoff = datetime.now() - timedelta(days=days)

        pipeline = [
            {"$match": {"generatedAt": {"$gte": cutoff}}},
            {"$unwind": "$recommendations"},
            {
                "$group": {
                    "_id": "$recommendations.type",
                    "total_recommended": {"$sum": 1},
                    "total_clicks": {"$sum": "$recommendations.clicks"},
                    "avg_score": {"$avg": "$recommendations.score"},
                    "users": {"$addToSet": "$userId"},
                }
            },
            {
                "$project": {
                    "type": "$_id",
                    "total_recommended": 1,
                    "total_clicks": 1,
                    "click_through_rate": {
                        "$cond": [
                            {"$gt": ["$total_recommended", 0]},
                            {
                                "$multiply": [
                                    {
                                        "$divide": [
                                            "$total_clicks",
                                            "$total_recommended",
                                        ]
                                    },
                                    100,
                                ]
                            },
                            0,
                        ]
                    },
                    "avg_score": 1,
                    "unique_users": {"$size": "$users"},
                }
            },
            {"$sort": {"total_recommended": -1}},
        ]

        by_type = await self.aggregate(pipeline)

        # Overall stats
        total_recommended = sum(t.get("total_recommended", 0) for t in by_type)
        total_clicks = sum(t.get("total_clicks", 0) for t in by_type)

        return {
            "total_recommendations": total_recommended,
            "total_clicks": total_clicks,
            "overall_ctr": (
                (total_clicks / total_recommended * 100) if total_recommended > 0 else 0
            ),
            "unique_users_reached": sum(t.get("unique_users", 0) for t in by_type),
            "by_type": by_type,
        }

    async def cleanup_expired(self) -> int:
        """Remove expired recommendation documents."""
        return await self.delete_many({"expiresAt": {"$lt": datetime.now()}})
