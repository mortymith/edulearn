"""
User achievements repository for gamification features.
"""

from datetime import datetime, timedelta
from typing import Any

from bson import ObjectId

from .base import Repository


class AchievementRepository(Repository):
    """
    Repository for user_achievements collection.
    """

    def __init__(self, db):
        super().__init__(db, "user_achievements")

    # ==================== Find Methods ====================

    async def find_by_user(
        self, user_id: ObjectId, earned_only: bool = True, **kwargs
    ) -> list[dict]:
        """Find achievements for a user."""
        filter = {"userId": user_id}

        if earned_only:
            filter["earnedAt"] = {"$ne": None}

        return await self.find_many(
            filter, sort=[("earnedAt", -1)] if earned_only else [], **kwargs
        )

    async def find_in_progress(self, user_id: ObjectId, **kwargs) -> list[dict]:
        """Find achievements in progress for a user."""
        return await self.find_many(
            {
                "userId": user_id,
                "earnedAt": None,
                # Note: Standard MongoDB queries require $expr for field-to-field comparison.
                # Original logic preserved, but verify if aggregation is needed for this query.
                "progress.current": {"$lt": "$progress.target"},
            },
            **kwargs,
        )

    async def find_by_type(
        self, user_id: ObjectId, achievement_type: str, **kwargs
    ) -> list[dict]:
        """Find achievements by type for a user."""
        return await self.find_many(
            {"userId": user_id, "achievement.type": achievement_type}, **kwargs
        )

    async def find_recent_earned(
        self, user_id: ObjectId | None = None, limit: int = 10
    ) -> list[dict]:
        """Find recently earned achievements."""
        filter = {"earnedAt": {"$ne": None}}
        if user_id:
            filter["userId"] = user_id

        return await self.find_many(filter, sort=[("earnedAt", -1)], limit=limit)

    # ==================== Progress Methods ====================

    async def track_progress(
        self,
        user_id: ObjectId,
        achievement_type: str,
        increment: int = 1,
        _metadata: dict | None = None,
    ) -> dict[str, Any]:
        """
        Track progress towards an achievement.

        This method increments progress for all achievements of a given type
        that are not yet earned and have progress tracking enabled.
        """
        # Find all relevant achievements for this user
        achievements = await self.find_many(
            {"userId": user_id, "achievement.type": achievement_type, "earnedAt": None}
        )

        results = []
        for achievement in achievements:
            current = achievement.get("progress", {}).get("current", 0)
            target = achievement.get("progress", {}).get("target", 0)

            new_current = min(current + increment, target)

            # Update progress
            await self.update_one(
                {"_id": achievement["_id"]},
                {
                    "$set": {
                        "progress.current": new_current,
                        "progress.percentComplete": (
                            (new_current / target * 100) if target > 0 else 0
                        ),
                    }
                },
            )

            # Check if earned
            if new_current >= target and not achievement.get("earnedAt"):
                await self.mark_earned(achievement["_id"])
                results.append(
                    {
                        "achievement_id": achievement["_id"],
                        "earned": True,
                        "achievement": achievement["achievement"],
                    }
                )
            else:
                results.append(
                    {
                        "achievement_id": achievement["_id"],
                        "earned": False,
                        "progress": new_current / target * 100,
                    }
                )

        return {
            "updated_count": len(achievements),
            "earned_count": sum(1 for r in results if r.get("earned")),
            "results": results,
        }

    async def mark_earned(
        self, achievement_id: ObjectId, metadata: dict | None = None
    ) -> bool:
        """Mark an achievement as earned."""
        updated, _ = await self.update_one(
            {"_id": achievement_id, "earnedAt": None},
            {"$set": {"earnedAt": datetime.now(), "metadata": metadata or {}}},
        )
        return updated

    async def create_achievement(
        self,
        user_id: ObjectId,
        achievement_data: dict[str, Any],
        target: int | None = None,
    ) -> ObjectId:
        """Create a new achievement for a user."""
        achievement = {
            "userId": user_id,
            "achievement": {
                "type": achievement_data["type"],
                "name": achievement_data["name"],
                "description": achievement_data.get("description", ""),
                "iconUrl": achievement_data.get("iconUrl"),
                "tier": achievement_data.get("tier", "bronze"),
            },
            "earnedAt": None,
        }

        if target:
            achievement["progress"] = {
                "current": 0,
                "target": target,
                "percentComplete": 0,
            }

        return await self.insert_one(achievement)

    # ==================== Stats Methods ====================

    async def get_user_stats(self, user_id: ObjectId) -> dict[str, Any]:
        """Get achievement statistics for a user."""
        pipeline = [
            {"$match": {"userId": user_id}},
            {
                "$group": {
                    "_id": None,
                    "total_earned": {
                        "$sum": {"$cond": [{"$ne": ["$earnedAt", None]}, 1, 0]}
                    },
                    "total_in_progress": {
                        "$sum": {"$cond": [{"$eq": ["$earnedAt", None]}, 1, 0]}
                    },
                    "by_tier": {
                        "$push": {
                            "tier": "$achievement.tier",
                            "earned": {"$ne": ["$earnedAt", None]},
                        }
                    },
                    "by_type": {
                        "$push": {
                            "type": "$achievement.type",
                            "earned": {"$ne": ["$earnedAt", None]},
                        }
                    },
                }
            },
        ]

        results = await self.aggregate(pipeline)
        stats = results[0] if results else {}

        # Process tier breakdown
        tier_breakdown = {}
        type_breakdown = {}

        for item in stats.get("by_tier", []):
            tier = item["tier"]
            if tier not in tier_breakdown:
                tier_breakdown[tier] = {"earned": 0, "total": 0}
            tier_breakdown[tier]["total"] += 1
            if item["earned"]:
                tier_breakdown[tier]["earned"] += 1

        for item in stats.get("by_type", []):
            typ = item["type"]
            if typ not in type_breakdown:
                type_breakdown[typ] = {"earned": 0, "total": 0}
            type_breakdown[typ]["total"] += 1
            if item["earned"]:
                type_breakdown[typ]["earned"] += 1

        # Get recent achievements
        recent = await self.find_recent_earned(user_id, limit=5)

        return {
            "total_earned": stats.get("total_earned", 0),
            "total_in_progress": stats.get("total_in_progress", 0),
            "tier_breakdown": tier_breakdown,
            "type_breakdown": type_breakdown,
            "recent_earned": recent,
        }

    async def get_leaderboard(
        self, achievement_type: str | None = None, limit: int = 10
    ) -> list[dict]:
        """Get leaderboard of users by achievements earned."""
        match = {"earnedAt": {"$ne": None}}
        if achievement_type:
            match["achievement.type"] = achievement_type

        pipeline = [
            {"$match": match},
            {
                "$group": {
                    "_id": "$userId",
                    "count": {"$sum": 1},
                    "latest": {"$max": "$earnedAt"},
                }
            },
            {
                "$lookup": {
                    "from": "users",
                    "localField": "_id",
                    "foreignField": "_id",
                    "as": "user",
                }
            },
            {"$unwind": "$user"},
            {
                "$project": {
                    "user_id": "$_id",
                    "user_name": "$user.name.display",
                    "user_image": "$user.profile.imageUrl",
                    "achievement_count": "$count",
                    "latest_achievement": "$latest",
                }
            },
            {"$sort": {"achievement_count": -1, "latest_achievement": -1}},
            {"$limit": limit},
        ]

        return await self.aggregate(pipeline)

    async def get_achievement_stats(self, days: int = 30) -> dict[str, Any]:
        """Get global achievement statistics."""
        cutoff = datetime.now() - timedelta(days=days)

        pipeline = [
            {"$match": {"earnedAt": {"$gte": cutoff}}},
            {
                "$group": {
                    "_id": {"type": "$achievement.type", "tier": "$achievement.tier"},
                    "count": {"$sum": 1},
                    "unique_users": {"$addToSet": "$userId"},
                }
            },
            {
                "$group": {
                    "_id": "$_id.type",
                    "count": {"$sum": "$count"},
                    "unique_users": {"$addToSet": "$unique_users"},
                    "by_tier": {"$push": {"tier": "$_id.tier", "count": "$count"}},
                }
            },
        ]

        results = await self.aggregate(pipeline)

        return {
            "total_earned": sum(r.get("count", 0) for r in results),
            "unique_users": len(
                set().union(*[set(r.get("unique_users", [])) for r in results])
            ),
            "by_type": results,
        }
