"""
Comprehensive Unit Test Suite for AIService
Tests query orchestration, rate limiting, context retrieval, LLM generation, tracking, and prompt building.
Uses AAA pattern and mocks all external dependencies (Repositories, Settings, Security, Time, AsyncIO).
"""

from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import pytest_asyncio
from app.schemas.ai_interactions import (
    AIQueryContext,
    AIQueryRequest,
)
from app.services.ai_service import (
    AIQueryLimitError,
    AIService,
)
from bson import ObjectId

# ========================================================================
# Fixtures & Setup
# ========================================================================


@pytest_asyncio.fixture
def ai_repo_mock():
    """Creates a deep mock of AIInteractionRepository."""
    mock = AsyncMock()
    mock.count.return_value = 0
    mock.track_interaction.return_value = None
    return mock


@pytest_asyncio.fixture
def resource_repo_mock():
    """Creates a deep mock of ResourceRepository."""
    mock = AsyncMock()
    mock.find_by_id.return_value = None
    return mock


@pytest.fixture
def settings_mock():
    """Mock application settings."""
    mock = MagicMock()
    mock.AI_QUERY_TIMEOUT_SECONDS = 10
    mock.API_BASE_URL = "https://api.edulearn.com"
    # Default to free tier limit
    mock.get_ai_daily_limit_for_tier.return_value = 50
    return mock


@pytest.fixture
def security_utils_mock():
    """Mock security utilities for deterministic ID generation."""
    mock = MagicMock()
    # Return predictable hex strings: n=8 -> "hex_8", n=6 -> "hex_6"
    mock.generate_secure_hex.side_effect = lambda n: f"hex_{n}"
    return mock


@pytest.fixture
def fixed_datetime():
    """Returns a fixed datetime for deterministic cutoff and timestamp assertions."""
    return datetime(2026, 4, 12, 12, 0, 0, tzinfo=UTC)


@pytest.fixture
def valid_user_id() -> ObjectId:
    return ObjectId("507f1f77bcf86cd799439011")


@pytest.fixture
def valid_request() -> AIQueryRequest:
    return AIQueryRequest(query="Explain present perfect tense")


@pytest_asyncio.fixture
def ai_service(
    ai_repo_mock,
    resource_repo_mock,
    settings_mock,
    security_utils_mock,
    fixed_datetime,
    valid_request,
):
    """Instantiates AIService with all dependencies mocked."""
    # Mock time.perf_counter: start -> end (1200ms delta)
    with patch(
        "app.services.ai_service.time.perf_counter", side_effect=[100.000, 101.200]
    ):
        # Mock datetime.now(UTC) for deterministic cutoff logic
        with patch("app.services.ai_service.datetime") as mock_dt:
            mock_dt.now.return_value = fixed_datetime
            mock_dt.UTC = UTC
            mock_dt.timedelta = timedelta

            with patch("app.services.ai_service.settings", settings_mock):
                with patch(
                    "app.services.ai_service.security_utils", security_utils_mock
                ):
                    # Patch asyncio.sleep to return instantly in _generate_response
                    with patch(
                        "app.services.ai_service.asyncio.sleep", new_callable=AsyncMock
                    ):
                        service = AIService(
                            ai_repo=ai_repo_mock,
                            resource_repo=resource_repo_mock,
                        )
                        yield service


# ========================================================================
# 1. Limit Enforcement Tests (_check_daily_limit)
# ========================================================================


class TestCheckDailyLimit:
    async def test_under_limit_returns_count(
        self, ai_service, ai_repo_mock, settings_mock, valid_user_id
    ):
        """Test returns current count when under daily limit."""
        # Arrange
        ai_repo_mock.count.return_value = 10
        settings_mock.get_ai_daily_limit_for_tier.return_value = 50

        # Act
        count = await ai_service._check_daily_limit(valid_user_id, "free")

        # Assert
        assert count == 10
        cutoff = datetime(2026, 4, 11, 12, 0, 0, tzinfo=UTC)  # fixed_datetime - 1 day
        ai_repo_mock.count.assert_awaited_once_with(
            {"metadata.userId": valid_user_id, "timestamp": {"$gte": cutoff}}
        )

    async def test_at_limit_raises_429(
        self, ai_service, ai_repo_mock, settings_mock, valid_user_id
    ):
        """Test raises AIQueryLimitError when count >= limit."""
        # Arrange
        ai_repo_mock.count.return_value = 50
        settings_mock.get_ai_daily_limit_for_tier.return_value = 50

        # Act & Assert
        with pytest.raises(AIQueryLimitError) as exc_info:
            await ai_service._check_daily_limit(valid_user_id, "free")
        assert exc_info.value.status_code == 429
        assert exc_info.value.detail["limit"] == 50
        assert exc_info.value.detail["current_queries"] == 50

    async def test_unlimited_tier_bypasses_check(
        self, ai_service, ai_repo_mock, settings_mock, valid_user_id
    ):
        """Test premium/unlimited tier (>=999999) skips DB count."""
        # Arrange
        settings_mock.get_ai_daily_limit_for_tier.return_value = 999999

        # Act
        count = await ai_service._check_daily_limit(valid_user_id, "premium")

        # Assert
        assert count == 0
        ai_repo_mock.count.assert_not_awaited()


# ========================================================================
# 2. Context & Source Retrieval Tests (_retrieve_sources)
# ========================================================================


class TestRetrieveSources:
    async def test_no_context_returns_empty(self, ai_service, valid_request):
        """Test returns empty list when request has no context."""
        # Act
        sources = await ai_service._retrieve_sources(valid_request)
        assert sources == []

    async def test_published_resource_match(self, ai_service, resource_repo_mock):
        """Test successful retrieval of published resource."""
        # Arrange
        res_oid = ObjectId("507f1f77bcf86cd799439012")
        resource_repo_mock.find_by_id.return_value = {
            "_id": res_oid,
            "status": "published",
            "baseMetadata": {"title": "Grammar Guide", "subject": "English"},
        }
        request = AIQueryRequest(
            query="Test",
            context=AIQueryContext(resource_id=f"res_{res_oid}", page_number=5),
        )

        # Act
        sources = await ai_service._retrieve_sources(request)

        # Assert
        assert len(sources) == 1
        assert sources[0].resource_id == f"res_{res_oid}"
        assert sources[0].title == "Grammar Guide"
        assert sources[0].page_number == 5
        assert sources[0].relevance == 0.95
        assert "English" in sources[0].excerpt

    async def test_unpublished_resource_skipped(self, ai_service, resource_repo_mock):
        """Test draft/archived resources are skipped."""
        # Arrange
        res_oid = ObjectId("507f1f77bcf86cd799439012")
        resource_repo_mock.find_by_id.return_value = {
            "_id": res_oid,
            "status": "draft",
            "baseMetadata": {"title": "Hidden"},
        }
        request = AIQueryRequest(
            query="Test", context=AIQueryContext(resource_id=f"res_{res_oid}")
        )

        # Act
        sources = await ai_service._retrieve_sources(request)
        assert sources == []

    async def test_invalid_resource_id_skips_gracefully(
        self, ai_service, resource_repo_mock
    ):
        """Test invalid ObjectId format (non-hex) logs warning and skips."""
        # Arrange: Use valid pattern but invalid hex for ObjectId conversion
        request = AIQueryRequest(
            query="Test",
            context=AIQueryContext(
                resource_id="res_123invalid"
            ),  # Valid pattern, invalid hex
        )

        # Act
        sources = await ai_service._retrieve_sources(request)

        # Assert
        assert sources == []
        resource_repo_mock.find_by_id.assert_not_awaited()

    async def test_fallback_to_course_context(self, ai_service, valid_request):
        """Test fallback simulated source when resourceId missing but courseId present."""
        # Arrange
        request = AIQueryRequest(
            query="Explain calculus derivatives",
            context=AIQueryContext(course_id="crs_math_101"),
        )

        # Act
        sources = await ai_service._retrieve_sources(request)

        # Assert
        assert len(sources) == 1
        assert sources[0].title == "Course Material: crs_math_101"
        assert sources[0].relevance == 0.72
        assert "calculus derivatives" in sources[0].excerpt


# ========================================================================
# 3. LLM Generation Tests (_generate_response)
# ========================================================================


class TestGenerateResponse:
    async def test_concise_response_format(self, ai_service, valid_request):
        """Test step_by_step=False generates concise answer."""
        # Act
        answer = await ai_service._generate_response(valid_request)

        # Assert
        assert "AI Response to:" in answer
        assert "Step 1:" not in answer

    async def test_step_by_step_response_format(self, ai_service):
        """Test step_by_step=True generates structured answer."""
        request = AIQueryRequest(query="Solve 2x+5=15", step_by_step=True)

        answer = await ai_service._generate_response(request)
        assert "Step 1:" in answer
        assert "Step 2:" in answer
        assert "Conclusion:" in answer


# ========================================================================
# 4. Main Flow Tests (process_query)
# ========================================================================


class TestProcessQuery:
    async def test_successful_query_flow(
        self, ai_service, ai_repo_mock, settings_mock, valid_request, valid_user_id
    ):
        """Test end-to-end success: limit check -> sources -> LLM -> track -> response."""
        # Arrange
        ai_repo_mock.count.return_value = 10
        settings_mock.get_ai_daily_limit_for_tier.return_value = 50

        # Act
        response = await ai_service.process_query(
            valid_user_id, valid_request, user_tier="free"
        )

        # Assert
        assert response.success is True
        assert response.processing_time == 1200  # From time.perf_counter mock
        assert response.remaining_queries == 39  # 50 - 10 - 1
        assert response.query_id.startswith("aiq_hex_6")
        assert response.data.confidence == 0.88
        assert response.data.metadata.tokens_used > 0
        assert len(response.data.suggestions) == 3

        # Verify tracking called
        ai_repo_mock.track_interaction.assert_awaited_once()
        track_call = ai_repo_mock.track_interaction.call_args[1]
        assert track_call["user_id"] == valid_user_id
        assert track_call["session_id"] == "ai_sesh_hex_8"

    async def test_limit_exceeded_blocks_query(
        self, ai_service, ai_repo_mock, settings_mock, valid_request, valid_user_id
    ):
        """Test query fails early with 429 if limit exceeded."""
        # Arrange
        ai_repo_mock.count.return_value = 50
        settings_mock.get_ai_daily_limit_for_tier.return_value = 50

        # Act & Assert
        with pytest.raises(AIQueryLimitError) as exc_info:
            await ai_service.process_query(valid_user_id, valid_request)
        assert exc_info.value.status_code == 429

        # Verify no LLM or tracking calls
        ai_repo_mock.track_interaction.assert_not_awaited()

    async def test_unlimited_tier_remaining_is_999999(
        self, ai_service, ai_repo_mock, settings_mock, valid_request, valid_user_id
    ):
        """Test unlimited tier returns 999999 remaining."""
        # Arrange
        settings_mock.get_ai_daily_limit_for_tier.return_value = 999999

        # Act
        response = await ai_service.process_query(
            valid_user_id, valid_request, user_tier="premium"
        )

        # Assert
        assert response.remaining_queries == 999999

    async def test_sources_included_when_requested(
        self, ai_service, ai_repo_mock, resource_repo_mock, valid_user_id
    ):
        """Test include_sources=True fetches context."""
        # Arrange
        request = AIQueryRequest(
            query="Test",
            include_sources=True,
            context=AIQueryContext(course_id="crs_math"),
        )
        resource_repo_mock.find_by_id.return_value = None  # Trigger fallback

        # Act
        response = await ai_service.process_query(valid_user_id, request)

        # Assert
        assert response.data.sources is not None
        assert len(response.data.sources) == 1

    async def test_sources_excluded_when_not_requested(
        self, ai_service, ai_repo_mock, valid_request, valid_user_id
    ):
        """Test include_sources=False skips retrieval."""
        # Arrange
        request = AIQueryRequest(query="Test", include_sources=False)

        # Act
        response = await ai_service.process_query(valid_user_id, request)

        # Assert
        assert response.data.sources is None

    async def test_tracking_failure_does_not_break_response(
        self, ai_service, ai_repo_mock, valid_request, valid_user_id, caplog
    ):
        """Test fire-and-forget tracking logs error but response succeeds."""
        # Arrange
        ai_repo_mock.track_interaction.side_effect = RuntimeError("DB Write Failed")

        # Act
        response = await ai_service.process_query(valid_user_id, valid_request)

        # Assert
        assert response.success is True
        assert "Failed to track AI interaction" in caplog.text


# ========================================================================
# 5. Internal Helper Tests (_build_prompt)
# ========================================================================


class TestBuildPrompt:
    def test_build_prompt_full_context(self, ai_service):
        """Test prompt includes all context fields."""
        request = AIQueryRequest(
            query="Explain this",
            language="es",
            response_format="markdown",
            context=AIQueryContext(
                course_id="crs_101",
                resource_id="res_202",
                selected_text="Highlighted text",
            ),
        )

        prompt = ai_service._build_prompt(request)
        assert "You are an expert educational assistant" in prompt
        assert "Language: es" in prompt
        assert "Format: markdown" in prompt
        assert "Course: crs_101" in prompt
        assert "Resource: res_202" in prompt
        assert "Selected Text: Highlighted text" in prompt
        assert "User Query: Explain this" in prompt

    def test_build_prompt_partial_context(self, ai_service):
        """Test prompt only includes provided context fields."""
        request = AIQueryRequest(
            query="Explain this", context=AIQueryContext(course_id="crs_101")
        )

        prompt = ai_service._build_prompt(request)
        assert "Course: crs_101" in prompt
        assert "Resource:" not in prompt
        assert "Selected Text:" not in prompt

    def test_build_prompt_no_context(self, ai_service):
        """Test prompt omits context section when None."""
        request = AIQueryRequest(query="Explain this")

        prompt = ai_service._build_prompt(request)
        assert "Context:" not in prompt
        assert "User Query: Explain this" in prompt
