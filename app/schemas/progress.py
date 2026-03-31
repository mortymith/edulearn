"""
User Progress Pydantic Schemas for EduLearn API
This module contains schemas for tracking user learning progress:
Overall progress summaries
Course-specific progress
Time-series activity data
Recent activity tracking
Usage Examples:
# User progress summary response
progress = UserProgressSummary(
overall=OverallProgress(
coursesEnrolled=5,
coursesCompleted=2,
completionRate=0.4,
totalStudyTime=3240,
averageQuizScore=78.5,
streak=7,
totalPoints=1250,
level=5
),
byCourse=[
CourseProgress(
courseId="crs_english_101",
courseTitle="English Grammar Mastery",
completionPercentage=65,
timeSpent=840
)
],
recentActivity=[
ActivityItem(
date=datetime.now(),
activityType="quiz",
resourceTitle="Grammar Quiz: Present Perfect",
score=85,
timeSpent=15
)
]
)
# Time-series progress data
time_series = ProgressDataPoint(
    period="2024-W10",
    studyTime=240,
    quizzesCompleted=3,
    averageScore=82,
    resourcesAccessed=12
)
"""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


# ============================================================================
# Overall Progress Schemas
# ============================================================================
class OverallProgress(BaseModel):
    """Overall user progress metrics across all courses."""

    courses_enrolled: int = Field(
        ...,
        alias="coursesEnrolled",
        description="Total number of courses enrolled",
        ge=0,
        examples=[5, 12],
    )
    courses_completed: int = Field(
        ...,
        alias="coursesCompleted",
        description="Number of courses completed",
        ge=0,
        examples=[2, 8],
    )
    completion_rate: float = Field(
        ...,
        alias="completionRate",
        description="Overall completion rate (0 to 1)",
        ge=0,
        le=1,
        examples=[0.4, 0.75],
    )
    total_study_time: int = Field(
        ...,
        alias="totalStudyTime",
        description="Total study time in minutes",
        ge=0,
        examples=[3240, 15000],
    )
    average_quiz_score: float | None = Field(
        None,
        alias="averageQuizScore",
        description="Average quiz score percentage",
        ge=0,
        le=100,
        examples=[78.5, 85.0],
    )
    streak: int = Field(
        ...,
        description="Current streak of consecutive days with study activity",
        ge=0,
        examples=[7, 14],
    )
    total_points: int = Field(
        ...,
        alias="totalPoints",
        description="Total gamification points earned",
        ge=0,
        examples=[1250, 5000],
    )
    level: int = Field(
        ..., description="User level based on points", ge=1, examples=[5, 12]
    )

    @model_validator(mode="after")
    def validate_completion_rate(self) -> "OverallProgress":
        if self.courses_enrolled > 0:
            expected_rate = self.courses_completed / self.courses_enrolled
            # Use round() or math.isclose to prevent floating point assertion failures in tests
            if abs(self.completion_rate - expected_rate) > 0.001:
                self.completion_rate = round(expected_rate, 2)
        else:
            self.completion_rate = 0.0
        return self

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "coursesEnrolled": 5,
                "coursesCompleted": 2,
                "completionRate": 0.4,
                "totalStudyTime": 3240,
                "averageQuizScore": 78.5,
                "streak": 7,
                "totalPoints": 1250,
                "level": 5,
            }
        },
        populate_by_name=True,
    )


# ============================================================================
# Course-Specific Progress Schemas
# ============================================================================
class CourseProgress(BaseModel):
    """Progress metrics for a specific course."""

    course_id: str = Field(
        ...,
        alias="courseId",
        description="Course identifier",
        pattern=r"^crs_[a-zA-Z0-9_]+$",
        examples=["crs_english_101"],
    )
    course_title: str = Field(
        ...,
        alias="courseTitle",
        description="Course title",
        max_length=300,
        examples=["English Grammar Mastery"],
    )
    enrollment_date: datetime = Field(
        ..., alias="enrollmentDate", description="Date when user enrolled in the course"
    )
    completion_percentage: int = Field(
        ...,
        alias="completionPercentage",
        description="Course completion percentage (0-100)",
        ge=0,
        le=100,
        examples=[65, 100],
    )
    time_spent: int = Field(
        ...,
        alias="timeSpent",
        description="Time spent on this course in minutes",
        ge=0,
        examples=[840, 1200],
    )
    quiz_scores: list[int] | None = Field(
        None,
        alias="quizScores",
        description="List of quiz scores for this course",
        max_length=100,
    )
    last_accessed: datetime | None = Field(
        None, alias="lastAccessed", description="Last time user accessed this course"
    )
    is_completed: bool = Field(
        False, alias="isCompleted", description="Whether the course has been completed"
    )

    @field_validator("quiz_scores")
    @classmethod
    def validate_quiz_scores(cls, v: list[int] | None) -> list[int] | None:
        """Validate quiz scores range."""
        if v is None:
            return v

        for score in v:
            if score < 0 or score > 100:
                raise ValueError("Quiz scores must be between 0 and 100")

        return v

    @model_validator(mode="after")
    def validate_completion_with_completed_flag(self) -> "CourseProgress":
        if self.is_completed and self.completion_percentage < 100:
            self.completion_percentage = 100
        return self

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "courseId": "crs_english_101",
                "courseTitle": "English Grammar Mastery",
                "enrollmentDate": "2024-01-15T10:30:00Z",
                "completionPercentage": 65,
                "timeSpent": 840,
                "quizScores": [85, 92, 78],
                "lastAccessed": "2024-03-19T14:25:00Z",
                "isCompleted": False,
            }
        },
        populate_by_name=True,
    )


# ============================================================================
# Activity Tracking Schemas
# ============================================================================
class ActivityItem(BaseModel):
    """Individual activity item for recent activity tracking."""

    date: datetime = Field(..., description="Timestamp of the activity")
    activity_type: str = Field(
        ...,
        alias="activityType",
        description="Type of activity",
        examples=["quiz", "video", "pdf", "exercise", "interactive", "audio"],
    )
    resource_id: str | None = Field(
        None,
        alias="resourceId",
        description="Resource identifier",
        pattern=r"^res_[a-zA-Z0-9_]+$",
        examples=["res_grammar_123"],
    )
    resource_title: str = Field(
        ...,
        alias="resourceTitle",
        description="Title of the resource",
        max_length=300,
        examples=["Grammar Quiz: Present Perfect"],
    )
    score: int | None = Field(
        None, description="Score achieved (for quizzes)", ge=0, le=100, examples=[85]
    )
    time_spent: int = Field(
        ...,
        alias="timeSpent",
        description="Time spent on this activity in minutes",
        ge=0,
        examples=[15],
    )

    @field_validator("activity_type")
    @classmethod
    def validate_activity_type(cls, v: str) -> str:
        """Validate activity type."""
        allowed = ["quiz", "video", "pdf", "exercise", "interactive", "audio"]
        if v not in allowed:
            raise ValueError(f"Activity type must be one of: {', '.join(allowed)}")
        return v

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "date": "2024-03-19T10:30:00Z",
                "activityType": "quiz",
                "resourceId": "res_grammar_123",
                "resourceTitle": "Grammar Quiz: Present Perfect",
                "score": 85,
                "timeSpent": 15,
            }
        },
        populate_by_name=True,
    )


# ============================================================================
# Time-Series Progress Schemas
# ============================================================================
class ProgressDataPoint(BaseModel):
    """
    Time-series data point for progress tracking.
    Represents aggregated progress metrics for a specific time period.
    """

    period: str = Field(
        ...,
        description="Period label (e.g., '2024-W10' for week 10, '2024-03-20' for date)",
        examples=["2024-W10", "2024-03-20", "2024-03"],
    )
    study_time: int = Field(
        ...,
        alias="studyTime",
        description="Study time in minutes for this period",
        ge=0,
        examples=[240, 120],
    )
    quizzes_completed: int = Field(
        ...,
        alias="quizzesCompleted",
        description="Number of quizzes completed in this period",
        ge=0,
        examples=[3, 5],
    )
    average_score: float | None = Field(
        None,
        alias="averageScore",
        description="Average quiz score for this period",
        ge=0,
        le=100,
        examples=[82.5, 75.0],
    )
    resources_accessed: int = Field(
        ...,
        alias="resourcesAccessed",
        description="Number of resources accessed in this period",
        ge=0,
        examples=[12, 25],
    )
    courses_progress: float | None = Field(
        None,
        alias="coursesProgress",
        description="Average course completion progress (0-1)",
        ge=0,
        le=1,
        examples=[0.35, 0.68],
    )

    @field_validator("average_score")
    @classmethod
    def validate_average_score(cls, v: float | None) -> float | None:
        """Validate average score range."""
        if v is not None and (v < 0 or v > 100):
            raise ValueError("Average score must be between 0 and 100")
        return v

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "period": "2024-W10",
                "studyTime": 240,
                "quizzesCompleted": 3,
                "averageScore": 82,
                "resourcesAccessed": 12,
                "coursesProgress": 0.35,
            }
        },
        populate_by_name=True,
    )


class TimeSeriesProgress(BaseModel):
    """Time-series progress data container."""

    data: list[ProgressDataPoint] = Field(
        ..., description="List of time-series data points"
    )
    granularity: str = Field(
        ..., description="Data granularity", examples=["daily", "weekly", "monthly"]
    )

    @field_validator("granularity")
    @classmethod
    def validate_granularity(cls, v: str) -> str:
        """Validate granularity value."""
        allowed = ["daily", "weekly", "monthly"]
        if v not in allowed:
            raise ValueError(f"Granularity must be one of: {', '.join(allowed)}")
        return v

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "data": [
                    {
                        "period": "2024-W10",
                        "studyTime": 240,
                        "quizzesCompleted": 3,
                        "averageScore": 82,
                        "resourcesAccessed": 12,
                    },
                    {
                        "period": "2024-W11",
                        "studyTime": 180,
                        "quizzesCompleted": 2,
                        "averageScore": 88,
                        "resourcesAccessed": 8,
                    },
                ],
                "granularity": "weekly",
            }
        },
        populate_by_name=True,
    )


# ============================================================================
# Complete Progress Summary Schemas
# ============================================================================
class UserProgressSummary(BaseModel):
    """
    Complete user progress summary.
    Includes overall metrics, course-specific progress, recent activity,
    and optional time-series data.
    """

    overall: OverallProgress = Field(..., description="Overall progress metrics")
    by_course: list[CourseProgress] = Field(
        ..., alias="byCourse", description="Progress per course"
    )
    recent_activity: list[ActivityItem] = Field(
        ..., alias="recentActivity", description="Recent user activities", max_length=50
    )
    time_series: TimeSeriesProgress | None = Field(
        None,
        alias="timeSeries",
        description="Time-series progress data (when requested)",
    )

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "overall": {
                    "coursesEnrolled": 5,
                    "coursesCompleted": 2,
                    "completionRate": 0.4,
                    "totalStudyTime": 3240,
                    "averageQuizScore": 78.5,
                    "streak": 7,
                    "totalPoints": 1250,
                    "level": 5,
                },
                "byCourse": [
                    {
                        "courseId": "crs_english_101",
                        "courseTitle": "English Grammar Mastery",
                        "enrollmentDate": "2024-01-15T10:30:00Z",
                        "completionPercentage": 65,
                        "timeSpent": 840,
                        "quizScores": [85, 92, 78],
                        "lastAccessed": "2024-03-19T14:25:00Z",
                        "isCompleted": False,
                    }
                ],
                "recentActivity": [
                    {
                        "date": "2024-03-19T10:30:00Z",
                        "activityType": "quiz",
                        "resourceId": "res_grammar_123",
                        "resourceTitle": "Grammar Quiz: Present Perfect",
                        "score": 85,
                        "timeSpent": 15,
                    }
                ],
                "timeSeries": {
                    "data": [
                        {
                            "period": "2024-W10",
                            "studyTime": 240,
                            "quizzesCompleted": 3,
                            "averageScore": 82,
                            "resourcesAccessed": 12,
                        }
                    ],
                    "granularity": "weekly",
                },
            }
        },
        populate_by_name=True,
        alias_generator=None,
    )


# ============================================================================
# Progress Query Parameters
# ============================================================================
class ProgressQueryParams(BaseModel):
    """Query parameters for progress endpoints."""

    course_id: str | None = Field(
        None,
        alias="courseId",
        description="Filter progress by specific course",
        pattern=r"^crs_[a-zA-Z0-9_]+$",
    )
    from_date: datetime | None = Field(
        None, alias="fromDate", description="Start date for progress data"
    )
    to_date: datetime | None = Field(
        None, alias="toDate", description="End date for progress data"
    )
    granularity: str | None = Field(
        "weekly",
        alias="granularity",
        description="Aggregation granularity for time-series data",
        examples=["daily", "weekly", "monthly"],
    )

    @field_validator("granularity")
    @classmethod
    def validate_granularity(cls, v: str | None) -> str | None:
        """Validate granularity value."""
        if v is None:
            return v
        allowed = ["daily", "weekly", "monthly"]
        if v not in allowed:
            raise ValueError(f"Granularity must be one of: {', '.join(allowed)}")
        return v

    @model_validator(mode="after")
    def validate_date_range(self) -> "ProgressQueryParams":
        """Validate that from_date is before to_date."""
        if self.from_date and self.to_date and self.from_date > self.to_date:
            raise ValueError("fromDate must be before toDate")
        return self

    model_config = ConfigDict(populate_by_name=True)
