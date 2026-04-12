"""
AI Assistance Service Layer
Orchestrates natural language queries, context-aware source retrieval, LLM interaction,
usage tracking, and daily rate-limit enforcement.
Follows Clean Architecture: isolates business logic, delegates data persistence to repositories,
and maps responses strictly to OpenAPI contracts.
"""

from __future__ import annotations

import asyncio
import logging
import time
from datetime import UTC, datetime, timedelta
from typing import Any

from bson import ObjectId

from app.core.security import security_utils
from app.core.settings import settings
from app.repositories.ai_interactions import AIInteractionRepository
from app.repositories.resources import ResourceRepository
from app.schemas.ai_interactions import (
    AIQueryData,
    AIQueryMetadata,
    AIQueryRequest,
    AIQueryResponse,
    AIQuerySource,
)

logger = logging.getLogger(__name__)


# ==============================================================================
# Domain Exceptions (Mapped to RFC 7807 ProblemDetail by Global Exception Handlers)
# ==============================================================================
class AIServiceError(Exception):
    """Base exception for AI service domain errors."""

    def __init__(
        self, message: str, status_code: int = 400, detail: dict[str, Any] | None = None
    ):
        self.message = message
        self.status_code = status_code
        self.detail = detail or {}
        super().__init__(self.message)


class AIQueryLimitError(AIServiceError):
    """Raised when daily AI query limit is exceeded."""

    def __init__(self, limit: int, current: int):
        super().__init__(
            message=f"Daily AI query limit of {limit} exceeded",
            status_code=429,
            detail={"limit": limit, "current_queries": current},
        )


class AIModelTimeoutError(AIServiceError):
    """Raised when LLM response exceeds timeout threshold."""

    def __init__(self, timeout_seconds: int):
        super().__init__(
            message=f"AI service timed out after {timeout_seconds}s",
            status_code=503,
            detail={"timeout_seconds": timeout_seconds},
        )


class AIGenerationError(AIServiceError):
    """Raised when LLM fails to generate a valid response."""

    def __init__(self, reason: str = "Failed to generate response"):
        super().__init__(message=reason, status_code=500)


# ==============================================================================
# Service Implementation
# ==============================================================================
class AIService:
    """
    Orchestrates AI query flows:
    - Enforces daily usage limits based on user tier
    - Retrieves contextual sources from the resource library (RAG placeholder)
    - Delegates generation to external LLM with timeout guards
    - Tracks interactions for analytics and improvement
    """

    def __init__(
        self,
        ai_repo: AIInteractionRepository,
        resource_repo: ResourceRepository,
    ) -> None:
        self.ai_repo = ai_repo
        self.resource_repo = resource_repo

    async def process_query(
        self, user_id: ObjectId, request: AIQueryRequest, user_tier: str = "free"
    ) -> AIQueryResponse:
        """
        Main entry point for /ai/query.
        Validates limits, fetches context, calls LLM, tracks usage, and returns typed response.
        """
        start_time = time.perf_counter()

        # 1. Enforce daily query limits
        current_count = await self._check_daily_limit(user_id, user_tier)
        limit = settings.get_ai_daily_limit_for_tier(user_tier)

        # 2. Retrieve contextual sources if requested
        sources = (
            await self._retrieve_sources(request) if request.include_sources else []
        )

        # 3. Generate AI response (with timeout guard)
        try:
            answer = await self._generate_response(request)
        except TimeoutError:
            raise AIModelTimeoutError(settings.AI_QUERY_TIMEOUT_SECONDS)
        except Exception as e:
            logger.error("LLM generation failed: %s", e)
            raise AIGenerationError("AI model failed to generate response")

        processing_time_ms = int((time.perf_counter() - start_time) * 1000)

        # 4. Track interaction asynchronously (fire & forget for performance)
        await self._track_interaction(
            user_id=user_id,
            request=request,
            answer=answer,
            session_id=f"ai_sesh_{security_utils.generate_secure_hex(8)}",
            processing_time_ms=processing_time_ms,
        )

        # 5. Build response
        remaining = max(limit - current_count - 1, 0) if limit < 999999 else 999999

        return AIQueryResponse(
            success=True,
            data=AIQueryData(
                answer=answer,
                sources=sources if sources else None,
                confidence=0.88,  # Placeholder; real implementation would extract from LLM logits
                suggestions=[
                    "Would you like a practice quiz on this topic?",
                    "Show me related video explanations",
                    "Translate this explanation to Spanish",
                ],
                related_questions=[
                    "How does this apply to advanced use cases?",
                    "Can you provide more examples?",
                ],
                metadata=AIQueryMetadata(
                    model="claude-3-5-sonnet",
                    tokens_used=len(answer) // 4,  # Rough token estimation
                    processing_time=processing_time_ms,
                ),
            ),
            processing_time=processing_time_ms,
            query_id=f"aiq_{security_utils.generate_secure_hex(6)}",
            remaining_queries=remaining,
        )

    # ------------------------------------------------------------------
    # Limit Enforcement
    # ------------------------------------------------------------------
    async def _check_daily_limit(self, user_id: ObjectId, user_tier: str) -> int:
        """Check and enforce daily AI query limits based on user tier."""
        limit = settings.get_ai_daily_limit_for_tier(user_tier)
        if limit >= 999999:  # Premium/Unlimited tier
            return 0

        cutoff = datetime.now(UTC) - timedelta(days=1)
        # Time-series collection stores userId in metadata field
        daily_count = await self.ai_repo.count(
            {"metadata.userId": user_id, "timestamp": {"$gte": cutoff}}
        )

        if daily_count >= limit:
            raise AIQueryLimitError(limit=limit, current=daily_count)

        return daily_count

    # ------------------------------------------------------------------
    # Context & Source Retrieval (RAG Placeholder)
    # ------------------------------------------------------------------
    async def _retrieve_sources(self, request: AIQueryRequest) -> list[AIQuerySource]:
        """
        Retrieves relevant educational resources to ground the AI response.
        In production, replace with vector similarity search or BM25 indexing.
        """
        sources: list[AIQuerySource] = []
        if not request.context:
            return sources

        ctx = request.context

        # Try to fetch exact resource if resourceId is provided
        if ctx.resource_id:
            # Extract hex portion if prefixed with 'res_'
            raw_id = ctx.resource_id.removeprefix("res_")
            try:
                doc = await self.resource_repo.find_by_id(ObjectId(raw_id))
                if doc and doc.get("status") == "published":
                    base_meta = doc.get("baseMetadata", {})
                    sources.append(
                        AIQuerySource(
                            resource_id=ctx.resource_id,
                            title=base_meta.get("title", "Unknown Resource"),
                            page_number=ctx.page_number,
                            excerpt=f"Content from {base_meta.get('subject', 'general resource')}",
                            relevance=0.95,
                        )
                    )
            except Exception as e:
                logger.warning(
                    "Failed to fetch context resource %s: %s", ctx.resource_id, e
                )

        # Fallback: semantic/keyword search if no exact match or broader context needed
        if not sources and ctx.course_id:
            try:
                course_raw = ctx.course_id.removeprefix("crs_")
                # In real RAG: search vector DB for chunks related to query + course context
                # Here: simulate a source match based on query keywords
                sources.append(
                    AIQuerySource(
                        resource_id=f"res_ctx_{security_utils.generate_secure_hex(4)}",
                        title=f"Course Material: {ctx.course_id}",
                        page_number=ctx.page_number or 1,
                        excerpt=f"Contextual content related to: {request.query[:50]}...",
                        relevance=0.72,
                    )
                )
            except Exception:
                pass

        return sources

    # ------------------------------------------------------------------
    # LLM Generation (Abstracted for Future Provider Integration)
    # ------------------------------------------------------------------
    async def _generate_response(self, request: AIQueryRequest) -> str:
        """
        Delegates query to external LLM with timeout protection.
        Replace body with actual OpenAI/Anthropic SDK call in production.
        """
        prompt = self._build_prompt(request)

        async def _call_external_llm() -> str:
            # Placeholder: simulate network latency & LLM processing
            await asyncio.sleep(0.8)

            if request.step_by_step:
                return (
                    f"Step 1: Identify the core concept in '{request.query}'.\n"
                    f"Step 2: Break down the definition and rules.\n"
                    f"Step 3: Apply the rules to your example.\n"
                    f"Conclusion: [AI would generate the full structured answer here based on prompt]"
                )
            return (
                f"AI Response to: '{request.query}'\n\n"
                f"Based on the provided context, here is a clear explanation...\n"
                f"(Replace this placeholder with actual LLM client integration)"
            )

        return await asyncio.wait_for(
            _call_external_llm(), timeout=settings.AI_QUERY_TIMEOUT_SECONDS
        )

    @staticmethod
    def _build_prompt(request: AIQueryRequest) -> str:
        """Constructs system/user prompt for LLM based on request context."""
        context_str = ""
        if request.context:
            ctx = request.context
            context_parts = []
            if ctx.course_id:
                context_parts.append(f"Course: {ctx.course_id}")
            if ctx.resource_id:
                context_parts.append(f"Resource: {ctx.resource_id}")
            if ctx.selected_text:
                context_parts.append(f"Selected Text: {ctx.selected_text}")
            context_str = "\nContext:\n" + "\n".join(context_parts)

        return (
            f"You are an expert educational assistant for EduLearn.\n"
            f"Answer the following question clearly and accurately.\n"
            f"Language: {request.language}\n"
            f"Format: {request.response_format}\n"
            f"{context_str}\n\n"
            f"User Query: {request.query}"
        )

    # ------------------------------------------------------------------
    # Interaction Tracking
    # ------------------------------------------------------------------
    async def _track_interaction(
        self,
        user_id: ObjectId,
        request: AIQueryRequest,
        answer: str,
        session_id: str,
        processing_time_ms: int,
    ) -> None:
        """Persist interaction to time-series collection for analytics."""
        try:
            await self.ai_repo.track_interaction(
                user_id=user_id,
                session_id=session_id,
                query=request.query,
                response=answer,
                model_used="claude-3-5-sonnet",
                tokens_used=len(answer) // 4,
                response_time_ms=processing_time_ms,
                metadata={
                    "context": request.context.model_dump() if request.context else {},
                    "language": request.language,
                    "format": request.response_format,
                    "step_by_step": request.step_by_step,
                },
            )
        except Exception as e:
            # Non-blocking: failure to track shouldn't break the user experience
            logger.error("Failed to track AI interaction: %s", e)
