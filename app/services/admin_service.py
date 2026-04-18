"""
Admin Analytics Service Layer
Orchestrates complex MongoDB aggregations for the admin dashboard.
Follows Clean Architecture: isolates business logic, delegates data persistence to the DB,
and maps aggregation results strictly to typed Pydantic responses.
"""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime
from typing import Any

from pymongo.asynchronous.database import AsyncDatabase

from app.schemas.admin import (
    AIUsageMetrics,
    AnalyticsDashboard,
    AnalyticsQueryParams,
    AnalyticsSummary,
    AnalyticsTrends,
    PeriodRange,
    TopResource,
    UserRetention,
)

logger = logging.getLogger(__name__)


class AdminService:
    """
    Orchestrates analytics dashboard flows:
    - Executes parallel MongoDB aggregations for summary, trends, resources, retention, and AI usage.
    - Applies date-range and metric filters efficiently.
    - Maps raw aggregation cursors to typed Pydantic responses.
    - Gracefully handles partial failures (non-blocking per-metric).
    """

    def __init__(self, db: AsyncDatabase) -> None:
        self.db = db
        self.logger = logging.getLogger(__name__)

    async def get_analytics(
        self,
        query_params: AnalyticsQueryParams,
        requested_by: str,
        user_roles: list[str],
    ) -> AnalyticsDashboard:
        """
        Main entry point for /admin/analytics.
        Dispatches concurrent aggregations and assembles the final dashboard payload.
        """
        from_date = query_params.from_date
        to_date = query_params.to_date
        date_filter = {"$gte": from_date, "$lte": to_date}

        # Determine which metrics to compute (optimizes DB load)
        metrics = set(
            query_params.metrics
            or ["users", "revenue", "engagement", "content", "ai", "performance"]
        )

        # Dispatch concurrent tasks
        tasks = [
            self._aggregate_summary(date_filter)
            if "users" in metrics or "revenue" in metrics
            else asyncio.sleep(0, result={}),
            self._aggregate_trends(date_filter, query_params.interval)
            if "users" in metrics or "engagement" in metrics
            else asyncio.sleep(
                0, result={"users": [], "revenue": [], "engagement": []}
            ),
            self._aggregate_top_resources(date_filter)
            if "content" in metrics
            else asyncio.sleep(0, result=[]),
            self._calculate_user_retention(from_date, to_date)
            if "users" in metrics
            else asyncio.sleep(0, result={}),
            self._aggregate_ai_usage(date_filter)
            if "ai" in metrics
            else asyncio.sleep(0, result={}),
        ]

        # Execute all aggregations concurrently
        results = await asyncio.gather(*tasks, return_exceptions=True)

        # Extract & sanitize results
        summary_data = results[0] if not isinstance(results[0], Exception) else {}
        trends_data = (
            results[1]
            if not isinstance(results[1], Exception)
            else {"users": [], "revenue": [], "engagement": []}
        )
        top_resources_data = results[2] if not isinstance(results[2], Exception) else []
        retention_data = results[3] if not isinstance(results[3], Exception) else {}
        ai_usage_data = results[4] if not isinstance(results[4], Exception) else {}

        # Map to Pydantic models (defaults handle missing keys gracefully)
        summary = AnalyticsSummary(**summary_data)
        trends = AnalyticsTrends(**trends_data)
        top_resources = [TopResource(**r) for r in top_resources_data]
        retention = UserRetention(**retention_data)
        ai_usage = AIUsageMetrics(**ai_usage_data) if ai_usage_data else None

        return AnalyticsDashboard(
            period=PeriodRange(from_date=from_date, to_date=to_date),
            summary=summary,
            trends=trends,
            top_resources=top_resources,
            user_retention=retention,
            ai_usage=ai_usage,
        )

    # =====================================================================
    # Aggregation Pipelines
    # =====================================================================

    async def _aggregate_summary(self, date_filter: dict[str, Any]) -> dict[str, Any]:
        """Compute high-level summary metrics in a single batch."""
        try:
            total_users = await self.db.users.count_documents({})
            new_users = await self.db.users.count_documents(
                {"timestamps.created": date_filter}
            )

            # Active users: distinct userId with recent activity in enrollments or progress_buckets
            active_users_cursor = self.db.enrollments.distinct(
                "userId", {"timestamps.lastAccessed": date_filter}
            )
            active_users = len(await active_users_cursor)

            # Revenue & purchases
            completed_purchases = await self.db.enrollments.count_documents(
                {
                    "purchase.status": "completed",
                    "timestamps.enrolled": date_filter,
                }
            )

            revenue_cursor = self.db.enrollments.aggregate(
                [
                    {
                        "$match": {
                            "purchase.status": "completed",
                            "timestamps.enrolled": date_filter,
                        }
                    },
                    {"$group": {"_id": None, "total": {"$sum": "$purchase.amount"}}},
                ]
            )
            revenue_doc = await revenue_cursor.to_list(length=1)
            total_revenue = revenue_doc[0]["total"] if revenue_doc else 0.0

            # Ratings & completion rate (sampled from published courses)
            course_stats_cursor = self.db.courses.aggregate(
                [
                    {"$match": {"status": "published"}},
                    {
                        "$group": {
                            "_id": None,
                            "avgRating": {"$avg": "$stats.averageRating"},
                            "completionRate": {"$avg": "$stats.completionRate"},
                        }
                    },
                ]
            )
            course_stats_doc = await course_stats_cursor.to_list(length=1)
            avg_rating = course_stats_doc[0]["avgRating"] if course_stats_doc else 0.0
            completion_rate = (
                course_stats_doc[0]["completionRate"] if course_stats_doc else 0.0
            )

            return {
                "total_users": total_users,
                "new_users": new_users,
                "active_users": active_users,
                "total_downloads": 0,  # Extend with offline_content count if needed
                "total_purchases": completed_purchases,
                "revenue": round(total_revenue, 2),
                "avg_rating": round(avg_rating, 2),
                "completion_rate": round(completion_rate, 4),
            }
        except Exception as e:
            self.logger.error("Failed to compute summary metrics: %s", e)
            return {
                "total_users": 0,
                "new_users": 0,
                "active_users": 0,
                "total_downloads": 0,
                "total_purchases": 0,
                "revenue": 0.0,
                "avg_rating": 0.0,
                "completion_rate": 0.0,
            }

    async def _aggregate_trends(
        self, date_filter: dict[str, Any], interval: str
    ) -> dict[str, Any]:
        """Compute time-series trends for users, revenue, and engagement."""
        try:
            # Map interval to MongoDB $dateToString format
            date_formats = {
                "hourly": "%Y-%m-%d %H:00",
                "daily": "%Y-%m-%d",
                "weekly": "%Y-%U",
                "monthly": "%Y-%m",
            }
            date_fmt = date_formats.get(interval, "%Y-%m-%d")

            # User trend pipeline
            user_trend_pipe = [
                {"$match": {"timestamps.created": date_filter}},
                {
                    "$group": {
                        "_id": {
                            "$dateToString": {
                                "format": date_fmt,
                                "date": "$timestamps.created",
                            }
                        },
                        "count": {"$sum": 1},
                    }
                },
                {"$sort": {"_id": 1}},
                {"$project": {"_id": 0, "date": "$_id", "count": 1}},
            ]
            user_trend_cursor = self.db.users.aggregate(user_trend_pipe)
            users = await user_trend_cursor.to_list(length=None)

            # Revenue trend pipeline
            revenue_trend_pipe = [
                {
                    "$match": {
                        "purchase.status": "completed",
                        "timestamps.enrolled": date_filter,
                    }
                },
                {
                    "$group": {
                        "_id": {
                            "$dateToString": {
                                "format": date_fmt,
                                "date": "$timestamps.enrolled",
                            }
                        },
                        "amount": {"$sum": "$purchase.amount"},
                    }
                },
                {"$sort": {"_id": 1}},
                {"$project": {"_id": 0, "date": "$_id", "amount": 1}},
            ]
            revenue_trend_cursor = self.db.enrollments.aggregate(revenue_trend_pipe)
            revenue = await revenue_trend_cursor.to_list(length=None)

            # Engagement trend pipeline (avg study time from progress_buckets)
            engagement_trend_pipe = [
                {"$match": {"timestamp": date_filter}},
                {
                    "$group": {
                        "_id": {
                            "$dateToString": {"format": date_fmt, "date": "$timestamp"}
                        },
                        "avgSessionMinutes": {"$avg": "$data.studyTimeMinutes"},
                    }
                },
                {"$sort": {"_id": 1}},
                {"$project": {"_id": 0, "date": "$_id", "avgSessionMinutes": 1}},
            ]
            engagement_trend_cursor = self.db.progress_buckets.aggregate(
                engagement_trend_pipe
            )
            engagement = await engagement_trend_cursor.to_list(length=None)

            return {
                "users": users,
                "revenue": revenue,
                "engagement": engagement,
            }
        except Exception as e:
            self.logger.error("Failed to compute trend metrics: %s", e)
            return {"users": [], "revenue": [], "engagement": []}

    async def _aggregate_top_resources(
        self, date_filter: dict[str, Any]
    ) -> list[dict[str, Any]]:
        """Retrieve top performing resources by engagement/downloads."""
        try:
            pipeline = [
                {"$match": {"status": "published"}},
                {"$sort": {"stats.totalViews": -1, "stats.totalDownloads": -1}},
                {"$limit": 10},
                {
                    "$project": {
                        "_id": 0,
                        "resourceId": {"$concat": ["res_", {"$toString": "$_id"}]},
                        "title": "$baseMetadata.title",
                        "downloads": {"$ifNull": ["$stats.totalDownloads", 0]},
                        "views": {"$ifNull": ["$stats.totalViews", 0]},
                        "rating": {"$ifNull": ["$stats.averageRating", None]},
                        "completions": {"$ifNull": ["$stats.completions", 0]},
                    }
                },
            ]
            cursor = self.db.resources.aggregate(pipeline)
            return await cursor.to_list(length=None)
        except Exception as e:
            self.logger.error("Failed to compute top resources: %s", e)
            return []

    async def _calculate_user_retention(
        self, from_date: datetime, to_date: datetime
    ) -> dict[str, Any]:
        """Calculate simplified cohort retention rates (Day 1, 7, 30, 90)."""
        try:
            # Get users created in the period
            new_users_cursor = self.db.users.find(
                {"timestamps.created": {"$gte": from_date, "$lte": to_date}},
                {"_id": 1, "timestamps.created": 1, "loginStats.lastLogin": 1},
            )
            users = await new_users_cursor.to_list(length=None)
            if not users:
                return {"day1": 0.0, "day7": 0.0, "day30": 0.0, "day90": 0.0}

            total = len(users)
            day1, day7, day30, day90 = 0, 0, 0, 0

            for u in users:
                created = u["timestamps"]["created"]
                last_login = u.get("loginStats", {}).get("lastLogin")
                if not last_login:
                    continue

                delta_days = (last_login - created).total_seconds() / 86400
                if delta_days >= 1:
                    day1 += 1
                if delta_days >= 7:
                    day7 += 1
                if delta_days >= 30:
                    day30 += 1
                if delta_days >= 90:
                    day90 += 1

            return {
                "day1": round(day1 / total, 2),
                "day7": round(day7 / total, 2),
                "day30": round(day30 / total, 2),
                "day90": round(day90 / total, 2),
            }
        except Exception as e:
            self.logger.error("Failed to calculate user retention: %s", e)
            return {"day1": 0.0, "day7": 0.0, "day30": 0.0, "day90": 0.0}

    async def _aggregate_ai_usage(self, date_filter: dict[str, Any]) -> dict[str, Any]:
        """Compute AI assistant usage metrics from time-series collection."""
        try:
            pipeline = [
                {"$match": {"timestamp": date_filter}},
                {
                    "$group": {
                        "_id": None,
                        "totalQueries": {"$sum": 1},
                        "avgResponseTime": {"$avg": "$responseTimeMs"},
                        "uniqueUsers": {"$addToSet": "$metadata.userId"},
                    }
                },
                {
                    "$project": {
                        "_id": 0,
                        "totalQueries": 1,
                        "avgResponseTime": {"$round": ["$avgResponseTime", 0]},
                        "uniqueUsers": {"$size": "$uniqueUsers"},
                    }
                },
            ]
            cursor = self.db.ai_interactions_ts.aggregate(pipeline)
            result = await cursor.to_list(length=1)
            if not result:
                return {
                    "total_queries": 0,
                    "avg_response_time": 0,
                    "top_topics": [],
                    "unique_users": 0,
                    "avg_queries_per_user": 0.0,
                }

            doc = result[0]
            avg_qpu = (
                doc["totalQueries"] / doc["uniqueUsers"]
                if doc["uniqueUsers"] > 0
                else 0.0
            )

            return {
                "total_queries": doc["totalQueries"],
                "avg_response_time": doc["avgResponseTime"],
                "top_topics": [],  # Extend with $group on $metadata.context.courseId if needed
                "unique_users": doc["uniqueUsers"],
                "avg_queries_per_user": round(avg_qpu, 2),
            }
        except Exception as e:
            self.logger.error("Failed to compute AI usage metrics: %s", e)
            return {
                "total_queries": 0,
                "avg_response_time": 0,
                "top_topics": [],
                "unique_users": 0,
                "avg_queries_per_user": 0.0,
            }
