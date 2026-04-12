"""
Security utilities: JWT handling, password hashing, authentication.
"""

import logging
import secrets
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import uuid4

import argon2
import jwt
from pydantic import BaseModel, Field

from .settings import settings

logger = logging.getLogger(__name__)

# Argon2id hasher configured with OWASP recommended parameters (2023)
# https://www.owasp.org/index.php/Password_Storage_Cheat_Sheet
_argon2_hasher = argon2.PasswordHasher(
    time_cost=settings.ARGON2_TIME_COST,
    memory_cost=settings.ARGON2_MEMORY_COST,
    parallelism=settings.ARGON2_PARALLELISM,
    hash_len=settings.ARGON2_HASH_LEN,
    salt_len=settings.ARGON2_SALT_LEN,
    type=argon2.Type.ID,  # Enforced: Always use Argon2id
)


class Token(BaseModel):
    """JWT token response model."""

    access_token: str = Field(..., description="JWT access token")
    refresh_token: str = Field(..., description="JWT refresh token")
    token_type: str = Field(default="Bearer", description="Token type")
    expires_in: int = Field(..., description="Access token expiration in seconds")


class TokenPayload(BaseModel):
    """JWT token payload model."""

    sub: str = Field(..., description="Subject (user ID)")
    exp: datetime = Field(..., description="Expiration timestamp")
    iat: datetime = Field(..., description="Issued at timestamp")
    jti: str = Field(..., description="JWT ID for token revocation")
    type: str = Field(..., description="Token type (access/refresh)")

    # Optional claims
    iss: str | None = Field(default=None, description="Issuer")
    aud: str | None = Field(default=None, description="Audience")
    username: str | None = Field(default=None, description="Username")
    email: str | None = Field(default=None, description="Email")
    roles: list[str] | None = Field(default=None, description="User roles")
    tier: str | None = Field(default=None, description="User tier (free/premium/admin)")


class JWTHandler:
    """
    JWT token generation and validation.
    """

    def __init__(self):
        self.secret_key = settings.SECRET_KEY.get_secret_value()
        self.algorithm = settings.ALGORITHM
        self.issuer = settings.JWT_ISSUER
        self.audience = settings.JWT_AUDIENCE

    def create_access_token(
        self,
        subject: str | int,
        expires_delta: timedelta | None = None,
        additional_claims: dict[str, Any] | None = None,
    ) -> str:
        """
        Create access token.

        Args:
            subject: User identifier
            expires_delta: Custom expiration time
            additional_claims: Extra claims to include

        Returns:
            Encoded JWT token
        """
        if expires_delta:
            expire = datetime.now(UTC) + expires_delta
        else:
            expire = datetime.now(UTC) + settings.access_token_expire_timedelta

        now = datetime.now(UTC)

        payload = {
            "sub": str(subject),
            "exp": expire,
            "iat": now,
            "jti": str(uuid4()),
            "type": "access",
            **(additional_claims or {}),
        }

        if self.issuer:
            payload["iss"] = self.issuer
        if self.audience:
            payload["aud"] = self.audience

        return jwt.encode(payload, self.secret_key, algorithm=self.algorithm)

    def create_refresh_token(
        self, subject: str | int, additional_claims: dict[str, Any] | None = None
    ) -> str:
        """
        Create refresh token with longer expiration.

        Args:
            subject: User identifier
            additional_claims: Extra claims to include

        Returns:
            Encoded JWT token
        """
        expire = datetime.now(UTC) + settings.refresh_token_expire_timedelta
        now = datetime.now(UTC)

        payload = {
            "sub": str(subject),
            "exp": expire,
            "iat": now,
            "jti": str(uuid4()),
            "type": "refresh",
            **(additional_claims or {}),
        }

        if self.issuer:
            payload["iss"] = self.issuer
        if self.audience:
            payload["aud"] = self.audience

        return jwt.encode(payload, self.secret_key, algorithm=self.algorithm)

    def decode_token(
        self, token: str, token_type: str | None = None, verify_exp: bool = True
    ) -> TokenPayload:
        """
        Decode and validate JWT token.

        Args:
            token: JWT token string
            token_type: Expected token type (access/refresh)
            verify_exp: Verify expiration

        Returns:
            TokenPayload: Decoded token payload

        Raises:
            jwt.PyJWTError: If token is invalid
        """
        try:
            payload = jwt.decode(
                token,
                self.secret_key,
                algorithms=[self.algorithm],
                options={"verify_exp": verify_exp},
                issuer=self.issuer,
                audience=self.audience if self.audience else None,
            )
        except jwt.ExpiredSignatureError:
            logger.warning("Token expired")
            raise
        except jwt.InvalidTokenError as e:
            logger.warning(f"Invalid token: {e}")
            raise

        if token_type and payload.get("type") != token_type:
            raise jwt.InvalidTokenError(
                f"Invalid token type. Expected {token_type}, got {payload.get('type')}"
            )

        return TokenPayload(**payload)

    def create_token_pair(
        self, subject: str | int, additional_claims: dict[str, Any] | None = None
    ) -> Token:
        """
        Create access and refresh token pair.

        Args:
            subject: User identifier
            additional_claims: Extra claims for both tokens

        Returns:
            Token: Token pair response
        """
        access_token = self.create_access_token(
            subject, additional_claims=additional_claims
        )
        refresh_token = self.create_refresh_token(
            subject, additional_claims=additional_claims
        )

        return Token(
            access_token=access_token,
            refresh_token=refresh_token,
            expires_in=settings.ACCESS_TOKEN_EXPIRE_SECONDS,
        )

    def refresh_access_token(self, refresh_token: str) -> str:
        """
        Generate new access token from valid refresh token.

        Args:
            refresh_token: Valid refresh token

        Returns:
            New access token
        """
        payload = self.decode_token(refresh_token, token_type="refresh")
        return self.create_access_token(payload.sub)

    def get_token_expiration(self, token: str) -> datetime | None:
        """
        Get token expiration timestamp.

        Args:
            token: JWT token

        Returns:
            Expiration datetime or None if invalid
        """
        try:
            payload = jwt.decode(
                token,
                self.secret_key,
                algorithms=[self.algorithm],
                options={"verify_exp": False},
            )
            exp = payload.get("exp")
            if exp:
                return datetime.fromtimestamp(exp, tz=UTC)
        except jwt.InvalidTokenError:
            pass
        return None

    def is_token_expired(self, token: str) -> bool:
        """Check if token is expired."""
        exp = self.get_token_expiration(token)
        if exp:
            return exp < datetime.now(UTC)
        return True


class PasswordHandler:
    """
    Password hashing and verification using Argon2id.
    """

    @classmethod
    def hash_password(cls, password: str) -> str:
        """
        Hash password using Argon2id.

        Note: Unlike bcrypt, Argon2 does not have a 72-byte truncation limit,
        making it superior for passphrases and longer passwords.
        """
        return _argon2_hasher.hash(password)

    @classmethod
    def verify_password(cls, plain_password: str, hashed_password: str) -> bool:
        """
        Verify password against Argon2id hash.

        Returns False for incorrect passwords or if the hash format is invalid,
        preventing credential stuffing attacks from causing unhandled exceptions.
        """
        try:
            # Note: argon2-cffi takes (hash, password) as arguments
            return _argon2_hasher.verify(hashed_password, plain_password)
        except argon2.exceptions.VerifyMismatchError:
            return False
        except argon2.exceptions.InvalidHashError:
            logger.warning("Attempted to verify password against invalid Argon2 hash")
            return False

    @classmethod
    def needs_rehash(cls, hashed_password: str) -> bool:
        """
        Check if password hash needs rehashing.

        Uses argon2-cffi's built-in parameter verification. Returns True if
        the hash parameters don't match the current OWASP configuration.
        """
        try:
            return _argon2_hasher.check_needs_rehash(hashed_password)
        except argon2.exceptions.InvalidHashError:
            return True


class SecurityUtils:
    """
    Additional security utilities.
    """

    @staticmethod
    def generate_verification_code(length: int = 6) -> str:
        """
        Generate a numeric verification code.

        Args:
            length: Number of digits

        Returns:
            Verification code string
        """
        return "".join(str(secrets.randbelow(10)) for _ in range(length))

    @staticmethod
    def generate_secure_token(length: int = 32) -> str:
        """
        Generate a secure random token.

        Args:
            length: Token length in bytes

        Returns:
            URL-safe base64 encoded token
        """
        return secrets.token_urlsafe(length)

    @staticmethod
    def generate_secure_hex(length: int = 32) -> str:
        """
        Generate a secure random hex string.

        Args:
            length: Token length in bytes

        Returns:
            Hex encoded token
        """
        return secrets.token_hex(length)

    @staticmethod
    def constant_time_compare(a: str, b: str) -> bool:
        """
        Constant-time string comparison to prevent timing attacks.

        Args:
            a: First string
            b: Second string

        Returns:
            True if strings are equal
        """
        return secrets.compare_digest(a, b)


# Singleton instances
jwt_handler = JWTHandler()
password_handler = PasswordHandler()
security_utils = SecurityUtils()
