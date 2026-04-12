"""
Application configuration management using Pydantic Settings.
Loads environment variables with validation and defaults for MongoDB.
"""

import secrets
from enum import Enum
from pathlib import Path
from typing import Any

from pydantic import Field, HttpUrl, MongoDsn, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Environment(str, Enum):
    """Deployment environment."""

    DEVELOPMENT = "development"
    STAGING = "staging"
    PRODUCTION = "production"
    TESTING = "testing"


class LogLevel(str, Enum):
    """Logging levels."""

    DEBUG = "DEBUG"
    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"
    CRITICAL = "CRITICAL"


class RateLimitUnit(str, Enum):
    """Rate limit time units."""

    SECOND = "second"
    MINUTE = "minute"
    HOUR = "hour"
    DAY = "day"


class Settings(BaseSettings):
    """
    Application settings loaded from environment variables.
    Environment variables are loaded from .env file automatically.
    """

    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", case_sensitive=True, extra="ignore"
    )

    # === Application Settings (from OpenAPI spec) ===
    APP_NAME: str = Field(
        default="EduLearn App API", description="Application name from OpenAPI spec"
    )
    APP_VERSION: str = Field(
        default="1.0.0", description="Application version from OpenAPI spec"
    )
    APP_DESCRIPTION: str = Field(
        default="Comprehensive learning platform API for educational resources",
        description="Application description from OpenAPI spec",
    )
    ENVIRONMENT: Environment = Field(
        default=Environment.DEVELOPMENT, description="Deployment environment"
    )
    API_BASE_URL: HttpUrl = "https://api.edulearn.com"
    DEBUG: bool = Field(default=False, description="Enable debug mode")

    # === Server Configuration ===
    HOST: str = Field(default="0.0.0.0", description="Server host")
    PORT: int = Field(default=8000, ge=1024, le=65535, description="Server port")
    WORKERS: int = Field(
        default=4, ge=1, le=16, description="Number of worker processes"
    )
    API_V1_PREFIX: str = Field(default="/v1", description="API version prefix")

    # === MongoDB Settings ===
    MONGODB_URL: MongoDsn = Field(
        default="mongodb://localhost:27017", description="MongoDB connection URL"
    )
    MONGODB_DATABASE: str = Field(
        default="edulearn", description="MongoDB database name"
    )
    MONGODB_MAX_POOL_SIZE: int = Field(
        default=100, ge=10, le=500, description="Maximum connection pool size"
    )
    MONGODB_MIN_POOL_SIZE: int = Field(
        default=10, ge=0, le=100, description="Minimum connection pool size"
    )
    MONGODB_MAX_IDLE_TIME_MS: int = Field(
        default=300000, ge=0, description="Maximum idle time in milliseconds"
    )
    MONGODB_CONNECT_TIMEOUT_MS: int = Field(
        default=10000, ge=1000, description="Connection timeout in milliseconds"
    )
    MONGODB_SERVER_SELECTION_TIMEOUT_MS: int = Field(
        default=30000, ge=1000, description="Server selection timeout in milliseconds"
    )
    MONGODB_RETRY_WRITES: bool = Field(
        default=True, description="Enable retryable writes"
    )
    MONGODB_RETRY_READS: bool = Field(
        default=True, description="Enable retryable reads"
    )
    MONGODB_SSL: bool = Field(
        default=False, description="Enable SSL/TLS for MongoDB connection"
    )
    MONGODB_AUTH_SOURCE: str | None = Field(
        default=None, description="Authentication database"
    )
    MONGODB_REPLICA_SET: str | None = Field(
        default=None, description="Replica set name"
    )

    # === Security Settings (from OpenAPI spec) ===
    SECRET_KEY: SecretStr = Field(
        default_factory=lambda: SecretStr(secrets.token_urlsafe(32)),
        description="Secret key for JWT and cryptography",
    )
    ALGORITHM: str = Field(default="HS256", description="JWT signing algorithm")
    ACCESS_TOKEN_EXPIRE_SECONDS: int = Field(
        default=3600,  # 1 hour from OpenAPI spec
        ge=60,
        le=86400,
        description="Access token expiration in seconds",
    )
    REFRESH_TOKEN_EXPIRE_DAYS: int = Field(
        default=30, ge=1, le=90, description="Refresh token expiration in days"
    )
    JWT_ISSUER: str | None = Field(
        default="edulearn-api", description="JWT issuer claim"
    )
    JWT_AUDIENCE: str | None = Field(
        default="edulearn-mobile", description="JWT audience claim"
    )

    # === Password Hashing ==
    ARGON2_TIME_COST: int = Field(
        default=2,
        ge=1,
        le=10,
        description="Number of iterations for Argon2. Increases CPU time. OWASP recommends 2 for standard web apps.",
    )

    ARGON2_MEMORY_COST: int = Field(
        default=65536,  # 64 MB
        ge=8192,  # Enforce minimum of 8 MB to prevent weak configurations
        description="Memory usage in Kibibytes (KiB). Higher values resist GPU/ASIC attacks. OWASP recommends 65536 (64 MB).",
    )

    ARGON2_PARALLELISM: int = Field(
        default=4,
        ge=1,
        le=32,  # Sanity limit based on typical server hardware
        description="Number of parallel threads used by Argon2. Should match available CPU cores. OWASP recommends 4.",
    )

    ARGON2_HASH_LEN: int = Field(
        default=32,
        ge=16,  # 128-bit minimum output
        description="Length of the final hash output in bytes. 32 bytes (256 bits) is the standard secure length.",
    )

    ARGON2_SALT_LEN: int = Field(
        default=16,
        ge=16,  # 128-bit minimum salt
        description="Length of the randomly generated salt in bytes. 16 bytes (128 bits) is standard.",
    )

    # === Password Requirements (from OpenAPI spec) ===
    PASSWORD_MIN_LENGTH: int = Field(
        default=8, ge=8, le=128, description="Minimum password length"
    )
    PASSWORD_MAX_LENGTH: int = Field(
        default=128, ge=8, le=128, description="Maximum password length"
    )
    PASSWORD_REQUIRE_UPPERCASE: bool = Field(
        default=True, description="Require uppercase letter in password"
    )
    PASSWORD_REQUIRE_LOWERCASE: bool = Field(
        default=True, description="Require lowercase letter in password"
    )
    PASSWORD_REQUIRE_DIGIT: bool = Field(
        default=True, description="Require digit in password"
    )
    PASSWORD_REQUIRE_SPECIAL: bool = Field(
        default=True, description="Require special character in password"
    )

    # === Redis/Cache Settings (Optional) ===
    REDIS_URL: str | None = Field(
        default=None, description="Redis URL for caching and session storage"
    )
    REDIS_MAX_CONNECTIONS: int = Field(
        default=10, ge=1, description="Redis connection pool size"
    )
    CACHE_TTL_DEFAULT: int = Field(
        default=300,  # 5 minutes
        ge=0,
        description="Default cache TTL in seconds",
    )

    # === CORS Settings ===
    ALLOWED_ORIGINS: list[str] = Field(
        default=[
            "http://localhost:3000",
            "http://localhost:8000",
            "https://api.edulearn.com",
            "https://staging-api.edulearn.com",
        ],
        description="CORS allowed origins",
    )
    ALLOWED_METHODS: list[str] = Field(
        default=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        description="CORS allowed methods",
    )
    ALLOWED_HEADERS: list[str] = Field(
        default=["*"], description="CORS allowed headers"
    )
    ALLOW_CREDENTIALS: bool = Field(default=True, description="CORS allow credentials")

    # === Rate Limiting (from OpenAPI spec) ===
    RATE_LIMIT_ENABLED: bool = Field(default=True, description="Enable rate limiting")
    RATE_LIMIT_FREE_TIER: str = Field(
        default="100/minute", description="Free tier rate limit"
    )
    RATE_LIMIT_PREMIUM_TIER: str = Field(
        default="1000/minute", description="Premium tier rate limit"
    )
    RATE_LIMIT_ADMIN_TIER: str = Field(
        default="5000/minute", description="Admin tier rate limit"
    )
    RATE_LIMIT_ANONYMOUS: str = Field(
        default="20/minute", description="Anonymous user rate limit"
    )
    RATE_LIMIT_AUTH_REGISTER: str = Field(
        default="5/hour", description="Registration attempts rate limit"
    )
    RATE_LIMIT_AUTH_VERIFY: str = Field(
        default="10/hour", description="Verification attempts rate limit"
    )
    RATE_LIMIT_AUTH_LOGIN: str = Field(
        default="5/minute", description="Login attempts rate limit"
    )
    RATE_LIMIT_FAILED_LOGIN_LOCKOUT_MINUTES: int = Field(
        default=15, description="Minutes to lock account after failed login attempts"
    )
    RATE_LIMIT_FAILED_LOGIN_ATTEMPTS: int = Field(
        default=5, description="Failed login attempts before lockout"
    )

    # === File Upload Settings (from OpenAPI spec) ===
    MAX_FILE_SIZE_BYTES: int = Field(
        default=104857600,  # 100 MB
        description="Maximum file upload size in bytes",
    )
    ALLOWED_UPLOAD_TYPES: list[str] = Field(
        default=["application/pdf", "video/mp4", "audio/mpeg"],
        description="Allowed MIME types for file uploads",
    )
    UPLOAD_CHUNK_SIZE: int = Field(
        default=5 * 1024 * 1024,  # 5 MB
        description="Upload chunk size in bytes",
    )

    # === AI Assistant Settings (from OpenAPI spec) ===
    AI_DAILY_QUERY_LIMIT_FREE: int = Field(
        default=50, ge=0, description="Daily AI query limit for free tier"
    )
    AI_DAILY_QUERY_LIMIT_PREMIUM: int = Field(
        default=999999, description="Daily AI query limit for premium tier"
    )
    AI_QUERY_TIMEOUT_SECONDS: int = Field(
        default=30, ge=5, description="AI query timeout in seconds"
    )
    AI_MAX_QUERY_LENGTH: int = Field(
        default=2000, ge=3, description="Maximum AI query length"
    )
    AI_MIN_QUERY_LENGTH: int = Field(default=3, description="Minimum AI query length")

    # === Pagination Defaults (from OpenAPI spec) ===
    DEFAULT_PAGE_SIZE: int = Field(
        default=20, ge=1, le=100, description="Default number of items per page"
    )
    MAX_PAGE_SIZE: int = Field(
        default=100, ge=1, le=1000, description="Maximum number of items per page"
    )

    # === Business Rules ===
    USERNAME_MIN_LENGTH: int = Field(
        default=3, ge=1, description="Minimum username length"
    )
    USERNAME_MAX_LENGTH: int = Field(default=50, description="Maximum username length")
    USERNAME_PATTERN: str = Field(
        default=r"^[a-zA-Z\s\-']+$", description="Username validation pattern"
    )
    EMAIL_MAX_LENGTH: int = Field(default=254, description="Maximum email length")
    PHONE_PATTERN: str = Field(
        default=r"^\+[1-9]\d{1,14}$",
        description="Phone number validation pattern (E.164)",
    )
    RESOURCE_TITLE_MAX_LENGTH: int = Field(
        default=300, description="Maximum resource title length"
    )
    RESOURCE_DESCRIPTION_MAX_LENGTH: int = Field(
        default=2000, description="Maximum resource description length"
    )
    MAX_TAGS_PER_RESOURCE: int = Field(
        default=20, description="Maximum number of tags per resource"
    )
    TAG_MAX_LENGTH: int = Field(default=50, description="Maximum tag length")

    # === Logging ===
    LOG_LEVEL: LogLevel = Field(default=LogLevel.INFO, description="Logging level")
    LOG_FORMAT: str = Field(default="json", description="Log format (json, console)")
    LOG_FILE: Path | None = Field(default=None, description="Log file path (optional)")

    # === External API Settings ===
    EXTERNAL_API_TIMEOUT: int = Field(
        default=30, ge=5, description="External API timeout in seconds"
    )
    EXTERNAL_API_RETRY_COUNT: int = Field(
        default=3, ge=0, description="Retry count for external API calls"
    )
    EXTERNAL_API_RETRY_BACKOFF: float = Field(
        default=1.0, ge=0.1, description="Retry backoff factor"
    )

    @field_validator("ALLOWED_ORIGINS", mode="before")
    @classmethod
    def parse_allowed_origins(cls, v):
        """Parse allowed origins from string if needed."""
        if isinstance(v, str):
            return [origin.strip() for origin in v.split(",")]
        return v

    @field_validator("ALLOWED_METHODS", mode="before")
    @classmethod
    def parse_allowed_methods(cls, v):
        """Parse allowed methods from string if needed."""
        if isinstance(v, str):
            return [method.strip() for method in v.split(",")]
        return v

    @property
    def mongodb_connection_kwargs(self) -> dict[str, Any]:
        """Get MongoDB connection keyword arguments."""
        kwargs = {
            "maxPoolSize": self.MONGODB_MAX_POOL_SIZE,
            "minPoolSize": self.MONGODB_MIN_POOL_SIZE,
            "maxIdleTimeMS": self.MONGODB_MAX_IDLE_TIME_MS,
            "connectTimeoutMS": self.MONGODB_CONNECT_TIMEOUT_MS,
            "serverSelectionTimeoutMS": self.MONGODB_SERVER_SELECTION_TIMEOUT_MS,
            "retryWrites": self.MONGODB_RETRY_WRITES,
            "retryReads": self.MONGODB_RETRY_READS,
        }

        if self.MONGODB_SSL:
            kwargs["ssl"] = True
            kwargs["tlsAllowInvalidCertificates"] = self.is_development

        if self.MONGODB_AUTH_SOURCE:
            kwargs["authSource"] = self.MONGODB_AUTH_SOURCE

        if self.MONGODB_REPLICA_SET:
            kwargs["replicaSet"] = self.MONGODB_REPLICA_SET

        return kwargs

    @property
    def access_token_expire_timedelta(self):
        """Get access token expiration as timedelta."""
        from datetime import timedelta

        return timedelta(seconds=self.ACCESS_TOKEN_EXPIRE_SECONDS)

    @property
    def refresh_token_expire_timedelta(self):
        """Get refresh token expiration as timedelta."""
        from datetime import timedelta

        return timedelta(days=self.REFRESH_TOKEN_EXPIRE_DAYS)

    @property
    def is_development(self) -> bool:
        """Check if running in development environment."""
        return self.ENVIRONMENT == Environment.DEVELOPMENT

    @property
    def is_production(self) -> bool:
        """Check if running in production environment."""
        return self.ENVIRONMENT == Environment.PRODUCTION

    @property
    def is_testing(self) -> bool:
        """Check if running in testing environment."""
        return self.ENVIRONMENT == Environment.TESTING

    @property
    def rate_limit_tiers(self) -> dict[str, str]:
        """Get rate limit tiers mapping."""
        return {
            "free": self.RATE_LIMIT_FREE_TIER,
            "premium": self.RATE_LIMIT_PREMIUM_TIER,
            "admin": self.RATE_LIMIT_ADMIN_TIER,
            "anonymous": self.RATE_LIMIT_ANONYMOUS,
        }

    def get_rate_limit_for_tier(self, tier: str) -> str:
        """Get rate limit for specific tier."""
        return self.rate_limit_tiers.get(tier, self.RATE_LIMIT_FREE_TIER)

    def get_ai_daily_limit_for_tier(self, tier: str) -> int:
        """Get AI daily query limit for specific tier."""
        if tier == "premium":
            return self.AI_DAILY_QUERY_LIMIT_PREMIUM
        return self.AI_DAILY_QUERY_LIMIT_FREE


# Singleton instance
settings = Settings()
