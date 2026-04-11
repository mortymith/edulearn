"""
AI Interaction Pydantic Schemas for EduLearn API
This module contains schemas for AI interaction tracking and storage:
- AI conversation history
- Interaction metadata
- User feedback on AI responses
- Session management for conversations

Usage Examples:
    # AI interaction record
    interaction = AIInteraction(
        id="ai_int_abc123",
        userId="usr_12345abcde",
        sessionId="ai_sesh_xyz789",
        query="What is the difference between present perfect and past simple?",
        response="The present perfect connects past actions to the present...",
        context={
            "courseId": "crs_english_101",
            "resourceId": "res_grammar_123"
        },
        metadata=AIInteractionMetadata(
            model="claude-3-5-sonnet",
            tokensUsed=450,
            processingTime=1250,
            confidence=0.95
        ),
        feedback=AIInteractionFeedback(
            rating=5,
            wasHelpful=True,
            comment="Very clear explanation"
        )
    )
"""

from datetime import datetime

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    HttpUrl,
    field_validator,
    model_validator,
)

# Try to import Pagination, provide fallback if not available
try:
    from .common import Pagination
except ImportError:
    # Fallback Pagination model for testing
    class Pagination(BaseModel):
        page: int = Field(1, ge=1)
        limit: int = Field(20, ge=1, le=100)
        total_pages: int = Field(0, alias="totalPages", ge=0)
        total_items: int = Field(0, alias="totalItems", ge=0)
        has_next: bool = Field(False, alias="hasNext")
        has_prev: bool = Field(False, alias="hasPrev")

        model_config = ConfigDict(populate_by_name=True)


# =============================================================================
# AI Query Schemas
# =============================================================================
class AIQueryContext(BaseModel):
    """Context for AI query."""

    course_id: str | None = Field(
        None,
        alias="courseId",
        description="Course context",
        pattern=r"^crs_[a-zA-Z0-9_]+$",  # FIXED: Added underscore to pattern
    )
    resource_id: str | None = Field(
        None,
        alias="resourceId",
        description="Resource context",
        pattern=r"^res_[a-zA-Z0-9_]+$",  # FIXED: Added underscore to pattern
    )
    page_number: int | None = Field(
        None, alias="pageNumber", description="Page number within resource", ge=1
    )
    selected_text: str | None = Field(
        None,
        alias="selectedText",
        description="Selected text the user is asking about",
        max_length=1000,
    )
    previous_query_id: str | None = Field(
        None,
        alias="previousQueryId",
        description="Previous query ID for conversation context",
        pattern=r"^aiq_[a-zA-Z0-9_]+$",  # FIXED: Added underscore to pattern
    )

    model_config = ConfigDict(populate_by_name=True)


class AIQueryRequest(BaseModel):
    """AI query request schema."""

    query: str = Field(
        ..., description="Natural language question", min_length=3, max_length=2000
    )
    context: AIQueryContext | None = Field(None, description="Query context")
    language: str = Field(
        "en",
        description="Response language",
        examples=["en", "es", "fr", "zh", "ar"],
    )
    response_format: str = Field(
        "text",
        alias="responseFormat",
        description="Response format",
        examples=["text", "markdown", "json"],
    )
    include_sources: bool = Field(
        True,
        alias="includeSources",
        description="Include source references in response",
    )
    step_by_step: bool = Field(
        False, alias="stepByStep", description="Request step-by-step explanation"
    )

    @field_validator("language")
    @classmethod
    def validate_language(cls, v: str) -> str:
        """Validate language code."""
        allowed = ["en", "es", "fr", "zh", "ar"]
        if v not in allowed:
            raise ValueError(f"Language must be one of: {', '.join(allowed)}")
        return v

    @field_validator("response_format")
    @classmethod
    def validate_response_format(cls, v: str) -> str:
        """Validate response format."""
        allowed = ["text", "markdown", "json"]
        if v not in allowed:
            raise ValueError(f"Response format must be one of: {', '.join(allowed)}")
        return v

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "query": "Explain the difference between present perfect and past simple",
                "context": {
                    "courseId": "crs_english_101",
                    "resourceId": "res_grammar_123",
                    "pageNumber": 45,
                },
                "language": "en",
                "responseFormat": "markdown",
                "stepByStep": True,
            }
        },
        populate_by_name=True,
    )


class AIQuerySource(BaseModel):
    """Source reference for AI response."""

    resource_id: str = Field(
        ...,
        alias="resourceId",
        description="Source resource identifier",
        pattern=r"^res_[a-zA-Z0-9_]+$",  # FIXED: Added underscore to pattern
    )
    title: str = Field(..., description="Source title")
    page_number: int | None = Field(
        None, alias="pageNumber", description="Page number within resource", ge=1
    )
    excerpt: str | None = Field(None, description="Relevant excerpt")
    relevance: float = Field(
        ..., description="Relevance score (0-1)", ge=0, le=1, examples=[0.95]
    )

    model_config = ConfigDict(populate_by_name=True)


class AIQueryMetadata(BaseModel):
    """Metadata about AI response."""

    model: str | None = Field(None, description="AI model used")
    tokens_used: int | None = Field(
        None, alias="tokensUsed", description="Number of tokens used", ge=0
    )

    model_config = ConfigDict(populate_by_name=True)


class AIQueryData(BaseModel):
    """Data portion of AI query response."""

    answer: str = Field(..., description="AI-generated answer")
    sources: list[AIQuerySource] | None = Field(None, description="Source references")
    confidence: float | None = Field(
        None, description="Confidence score (0-1)", ge=0, le=1
    )
    suggestions: list[str] | None = Field(None, description="Follow-up suggestions")
    related_questions: list[str] | None = Field(
        None, alias="relatedQuestions", description="Related questions to explore"
    )
    metadata: AIQueryMetadata | None = Field(None, description="Response metadata")

    model_config = ConfigDict(populate_by_name=True)


class AIQueryResponse(BaseModel):
    """AI query response schema."""

    success: bool = Field(True, description="Indicates query success")
    data: AIQueryData = Field(..., description="AI response data")
    processing_time: int = Field(
        ...,
        alias="processingTime",
        description="Processing time in milliseconds",
        ge=0,
    )
    query_id: str = Field(
        ...,
        alias="queryId",
        description="Unique query identifier",
        pattern=r"^aiq_[a-zA-Z0-9_]+$",  # FIXED: Added underscore to pattern
    )
    remaining_queries: int | None = Field(
        None,
        alias="remainingQueries",
        description="Remaining queries for today",
        ge=0,
    )

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "success": True,
                "data": {
                    "answer": "The present perfect tense connects past actions to the present...",
                    "sources": [
                        {
                            "resourceId": "res_grammar_123",
                            "title": "English Grammar Guide",
                            "pageNumber": 45,
                            "relevance": 0.95,
                        }
                    ],
                    "confidence": 0.95,
                    "suggestions": ["Practice with these exercises"],
                    "relatedQuestions": ["When do we use present perfect continuous?"],
                },
                "processingTime": 1250,
                "queryId": "aiq_abc123def",
                "remainingQueries": 42,
            }
        },
        populate_by_name=True,
    )


# ============================================================================
# AI Interaction Metadata Schemas
# ============================================================================
class AIInteractionMetadata(BaseModel):
    """Metadata for AI interaction."""

    model: str = Field(
        ...,
        description="AI model identifier used for generation",
        examples=["claude-3-5-sonnet", "gpt-4", "llama-3"],
    )
    tokens_used: int = Field(
        ...,
        alias="tokensUsed",
        description="Number of tokens consumed",
        ge=0,
        examples=[450],
    )
    prompt_tokens: int | None = Field(
        None, alias="promptTokens", description="Number of tokens in the prompt", ge=0
    )
    completion_tokens: int | None = Field(
        None,
        alias="completionTokens",
        description="Number of tokens in the completion",
        ge=0,
    )
    processing_time: int = Field(
        ...,
        alias="processingTime",
        description="Processing time in milliseconds",
        ge=0,
        examples=[1250],
    )
    confidence: float | None = Field(
        None, description="Confidence score (0-1)", ge=0, le=1, examples=[0.95]
    )
    temperature: float | None = Field(
        None, description="Temperature setting used", ge=0, le=2
    )
    language: str = Field(
        "en", description="Response language", examples=["en", "es", "fr", "zh", "ar"]
    )
    response_format: str = Field(
        "text",
        alias="responseFormat",
        description="Response format",
        examples=["text", "markdown", "json"],
    )

    @field_validator("language")
    @classmethod
    def validate_language(cls, v: str) -> str:
        """Validate language code."""
        allowed = ["en", "es", "fr", "zh", "ar"]
        if v not in allowed:
            raise ValueError(f"Language must be one of: {', '.join(allowed)}")
        return v

    @field_validator("response_format")
    @classmethod
    def validate_response_format(cls, v: str) -> str:
        """Validate response format."""
        allowed = ["text", "markdown", "json"]
        if v not in allowed:
            raise ValueError(f"Response format must be one of: {', '.join(allowed)}")
        return v

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "model": "claude-3-5-sonnet",
                "tokensUsed": 450,
                "promptTokens": 150,
                "completionTokens": 300,
                "processingTime": 1250,
                "confidence": 0.95,
                "language": "en",
                "responseFormat": "markdown",
            }
        },
        populate_by_name=True,
    )


# ============================================================================
# AI Interaction Context Schemas
# ============================================================================
class AIInteractionContext(BaseModel):
    """Context information for AI interaction."""

    course_id: str | None = Field(
        None,
        alias="courseId",
        description="Course context",
        pattern=r"^crs_[a-zA-Z0-9_]+$",
    )
    resource_id: str | None = Field(
        None,
        alias="resourceId",
        description="Resource context",
        pattern=r"^res_[a-zA-Z0-9_]+$",
    )
    module_id: str | None = Field(
        None,
        alias="moduleId",
        description="Module context",
        pattern=r"^mod_[a-zA-Z0-9_]+$",
    )
    lesson_id: str | None = Field(
        None,
        alias="lessonId",
        description="Lesson context",
        pattern=r"^les_[a-zA-Z0-9_]+$",
    )
    page_number: int | None = Field(
        None, alias="pageNumber", description="Page number within resource", ge=1
    )
    selected_text: str | None = Field(
        None, alias="selectedText", description="Text selected by user", max_length=1000
    )
    previous_query_id: str | None = Field(
        None,
        alias="previousQueryId",
        description="Previous query ID for conversation continuity",
        pattern=r"^aiq_[a-zA-Z0-9_]+$",
    )
    session_id: str | None = Field(
        None,
        alias="sessionId",
        description="Conversation session identifier",
        pattern=r"^ai_sesh_[a-zA-Z0-9_]+$",
    )

    model_config = ConfigDict(populate_by_name=True)


# ============================================================================
# AI Interaction Source Schemas
# ============================================================================
class AIInteractionSource(BaseModel):
    """Source reference for AI response."""

    resource_id: str = Field(
        ...,
        alias="resourceId",
        description="Source resource identifier",
        pattern=r"^res_[a-zA-Z0-9_]+$",
    )
    title: str = Field(..., description="Source title", max_length=300)
    page_number: int | None = Field(
        None, alias="pageNumber", description="Page number within resource", ge=1
    )
    excerpt: str | None = Field(None, description="Relevant excerpt", max_length=500)
    relevance: float = Field(
        ..., description="Relevance score (0-1)", ge=0, le=1, examples=[0.95]
    )
    url: HttpUrl | None = Field(None, description="Source URL if external")

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "resourceId": "res_grammar_123",
                "title": "English Grammar Guide",
                "pageNumber": 45,
                "excerpt": "The present perfect tense connects past actions to the present...",
                "relevance": 0.95,
            }
        },
        populate_by_name=True,
    )


# ============================================================================
# AI Interaction Feedback Schemas
# ============================================================================
class AIInteractionFeedback(BaseModel):
    """User feedback on AI response."""

    rating: int | None = Field(
        None, description="User rating (1-5)", ge=1, le=5, examples=[5]
    )
    was_helpful: bool = Field(
        False, alias="wasHelpful", description="Whether the response was helpful"
    )
    comment: str | None = Field(
        None,
        description="User comment",
        max_length=500,
        examples=["Very clear explanation, helped me understand the concept"],
    )
    reported_issue: str | None = Field(
        None,
        alias="reportedIssue",
        description="Issue reported by user",
        examples=["incorrect", "incomplete", "offensive", "unclear"],
    )
    submitted_at: datetime | None = Field(
        None, alias="submittedAt", description="Timestamp when feedback was submitted"
    )

    @field_validator("reported_issue")
    @classmethod
    def validate_reported_issue(cls, v: str | None) -> str | None:
        """Validate reported issue type."""
        if v is None:
            return v
        allowed = ["incorrect", "incomplete", "offensive", "unclear", "other"]
        if v not in allowed:
            raise ValueError(f"Reported issue must be one of: {', '.join(allowed)}")
        return v

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "rating": 5,
                "wasHelpful": True,
                "comment": "Very clear explanation, helped me understand the concept",
                "submittedAt": "2024-03-20T15:35:00Z",
            }
        },
        populate_by_name=True,
    )


# ============================================================================
# AI Interaction Schemas
# ============================================================================
class AIInteraction(BaseModel):
    """
    Complete AI interaction record.
    Stores user queries, AI responses, context, and feedback for analysis.
    """

    id: str = Field(
        ...,
        description="Interaction identifier",
        pattern=r"^ai_int_[a-zA-Z0-9_]+$",
        examples=["ai_int_abc123def"],
    )
    user_id: str = Field(
        ...,
        alias="userId",
        description="User identifier",
        pattern=r"^usr_[a-zA-Z0-9_]+$",
    )
    session_id: str | None = Field(
        None,
        alias="sessionId",
        description="Conversation session identifier",
        pattern=r"^ai_sesh_[a-zA-Z0-9_]+$",
    )
    query: str = Field(
        ..., description="User's original query", min_length=1, max_length=2000
    )
    response: str = Field(..., description="AI-generated response", max_length=10000)
    context: AIInteractionContext | None = Field(
        None, description="Context information"
    )
    sources: list[AIInteractionSource] = Field(
        default_factory=list, description="Source references"
    )
    suggestions: list[str] = Field(
        default_factory=list, description="Suggested follow-up questions"
    )
    metadata: AIInteractionMetadata = Field(..., description="Interaction metadata")
    feedback: AIInteractionFeedback | None = Field(None, description="User feedback")
    created_at: datetime = Field(
        ..., alias="createdAt", description="Interaction timestamp"
    )
    ip_address: str | None = Field(
        None, alias="ipAddress", description="User's IP address (for abuse prevention)"
    )
    user_agent: str | None = Field(
        None, alias="userAgent", description="User's browser/user agent"
    )

    @field_validator("sources")
    @classmethod
    def validate_sources_length(
        cls, v: list[AIInteractionSource]
    ) -> list[AIInteractionSource]:
        """Validate sources list cannot exceed 50 items."""
        if len(v) > 50:
            raise ValueError("Sources list cannot exceed 50 items")
        return v

    @field_validator("suggestions")
    @classmethod
    def validate_suggestions(cls, v: list[str]) -> list[str]:
        """Validate suggestions list constraints."""
        if len(v) > 20:
            raise ValueError("Suggestions list cannot exceed 20 items")
        for _, suggestion in enumerate(v):
            if len(suggestion) > 200:
                raise ValueError("Each suggestion must be at most 200 characters")
        return v

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "id": "ai_int_abc123def",
                "userId": "usr_12345abcde",
                "sessionId": "ai_sesh_xyz789",
                "query": "What is the difference between present perfect and past simple?",
                "response": "The present perfect tense connects past actions to the present...",
                "context": {
                    "courseId": "crs_english_101",
                    "resourceId": "res_grammar_123",
                },
                "sources": [
                    {
                        "resourceId": "res_grammar_123",
                        "title": "English Grammar Guide",
                        "relevance": 0.95,
                    }
                ],
                "metadata": {
                    "model": "claude-3-5-sonnet",
                    "tokensUsed": 450,
                    "processingTime": 1250,
                    "confidence": 0.95,
                    "language": "en",
                },
                "createdAt": "2024-03-20T15:30:00Z",
            }
        },
        populate_by_name=True,
    )


# ============================================================================
# AI Conversation Session Schemas
# ============================================================================
class AIConversationSession(BaseModel):
    """
    AI conversation session.
    Tracks a continuous conversation between a user and the AI assistant.
    """

    id: str = Field(
        ...,
        description="Session identifier",
        pattern=r"^ai_sesh_[a-zA-Z0-9_]+$",
        examples=["ai_sesh_xyz789"],
    )
    user_id: str = Field(
        ...,
        alias="userId",
        description="User identifier",
        pattern=r"^usr_[a-zA-Z0-9_]+$",
    )
    course_id: str | None = Field(
        None,
        alias="courseId",
        description="Course context for the session",
        pattern=r"^crs_[a-zA-Z0-9_]+$",
    )
    resource_id: str | None = Field(
        None,
        alias="resourceId",
        description="Resource context for the session",
        pattern=r"^res_[a-zA-Z0-9_]+$",
    )
    started_at: datetime = Field(
        ..., alias="startedAt", description="Session start timestamp"
    )
    last_activity_at: datetime = Field(
        ..., alias="lastActivityAt", description="Last activity timestamp"
    )
    ended_at: datetime | None = Field(
        None, alias="endedAt", description="Session end timestamp"
    )
    total_interactions: int = Field(
        0, alias="totalInteractions", description="Total interactions in session", ge=0
    )
    total_tokens_used: int = Field(
        0, alias="totalTokensUsed", description="Total tokens consumed in session", ge=0
    )
    average_response_time: int | None = Field(
        None,
        alias="averageResponseTime",
        description="Average response time in milliseconds",
        ge=0,
    )
    status: str = Field(
        "active", description="Session status", examples=["active", "expired", "closed"]
    )

    @field_validator("status")
    @classmethod
    def validate_status(cls, v: str) -> str:
        """Validate session status."""
        allowed = ["active", "expired", "closed"]
        if v not in allowed:
            raise ValueError(f"Status must be one of: {', '.join(allowed)}")
        return v

    @model_validator(mode="after")
    def validate_activity_times(self) -> "AIConversationSession":
        """Validate last_activity_at must be after started_at."""
        if (
            self.last_activity_at
            and self.started_at
            and self.last_activity_at < self.started_at
        ):
            raise ValueError("last_activity_at must be after started_at")
        return self

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "id": "ai_sesh_xyz789",
                "userId": "usr_12345abcde",
                "courseId": "crs_english_101",
                "startedAt": "2024-03-20T14:30:00Z",
                "lastActivityAt": "2024-03-20T15:45:00Z",
                "totalInteractions": 12,
                "totalTokensUsed": 5400,
                "averageResponseTime": 1250,
                "status": "active",
            }
        },
        populate_by_name=True,
    )


# ============================================================================
# AI Usage Statistics Schemas
# ============================================================================
class AIUsageStats(BaseModel):
    """AI usage statistics for a user or period."""

    user_id: str | None = Field(
        None,
        alias="userId",
        description="User identifier (if for specific user)",
        pattern=r"^usr_[a-zA-Z0-9_]+$",
    )
    period_start: datetime = Field(
        ..., alias="periodStart", description="Start of statistics period"
    )
    period_end: datetime = Field(
        ..., alias="periodEnd", description="End of statistics period"
    )
    total_queries: int = Field(
        ..., alias="totalQueries", description="Total number of queries", ge=0
    )
    total_tokens_used: int = Field(
        ..., alias="totalTokensUsed", description="Total tokens consumed", ge=0
    )
    average_response_time: float = Field(
        ...,
        alias="averageResponseTime",
        description="Average response time in milliseconds",
        ge=0,
    )
    unique_sessions: int = Field(
        ..., alias="uniqueSessions", description="Number of unique sessions", ge=0
    )
    top_topics: list[str] = Field(
        default_factory=list,
        alias="topTopics",
        description="Most frequently queried topics",
        max_length=10,
    )
    helpful_rate: float | None = Field(
        None,
        alias="helpfulRate",
        description="Rate of helpful feedback (0-1)",
        ge=0,
        le=1,
    )

    @model_validator(mode="after")
    def validate_period_range(self) -> "AIUsageStats":
        """Validate period_start must be before period_end."""
        if (
            self.period_start
            and self.period_end
            and self.period_start >= self.period_end
        ):
            raise ValueError("period_start must be before period_end")
        return self

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "userId": "usr_12345abcde",
                "periodStart": "2024-03-01T00:00:00Z",
                "periodEnd": "2024-03-31T23:59:59Z",
                "totalQueries": 125,
                "totalTokensUsed": 56250,
                "averageResponseTime": 1180,
                "uniqueSessions": 8,
                "topTopics": ["grammar", "vocabulary", "pronunciation"],
                "helpfulRate": 0.92,
            }
        },
        populate_by_name=True,
    )


# ============================================================================
# AI Interaction List Response
# ============================================================================
class AIInteractionListResponse(BaseModel):
    """Paginated list of AI interactions."""

    success: bool = Field(True, description="Indicates operation success")
    data: list[AIInteraction] = Field(..., description="List of AI interactions")
    pagination: Pagination = Field(..., description="Pagination metadata")
    user_stats: AIUsageStats | None = Field(
        None, alias="userStats", description="User usage statistics"
    )

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "success": True,
                "data": [],
                "pagination": {
                    "page": 1,
                    "limit": 20,
                    "totalPages": 5,
                    "totalItems": 97,
                    "hasNext": True,
                    "hasPrev": False,
                },
            }
        },
        populate_by_name=True,
    )


# ============================================================================
# AI Feedback Submission Schemas
# ============================================================================
class AIFeedbackRequest(BaseModel):
    """Request schema for submitting AI response feedback."""

    interaction_id: str = Field(
        ...,
        alias="interactionId",
        description="Interaction identifier",
        pattern=r"^ai_int_[a-zA-Z0-9_]+$",
    )
    rating: int | None = Field(None, description="Rating (1-5)", ge=1, le=5)
    was_helpful: bool = Field(
        ..., alias="wasHelpful", description="Whether the response was helpful"
    )
    comment: str | None = Field(None, description="Feedback comment", max_length=500)
    reported_issue: str | None = Field(
        None, alias="reportedIssue", description="Issue type if reporting problem"
    )

    @field_validator("reported_issue")
    @classmethod
    def validate_reported_issue(cls, v: str | None) -> str | None:
        """Validate reported issue type."""
        if v is None:
            return v
        allowed = ["incorrect", "incomplete", "offensive", "unclear", "other"]
        if v not in allowed:
            raise ValueError(f"Reported issue must be one of: {', '.join(allowed)}")
        return v

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "interactionId": "ai_int_abc123def",
                "rating": 5,
                "wasHelpful": True,
                "comment": "Very helpful explanation!",
            }
        },
        populate_by_name=True,
    )


# ============================================================================
# AI Interaction Filters
# ============================================================================
class AIInteractionFilterParams(BaseModel):
    """Query parameters for filtering AI interactions."""

    page: int = Field(1, ge=1, description="Page number")
    limit: int = Field(20, ge=1, le=100, description="Items per page")
    user_id: str | None = Field(
        None,
        alias="userId",
        description="Filter by user",
        pattern=r"^usr_[a-zA-Z0-9_]+$",
    )
    session_id: str | None = Field(
        None,
        alias="sessionId",
        description="Filter by session",
        pattern=r"^ai_sesh_[a-zA-Z0-9_]+$",
    )
    course_id: str | None = Field(
        None,
        alias="courseId",
        description="Filter by course",
        pattern=r"^crs_[a-zA-Z0-9_]+$",
    )
    from_date: datetime | None = Field(
        None, alias="fromDate", description="Start date filter"
    )
    to_date: datetime | None = Field(
        None, alias="toDate", description="End date filter"
    )
    has_feedback: bool | None = Field(
        None, alias="hasFeedback", description="Filter interactions with feedback"
    )
    min_confidence: float | None = Field(
        None, alias="minConfidence", description="Minimum confidence score", ge=0, le=1
    )

    @model_validator(mode="after")
    def validate_date_range(self) -> "AIInteractionFilterParams":
        """Validate date range."""
        if self.from_date and self.to_date and self.from_date > self.to_date:
            raise ValueError("fromDate must be before toDate")
        return self

    model_config = ConfigDict(populate_by_name=True)


# Rebuild models to resolve forward references
AIInteractionListResponse.model_rebuild()
