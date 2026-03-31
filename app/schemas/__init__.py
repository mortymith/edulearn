# ruff: noqa
"""
EduLearn API Pydantic Schemas

This package contains all Pydantic v2 schemas for request/response validation,
organized by domain/feature. Each module follows the OpenAPI specification
and includes comprehensive validation rules.

Package Structure:
    - common.py: Shared schemas (ProblemDetail, Pagination, SuccessResponse)
    - auth.py: Authentication schemas (Registration, Login, Tokens)
    - users.py: User profile management
    - progress.py: Learning progress tracking
    - resources.py: Educational resources and AI queries
    - courses.py: Course management and enrollments
    - admin.py: Admin analytics dashboard
    - health.py: API health monitoring
    - ai_interactions.py: AI conversation tracking
    - webhooks.py: Webhook handling

Usage Examples:
    from app.schemas import (
        UserProfile,
        AuthResponse,
        ResourceListResponse,
        Course,
        ProblemDetail
    )

    # Use in route handlers
    @router.post("/auth/login", response_model=AuthResponse)
    async def login(request: LoginRequest):
        ...
"""

# ============================================================================
# Common Schemas
# ============================================================================

from app.schemas.common import (
    # Error schemas
    ProblemDetail,
    ProblemDetailError,
    # Pagination schemas
    Pagination,
    PaginatedLinks,
    # Response wrappers
    SuccessResponse,
    ListResponse,
    # Custom types
    PhoneNumberStr,
    ObjectIdStr,
    # Mixins
    TimestampMixin,
    AuditFields,
)

# ============================================================================
# Authentication Schemas
# ============================================================================

from app.schemas.auth import (
    # Registration
    RegistrationRequest,
    PhoneVerificationRequest,
    Consents,
    # Login
    LoginRequest,
    DeviceInfo,
    # Tokens
    AuthResponse,
    AuthData,
    TokenResponse,
    TokenData,
    RefreshTokenRequest,
    LogoutRequest,
)

# ============================================================================
# User Profile Schemas
# ============================================================================

from app.schemas.users import (
    # Profile
    UserProfile,
    UserProfileUpdate,
    # Preferences
    UserPreferences,
    UserPreferencesUpdate,
    # Statistics
    UserStats,
    # Devices
    UserDevice,
    UserDevicesResponse,
)

# ============================================================================
# Progress Tracking Schemas
# ============================================================================

from app.schemas.progress import (
    # Overall progress
    OverallProgress,
    UserProgressSummary,
    # Course progress
    CourseProgress,
    # Activity tracking
    ActivityItem,
    ProgressDataPoint,
    TimeSeriesProgress,
    # Query parameters
    ProgressQueryParams,
)

# ============================================================================
# Resource Management Schemas
# ============================================================================

from app.schemas.resources import (
    # Base resources
    Resource,
    ResourceDetail,
    ResourceListResponse,
    # Resource content
    ContentSection,
    DownloadFormat,
    ResourceMetadata,
    # Reviews
    Review,
    # Contributions
    ResourceContribution,
    ResourceContributionResponse,
    ContributionData,
    # AI queries
    AIQueryRequest,
    AIQueryResponse,
    AIQueryData,
    AIQueryContext,
    AIQuerySource,
    AIQueryMetadata,
    # Webhooks
    PaymentWebhookPayload,
    # Filtering
    ResourceFilterParams,
)

# ============================================================================
# Course Management Schemas
# ============================================================================

from app.schemas.courses import (
    # Courses
    Course,
    CourseListResponse,
    CourseMedia,
    CourseClassification,
    CoursePricing,
    CourseStats,
    # Modules and lessons
    CourseModule,
    CourseLesson,
    CourseModulesResponse,
    # Enrollments
    Enrollment,
    EnrollmentProgress,
    PurchaseDetails,
    Certificate,
    # Progress tracking
    CourseProgressDetail,
    ModuleProgress,
    LessonProgress,
    # Filtering
    CourseFilterParams,
)

# ============================================================================
# Admin Analytics Schemas
# ============================================================================

from app.schemas.admin import (
    # Dashboard
    AnalyticsDashboard,
    AnalyticsSummary,
    AnalyticsTrends,
    PeriodRange,
    # Trends
    UserTrendDataPoint,
    RevenueTrendDataPoint,
    EngagementTrendDataPoint,
    # Metrics
    TopResource,
    UserRetention,
    AIUsageMetrics,
    # Query parameters
    AnalyticsQueryParams,
)

# ============================================================================
# Health Check Schemas
# ============================================================================

from app.schemas.health import (
    HealthStatus,
    ServiceStatus,
    HealthMetrics,
    HealthCheckParams,
)

# ============================================================================
# AI Interaction Schemas
# ============================================================================

from app.schemas.ai_interactions import (
    # Interactions
    AIInteraction,
    AIInteractionListResponse,
    AIInteractionContext,
    AIInteractionMetadata,
    AIInteractionSource,
    AIInteractionFeedback,
    # Sessions
    AIConversationSession,
    # Statistics
    AIUsageStats,
    # Feedback
    AIFeedbackRequest,
    # Filtering
    AIInteractionFilterParams,
)

# ============================================================================
# Webhook Schemas
# ============================================================================

from app.schemas.webhooks import (
    # Webhook payloads
    PaymentWebhookPayload,
    StripeWebhookData,
    PayPalWebhookData,
    ApplePayWebhookData,
    GooglePayWebhookData,
    # Webhook management
    WebhookRegistration,
    WebhookRegistrationResponse,
    WebhookDeliveryAttempt,
    WebhookDeliveryStats,
    WebhookEvent,
    # Security
    WebhookSignatureVerification,
    # Filtering
    WebhookFilterParams,
    WebhookListResponse,
)

# ============================================================================
# Package Exports
# ============================================================================

__all__ = [
    # Common
    "ProblemDetail",
    "ProblemDetailError",
    "Pagination",
    "PaginatedLinks",
    "SuccessResponse",
    "ListResponse",
    "PhoneNumberStr",
    "ObjectIdStr",
    "TimestampMixin",
    "AuditFields",
    # Authentication
    "RegistrationRequest",
    "PhoneVerificationRequest",
    "Consents",
    "LoginRequest",
    "DeviceInfo",
    "AuthResponse",
    "AuthData",
    "TokenResponse",
    "TokenData",
    "RefreshTokenRequest",
    "LogoutRequest",
    # Users
    "UserProfile",
    "UserProfileUpdate",
    "UserPreferences",
    "UserPreferencesUpdate",
    "UserStats",
    "UserDevice",
    "UserDevicesResponse",
    # Progress
    "OverallProgress",
    "UserProgressSummary",
    "CourseProgress",
    "ActivityItem",
    "ProgressDataPoint",
    "TimeSeriesProgress",
    "ProgressQueryParams",
    # Resources
    "Resource",
    "ResourceDetail",
    "ResourceListResponse",
    "ContentSection",
    "DownloadFormat",
    "ResourceMetadata",
    "Review",
    "ResourceContribution",
    "ResourceContributionResponse",
    "ContributionData",
    "AIQueryRequest",
    "AIQueryResponse",
    "AIQueryData",
    "AIQueryContext",
    "AIQuerySource",
    "AIQueryMetadata",
    "PaymentWebhookPayload",
    "ResourceFilterParams",
    # Courses
    "Course",
    "CourseListResponse",
    "CourseMedia",
    "CourseClassification",
    "CoursePricing",
    "CourseStats",
    "CourseModule",
    "CourseLesson",
    "CourseModulesResponse",
    "Enrollment",
    "EnrollmentProgress",
    "PurchaseDetails",
    "Certificate",
    "CourseProgressDetail",
    "ModuleProgress",
    "LessonProgress",
    "CourseFilterParams",
    # Admin
    "AnalyticsDashboard",
    "AnalyticsSummary",
    "AnalyticsTrends",
    "PeriodRange",
    "UserTrendDataPoint",
    "RevenueTrendDataPoint",
    "EngagementTrendDataPoint",
    "TopResource",
    "UserRetention",
    "AIUsageMetrics",
    "AnalyticsQueryParams",
    # Health
    "HealthStatus",
    "ServiceStatus",
    "HealthMetrics",
    "HealthCheckParams",
    # AI Interactions
    "AIInteraction",
    "AIInteractionListResponse",
    "AIInteractionContext",
    "AIInteractionMetadata",
    "AIInteractionSource",
    "AIInteractionFeedback",
    "AIConversationSession",
    "AIUsageStats",
    "AIFeedbackRequest",
    "AIInteractionFilterParams",
    # Webhooks
    "StripeWebhookData",
    "PayPalWebhookData",
    "ApplePayWebhookData",
    "GooglePayWebhookData",
    "WebhookRegistration",
    "WebhookRegistrationResponse",
    "WebhookDeliveryAttempt",
    "WebhookDeliveryStats",
    "WebhookEvent",
    "WebhookSignatureVerification",
    "WebhookFilterParams",
    "WebhookListResponse",
]
