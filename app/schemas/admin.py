"""
Admin Analytics Pydantic Schemas for EduLearn API

This module contains schemas for administrative functions:
- Analytics dashboard data
- User acquisition and retention metrics
- Revenue and engagement trends
- System performance monitoring

Usage Examples:
    # Analytics dashboard response
    analytics = AnalyticsDashboard(
        period=PeriodRange(
            from_date=datetime(2024, 1, 1),
            to_date=datetime(2024, 3, 1)
        ),
        summary=AnalyticsSummary(
            totalUsers=125000,
            newUsers=5432,
            activeUsers=32450,
            revenue=987654.32
        ),
        trends=AnalyticsTrends(
            users=[TrendDataPoint(date="2024-01-01", count=1000)],
            revenue=[TrendDataPoint(date="2024-01-01", amount=15000)]
        )
    )
"""

from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

# ============================================================================
# Period and Time Range Schemas
# ============================================================================


class PeriodRange(BaseModel):
    """Date range for analytics period."""

    from_date: datetime = Field(
        ..., alias="from", description="Start date of analytics period"
    )
    to_date: datetime = Field(
        ..., alias="to", description="End date of analytics period"
    )

    @model_validator(mode="after")
    def validate_date_range(self) -> "PeriodRange":
        """Validate that end date is after start date.

        Using model_validator(mode='after') guarantees both fields have already
        been coerced to datetime objects before comparison, avoiding a
        TypeError when raw JSON strings are passed via model_validate / JSON.
        """
        if self.to_date < self.from_date:
            raise ValueError("End date must be after start date")
        return self

    model_config = ConfigDict(populate_by_name=True)


# ============================================================================
# Summary Metrics Schemas
# ============================================================================


class AnalyticsSummary(BaseModel):
    """Summary metrics for analytics dashboard."""

    total_users: int = Field(
        ...,
        alias="totalUsers",
        description="Total number of registered users",
        ge=0,
        examples=[125000],
    )
    new_users: int = Field(
        ...,
        alias="newUsers",
        description="New users in the period",
        ge=0,
        examples=[5432],
    )
    active_users: int = Field(
        ...,
        alias="activeUsers",
        description="Active users in the period",
        ge=0,
        examples=[32450],
    )
    total_downloads: int = Field(
        ...,
        alias="totalDownloads",
        description="Total resource downloads",
        ge=0,
        examples=[345678],
    )
    total_purchases: int = Field(
        ...,
        alias="totalPurchases",
        description="Total number of purchases",
        ge=0,
        examples=[12345],
    )
    revenue: float = Field(..., description="Total revenue", ge=0, examples=[987654.32])
    avg_rating: float = Field(
        ...,
        alias="avgRating",
        description="Average rating across all resources",
        ge=0,
        le=5,
        examples=[4.7],
    )
    completion_rate: float = Field(
        ...,
        alias="completionRate",
        description="Overall course completion rate (0-1)",
        ge=0,
        le=1,
        examples=[0.68],
    )

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "totalUsers": 125000,
                "newUsers": 5432,
                "activeUsers": 32450,
                "totalDownloads": 345678,
                "totalPurchases": 12345,
                "revenue": 987654.32,
                "avgRating": 4.7,
                "completionRate": 0.68,
            }
        },
        populate_by_name=True,
    )


# ============================================================================
# Trend Data Schemas
# ============================================================================


class UserTrendDataPoint(BaseModel):
    """User trend data point for time series."""

    entry_date: date = Field(..., alias="date", description="Date of the data point")
    count: int = Field(..., description="User count", ge=0)

    model_config = ConfigDict(
        populate_by_name=True,
        json_schema_extra={"example": {"date": "2024-01-01", "count": 1000}},
    )


class RevenueTrendDataPoint(BaseModel):
    """Revenue trend data point for time series."""

    entry_date: date = Field(..., alias="date", description="Date of the data point")
    amount: float = Field(..., description="Revenue amount", ge=0)

    model_config = ConfigDict(
        populate_by_name=True,
        json_schema_extra={"example": {"date": "2024-01-01", "amount": 15000.00}},
    )


class EngagementTrendDataPoint(BaseModel):
    """Engagement trend data point for time series."""

    entry_date: date = Field(..., alias="date", description="Date of the data point")
    avg_session_minutes: float = Field(
        ...,
        alias="avgSessionMinutes",
        description="Average session duration in minutes",
        ge=0,
        examples=[45.5],
    )
    avg_quizzes_taken: float | None = Field(
        None, alias="avgQuizzesTaken", description="Average quizzes taken per user"
    )
    avg_resources_accessed: float | None = Field(
        None,
        alias="avgResourcesAccessed",
        description="Average resources accessed per user",
    )

    model_config = ConfigDict(populate_by_name=True)


class AnalyticsTrends(BaseModel):
    """Trend data for various metrics."""

    users: list[UserTrendDataPoint] = Field(
        default_factory=list, description="User acquisition trends"
    )
    revenue: list[RevenueTrendDataPoint] = Field(
        default_factory=list, description="Revenue trends"
    )
    engagement: list[EngagementTrendDataPoint] = Field(
        default_factory=list, description="Engagement trends"
    )

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "users": [
                    {"date": "2024-01-01", "count": 1000},
                    {"date": "2024-01-02", "count": 1050},
                ],
                "revenue": [
                    {"date": "2024-01-01", "amount": 15000},
                    {"date": "2024-01-02", "amount": 16500},
                ],
                "engagement": [
                    {"date": "2024-01-01", "avgSessionMinutes": 45.5},
                    {"date": "2024-01-02", "avgSessionMinutes": 47.2},
                ],
            }
        },
        populate_by_name=True,
    )


# ============================================================================
# Top Resources Schemas
# ============================================================================


class TopResource(BaseModel):
    """Top performing resource data."""

    resource_id: str = Field(
        ...,
        alias="resourceId",
        description="Resource identifier",
        pattern=r"^res_[a-zA-Z0-9_]+$",
    )
    title: str = Field(..., description="Resource title")
    downloads: int = Field(..., description="Number of downloads", ge=0)
    rating: float | None = Field(None, description="Average rating (1-5)", ge=0, le=5)
    views: int | None = Field(None, description="Number of views", ge=0)
    completions: int | None = Field(None, description="Number of completions", ge=0)

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "resourceId": "res_grammar_123",
                "title": "English Grammar Mastery",
                "downloads": 15420,
                "rating": 4.7,
                "views": 25000,
                "completions": 12345,
            }
        },
        populate_by_name=True,
    )


# ============================================================================
# User Retention Schemas
# ============================================================================


class UserRetention(BaseModel):
    """User retention metrics."""

    day1: float = Field(
        ..., description="Day 1 retention rate (0-1)", ge=0, le=1, examples=[0.75]
    )
    day7: float = Field(
        ..., description="Day 7 retention rate (0-1)", ge=0, le=1, examples=[0.45]
    )
    day30: float = Field(
        ..., description="Day 30 retention rate (0-1)", ge=0, le=1, examples=[0.28]
    )
    day90: float = Field(
        ..., description="Day 90 retention rate (0-1)", ge=0, le=1, examples=[0.15]
    )

    model_config = ConfigDict(
        json_schema_extra={
            "example": {"day1": 0.75, "day7": 0.45, "day30": 0.28, "day90": 0.15}
        }
    )


# ============================================================================
# AI Usage Schemas
# ============================================================================


class AIUsageMetrics(BaseModel):
    """AI assistant usage metrics."""

    total_queries: int = Field(
        ...,
        alias="totalQueries",
        description="Total number of AI queries",
        ge=0,
        examples=[125000],
    )
    avg_response_time: int = Field(
        ...,
        alias="avgResponseTime",
        description="Average response time in milliseconds",
        ge=0,
        examples=[1250],
    )
    top_topics: list[str] = Field(
        default_factory=list,
        alias="topTopics",
        description="Most queried topics",
        max_length=20,
    )
    unique_users: int | None = Field(
        None, alias="uniqueUsers", description="Number of unique users using AI", ge=0
    )
    avg_queries_per_user: float | None = Field(
        None, alias="avgQueriesPerUser", description="Average queries per user", ge=0
    )

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "totalQueries": 125000,
                "avgResponseTime": 1250,
                "topTopics": ["grammar", "vocabulary", "pronunciation"],
                "uniqueUsers": 8500,
                "avgQueriesPerUser": 14.7,
            }
        },
        populate_by_name=True,
    )


# ============================================================================
# Complete Analytics Dashboard Schemas
# ============================================================================


class AnalyticsDashboard(BaseModel):
    """
    Complete analytics dashboard data.

    Provides comprehensive analytics for administrators including
    summary metrics, trends, top content, retention, and AI usage.
    """

    period: PeriodRange = Field(..., description="Analytics period")
    summary: AnalyticsSummary = Field(..., description="Summary metrics")
    trends: AnalyticsTrends = Field(..., description="Trend data")
    top_resources: list[TopResource] = Field(
        ..., alias="topResources", description="Top performing resources"
    )
    user_retention: UserRetention = Field(
        ..., alias="userRetention", description="User retention metrics"
    )
    ai_usage: AIUsageMetrics | None = Field(
        None, alias="aiUsage", description="AI assistant usage metrics"
    )

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "period": {
                    "from": "2024-01-01T00:00:00Z",
                    "to": "2024-03-01T00:00:00Z",
                },
                "summary": {
                    "totalUsers": 125000,
                    "newUsers": 5432,
                    "activeUsers": 32450,
                    "totalDownloads": 345678,
                    "totalPurchases": 12345,
                    "revenue": 987654.32,
                    "avgRating": 4.7,
                    "completionRate": 0.68,
                },
                "trends": {"users": [], "revenue": [], "engagement": []},
                "topResources": [],
                "userRetention": {
                    "day1": 0.75,
                    "day7": 0.45,
                    "day30": 0.28,
                    "day90": 0.15,
                },
                "aiUsage": {
                    "totalQueries": 125000,
                    "avgResponseTime": 1250,
                    "topTopics": ["grammar", "vocabulary"],
                },
            }
        },
        populate_by_name=True,
    )


# ============================================================================
# Analytics Query Parameters
# ============================================================================


class AnalyticsQueryParams(BaseModel):
    """Query parameters for analytics endpoints."""

    from_date: datetime = Field(
        ..., alias="fromDate", description="Start date for analytics period"
    )
    to_date: datetime = Field(
        ..., alias="toDate", description="End date for analytics period"
    )
    interval: str = Field(
        "daily",
        description="Aggregation interval",
        examples=["hourly", "daily", "weekly", "monthly"],
    )
    metrics: list[str] | None = Field(
        None, description="Specific metrics to include", max_length=10
    )

    @field_validator("interval")
    @classmethod
    def validate_interval(cls, v: str) -> str:
        """Validate interval value."""
        allowed = ["hourly", "daily", "weekly", "monthly"]
        if v not in allowed:
            raise ValueError(f"Interval must be one of: {', '.join(allowed)}")
        return v

    @field_validator("metrics")
    @classmethod
    def validate_metrics(cls, v: list[str] | None) -> list[str] | None:
        """Validate metric names."""
        if v is None:
            return v

        allowed = ["users", "revenue", "engagement", "content", "ai", "performance"]
        for metric in v:
            if metric not in allowed:
                raise ValueError(f"Metric '{metric}' is not valid")

        return v

    @model_validator(mode="after")
    def validate_date_range(self) -> "AnalyticsQueryParams":
        """Validate date range."""
        if self.from_date > self.to_date:
            raise ValueError("fromDate must be before toDate")
        return self

    model_config = ConfigDict(populate_by_name=True)
