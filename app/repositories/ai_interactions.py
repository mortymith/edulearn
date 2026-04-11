"""
AI Interactions repository for tracking AI assistant conversations.
"""

from datetime import datetime, timedelta
from typing import Any

from bson import ObjectId

from .base import Repository


class AIInteractionRepository(Repository):
    """
    Repository for ai_interactions_ts time-series collection.
    Tracks all AI assistant interactions for analytics and improvement.
    """

    def __init__(self, db):
        super().__init__(db, "ai_interactions_ts", enable_audit=False)

    # ==================== Insert Methods ====================

    async def add_feedback(
        self, interaction_id: ObjectId, rating: int, feedback_text: str | None = None
    ) -> bool:
        """
        Add user feedback to an interaction.

        Since time-series collections don't support update_one, we insert
        a feedback document into a separate collection.
        """
        # Insert into a separate feedback collection
        feedback_collection = self.db["ai_feedback"]

        feedback_doc = {
            "interactionId": interaction_id,
            "rating": rating,
            "text": feedback_text,
            "timestamp": datetime.now(),
            "createdAt": datetime.now(),
        }

        try:
            result = await feedback_collection.insert_one(feedback_doc)
            return result.inserted_id is not None
        except Exception as e:
            self.logger.error(f"Failed to add feedback: {e}")
            return False

    async def track_interaction(
        self,
        user_id: ObjectId,
        session_id: str,
        query: str,
        response: str,
        model_used: str,
        tokens_used: int,
        response_time_ms: int,
        metadata: dict | None = None,
    ) -> ObjectId:
        """
        Track an AI interaction.

        Args:
            user_id: User ID
            session_id: Conversation session ID
            query: User query
            response: AI response
            model_used: AI model used (GPT-4, Claude, etc.)
            tokens_used: Number of tokens used
            response_time_ms: Response time in milliseconds
            metadata: Additional metadata

        Returns:
            Inserted document ID
        """
        document = {
            "timestamp": datetime.now(),
            "metadata": {
                "userId": user_id,
                "sessionId": session_id,
                "model": model_used,
            },
            "query": query,
            "response": response,
            "tokens": tokens_used,
            "responseTimeMs": response_time_ms,
            "data": metadata or {},
        }

        return await self.insert_one(document)

    async def track_feedback(
        self, interaction_id: ObjectId, rating: int, feedback_text: str | None = None
    ) -> bool:
        """Add user feedback to an interaction."""
        updated, _ = await self.update_one(
            {"_id": interaction_id},
            {
                "$set": {
                    "feedback": {
                        "rating": rating,
                        "text": feedback_text,
                        "timestamp": datetime.now(),
                    }
                }
            },
        )
        return updated

    # ==================== Query Methods ====================

    async def get_user_interactions(
        self,
        user_id: ObjectId,
        start_time: datetime | None = None,
        end_time: datetime | None = None,
        limit: int = 100,
    ) -> list[dict]:
        """Get interactions for a specific user."""
        filter = {"metadata.userId": user_id}

        if start_time or end_time:
            filter["timestamp"] = {}
            if start_time:
                filter["timestamp"]["$gte"] = start_time
            if end_time:
                filter["timestamp"]["$lte"] = end_time

        return await self.find_many(filter, sort=[("timestamp", -1)], limit=limit)

    async def get_session_history(self, session_id: str, limit: int = 50) -> list[dict]:
        """Get full conversation history for a session."""
        return await self.find_many(
            {"metadata.sessionId": session_id}, sort=[("timestamp", 1)], limit=limit
        )

    async def get_model_usage_stats(self, days: int = 30) -> list[dict]:
        """Get usage statistics by model."""
        cutoff = datetime.now() - timedelta(days=days)

        pipeline = [
            {"$match": {"timestamp": {"$gte": cutoff}}},
            {
                "$group": {
                    "_id": "$metadata.model",
                    "total_interactions": {"$sum": 1},
                    "total_tokens": {"$sum": "$tokens"},
                    "avg_response_time": {"$avg": "$responseTimeMs"},
                    "unique_users": {"$addToSet": "$metadata.userId"},
                }
            },
            {
                "$project": {
                    "model": "$_id",
                    "total_interactions": 1,
                    "total_tokens": 1,
                    "avg_response_time": 1,
                    "unique_users": {"$size": "$unique_users"},
                }
            },
            {"$sort": {"total_interactions": -1}},
        ]

        return await self.aggregate(pipeline)

    async def get_usage_trends(
        self, days: int = 30, bucket_size: str = "day"
    ) -> list[dict]:
        """Get usage trends over time."""
        cutoff = datetime.now() - timedelta(days=days)

        date_format = {
            "hour": "%Y-%m-%d %H:00",
            "day": "%Y-%m-%d",
            "week": "%Y-%U",
        }.get(bucket_size, "%Y-%m-%d")

        pipeline = [
            {"$match": {"timestamp": {"$gte": cutoff}}},
            {
                "$group": {
                    "_id": {
                        "$dateToString": {"format": date_format, "date": "$timestamp"}
                    },
                    "count": {"$sum": 1},
                    "total_tokens": {"$sum": "$tokens"},
                    "unique_users": {"$addToSet": "$metadata.userId"},
                    "avg_response_time": {"$avg": "$responseTimeMs"},
                }
            },
            {
                "$project": {
                    "bucket": "$_id",
                    "count": 1,
                    "total_tokens": 1,
                    "unique_users": {"$size": "$unique_users"},
                    "avg_response_time": 1,
                }
            },
            {"$sort": {"bucket": 1}},
        ]

        return await self.aggregate(pipeline)

    async def get_top_queries(self, days: int = 30, limit: int = 20) -> list[dict]:
        """Get most frequent query patterns."""
        cutoff = datetime.now() - timedelta(days=days)

        pipeline = [
            {"$match": {"timestamp": {"$gte": cutoff}}},
            {
                "$group": {
                    "_id": "$query",
                    "count": {"$sum": 1},
                    "avg_tokens": {"$avg": "$tokens"},
                    "avg_response_time": {"$avg": "$responseTimeMs"},
                }
            },
            {"$sort": {"count": -1}},
            {"$limit": limit},
        ]

        return await self.aggregate(pipeline)

    async def get_feedback_analytics(self, days: int = 30) -> dict[str, Any]:
        """Get analytics on user feedback."""
        cutoff = datetime.now() - timedelta(days=days)

        pipeline = [
            {"$match": {"timestamp": {"$gte": cutoff}, "feedback": {"$exists": True}}},
            {
                "$group": {
                    "_id": None,
                    "total_feedback": {"$sum": 1},
                    "avg_rating": {"$avg": "$feedback.rating"},
                    "rating_distribution": {"$push": "$feedback.rating"},
                }
            },
        ]

        results = await self.aggregate(pipeline)
        if not results:
            return {"total_feedback": 0, "avg_rating": 0, "rating_breakdown": {}}

        r = results[0]
        ratings = r.get("rating_distribution", [])

        # Calculate rating breakdown
        rating_breakdown = {}
        for rating in ratings:
            rating_breakdown[str(rating)] = rating_breakdown.get(str(rating), 0) + 1

        return {
            "total_feedback": r.get("total_feedback", 0),
            "avg_rating": r.get("avg_rating", 0),
            "rating_breakdown": rating_breakdown,
        }

    async def get_interaction_with_feedback(
        self, interaction_id: ObjectId
    ) -> dict | None:
        """
        Get interaction with its feedback from the separate collection.

        Args:
            interaction_id: The ID of the interaction to retrieve

        Returns:
            Interaction document with feedback field added, or None if not found
        """
        # Get the interaction
        interaction = await self.find_by_id(interaction_id)
        if not interaction:
            return None

        # Get feedback if exists
        feedback_collection = self.db["ai_feedback"]
        feedback = await feedback_collection.find_one({"interactionId": interaction_id})

        if feedback:
            interaction["feedback"] = {
                "rating": feedback.get("rating"),
                "text": feedback.get("text"),
                "timestamp": feedback.get("timestamp"),
            }

        return interaction

    # ==================== Cost Analysis ====================

    async def estimate_token_costs(
        self,
        days: int = 30,
        cost_per_token: float = 0.000002,  # Approximate GPT-4 cost
    ) -> dict[str, Any]:
        """Estimate token usage costs."""
        cutoff = datetime.now() - timedelta(days=days)

        pipeline = [
            {"$match": {"timestamp": {"$gte": cutoff}}},
            {
                "$group": {
                    "_id": "$metadata.model",
                    "total_tokens": {"$sum": "$tokens"},
                    "interactions": {"$sum": 1},
                }
            },
            {
                "$project": {
                    "model": "$_id",
                    "total_tokens": 1,
                    "interactions": 1,
                    "estimated_cost": {"$multiply": ["$total_tokens", cost_per_token]},
                }
            },
        ]

        usage_by_model = await self.aggregate(pipeline)

        total_tokens = sum(m.get("total_tokens", 0) for m in usage_by_model)
        total_cost = sum(m.get("estimated_cost", 0) for m in usage_by_model)

        return {
            "total_tokens": total_tokens,
            "total_cost": total_cost,
            "by_model": usage_by_model,
            "avg_tokens_per_interaction": (
                total_tokens / sum(m.get("interactions", 0) for m in usage_by_model)
                if usage_by_model
                else 0
            ),
        }

    # ==================== Cleanup Methods ====================

    async def cleanup_old_interactions(self, days_to_keep: int = 180) -> int:
        """Delete interactions older than specified days."""
        cutoff = datetime.now() - timedelta(days=days_to_keep)
        return await self.delete_many({"timestamp": {"$lt": cutoff}})
