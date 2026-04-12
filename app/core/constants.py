"""
Application-wide constants derived from OpenAPI specification.
Defaults for pagination, rate limiting, and business rules.
"""

import enum
from dataclasses import dataclass
from typing import Any


# === Pagination Defaults ===
class PaginationDefaults:
    """Default pagination values from OpenAPI spec."""

    DEFAULT_LIMIT: int = 20
    MAX_LIMIT: int = 100
    MIN_LIMIT: int = 1
    DEFAULT_PAGE: int = 1
    MAX_PAGE: int = 1000

    # Sorting
    DEFAULT_SORT_FIELD: str = "created_at"
    DEFAULT_SORT_ORDER: str = "desc"
    ALLOWED_SORT_FIELDS: list[str] = [
        "created_at",
        "updated_at",
        "id",
        "title",
        "name",
        "popularity",
        "rating",
    ]
    ALLOWED_SORT_ORDERS: list[str] = ["asc", "desc"]


# === Rate Limiting Constants ===
class RateLimitDefaults:
    """Rate limiting constants from OpenAPI spec."""

    ENABLED: bool = True
    FREE_TIER: str = "100/minute"
    PREMIUM_TIER: str = "1000/minute"
    ADMIN_TIER: str = "5000/minute"
    ANONYMOUS: str = "20/minute"

    # Auth-specific limits
    AUTH_REGISTER: str = "5/hour"
    AUTH_VERIFY: str = "10/hour"
    AUTH_LOGIN: str = "5/minute"

    # Failed login lockout
    FAILED_LOGIN_ATTEMPTS: int = 5
    FAILED_LOGIN_LOCKOUT_MINUTES: int = 15

    # Redis keys
    REDIS_KEY_PREFIX: str = "rate_limit:"
    REDIS_KEY_LOCKOUT: str = "lockout:"

    # Headers
    HEADERS_ENABLED: bool = True


# === Cache Constants ===
class CacheDefaults:
    """Cache TTL defaults."""

    DEFAULT_TTL: int = 300  # 5 minutes
    SHORT_TTL: int = 60  # 1 minute
    MEDIUM_TTL: int = 3600  # 1 hour
    LONG_TTL: int = 86400  # 24 hours

    # Endpoint-specific TTLs
    USER_PROFILE_TTL: int = 300  # 5 minutes
    RESOURCE_LIST_TTL: int = 60  # 1 minute
    RESOURCE_DETAIL_TTL: int = 3600  # 1 hour
    COURSE_DETAIL_TTL: int = 3600  # 1 hour

    KEY_PREFIX: str = "cache:"
    DISABLE_FOR_MUTATIONS: bool = True


# === HTTP Headers ===
class HTTPHeaders:
    """Common HTTP headers."""

    X_REQUEST_ID: str = "X-Request-ID"
    X_RATE_LIMIT_LIMIT: str = "X-RateLimit-Limit"
    X_RATE_LIMIT_REMAINING: str = "X-RateLimit-Remaining"
    X_RATE_LIMIT_RESET: str = "X-RateLimit-Reset"
    X_TOTAL_COUNT: str = "X-Total-Count"
    X_PAGE_COUNT: str = "X-Page-Count"
    X_PAGE: str = "X-Page"
    X_PAGE_SIZE: str = "X-Page-Size"
    ETAG: str = "ETag"
    CACHE_CONTROL: str = "Cache-Control"
    WWW_AUTHENTICATE: str = "WWW-Authenticate"
    LOCATION: str = "Location"
    RETRY_AFTER: str = "Retry-After"


# === Business Rules (from OpenAPI spec) ===
class BusinessRules:
    """Business-specific constants from OpenAPI spec."""

    # User constraints
    USERNAME_MIN_LENGTH: int = 1
    USERNAME_MAX_LENGTH: int = 50
    USERNAME_PATTERN: str = r"^[a-zA-Z\s\-']+$"

    PASSWORD_MIN_LENGTH: int = 8
    PASSWORD_MAX_LENGTH: int = 128
    PASSWORD_PATTERN: str = (
        r"^(?=.*[a-z])(?=.*[A-Z])(?=.*\d)(?=.*[@$!%*?&#])[A-Za-z\d@$!%*?&#]{8,}$"
    )

    EMAIL_MAX_LENGTH: int = 254
    EMAIL_PATTERN: str = r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$"

    PHONE_PATTERN: str = r"^\+[1-9]\d{1,14}$"

    # Education levels (from OpenAPI spec)
    EDUCATION_LEVELS: list[str] = ["high_school", "college", "graduate", "professional"]

    # Exam types (from OpenAPI spec)
    EXAM_TYPES: list[str] = [
        "TOEFL",
        "IGCSE",
        "SAT",
        "ACT",
        "GRE",
        "GMAT",
        "IELTS",
        "CUSTOM",
        "NONE",
    ]

    # Resource types (from OpenAPI spec)
    RESOURCE_TYPES: list[str] = [
        "video",
        "pdf",
        "quiz",
        "exercise",
        "interactive",
        "audio",
    ]

    # Difficulty levels
    DIFFICULTY_LEVELS: list[str] = ["beginner", "intermediate", "advanced", "expert"]

    # Access types
    ACCESS_TYPES: list[str] = ["free", "premium", "enrolled_only"]

    # Languages (from OpenAPI spec)
    LANGUAGES: list[str] = ["en", "es", "fr", "zh", "ar"]

    # Resource constraints
    RESOURCE_TITLE_MAX_LENGTH: int = 300
    RESOURCE_DESCRIPTION_MAX_LENGTH: int = 2000
    MAX_TAGS_PER_RESOURCE: int = 20
    TAG_MAX_LENGTH: int = 50

    # Course constraints
    COURSE_TITLE_MAX_LENGTH: int = 300
    COURSE_DESCRIPTION_MAX_LENGTH: int = 5000

    # AI Query constraints
    AI_QUERY_MIN_LENGTH: int = 3
    AI_QUERY_MAX_LENGTH: int = 2000

    # Batch operations
    MAX_BATCH_SIZE: int = 100

    # File uploads (from OpenAPI spec)
    MAX_FILE_SIZE_BYTES: int = 104857600  # 100 MB
    ALLOWED_FILE_TYPES: list[str] = ["application/pdf", "video/mp4", "audio/mpeg"]
    ALLOWED_FILE_EXTENSIONS: list[str] = [".pdf", ".mp4", ".mp3", ".mpeg"]


# === API Response Messages ===
class ResponseMessages:
    """Standard API response messages."""

    SUCCESS: str = "Operation completed successfully"
    CREATED: str = "Resource created successfully"
    UPDATED: str = "Resource updated successfully"
    DELETED: str = "Resource deleted successfully"
    VERIFIED: str = "Verification completed successfully"
    LOGOUT: str = "Logged out successfully"

    NOT_FOUND: str = "Resource not found"
    UNAUTHORIZED: str = "Authentication required"
    FORBIDDEN: str = "Insufficient permissions"
    CONFLICT: str = "Resource already exists"
    VALIDATION_ERROR: str = "Validation failed"
    INTERNAL_ERROR: str = "Internal server error"
    RATE_LIMIT_EXCEEDED: str = "Rate limit exceeded"

    INVALID_CREDENTIALS: str = "Invalid credentials"
    ACCOUNT_LOCKED: str = "Account temporarily locked due to multiple failed attempts"
    VERIFICATION_CODE_INVALID: str = "Invalid verification code"
    VERIFICATION_CODE_EXPIRED: str = "Verification code has expired"

    AI_SERVICE_UNAVAILABLE: str = "AI service temporarily unavailable"
    FILE_TOO_LARGE: str = (
        f"File too large (max {BusinessRules.MAX_FILE_SIZE_BYTES // 1024 // 1024} MB)"
    )


# === Token Constants ===
class TokenConstants:
    """JWT token constants."""

    ACCESS_TOKEN_TYPE: str = "access"
    REFRESH_TOKEN_TYPE: str = "refresh"
    TOKEN_PREFIX: str = "Bearer"
    HEADER_NAME: str = "Authorization"

    # Token scopes
    SCOPE_ADMIN: str = "admin"
    SCOPE_CONTENT_MANAGER: str = "content_manager"
    SCOPE_USER: str = "user"


# === User Roles ===
class UserRoles(enum.StrEnum):
    """User role definitions."""

    USER = "user"
    CONTENT_MANAGER = "content_manager"
    ADMIN = "admin"
    ANALYST = "analyst"

    @classmethod
    def roles_list(cls) -> list[str]:
        return [role.value for role in cls]


# === User Tiers ===
class UserTiers(enum.StrEnum):
    """User subscription tiers."""

    FREE = "free"
    PREMIUM = "premium"
    ADMIN = "admin"

    @classmethod
    def tiers_list(cls) -> list[str]:
        return [tier.value for tier in cls]


# === Activity Types ===
class ActivityType(enum.StrEnum):
    """User activity types for tracking."""

    QUIZ = "quiz"
    VIDEO = "video"
    PDF = "pdf"
    EXERCISE = "exercise"
    INTERACTIVE = "interactive"
    AUDIO = "audio"

    @classmethod
    def types_list(cls) -> list[str]:
        return [activity.value for activity in cls]


# === Webhook Providers ===
class WebhookProvider(enum.StrEnum):
    """Payment webhook providers."""

    STRIPE = "stripe"
    PAYPAL = "paypal"
    APPLE_PAY = "apple_pay"
    GOOGLE_PAY = "google_pay"

    @classmethod
    def providers_list(cls) -> list[str]:
        return [provider.value for provider in cls]

    @classmethod
    def signature_header(cls, provider: str) -> str | None:
        """Get signature header name for provider."""
        headers = {
            "stripe": "Stripe-Signature",
            "paypal": "Paypal-Transmission-Sig",
            "apple_pay": "Apple-Pay-Signature",
            "google_pay": "GCP-Signature",
        }
        return headers.get(provider)


# === Contribution Status ===
class ContributionStatus(enum.StrEnum):
    """Resource contribution status."""

    PENDING = "pending"
    UNDER_REVIEW = "under_review"
    APPROVED = "approved"
    REJECTED = "rejected"

    @classmethod
    def statuses_list(cls) -> list[str]:
        return [status.value for status in cls]


# === Health Status ===
class HealthStatus(enum.StrEnum):
    """Health check status."""

    HEALTHY = "healthy"
    DEGRADED = "degraded"
    UNHEALTHY = "unhealthy"

    @classmethod
    def statuses_list(cls) -> list[str]:
        return [status.value for status in cls]


# === Service Status ===
class ServiceStatus(enum.StrEnum):
    """Individual service health status."""

    UP = "up"
    DOWN = "down"
    DEGRADED = "degraded"


# === Pagination Helper ===
@dataclass
class PaginationParams:
    """Pagination parameters wrapper."""

    skip: int
    limit: int
    page: int
    size: int

    @classmethod
    def from_query(
        cls,
        page: int = 1,
        size: int = PaginationDefaults.DEFAULT_LIMIT,
        max_size: int = PaginationDefaults.MAX_LIMIT,
    ) -> "PaginationParams":
        """Create pagination params from query parameters."""
        size = min(size, max_size)
        size = max(size, PaginationDefaults.MIN_LIMIT)
        page = max(page, 1)
        skip = (page - 1) * size
        return cls(skip=skip, limit=size, page=page, size=size)

    def to_response(self, total_items: int) -> dict[str, Any]:
        """Convert to pagination response dictionary."""
        total_pages = (
            (total_items + self.limit - 1) // self.limit if total_items > 0 else 0
        )

        return {
            "page": self.page,
            "limit": self.limit,
            "totalPages": total_pages,
            "totalItems": total_items,
            "hasNext": self.page < total_pages,
            "hasPrev": self.page > 1,
        }


# === Sort Helper ===
@dataclass
class SortParams:
    """Sort parameters wrapper."""

    field: str
    order: str

    @classmethod
    def from_query(
        cls,
        sort_by: str = PaginationDefaults.DEFAULT_SORT_FIELD,
        sort_order: str = PaginationDefaults.DEFAULT_SORT_ORDER,
        allowed_fields: list[str] | None = None,
    ) -> "SortParams":
        """Create sort params from query parameters."""
        if allowed_fields and sort_by not in allowed_fields:
            sort_by = PaginationDefaults.DEFAULT_SORT_FIELD

        if sort_order not in PaginationDefaults.ALLOWED_SORT_ORDERS:
            sort_order = PaginationDefaults.DEFAULT_SORT_ORDER

        return cls(field=sort_by, order=sort_order)

    def to_mongo(self) -> list[tuple]:
        """Convert to MongoDB sort tuple."""
        direction = 1 if self.order == "asc" else -1
        return [(self.field, direction)]


# === Environment-Specific Overrides ===
def get_constants_for_env(environment: str) -> dict[str, Any]:
    """Get environment-specific constant overrides."""
    overrides = {}

    if environment == "testing":
        overrides.update(
            {
                "PaginationDefaults.MAX_LIMIT": 50,
                "RateLimitDefaults.ENABLED": False,
                "CacheDefaults.DEFAULT_TTL": 1,
                "CacheDefaults.SHORT_TTL": 1,
                "CacheDefaults.MEDIUM_TTL": 2,
                "CacheDefaults.LONG_TTL": 5,
            }
        )
    elif environment == "development":
        overrides.update(
            {
                "RateLimitDefaults.ENABLED": False,
                "CacheDefaults.DEFAULT_TTL": 60,
            }
        )
    elif environment == "production":
        overrides.update(
            {
                "PaginationDefaults.MAX_LIMIT": 100,
                "RateLimitDefaults.ENABLED": True,
                "RateLimitDefaults.FREE_TIER": "100/minute",
                "RateLimitDefaults.PREMIUM_TIER": "1000/minute",
                "RateLimitDefaults.ADMIN_TIER": "5000/minute",
            }
        )

    return overrides


# === Collection Names ===
class Collections:
    """MongoDB collection names."""

    USERS: str = "users"
    RESOURCES: str = "resources"
    COURSES: str = "courses"
    ENROLLMENTS: str = "enrollments"
    PROGRESS: str = "progress"
    QUIZZES: str = "quizzes"
    AI_QUERIES: str = "ai_queries"
    CONTRIBUTIONS: str = "contributions"
    PURCHASES: str = "purchases"
    SESSIONS: str = "sessions"
    VERIFICATION_CODES: str = "verification_codes"
    WEBHOOK_EVENTS: str = "webhook_events"

    @classmethod
    def list_all(cls) -> list[str]:
        """Get all collection names."""
        return [
            getattr(cls, attr)
            for attr in dir(cls)
            if not attr.startswith("_") and isinstance(getattr(cls, attr), str)
        ]
