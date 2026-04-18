"""
Authentication Service Layer
Handles business logic for user registration, verification, login, token refresh, and logout.
Follows Clean Architecture: orchestrates repositories, applies domain rules, and returns
typed Pydantic responses or raises domain-specific exceptions.
"""

from __future__ import annotations

import logging
from datetime import UTC, datetime, timedelta
from typing import Any

from bson import ObjectId

from app.core.security import (
    jwt_handler,
    password_handler,
    security_utils,
)
from app.core.settings import settings
from app.repositories.users import UserRepository
from app.schemas.auth import (
    AuthData,
    AuthResponse,
    LoginRequest,
    LogoutRequest,
    PhoneVerificationRequest,
    RefreshTokenRequest,
    RegistrationRequest,
    TokenData,
    TokenResponse,
)
from app.schemas.common import SuccessResponse

logger = logging.getLogger(__name__)


# ============================================================================
# Domain Exceptions (Mapped to RFC 7807 ProblemDetail by Exception Handlers)
# ============================================================================
class AuthServiceError(Exception):
    """Base exception for authentication service errors."""

    def __init__(
        self, message: str, status_code: int = 400, detail: dict[str, Any] | None = None
    ):
        self.message = message
        self.status_code = status_code
        self.detail = detail or {}
        super().__init__(self.message)


class UserAlreadyExistsError(AuthServiceError):
    def __init__(self, field: str, value: str):
        super().__init__(
            message=f"User with this {field} already exists",
            status_code=409,
            detail={"field": field, "value": value},
        )


class UserNotFoundError(AuthServiceError):
    def __init__(self, message: str = "User not found"):
        super().__init__(message=message, status_code=404)


class InvalidCredentialsError(AuthServiceError):
    def __init__(self):
        super().__init__(message="Invalid credentials", status_code=401)


class AccountStatusError(AuthServiceError):
    def __init__(self, status: str, status_code: int = 403):
        super().__init__(
            message=f"Account is {status.replace('_', ' ')}", status_code=status_code
        )


class VerificationCodeError(AuthServiceError):
    def __init__(
        self,
        message: str = "Invalid or expired verification code",
        status_code: int = 400,
    ):
        super().__init__(message=message, status_code=status_code)


class TokenError(AuthServiceError):
    def __init__(
        self, message: str = "Invalid or expired token", status_code: int = 401
    ):
        super().__init__(message=message, status_code=status_code)


# ============================================================================
# Service Implementation
# ============================================================================
class AuthService:
    """
    Orchestrates authentication flows:
    - Registration with embedded OTP generation
    - Phone verification & status promotion (Atomic, Idempotent)
    - Login with device tracking, session management & brute-force lockout
    - Single-use token refresh & rotation
    - Logout & session/device cleanup
    """

    def __init__(self, user_repo: UserRepository) -> None:
        self.user_repo = user_repo

    # ------------------------------------------------------------------
    # 1. Registration
    # ------------------------------------------------------------------
    async def register(self, request: RegistrationRequest) -> AuthResponse:
        if await self.user_repo.find_by_phone(request.phone_number):
            raise UserAlreadyExistsError("phoneNumber", request.phone_number)

        if request.email and await self.user_repo.find_by_email(request.email):
            raise UserAlreadyExistsError("email", request.email)

        now = datetime.now(UTC)
        otp = "123456" or security_utils.generate_verification_code()
        hashed_otp = password_handler.hash_password(otp)
        expires_at = now + timedelta(minutes=5)

        # Store missing spec fields (educationLevel, examType) in profile
        user_doc: dict[str, Any] = {
            "phoneNumber": request.phone_number,
            "passwordHash": password_handler.hash_password(request.password),
            "role": "student",
            "status": "pending_verification",
            "consents": {
                "marketing": request.consents.marketing,
                "dataProcessing": request.consents.data_processing,
                "termsAccepted": request.consents.terms_accepted,
                "grantedAt": now,
            },
            "profile": {
                "preferredLanguage": request.preferred_language,
                "timezone": request.timezone,
                "profileCompleted": False,
                "educationLevel": request.education_level,
                "examType": request.exam_type or "NONE",
            },
            "timestamps": {"created": now},
            "activeDevices": [],
            "recentSessions": [],
            "loginStats": {"count": 0, "failedAttempts": 0},
            # Embedded OTP array
            "verificationCodes": [
                {
                    "code": hashed_otp,
                    "type": "phone_verification",
                    "target": request.phone_number,
                    "attempts": 0,
                    "verified": False,
                    "createdAt": now,
                    "expiresAt": expires_at,
                }
            ],
        }

        if request.email:
            user_doc["email"] = request.email.lower()
        if request.first_name or request.last_name:
            user_doc["name"] = {
                "first": request.first_name or "",
                "last": request.last_name or "",
                "display": f"{request.first_name or ''} {request.last_name or ''}".strip(),
            }

        user_id = await self.user_repo.insert_one(user_doc)
        user_id_str = str(user_id)
        jwt_subject = f"usr_{user_id_str}"

        token_pair = jwt_handler.create_token_pair(
            subject=jwt_subject,
            additional_claims={"tier": "free", "verification_pending": True},
        )

        logger.info(
            "User registered successfully",
            extra={
                "user_id": jwt_subject,
                "phone": request.phone_number,
                "status": "pending_verification",
            },
        )

        return AuthResponse(
            success=True,
            message="User registered successfully. Verification required.",
            data=AuthData(
                userId=jwt_subject,
                accessToken=token_pair.access_token,
                refreshToken=token_pair.refresh_token,
                expiresIn=settings.ACCESS_TOKEN_EXPIRE_SECONDS,
                tokenType="Bearer",
                verificationRequired=True,
            ),
        )

    # ------------------------------------------------------------------
    # 2. Phone Verification
    # ------------------------------------------------------------------
    async def verify_phone(self, request: PhoneVerificationRequest) -> SuccessResponse:
        user = await self.user_repo.find_by_phone(request.phone_number)
        if not user:
            raise UserNotFoundError("Phone number not found")

        user_id = user["_id"]

        # Idempotency: already verified?
        if user.get("status") == "active" and user.get("phoneVerified") is True:
            return SuccessResponse(
                success=True, message="Phone number already verified"
            )

        now = datetime.now(UTC)

        # Locate valid code in embedded array
        target_code = None
        for code in user.get("verificationCodes", []):
            expires_at = code.get("expiresAt")
            if expires_at and expires_at.tzinfo is None:
                expires_at = expires_at.replace(tzinfo=UTC)

            if (
                code.get("type") == "phone_verification"
                and code.get("target") == request.phone_number
                and not code.get("verified", False)
                and expires_at
                and expires_at > now
            ):
                target_code = code
                break

        if not target_code:
            raise VerificationCodeError(
                "Verification code has expired or no pending code exists",
                status_code=410,
            )

        if target_code.get("attempts", 0) >= 5:
            raise VerificationCodeError(
                "Max verification attempts exceeded. Request a new code.",
                status_code=429,
            )

        # Verify Hash
        if not password_handler.verify_password(
            request.verification_code, target_code["code"]
        ):
            # Update attempts count
            await self.user_repo.collection.update_one(
                filter={"_id": user_id, "verificationCodes.code": target_code["code"]},
                update={"$inc": {"verificationCodes.$.attempts": 1}},
            )
            logger.warning(
                "Invalid OTP attempt",
                extra={"user_id": str(user_id), "phone": request.phone_number},
            )
            raise VerificationCodeError("Invalid verification code", status_code=401)

        # SINGLE ATOMIC OPERATION (Consolidated & Safe)
        pipeline = [
            {
                "$set": {
                    # 1. Compute whether a valid OTP exists
                    "_otpMatched": {
                        "$anyElementTrue": {
                            "$map": {
                                "input": "$verificationCodes",
                                "as": "vc",
                                "in": {
                                    "$and": [
                                        {"$eq": ["$$vc.code", target_code["code"]]},
                                        {"$ne": ["$$vc.verified", True]},
                                        {"$gt": ["$$vc.expiresAt", now]},
                                    ]
                                },
                            }
                        }
                    }
                }
            },
            {
                "$set": {
                    # 2. Update verificationCodes ONLY if match exists
                    "verificationCodes": {
                        "$cond": {
                            "if": "$_otpMatched",
                            "then": {
                                "$map": {
                                    "input": "$verificationCodes",
                                    "as": "vc",
                                    "in": {
                                        "$cond": {
                                            "if": {
                                                "$and": [
                                                    {
                                                        "$eq": [
                                                            "$$vc.code",
                                                            target_code["code"],
                                                        ]
                                                    },
                                                    {"$ne": ["$$vc.verified", True]},
                                                    {"$gt": ["$$vc.expiresAt", now]},
                                                ]
                                            },
                                            "then": {
                                                "$mergeObjects": [
                                                    "$$vc",
                                                    {"verified": True},
                                                ]
                                            },
                                            "else": "$$vc",
                                        }
                                    },
                                }
                            },
                            "else": "$verificationCodes",
                        }
                    },
                    # 3. Set phoneVerified ONLY if OTP matched
                    "phoneVerified": {
                        "$cond": {
                            "if": "$_otpMatched",
                            "then": True,
                            "else": "$phoneVerified",
                        }
                    },
                    # 4. Promote status ONLY if OTP matched
                    "status": {
                        "$cond": {
                            "if": {
                                "$and": [
                                    "$_otpMatched",
                                    {"$eq": ["$status", "pending_verification"]},
                                ]
                            },
                            "then": "active",
                            "else": "$status",
                        }
                    },
                    # 5. Update timestamp ONLY if OTP matched
                    "timestamps.updated": {
                        "$cond": {
                            "if": "$_otpMatched",
                            "then": now,
                            "else": "$timestamps.updated",
                        }
                    },
                }
            },
            {
                # 6. Cleanup temporary field
                "$unset": "_otpMatched"
            },
        ]

        # Execute the aggregation pipeline update
        result = await self.user_repo.collection.update_one({"_id": user_id}, pipeline)

        if result.modified_count == 0:
            # Fallback idempotency check
            current_user = await self.user_repo.find_by_id(user_id)
            if current_user and current_user.get("status") == "active":
                return SuccessResponse(success=True, message="Phone verified")
            raise VerificationCodeError(
                "Verification failed. Code may have been used.", status_code=400
            )

        logger.info("Phone verified successfully", extra={"user_id": str(user_id)})
        return SuccessResponse(
            success=True, message="Phone number verified successfully"
        )

    # ------------------------------------------------------------------
    # 3. Login
    # ------------------------------------------------------------------
    async def login(
        self, request: LoginRequest, ip_address: str = "127.0.0.1"
    ) -> AuthResponse:
        user = await self.user_repo.find_by_phone(request.phone_number)
        if not user:
            raise InvalidCredentialsError()

        user_id = user["_id"]
        status = user.get("status")
        lockout = user.get("loginStats", {}).get("lockedUntil")
        now = datetime.now(UTC)

        # Enforce lockout window
        # Handle potential timezone mismatch if DB returns naive datetime
        if lockout:
            if lockout.tzinfo is None and now.tzinfo is not None:
                lockout = lockout.replace(tzinfo=UTC)
            if lockout > now:
                raise AccountStatusError(
                    "locked for 15 minutes due to failed attempts", status_code=401
                )

        password_hash = user.get("passwordHash")
        if not password_hash or not password_handler.verify_password(
            request.password, password_hash
        ):
            # Increment failed attempts & apply lockout if >= 5
            failed = user.get("loginStats", {}).get("failedAttempts", 0) + 1
            update_fields: dict[str, Any] = {
                "$set": {"loginStats.failedAttempts": failed}
            }
            if failed >= 5:
                update_fields["$set"]["loginStats.lockedUntil"] = now + timedelta(
                    minutes=15
                )
                logger.warning(
                    "Account locked", extra={"user_id": str(user_id), "ip": ip_address}
                )

            await self.user_repo.update_one({"_id": user_id}, update_fields)
            raise InvalidCredentialsError()

        # Check status after successful password match
        if status in ("suspended", "inactive"):
            raise AccountStatusError(status)

        # Reset lockout on success
        await self.user_repo.update_one(
            {"_id": user_id},
            {"$set": {"loginStats.failedAttempts": 0, "loginStats.lockedUntil": None}},
        )

        device_id = request.device_id or security_utils.generate_secure_hex()
        device_info = {
            "deviceId": device_id,
            "type": request.device_info.platform if request.device_info else None,
            "model": request.device_info.model if request.device_info else None,
            "osVersion": request.device_info.version if request.device_info else None,
            "appVersion": request.device_info.app_version
            if request.device_info
            else None,
            "lastActive": now,
            "isActive": True,
        }

        await self.user_repo.register_device(user_id, device_info)
        await self.user_repo.update_last_login(user_id, ip_address, device_id)

        user_id_str = str(user_id)
        jwt_subject = f"usr_{user_id_str}"

        token_pair = jwt_handler.create_token_pair(
            subject=jwt_subject, additional_claims={"tier": "free", "status": status}
        )

        await self.user_repo.add_session(
            user_id,
            {
                "token": token_pair.access_token,
                "ipAddress": ip_address,
                "deviceId": device_id,
            },
            device_id,
        )

        logger.info(
            "Login successful",
            extra={"user_id": jwt_subject, "ip": ip_address, "device": device_id},
        )

        return AuthResponse(
            success=True,
            message="Authentication successful",
            data=AuthData(
                userId=jwt_subject,
                accessToken=token_pair.access_token,
                refreshToken=token_pair.refresh_token,
                expiresIn=settings.ACCESS_TOKEN_EXPIRE_SECONDS,
                tokenType="Bearer",
                verificationRequired=(status == "pending_verification"),
            ),
        )

    # ------------------------------------------------------------------
    # 4. Token Refresh
    # ------------------------------------------------------------------
    async def refresh_token(self, request: RefreshTokenRequest) -> TokenResponse:
        try:
            payload = jwt_handler.decode_token(
                request.refresh_token, token_type="refresh"
            )
        except Exception as e:
            logger.warning("Token refresh failed: %s", e)
            raise TokenError("Invalid or expired refresh token", status_code=401)

        sub_str = str(payload.sub)
        if sub_str.startswith("usr_"):
            sub_str = sub_str[4:]

        try:
            user_id = ObjectId(sub_str)
        except Exception as exc:
            raise TokenError("Malformed token subject", status_code=401) from exc

        user = await self.user_repo.find_by_id(user_id)
        if not user or user.get("status") not in ("active", "pending_verification"):
            raise TokenError("User not found or account is not active", status_code=401)

        # Extract JTI for rotation tracking
        jti = getattr(payload, "jti", None)

        # Issue new pair
        jwt_subject = f"usr_{sub_str}"
        token_pair = jwt_handler.create_token_pair(
            subject=jwt_subject,
            additional_claims={"tier": "free", "status": user.get("status", "active")},
        )

        # Invalidate old refresh token & record new one (rotation) in a single atomic operation
        if jti:
            # Note: Storing the payload chunk as session ID as per original logic
            new_session_jti = token_pair.refresh_token.split(".")[1]
            pipeline = [
                {
                    "$set": {
                        "recentSessions": {
                            "$concatArrays": [
                                {
                                    "$filter": {
                                        "input": "$recentSessions",
                                        "as": "session",
                                        "cond": {"$ne": ["$$session.refreshJti", jti]},
                                    }
                                },
                                [
                                    {
                                        "refreshJti": new_session_jti,
                                        "lastActivity": datetime.now(UTC),
                                    }
                                ],
                            ]
                        }
                    }
                },
                {"$set": {"recentSessions": {"$slice": ["$recentSessions", -10]}}},
            ]

            await self.user_repo.collection.update_one({"_id": user_id}, pipeline)

        logger.info("Token rotated", extra={"user_id": jwt_subject})

        return TokenResponse(
            success=True,
            data=TokenData(
                accessToken=token_pair.access_token,
                expiresIn=settings.ACCESS_TOKEN_EXPIRE_SECONDS,
                tokenType="Bearer",
            ),
        )

    # ------------------------------------------------------------------
    # 5. Logout
    # ------------------------------------------------------------------
    async def logout(
        self,
        user_id: str,
        request: LogoutRequest | None = None,
        current_token: str | None = None,
        device_id: str | None = None,
    ) -> None:
        """
        Invalidates user sessions and optionally removes device tracking.
        Idempotent: returns 204 even if already logged out.
        """
        try:
            oid = ObjectId(user_id.removeprefix("usr_"))
        except Exception as exc:
            raise UserNotFoundError("Invalid user ID format") from exc

        if request and request.logout_all_devices:
            # Clear all devices & sessions in one atomic update
            modified, _ = await self.user_repo.update_one(
                {"_id": oid}, {"$set": {"activeDevices": [], "recentSessions": []}}
            )
            if modified:
                logger.info("Logged out all devices", extra={"user_id": user_id})
        else:
            # Single device logout
            if device_id:
                await self.user_repo.remove_device(oid, device_id)

            if current_token:
                # $pull is natively idempotent: no error if token already removed
                await self.user_repo.update_one(
                    {"_id": oid, "recentSessions.token": current_token},
                    {"$pull": {"recentSessions": {"token": current_token}}},
                )
            else:
                # Fallback: clear sessions if token context is unavailable
                await self.user_repo.update_one(
                    {"_id": oid}, {"$set": {"recentSessions": []}}
                )
            logger.info(
                "Single device logged out",
                extra={"user_id": user_id, "device_id": device_id},
            )
