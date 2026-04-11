"""
Comprehensive test suite for AI Interaction Pydantic schemas
Generated: 2026-03-30 (Refactored with enhanced coverage)

Test coverage includes:
- AIInteractionMetadata
- AIInteractionContext
- AIInteractionSource
- AIInteractionFeedback
- AIInteraction
- AIConversationSession
- AIUsageStats
- AIInteractionListResponse
- AIFeedbackRequest
- AIInteractionFilterParams
- Edge cases and boundary testing
- Serialization/deserialization
- Validation error messages
"""

import json
from datetime import datetime, timedelta

import pytest
from app.schemas.ai_interactions import (
    AIConversationSession,
    AIFeedbackRequest,
    AIInteraction,
    AIInteractionContext,
    AIInteractionFeedback,
    AIInteractionFilterParams,
    AIInteractionListResponse,
    AIInteractionMetadata,
    AIInteractionSource,
    AIQueryContext,
    AIQueryData,
    AIQueryMetadata,
    AIQueryRequest,
    AIQueryResponse,
    AIQuerySource,
    AIUsageStats,
    Pagination,
)
from pydantic import HttpUrl, ValidationError


# ============================================================================
# Fixtures
# ============================================================================
@pytest.fixture
def valid_metadata_data():
    """Provide valid AIInteractionMetadata data."""
    return {
        "model": "claude-3-5-sonnet",
        "tokensUsed": 450,
        "promptTokens": 150,
        "completionTokens": 300,
        "processingTime": 1250,
        "confidence": 0.95,
        "temperature": 0.7,
        "language": "en",
        "responseFormat": "markdown",
    }


@pytest.fixture
def valid_metadata_object(valid_metadata_data):
    """Provide valid AIInteractionMetadata instance."""
    return AIInteractionMetadata(**valid_metadata_data)


@pytest.fixture
def valid_context_data():
    """Provide valid AIInteractionContext data."""
    return {
        "courseId": "crs_english_101",
        "resourceId": "res_grammar_123",
        "moduleId": "mod_grammar_1",
        "lessonId": "les_present_perfect",
        "pageNumber": 45,
        "selectedText": "The present perfect tense connects past actions to the present...",
        "previousQueryId": "aiq_previous123",
        "sessionId": "ai_sesh_xyz789",
    }


@pytest.fixture
def valid_context_object(valid_context_data):
    """Provide valid AIInteractionContext instance."""
    return AIInteractionContext(**valid_context_data)


@pytest.fixture
def valid_source_data():
    """Provide valid AIInteractionSource data."""
    return {
        "resourceId": "res_grammar_123",
        "title": "English Grammar Guide",
        "pageNumber": 45,
        "excerpt": "The present perfect tense connects past actions to the present...",
        "relevance": 0.95,
        "url": "https://example.com/grammar-guide",
    }


@pytest.fixture
def valid_source_object(valid_source_data):
    """Provide valid AIInteractionSource instance."""
    return AIInteractionSource(**valid_source_data)


@pytest.fixture
def valid_feedback_data():
    """Provide valid AIInteractionFeedback data."""
    return {
        "rating": 5,
        "wasHelpful": True,
        "comment": "Very clear explanation, helped me understand the concept",
        "reportedIssue": None,
        "submittedAt": datetime(2024, 3, 20, 15, 35, 0),
    }


@pytest.fixture
def valid_feedback_object(valid_feedback_data):
    """Provide valid AIInteractionFeedback instance."""
    return AIInteractionFeedback(**valid_feedback_data)


@pytest.fixture
def valid_interaction_data(valid_metadata_data, valid_context_data):
    """Provide valid AIInteraction data."""
    return {
        "id": "ai_int_abc123def",
        "userId": "usr_12345abcde",
        "sessionId": "ai_sesh_xyz789",
        "query": "What is the difference between present perfect and past simple?",
        "response": "The present perfect tense connects past actions to the present...",
        "context": valid_context_data,
        "sources": [],
        "suggestions": ["Can you give more examples?", "What about past continuous?"],
        "metadata": valid_metadata_data,
        "feedback": None,
        "createdAt": datetime(2024, 3, 20, 15, 30, 0),
        "ipAddress": "192.168.1.1",
        "userAgent": "Mozilla/5.0...",
    }


@pytest.fixture
def valid_interaction_object(valid_interaction_data):
    """Provide valid AIInteraction instance."""
    return AIInteraction(**valid_interaction_data)


@pytest.fixture
def valid_session_data():
    """Provide valid AIConversationSession data."""
    return {
        "id": "ai_sesh_xyz789",
        "userId": "usr_12345abcde",
        "courseId": "crs_english_101",
        "resourceId": "res_grammar_123",
        "startedAt": datetime(2024, 3, 20, 14, 30, 0),
        "lastActivityAt": datetime(2024, 3, 20, 15, 45, 0),
        "endedAt": None,
        "totalInteractions": 12,
        "totalTokensUsed": 5400,
        "averageResponseTime": 1250,
        "status": "active",
    }


@pytest.fixture
def valid_session_object(valid_session_data):
    """Provide valid AIConversationSession instance."""
    return AIConversationSession(**valid_session_data)


@pytest.fixture
def valid_usage_stats_data():
    """Provide valid AIUsageStats data."""
    return {
        "userId": "usr_12345abcde",
        "periodStart": datetime(2024, 3, 1, 0, 0, 0),
        "periodEnd": datetime(2024, 3, 31, 23, 59, 59),
        "totalQueries": 125,
        "totalTokensUsed": 56250,
        "averageResponseTime": 1180.5,
        "uniqueSessions": 8,
        "topTopics": ["grammar", "vocabulary", "pronunciation"],
        "helpfulRate": 0.92,
    }


@pytest.fixture
def valid_usage_stats_object(valid_usage_stats_data):
    """Provide valid AIUsageStats instance."""
    return AIUsageStats(**valid_usage_stats_data)


@pytest.fixture
def valid_feedback_request_data():
    """Provide valid AIFeedbackRequest data."""
    return {
        "interactionId": "ai_int_abc123def",
        "rating": 5,
        "wasHelpful": True,
        "comment": "Very helpful explanation!",
        "reportedIssue": None,
    }


@pytest.fixture
def valid_feedback_request_object(valid_feedback_request_data):
    """Provide valid AIFeedbackRequest instance."""
    return AIFeedbackRequest(**valid_feedback_request_data)


# =============================================================================
# AIQueryContext Tests
# =============================================================================
class TestAIQueryContext:
    """Test suite for AIQueryContext schema."""

    def test_valid_context(self):
        """Test valid context."""
        instance = AIQueryContext(
            courseId="crs_english_101",
            resourceId="res_grammar_123",
            pageNumber=45,
            selectedText="Selected text",
            previousQueryId="aiq_previous123",
        )

        assert instance.course_id == "crs_english_101"

    @pytest.mark.parametrize(
        "page_number,is_valid",
        [
            (1, True),
            (100, True),
            (0, False),
            (-1, False),
        ],
    )
    def test_page_number_validation(self, page_number, is_valid):
        """Test page_number must be >= 1."""
        data = {"pageNumber": page_number}

        if is_valid:
            instance = AIQueryContext(**data)
            assert instance.page_number == page_number
        else:
            with pytest.raises(ValidationError):
                AIQueryContext(**data)

    def test_selected_text_max_length(self):
        """Test selected_text max_length constraint."""
        long_text = "a" * 1001

        with pytest.raises(ValidationError):
            AIQueryContext(selectedText=long_text)

    def test_selected_text_valid_length(self):
        """Test selected_text valid length."""
        text = "a" * 1000

        instance = AIQueryContext(selectedText=text)
        assert len(instance.selected_text) == 1000

    def test_all_fields_optional(self):
        """Test all fields are optional."""
        instance = AIQueryContext()

        assert instance.course_id is None
        assert instance.resource_id is None
        assert instance.page_number is None
        assert instance.selected_text is None
        assert instance.previous_query_id is None

    def test_invalid_course_id_pattern(self):
        """Test invalid course_id pattern."""
        with pytest.raises(ValidationError):
            AIQueryContext(courseId="invalid")

    def test_invalid_resource_id_pattern(self):
        """Test invalid resource_id pattern."""
        with pytest.raises(ValidationError):
            AIQueryContext(resourceId="invalid")

    def test_invalid_previous_query_id_pattern(self):
        """Test invalid previous_query_id pattern."""
        with pytest.raises(ValidationError):
            AIQueryContext(previousQueryId="invalid")


# =============================================================================
# AIQueryRequest Tests
# =============================================================================
class TestAIQueryRequest:
    """Test suite for AIQueryRequest schema."""

    @pytest.mark.parametrize(
        "query,is_valid",
        [
            ("Short query", True),
            ("a" * 2000, True),
            ("ab", False),
            ("a" * 2001, False),
            ("", False),
        ],
    )
    def test_query_length(self, query, is_valid):
        """Test query length constraints."""
        data = {"query": query}

        if is_valid:
            instance = AIQueryRequest(**data)
            assert instance.query == query
        else:
            with pytest.raises(ValidationError):
                AIQueryRequest(**data)

    @pytest.mark.parametrize(
        "language,is_valid",
        [
            ("en", True),
            ("es", True),
            ("fr", True),
            ("zh", True),
            ("ar", True),
            ("de", False),
            ("", False),
        ],
    )
    def test_language_validation(self, language, is_valid):
        """Test language allowed values."""
        data = {"query": "test", "language": language}

        if is_valid:
            instance = AIQueryRequest(**data)
            assert instance.language == language
        else:
            with pytest.raises(ValidationError):
                AIQueryRequest(**data)

    @pytest.mark.parametrize(
        "response_format,is_valid",
        [
            ("text", True),
            ("markdown", True),
            ("json", True),
            ("invalid", False),
            ("", False),
        ],
    )
    def test_response_format_validation(self, response_format, is_valid):
        """Test response_format allowed values."""
        data = {"query": "test", "responseFormat": response_format}

        if is_valid:
            instance = AIQueryRequest(**data)
            assert instance.response_format == response_format
        else:
            with pytest.raises(ValidationError):
                AIQueryRequest(**data)

    class TestDefaultValues:
        """Test default values."""

        def test_language_default(self):
            """Test language defaults to en."""
            instance = AIQueryRequest(query="test")
            assert instance.language == "en"

        def test_response_format_default(self):
            """Test response_format defaults to text."""
            instance = AIQueryRequest(query="test")
            assert instance.response_format == "text"

        def test_include_sources_default(self):
            """Test include_sources defaults to True."""
            instance = AIQueryRequest(query="test")
            assert instance.include_sources is True

        def test_step_by_step_default(self):
            """Test step_by_step defaults to False."""
            instance = AIQueryRequest(query="test")
            assert instance.step_by_step is False

    class TestEdgeCases:
        """Test edge cases."""

        def test_context_optional(self):
            """Test context is optional."""
            instance = AIQueryRequest(query="test")
            assert instance.context is None


# =============================================================================
# AIQuerySource Tests
# =============================================================================
class TestAIQuerySource:
    """Test suite for AIQuerySource schema."""

    def test_valid_source(self):
        """Test valid source."""
        instance = AIQuerySource(
            resourceId="res_grammar_123",
            title="English Grammar Guide",
            pageNumber=45,
            excerpt="The present perfect tense connects past actions",
            relevance=0.95,
        )

        assert instance.resource_id == "res_grammar_123"

    @pytest.mark.parametrize(
        "relevance,is_valid",
        [
            (0, True),
            (0.5, True),
            (1, True),
            (-0.1, False),
            (1.1, False),
        ],
    )
    def test_relevance_range(self, relevance, is_valid):
        """Test relevance must be between 0 and 1."""
        data = {"resourceId": "res_123", "title": "Test", "relevance": relevance}

        if is_valid:
            instance = AIQuerySource(**data)
            assert instance.relevance == relevance
        else:
            with pytest.raises(ValidationError):
                AIQuerySource(**data)

    def test_page_number_optional(self):
        """Test page_number is optional."""
        instance = AIQuerySource(
            resourceId="res_123",
            title="Test",
            relevance=0.5,
        )

        assert instance.page_number is None

    def test_excerpt_optional(self):
        """Test excerpt is optional."""
        instance = AIQuerySource(
            resourceId="res_123",
            title="Test",
            relevance=0.5,
        )

        assert instance.excerpt is None

    def test_invalid_resource_id_pattern(self):
        """Test invalid resource_id pattern."""
        with pytest.raises(ValidationError):
            AIQuerySource(
                resourceId="invalid",
                title="Test",
                relevance=0.5,
            )

    def test_page_number_zero_invalid(self):
        """Test page_number zero is invalid."""
        with pytest.raises(ValidationError):
            AIQuerySource(
                resourceId="res_123",
                title="Test",
                pageNumber=0,
                relevance=0.5,
            )


# =============================================================================
# AIQueryData Tests
# =============================================================================
class TestAIQueryData:
    """Test suite for AIQueryData schema."""

    def test_valid_data(self):
        """Test valid query data."""
        instance = AIQueryData(
            answer="The present perfect tense connects past actions to the present...",
            sources=[],
            confidence=0.95,
            suggestions=["Practice exercises", "Review examples"],
            relatedQuestions=["What about past continuous?"],
        )

        assert instance.answer is not None

    @pytest.mark.parametrize(
        "confidence,is_valid",
        [
            (0, True),
            (0.95, True),
            (1, True),
            (None, True),
            (-0.1, False),
            (1.1, False),
        ],
    )
    def test_confidence_range(self, confidence, is_valid):
        """Test confidence must be between 0 and 1."""
        data = {"answer": "test"}
        if confidence is not None:
            data["confidence"] = confidence

        if is_valid:
            instance = AIQueryData(**data)
            if confidence is not None:
                assert instance.confidence == confidence
        else:
            with pytest.raises(ValidationError):
                AIQueryData(**data)

    def test_sources_optional(self):
        """Test sources is optional."""
        instance = AIQueryData(answer="test")
        assert instance.sources is None

    def test_suggestions_optional(self):
        """Test suggestions is optional."""
        instance = AIQueryData(answer="test")
        assert instance.suggestions is None

    def test_related_questions_optional(self):
        """Test related_questions is optional."""
        instance = AIQueryData(answer="test")
        assert instance.related_questions is None

    def test_metadata_optional(self):
        """Test metadata is optional."""
        instance = AIQueryData(answer="test")
        assert instance.metadata is None

    def test_serialization(self):
        """Test serialization."""
        instance = AIQueryData(
            answer="test",
            confidence=0.95,
        )

        json_str = instance.model_dump_json()
        parsed = json.loads(json_str)

        assert parsed["answer"] == "test"
        assert parsed["confidence"] == 0.95


# =============================================================================
# AIQueryResponse Tests
# =============================================================================
class TestAIQueryResponse:
    """Test suite for AIQueryResponse schema."""

    def test_valid_response(self):
        """Test valid AI query response."""
        data = AIQueryData(answer="Test answer")

        response = AIQueryResponse(
            success=True,
            data=data,
            processingTime=1250,
            queryId="aiq_abc123def",
            remainingQueries=42,
        )

        assert response.success is True
        assert response.processing_time == 1250

    @pytest.mark.parametrize(
        "processing_time,is_valid",
        [
            (0, True),
            (1250, True),
            (-1, False),
        ],
    )
    def test_processing_time_validation(self, processing_time, is_valid):
        """Test processing_time must be >= 0."""
        data = AIQueryData(answer="test")

        if is_valid:
            response = AIQueryResponse(
                success=True,
                data=data,
                processingTime=processing_time,
                queryId="aiq_123",
            )
            assert response.processing_time == processing_time
        else:
            with pytest.raises(ValidationError):
                AIQueryResponse(
                    success=True,
                    data=data,
                    processingTime=processing_time,
                    queryId="aiq_123",
                )

    def test_query_id_pattern(self):
        """Test query_id pattern validation."""
        data = AIQueryData(answer="test")

        with pytest.raises(ValidationError):
            AIQueryResponse(
                success=True,
                data=data,
                processingTime=100,
                queryId="invalid",
            )

    def test_remaining_queries_optional(self):
        """Test remaining_queries is optional."""
        data = AIQueryData(answer="test")

        response = AIQueryResponse(
            success=True,
            data=data,
            processingTime=100,
            queryId="aiq_123",
        )

        assert response.remaining_queries is None

    def test_remaining_queries_zero_valid(self):
        """Test remaining_queries zero is valid."""
        data = AIQueryData(answer="test")

        response = AIQueryResponse(
            success=True,
            data=data,
            processingTime=100,
            queryId="aiq_123",
            remainingQueries=0,
        )

        assert response.remaining_queries == 0

    def test_remaining_queries_negative_invalid(self):
        """Test remaining_queries negative is invalid."""
        data = AIQueryData(answer="test")

        with pytest.raises(ValidationError):
            AIQueryResponse(
                success=True,
                data=data,
                processingTime=100,
                queryId="aiq_123",
                remainingQueries=-1,
            )

    def test_serialization(self):
        """Test serialization."""
        data = AIQueryData(answer="test")

        response = AIQueryResponse(
            success=True,
            data=data,
            processingTime=100,
            queryId="aiq_123",
        )

        json_str = response.model_dump_json(by_alias=True)
        parsed = json.loads(json_str)

        assert parsed["success"] is True
        assert parsed["queryId"] == "aiq_123"


# =============================================================================
# AIQueryMetadata Tests
# =============================================================================
class TestAIQueryMetadata:
    """Test suite for AIQueryMetadata schema."""

    def test_valid_metadata(self):
        """Test valid metadata."""
        instance = AIQueryMetadata(
            model="gpt-4",
            tokensUsed=1000,
        )

        assert instance.model == "gpt-4"
        assert instance.tokens_used == 1000

    def test_model_optional(self):
        """Test model is optional."""
        instance = AIQueryMetadata()
        assert instance.model is None

    def test_tokens_used_optional(self):
        """Test tokens_used is optional."""
        instance = AIQueryMetadata()
        assert instance.tokens_used is None

    def test_tokens_used_zero_valid(self):
        """Test tokens_used zero is valid."""
        instance = AIQueryMetadata(tokensUsed=0)
        assert instance.tokens_used == 0

    def test_tokens_used_negative_invalid(self):
        """Test tokens_used negative is invalid."""
        with pytest.raises(ValidationError):
            AIQueryMetadata(tokensUsed=-1)


# ============================================================================
# AIInteractionMetadata Tests
# ============================================================================
class TestAIInteractionMetadata:
    """Test suite for AIInteractionMetadata schema."""

    class TestFieldValidation:
        """Test field constraints."""

        @pytest.mark.parametrize(
            "tokens,is_valid",
            [
                (0, True),
                (450, True),
                (-1, False),
            ],
        )
        def test_tokens_validation(self, tokens, is_valid):
            """Test tokens fields must be non-negative."""
            data = {
                "model": "test-model",
                "tokensUsed": tokens,
                "processingTime": 100,
                "language": "en",
                "responseFormat": "text",
            }

            if is_valid:
                instance = AIInteractionMetadata(**data)
                assert instance.tokens_used == tokens
            else:
                with pytest.raises(ValidationError):
                    AIInteractionMetadata(**data)

        @pytest.mark.parametrize(
            "processing_time,is_valid",
            [
                (0, True),
                (1250, True),
                (-1, False),
            ],
        )
        def test_processing_time_validation(self, processing_time, is_valid):
            """Test processing_time must be non-negative."""
            data = {
                "model": "test-model",
                "tokensUsed": 100,
                "processingTime": processing_time,
                "language": "en",
                "responseFormat": "text",
            }

            if is_valid:
                instance = AIInteractionMetadata(**data)
                assert instance.processing_time == processing_time
            else:
                with pytest.raises(ValidationError):
                    AIInteractionMetadata(**data)

        @pytest.mark.parametrize(
            "confidence,is_valid",
            [
                (0, True),
                (0.5, True),
                (1, True),
                (None, True),
                (-0.1, False),
                (1.1, False),
            ],
        )
        def test_confidence_validation(self, confidence, is_valid):
            """Test confidence must be between 0 and 1."""
            data = {
                "model": "test-model",
                "tokensUsed": 100,
                "processingTime": 100,
                "language": "en",
                "responseFormat": "text",
            }
            if confidence is not None:
                data["confidence"] = confidence

            if is_valid:
                instance = AIInteractionMetadata(**data)
                if confidence is not None:
                    assert instance.confidence == confidence
            else:
                with pytest.raises(ValidationError):
                    AIInteractionMetadata(**data)

        @pytest.mark.parametrize(
            "temperature,is_valid",
            [
                (0, True),
                (1, True),
                (2, True),
                (None, True),
                (-0.1, False),
                (2.1, False),
            ],
        )
        def test_temperature_validation(self, temperature, is_valid):
            """Test temperature must be between 0 and 2."""
            data = {
                "model": "test-model",
                "tokensUsed": 100,
                "processingTime": 100,
                "language": "en",
                "responseFormat": "text",
            }
            if temperature is not None:
                data["temperature"] = temperature

            if is_valid:
                instance = AIInteractionMetadata(**data)
                if temperature is not None:
                    assert instance.temperature == temperature
            else:
                with pytest.raises(ValidationError):
                    AIInteractionMetadata(**data)

        @pytest.mark.parametrize(
            "language,is_valid",
            [
                ("en", True),
                ("es", True),
                ("fr", True),
                ("zh", True),
                ("ar", True),
                ("de", False),
                ("", False),
            ],
        )
        def test_language_validation(self, language, is_valid):
            """Test language must be from allowed list."""
            data = {
                "model": "test-model",
                "tokensUsed": 100,
                "processingTime": 100,
                "language": language,
                "responseFormat": "text",
            }

            if is_valid:
                instance = AIInteractionMetadata(**data)
                assert instance.language == language
            else:
                with pytest.raises(ValidationError):
                    AIInteractionMetadata(**data)

        @pytest.mark.parametrize(
            "response_format,is_valid",
            [
                ("text", True),
                ("markdown", True),
                ("json", True),
                ("html", False),
                ("", False),
            ],
        )
        def test_response_format_validation(self, response_format, is_valid):
            """Test response_format must be from allowed list."""
            data = {
                "model": "test-model",
                "tokensUsed": 100,
                "processingTime": 100,
                "language": "en",
                "responseFormat": response_format,
            }

            if is_valid:
                instance = AIInteractionMetadata(**data)
                assert instance.response_format == response_format
            else:
                with pytest.raises(ValidationError):
                    AIInteractionMetadata(**data)

    class TestOptionalFields:
        """Test optional fields."""

        def test_optional_fields_can_be_none(self):
            """Test optional fields can be None."""
            data = {
                "model": "test-model",
                "tokensUsed": 100,
                "processingTime": 100,
                "language": "en",
                "responseFormat": "text",
            }

            instance = AIInteractionMetadata(**data)
            assert instance.prompt_tokens is None
            assert instance.completion_tokens is None
            assert instance.confidence is None
            assert instance.temperature is None

    class TestAliasBehavior:
        """Test field aliases work correctly."""

        def test_aliases_work_with_field_names(self):
            """Test using Python field names."""
            instance = AIInteractionMetadata(
                model="test",
                tokens_used=100,
                prompt_tokens=50,
                completion_tokens=50,
                processing_time=100,
                language="en",
                response_format="text",
            )
            assert instance.tokens_used == 100

        def test_aliases_work_with_alias_names(self, valid_metadata_data):
            """Test using JSON alias names."""
            instance = AIInteractionMetadata(**valid_metadata_data)
            assert instance.tokens_used == valid_metadata_data["tokensUsed"]

    class TestSerialization:
        """Test JSON serialization/deserialization."""

        def test_model_dump(self, valid_metadata_object):
            """Test model_dump works correctly."""
            dumped = valid_metadata_object.model_dump()
            assert isinstance(dumped, dict)
            assert dumped["model"] == "claude-3-5-sonnet"
            # Without by_alias=True, uses snake_case field names
            assert "tokens_used" in dumped

        def test_model_dump_by_alias(self, valid_metadata_object):
            """Test model_dump with by_alias=True."""
            dumped = valid_metadata_object.model_dump(by_alias=True)
            assert "tokensUsed" in dumped
            assert "tokens_used" not in dumped

        def test_model_dump_json(self, valid_metadata_object):
            """Test model_dump_json works correctly."""
            json_str = valid_metadata_object.model_dump_json(by_alias=True)
            parsed = json.loads(json_str)
            assert parsed["model"] == "claude-3-5-sonnet"
            # model_dump_json uses aliases by default in Pydantic v2
            assert "tokensUsed" in parsed


# ============================================================================
# AIInteractionContext Tests
# ============================================================================
class TestAIInteractionContext:
    """Test suite for AIInteractionContext schema."""

    class TestPatternValidation:
        """Test regex pattern validation."""

        @pytest.mark.parametrize(
            "field,attr_name,value,is_valid",
            [
                ("courseId", "course_id", "crs_english_101", True),
                ("courseId", "course_id", "crs_123abc", True),
                ("courseId", "course_id", "invalid_id", False),
                ("resourceId", "resource_id", "res_grammar_123", True),
                ("resourceId", "resource_id", "res_abc123", True),
                ("resourceId", "resource_id", "invalid", False),
                ("moduleId", "module_id", "mod_grammar_1", True),
                ("moduleId", "module_id", "mod_123", True),
                ("moduleId", "module_id", "invalid", False),
                ("lessonId", "lesson_id", "les_present_perfect", True),
                ("lessonId", "lesson_id", "les_123", True),
                ("lessonId", "lesson_id", "invalid", False),
                ("previousQueryId", "previous_query_id", "aiq_previous123", True),
                ("previousQueryId", "previous_query_id", "aiq_123", True),
                ("previousQueryId", "previous_query_id", "invalid", False),
                ("sessionId", "session_id", "ai_sesh_xyz789", True),
                ("sessionId", "session_id", "ai_sesh_123", True),
                ("sessionId", "session_id", "invalid", False),
            ],
        )
        def test_pattern_validation(self, field, attr_name, value, is_valid):
            """Test pattern validation for ID fields."""
            data = {field: value}

            if is_valid:
                instance = AIInteractionContext(**data)
                assert getattr(instance, attr_name) == value
            else:
                with pytest.raises(ValidationError):
                    AIInteractionContext(**data)

        @pytest.mark.parametrize(
            "page_number,is_valid",
            [
                (1, True),
                (100, True),
                (0, False),
                (-1, False),
            ],
        )
        def test_page_number_validation(self, page_number, is_valid):
            """Test page_number must be >= 1."""
            data = {"pageNumber": page_number}

            if is_valid:
                instance = AIInteractionContext(**data)
                assert instance.page_number == page_number
            else:
                with pytest.raises(ValidationError):
                    AIInteractionContext(**data)

        def test_selected_text_max_length(self):
            """Test selected_text max_length constraint."""
            long_text = "a" * 1001

            with pytest.raises(ValidationError):
                AIInteractionContext(selectedText=long_text)

    class TestOptionalFields:
        """Test all fields are optional."""

        def test_empty_context(self):
            """Test context can be empty."""
            instance = AIInteractionContext()
            assert instance.course_id is None
            assert instance.resource_id is None
            assert instance.page_number is None

    class TestSerialization:
        """Test JSON serialization/deserialization."""

        def test_model_dump(self, valid_context_object):
            """Test model_dump works correctly."""
            dumped = valid_context_object.model_dump()
            assert isinstance(dumped, dict)
            assert dumped["course_id"] == "crs_english_101"
            assert "selectedText" not in dumped

        def test_model_dump_by_alias(self, valid_context_object):
            """Test model_dump with by_alias=True."""
            dumped = valid_context_object.model_dump(by_alias=True)
            assert "courseId" in dumped
            assert "selectedText" in dumped


# ============================================================================
# AIInteractionSource Tests
# ============================================================================
class TestAIInteractionSource:
    """Test suite for AIInteractionSource schema."""

    class TestFieldValidation:
        """Test field validation."""

        def test_valid_source(self, valid_source_data):
            """Test valid source data."""
            instance = AIInteractionSource(**valid_source_data)
            assert instance.resource_id == "res_grammar_123"
            assert instance.title == "English Grammar Guide"
            assert instance.relevance == 0.95

        @pytest.mark.parametrize(
            "resource_id,is_valid",
            [
                ("res_grammar_123", True),
                ("res_abc123", True),
                ("invalid", False),
            ],
        )
        def test_resource_id_pattern(self, resource_id, is_valid):
            """Test resource_id pattern validation."""
            data = {
                "resourceId": resource_id,
                "title": "Test Title",
                "relevance": 0.5,
            }

            if is_valid:
                instance = AIInteractionSource(**data)
                assert instance.resource_id == resource_id
            else:
                with pytest.raises(ValidationError):
                    AIInteractionSource(**data)

        @pytest.mark.parametrize(
            "relevance,is_valid",
            [
                (0, True),
                (0.5, True),
                (1, True),
                (-0.1, False),
                (1.1, False),
            ],
        )
        def test_relevance_validation(self, relevance, is_valid):
            """Test relevance must be between 0 and 1."""
            data = {
                "resourceId": "res_test_123",
                "title": "Test",
                "relevance": relevance,
            }

            if is_valid:
                instance = AIInteractionSource(**data)
                assert instance.relevance == relevance
            else:
                with pytest.raises(ValidationError):
                    AIInteractionSource(**data)

        def test_title_max_length(self):
            """Test title max_length constraint."""
            long_title = "a" * 301

            with pytest.raises(ValidationError):
                AIInteractionSource(
                    resourceId="res_test_123", title=long_title, relevance=0.5
                )

        def test_url_validation(self):
            """Test URL validation."""
            data = {
                "resourceId": "res_test_123",
                "title": "Test",
                "relevance": 0.5,
                "url": "https://valid-url.com",
            }

            instance = AIInteractionSource(**data)
            assert isinstance(instance.url, HttpUrl)

            # Invalid URL
            with pytest.raises(ValidationError):
                AIInteractionSource(
                    resourceId="res_test_123",
                    title="Test",
                    relevance=0.5,
                    url="not-a-url",
                )

    class TestSerialization:
        """Test JSON serialization/deserialization."""

        def test_model_dump(self, valid_source_object):
            """Test model_dump works correctly."""
            dumped = valid_source_object.model_dump()
            assert isinstance(dumped, dict)
            assert dumped["resource_id"] == "res_grammar_123"
            assert dumped["relevance"] == 0.95

        def test_model_dump_by_alias(self, valid_source_object):
            """Test model_dump with by_alias=True."""
            dumped = valid_source_object.model_dump(by_alias=True)
            assert "resourceId" in dumped
            assert "pageNumber" in dumped


# ============================================================================
# AIInteractionFeedback Tests
# ============================================================================
class TestAIInteractionFeedback:
    """Test suite for AIInteractionFeedback schema."""

    class TestFieldValidation:
        """Test field validation."""

        @pytest.mark.parametrize(
            "rating,is_valid",
            [
                (1, True),
                (3, True),
                (5, True),
                (None, True),
                (0, False),
                (6, False),
            ],
        )
        def test_rating_validation(self, rating, is_valid):
            """Test rating must be between 1 and 5."""
            data = {"wasHelpful": True}
            if rating is not None:
                data["rating"] = rating

            if is_valid:
                instance = AIInteractionFeedback(**data)
                if rating is not None:
                    assert instance.rating == rating
            else:
                with pytest.raises(ValidationError):
                    AIInteractionFeedback(**data)

        @pytest.mark.parametrize(
            "reported_issue,is_valid",
            [
                ("incorrect", True),
                ("incomplete", True),
                ("offensive", True),
                ("unclear", True),
                ("other", True),
                (None, True),
                ("invalid", False),
            ],
        )
        def test_reported_issue_validation(self, reported_issue, is_valid):
            """Test reported_issue must be from allowed list."""
            data = {"wasHelpful": True}
            if reported_issue is not None:
                data["reportedIssue"] = reported_issue

            if is_valid:
                instance = AIInteractionFeedback(**data)
                if reported_issue is not None:
                    assert instance.reported_issue == reported_issue
            else:
                with pytest.raises(ValidationError):
                    AIInteractionFeedback(**data)

        def test_comment_max_length(self):
            """Test comment max_length constraint."""
            long_comment = "a" * 501

            with pytest.raises(ValidationError):
                AIInteractionFeedback(wasHelpful=True, comment=long_comment)

    class TestDefaultValues:
        """Test default values."""

        def test_was_helpful_default_false(self):
            """Test was_helpful defaults to False."""
            instance = AIInteractionFeedback()
            assert instance.was_helpful is False

    class TestOptionalFields:
        """Test optional fields."""

        def test_all_fields_optional(self):
            """Test all fields are optional."""
            instance = AIInteractionFeedback()
            assert instance.rating is None
            assert instance.was_helpful is False
            assert instance.comment is None
            assert instance.reported_issue is None
            assert instance.submitted_at is None

    class TestSerialization:
        """Test JSON serialization/deserialization."""

        def test_model_dump(self, valid_feedback_object):
            """Test model_dump works correctly."""
            dumped = valid_feedback_object.model_dump()
            assert isinstance(dumped, dict)
            assert dumped["rating"] == 5
            assert dumped["was_helpful"] is True

        def test_model_dump_by_alias(self, valid_feedback_object):
            """Test model_dump with by_alias=True."""
            dumped = valid_feedback_object.model_dump(by_alias=True)
            assert "wasHelpful" in dumped
            assert "submittedAt" in dumped


# ============================================================================
# AIInteraction Tests
# ============================================================================
class TestAIInteraction:
    """Test suite for AIInteraction schema."""

    class TestFieldValidation:
        """Test field validation."""

        def test_valid_interaction(self, valid_interaction_data):
            """Test valid interaction data."""
            instance = AIInteraction(**valid_interaction_data)
            assert instance.id == "ai_int_abc123def"
            assert (
                instance.query
                == "What is the difference between present perfect and past simple?"
            )

        @pytest.mark.parametrize(
            "id_value,is_valid",
            [
                ("ai_int_abc123def", True),
                ("ai_int_123abc", True),
                ("invalid", False),
            ],
        )
        def test_id_pattern(self, id_value, is_valid, valid_interaction_data):
            """Test id pattern validation."""
            data = valid_interaction_data.copy()
            data["id"] = id_value

            if is_valid:
                instance = AIInteraction(**data)
                assert instance.id == id_value
            else:
                with pytest.raises(ValidationError):
                    AIInteraction(**data)

        @pytest.mark.parametrize(
            "query,is_valid",
            [
                ("Short query", True),
                ("a" * 2000, True),
                ("", False),
                ("a" * 2001, False),
            ],
        )
        def test_query_length_constraints(
            self, query, is_valid, valid_interaction_data
        ):
            """Test query min_length and max_length."""
            data = valid_interaction_data.copy()
            data["query"] = query

            if is_valid:
                instance = AIInteraction(**data)
                assert instance.query == query
            else:
                with pytest.raises(ValidationError):
                    AIInteraction(**data)

        def test_response_max_length(self, valid_interaction_data):
            """Test response max_length constraint."""
            long_response = "a" * 10001
            data = valid_interaction_data.copy()
            data["response"] = long_response

            with pytest.raises(ValidationError):
                AIInteraction(**data)

        def test_sources_max_length(self, valid_source_data, valid_interaction_data):
            """Test sources list cannot exceed 50 items."""
            sources = [valid_source_data.copy() for _ in range(51)]
            data = valid_interaction_data.copy()
            data["sources"] = sources

            with pytest.raises(ValidationError) as exc_info:
                AIInteraction(**data)

            error_msg = str(exc_info.value)
            assert "Sources list cannot exceed 50 items" in error_msg

        def test_suggestions_max_length(self, valid_interaction_data):
            """Test suggestions list cannot exceed 20 items."""
            suggestions = [f"Suggestion {i}" for i in range(21)]
            data = valid_interaction_data.copy()
            data["suggestions"] = suggestions

            with pytest.raises(ValidationError) as exc_info:
                AIInteraction(**data)

            error_msg = str(exc_info.value)
            assert "Suggestions list cannot exceed 20 items" in error_msg

        def test_suggestion_item_max_length(self, valid_interaction_data):
            """Test each suggestion must be at most 200 characters."""
            long_suggestion = "a" * 201
            data = valid_interaction_data.copy()
            data["suggestions"] = [long_suggestion]

            with pytest.raises(ValidationError) as exc_info:
                AIInteraction(**data)

            error_msg = str(exc_info.value)
            assert "Each suggestion must be at most 200 characters" in error_msg

    class TestNestedModels:
        """Test nested models."""

        def test_nested_metadata(self, valid_interaction_data, valid_metadata_data):
            """Test nested metadata validation."""
            instance = AIInteraction(**valid_interaction_data)
            assert isinstance(instance.metadata, AIInteractionMetadata)
            assert instance.metadata.model == valid_metadata_data["model"]

        def test_nested_context(self, valid_interaction_data):
            """Test nested context validation."""
            instance = AIInteraction(**valid_interaction_data)
            assert isinstance(instance.context, AIInteractionContext)
            assert instance.context.course_id == "crs_english_101"

        def test_invalid_nested_metadata(self, valid_interaction_data):
            """Test nested metadata validation error propagates."""
            data = valid_interaction_data.copy()
            data["metadata"]["confidence"] = 1.5  # Invalid confidence

            with pytest.raises(ValidationError) as exc_info:
                AIInteraction(**data)

            errors = exc_info.value.errors()
            assert any("metadata" in str(error["loc"]) for error in errors)

        def test_sources_list_validation(
            self, valid_source_data, valid_interaction_data
        ):
            """Test sources list validation."""
            data = valid_interaction_data.copy()
            data["sources"] = [valid_source_data]

            instance = AIInteraction(**data)
            assert len(instance.sources) == 1
            assert isinstance(instance.sources[0], AIInteractionSource)

        def test_suggestions_list(self, valid_interaction_data):
            """Test suggestions list."""
            data = valid_interaction_data.copy()
            data["suggestions"] = ["Question 1", "Question 2"]

            instance = AIInteraction(**data)
            assert instance.suggestions == ["Question 1", "Question 2"]

    class TestAliasBehavior:
        """Test field aliases work correctly."""

        def test_aliases_work_with_field_names(self, valid_interaction_data):
            """Test using Python field names."""
            instance = AIInteraction(
                id=valid_interaction_data["id"],
                user_id=valid_interaction_data["userId"],
                session_id=valid_interaction_data["sessionId"],
                query=valid_interaction_data["query"],
                response=valid_interaction_data["response"],
                metadata=AIInteractionMetadata(**valid_interaction_data["metadata"]),
                created_at=valid_interaction_data["createdAt"],
            )
            assert instance.user_id == valid_interaction_data["userId"]

        def test_aliases_work_with_alias_names(self, valid_interaction_data):
            """Test using JSON alias names."""
            instance = AIInteraction(**valid_interaction_data)
            assert instance.user_id == valid_interaction_data["userId"]

    class TestSerialization:
        """Test JSON serialization/deserialization."""

        def test_model_dump(self, valid_interaction_object):
            """Test model_dump works correctly."""
            dumped = valid_interaction_object.model_dump()
            assert isinstance(dumped, dict)
            assert dumped["id"] == "ai_int_abc123def"
            assert "user_id" in dumped

        def test_model_dump_by_alias(self, valid_interaction_object):
            """Test model_dump with by_alias=True."""
            dumped = valid_interaction_object.model_dump(by_alias=True)
            assert "userId" in dumped
            assert "sessionId" in dumped
            assert "createdAt" in dumped

        def test_model_dump_json(self, valid_interaction_object):
            """Test model_dump_json works correctly."""
            json_str = valid_interaction_object.model_dump_json(by_alias=True)
            parsed = json.loads(json_str)
            assert parsed["id"] == "ai_int_abc123def"
            # model_dump_json uses aliases by default in Pydantic v2
            assert "createdAt" in parsed

        def test_model_validate_json(self, valid_interaction_data):
            """Test creating model from JSON string."""
            json_data = json.loads(json.dumps(valid_interaction_data, default=str))
            json_str = json.dumps(json_data)

            instance = AIInteraction.model_validate_json(json_str)
            assert instance.id == valid_interaction_data["id"]


# ============================================================================
# AIConversationSession Tests
# ============================================================================
class TestAIConversationSession:
    """Test suite for AIConversationSession schema."""

    class TestFieldValidation:
        """Test field validation."""

        def test_valid_session(self, valid_session_data):
            """Test valid session data."""
            instance = AIConversationSession(**valid_session_data)
            assert instance.id == "ai_sesh_xyz789"
            assert instance.status == "active"

        @pytest.mark.parametrize(
            "status,is_valid",
            [
                ("active", True),
                ("expired", True),
                ("closed", True),
                ("invalid", False),
            ],
        )
        def test_status_validation(self, status, is_valid, valid_session_data):
            """Test status must be from allowed list."""
            data = valid_session_data.copy()
            data["status"] = status

            if is_valid:
                instance = AIConversationSession(**data)
                assert instance.status == status
            else:
                with pytest.raises(ValidationError):
                    AIConversationSession(**data)

        @pytest.mark.parametrize(
            "field,value,is_valid",
            [
                ("totalInteractions", 0, True),
                ("totalInteractions", 100, True),
                ("totalInteractions", -1, False),
                ("totalTokensUsed", 0, True),
                ("totalTokensUsed", -1, False),
                ("averageResponseTime", 0, True),
                ("averageResponseTime", 1000, True),
                ("averageResponseTime", None, True),
                ("averageResponseTime", -1, False),
            ],
        )
        def test_numeric_fields(self, field, value, is_valid, valid_session_data):
            """Test numeric field constraints."""
            data = valid_session_data.copy()
            data[field] = value

            if is_valid:
                instance = AIConversationSession(**data)
                if value is not None:
                    attr_name = (
                        field.replace("Interactions", "_interactions")
                        .replace("TokensUsed", "_tokens_used")
                        .replace("ResponseTime", "_response_time")
                    )
                    assert getattr(instance, attr_name) == value
            else:
                with pytest.raises(ValidationError):
                    AIConversationSession(**data)

    class TestModelValidators:
        """Test model-level validators."""

        def test_last_activity_after_started(self, valid_session_data):
            """Test last_activity_at must be after started_at."""
            data = valid_session_data.copy()
            data["lastActivityAt"] = datetime(
                2024, 3, 20, 13, 30, 0
            )  # Before started_at

            with pytest.raises(ValidationError) as exc_info:
                AIConversationSession(**data)

            error_msg = str(exc_info.value)
            assert "last_activity_at must be after started_at" in error_msg

        def test_valid_activity_times(self, valid_session_data):
            """Test valid activity times pass validation."""
            instance = AIConversationSession(**valid_session_data)
            assert instance.last_activity_at > instance.started_at

    class TestDefaultValues:
        """Test default values."""

        def test_total_interactions_default(self, valid_session_data):
            """Test total_interactions defaults to 0."""
            data = valid_session_data.copy()
            del data["totalInteractions"]

            instance = AIConversationSession(**data)
            assert instance.total_interactions == 0

        def test_total_tokens_used_default(self, valid_session_data):
            """Test total_tokens_used defaults to 0."""
            data = valid_session_data.copy()
            del data["totalTokensUsed"]

            instance = AIConversationSession(**data)
            assert instance.total_tokens_used == 0

    class TestAliasBehavior:
        """Test field aliases work correctly."""

        def test_aliases_work_with_field_names(self, valid_session_data):
            """Test using Python field names."""
            instance = AIConversationSession(
                id=valid_session_data["id"],
                user_id=valid_session_data["userId"],
                course_id=valid_session_data["courseId"],
                started_at=valid_session_data["startedAt"],
                last_activity_at=valid_session_data["lastActivityAt"],
                total_interactions=valid_session_data["totalInteractions"],
                total_tokens_used=valid_session_data["totalTokensUsed"],
                status=valid_session_data["status"],
            )
            assert instance.user_id == valid_session_data["userId"]

    class TestSerialization:
        """Test JSON serialization/deserialization."""

        def test_model_dump(self, valid_session_object):
            """Test model_dump works correctly."""
            dumped = valid_session_object.model_dump()
            assert isinstance(dumped, dict)
            assert dumped["id"] == "ai_sesh_xyz789"
            assert "user_id" in dumped

        def test_model_dump_by_alias(self, valid_session_object):
            """Test model_dump with by_alias=True."""
            dumped = valid_session_object.model_dump(by_alias=True)
            assert "userId" in dumped
            assert "courseId" in dumped


# ============================================================================
# AIUsageStats Tests
# ============================================================================
class TestAIUsageStats:
    """Test suite for AIUsageStats schema."""

    class TestFieldValidation:
        """Test field validation."""

        def test_valid_stats(self, valid_usage_stats_data):
            """Test valid usage statistics."""
            instance = AIUsageStats(**valid_usage_stats_data)
            assert instance.total_queries == 125
            assert instance.helpful_rate == 0.92

        @pytest.mark.parametrize(
            "field,value,is_valid",
            [
                ("totalQueries", 0, True),
                ("totalQueries", -1, False),
                ("totalTokensUsed", 0, True),
                ("totalTokensUsed", -1, False),
                ("averageResponseTime", 0, True),
                ("averageResponseTime", -1, False),
                ("uniqueSessions", 0, True),
                ("uniqueSessions", -1, False),
                ("helpfulRate", 0, True),
                ("helpfulRate", 0.5, True),
                ("helpfulRate", 1, True),
                ("helpfulRate", None, True),
                ("helpfulRate", -0.1, False),
                ("helpfulRate", 1.1, False),
            ],
        )
        def test_numeric_fields(self, field, value, is_valid, valid_usage_stats_data):
            """Test numeric field constraints."""
            data = valid_usage_stats_data.copy()
            data[field] = value

            if is_valid:
                instance = AIUsageStats(**data)
                if value is not None:
                    attr_name = (
                        field.replace("Queries", "_queries")
                        .replace("TokensUsed", "_tokens_used")
                        .replace("ResponseTime", "_response_time")
                        .replace("Sessions", "_sessions")
                        .replace("Rate", "_rate")
                    )
                    assert getattr(instance, attr_name) == value
            else:
                with pytest.raises(ValidationError):
                    AIUsageStats(**data)

        def test_top_topics_max_length(self):
            """Test top_topics max_length constraint."""
            topics = ["topic"] * 11

            with pytest.raises(ValidationError):
                AIUsageStats(
                    periodStart=datetime.now(),
                    periodEnd=datetime.now() + timedelta(days=1),
                    totalQueries=100,
                    totalTokensUsed=1000,
                    averageResponseTime=100,
                    uniqueSessions=10,
                    topTopics=topics,
                )

    class TestModelValidators:
        """Test model-level validators."""

        def test_period_start_before_end(self, valid_usage_stats_data):
            """Test period_start must be before period_end."""
            data = valid_usage_stats_data.copy()
            data["periodStart"] = datetime(2024, 4, 1)
            data["periodEnd"] = datetime(2024, 3, 31)

            with pytest.raises(ValidationError) as exc_info:
                AIUsageStats(**data)

            error_msg = str(exc_info.value)
            assert "period_start must be before period_end" in error_msg

        def test_valid_period(self, valid_usage_stats_data):
            """Test valid period passes validation."""
            instance = AIUsageStats(**valid_usage_stats_data)
            assert instance.period_start < instance.period_end

    class TestOptionalFields:
        """Test optional fields."""

        def test_optional_fields_can_be_none(self):
            """Test optional fields can be None."""
            data = {
                "periodStart": datetime.now(),
                "periodEnd": datetime.now() + timedelta(days=1),
                "totalQueries": 100,
                "totalTokensUsed": 1000,
                "averageResponseTime": 100,
                "uniqueSessions": 10,
            }

            instance = AIUsageStats(**data)
            assert instance.user_id is None
            assert instance.helpful_rate is None

    class TestSerialization:
        """Test JSON serialization/deserialization."""

        def test_model_dump(self, valid_usage_stats_object):
            """Test model_dump works correctly."""
            dumped = valid_usage_stats_object.model_dump()
            assert isinstance(dumped, dict)
            assert dumped["total_queries"] == 125

        def test_model_dump_by_alias(self, valid_usage_stats_object):
            """Test model_dump with by_alias=True."""
            dumped = valid_usage_stats_object.model_dump(by_alias=True)
            assert "userId" in dumped
            assert "totalQueries" in dumped


# ============================================================================
# AIInteractionListResponse Tests
# ============================================================================
class TestAIInteractionListResponse:
    """Test suite for AIInteractionListResponse schema."""

    def test_valid_response(self, valid_interaction_data):
        """Test valid list response."""
        pagination = Pagination(
            page=1, limit=20, totalPages=5, totalItems=97, hasNext=True, hasPrev=False
        )

        response = AIInteractionListResponse(
            success=True,
            data=[AIInteraction(**valid_interaction_data)],
            pagination=pagination,
        )

        assert response.success is True
        assert len(response.data) == 1
        assert response.pagination.page == 1

    def test_empty_data_list(self):
        """Test response with empty data list."""
        pagination = Pagination(
            page=1, limit=20, totalPages=0, totalItems=0, hasNext=False, hasPrev=False
        )

        response = AIInteractionListResponse(
            success=True, data=[], pagination=pagination
        )

        assert response.data == []

    def test_user_stats_optional(self, valid_interaction_data, valid_usage_stats_data):
        """Test user_stats is optional."""
        pagination = Pagination(
            page=1, limit=20, totalPages=1, totalItems=1, hasNext=False, hasPrev=False
        )

        response = AIInteractionListResponse(
            success=True,
            data=[AIInteraction(**valid_interaction_data)],
            pagination=pagination,
            userStats=AIUsageStats(**valid_usage_stats_data),
        )

        assert response.user_stats.total_queries == 125

    def test_model_dump(self):
        """Test model_dump works correctly."""
        pagination = Pagination(
            page=1, limit=20, totalPages=1, totalItems=1, hasNext=False, hasPrev=False
        )
        response = AIInteractionListResponse(
            success=True, data=[], pagination=pagination
        )

        dumped = response.model_dump()
        assert dumped["success"] is True
        assert "user_stats" in dumped


# ============================================================================
# AIFeedbackRequest Tests
# ============================================================================
class TestAIFeedbackRequest:
    """Test suite for AIFeedbackRequest schema."""

    class TestFieldValidation:
        """Test field validation."""

        def test_valid_request(self, valid_feedback_request_data):
            """Test valid feedback request."""
            instance = AIFeedbackRequest(**valid_feedback_request_data)
            assert instance.interaction_id == "ai_int_abc123def"
            assert instance.was_helpful is True

        @pytest.mark.parametrize(
            "interaction_id,is_valid",
            [
                ("ai_int_abc123def", True),
                ("ai_int_123", True),
                ("invalid", False),
            ],
        )
        def test_interaction_id_pattern(
            self, interaction_id, is_valid, valid_feedback_request_data
        ):
            """Test interaction_id pattern validation."""
            data = valid_feedback_request_data.copy()
            data["interactionId"] = interaction_id

            if is_valid:
                instance = AIFeedbackRequest(**data)
                assert instance.interaction_id == interaction_id
            else:
                with pytest.raises(ValidationError):
                    AIFeedbackRequest(**data)

        @pytest.mark.parametrize(
            "rating,is_valid",
            [
                (1, True),
                (5, True),
                (None, True),
                (0, False),
                (6, False),
            ],
        )
        def test_rating_validation(self, rating, is_valid, valid_feedback_request_data):
            """Test rating must be between 1 and 5."""
            data = valid_feedback_request_data.copy()
            if rating is not None:
                data["rating"] = rating
            else:
                del data["rating"]

            if is_valid:
                instance = AIFeedbackRequest(**data)
                if rating is not None:
                    assert instance.rating == rating
            else:
                with pytest.raises(ValidationError):
                    AIFeedbackRequest(**data)

        @pytest.mark.parametrize(
            "reported_issue,is_valid",
            [
                ("incorrect", True),
                ("incomplete", True),
                (None, True),
                ("invalid", False),
            ],
        )
        def test_reported_issue_validation(
            self, reported_issue, is_valid, valid_feedback_request_data
        ):
            """Test reported_issue must be from allowed list."""
            data = valid_feedback_request_data.copy()
            if reported_issue is not None:
                data["reportedIssue"] = reported_issue
            else:
                data["reportedIssue"] = None

            if is_valid:
                instance = AIFeedbackRequest(**data)
                if reported_issue is not None:
                    assert instance.reported_issue == reported_issue
            else:
                with pytest.raises(ValidationError):
                    AIFeedbackRequest(**data)

    class TestRequiredFields:
        """Test required fields."""

        def test_was_helpful_required(self):
            """Test was_helpful is required."""
            data = {"interactionId": "ai_int_abc123def"}

            with pytest.raises(ValidationError):
                AIFeedbackRequest(**data)

    class TestSerialization:
        """Test JSON serialization/deserialization."""

        def test_model_dump(self, valid_feedback_request_object):
            """Test model_dump works correctly."""
            dumped = valid_feedback_request_object.model_dump()
            assert isinstance(dumped, dict)
            assert dumped["interaction_id"] == "ai_int_abc123def"
            assert dumped["was_helpful"] is True

        def test_model_dump_by_alias(self, valid_feedback_request_object):
            """Test model_dump with by_alias=True."""
            dumped = valid_feedback_request_object.model_dump(by_alias=True)
            assert "interactionId" in dumped
            assert "wasHelpful" in dumped


# ============================================================================
# AIInteractionFilterParams Tests
# ============================================================================
class TestAIInteractionFilterParams:
    """Test suite for AIInteractionFilterParams schema."""

    class TestFieldValidation:
        """Test field validation."""

        def test_default_values(self):
            """Test default values."""
            params = AIInteractionFilterParams()
            assert params.page == 1
            assert params.limit == 20

        @pytest.mark.parametrize(
            "page,is_valid",
            [
                (1, True),
                (10, True),
                (0, False),
                (-1, False),
            ],
        )
        def test_page_validation(self, page, is_valid):
            """Test page must be >= 1."""
            if is_valid:
                params = AIInteractionFilterParams(page=page)
                assert params.page == page
            else:
                with pytest.raises(ValidationError):
                    AIInteractionFilterParams(page=page)

        @pytest.mark.parametrize(
            "limit,is_valid",
            [
                (1, True),
                (20, True),
                (100, True),
                (0, False),
                (101, False),
            ],
        )
        def test_limit_validation(self, limit, is_valid):
            """Test limit must be between 1 and 100."""
            if is_valid:
                params = AIInteractionFilterParams(limit=limit)
                assert params.limit == limit
            else:
                with pytest.raises(ValidationError):
                    AIInteractionFilterParams(limit=limit)

        @pytest.mark.parametrize(
            "confidence,is_valid",
            [
                (0, True),
                (0.5, True),
                (1, True),
                (None, True),
                (-0.1, False),
                (1.1, False),
            ],
        )
        def test_min_confidence_validation(self, confidence, is_valid):
            """Test min_confidence must be between 0 and 1."""
            if is_valid:
                params = AIInteractionFilterParams(minConfidence=confidence)
                if confidence is not None:
                    assert params.min_confidence == confidence
            else:
                with pytest.raises(ValidationError):
                    AIInteractionFilterParams(minConfidence=confidence)

        @pytest.mark.parametrize(
            "field,value,is_valid",
            [
                ("userId", "usr_12345abcde", True),
                ("userId", "invalid", False),
                ("sessionId", "ai_sesh_xyz789", True),
                ("sessionId", "invalid", False),
                ("courseId", "crs_english_101", True),
                ("courseId", "invalid", False),
            ],
        )
        def test_id_patterns(self, field, value, is_valid):
            """Test ID field pattern validation."""
            data = {field: value}

            if is_valid:
                params = AIInteractionFilterParams(**data)
                attr_name = field.replace("Id", "_id")
                assert getattr(params, attr_name) == value
            else:
                with pytest.raises(ValidationError):
                    AIInteractionFilterParams(**data)

    class TestModelValidators:
        """Test model-level validators."""

        def test_date_range_validation(self):
            """Test date range validation."""
            from_date = datetime(2024, 3, 1)
            to_date = datetime(2024, 1, 1)  # Invalid: to_date before from_date

            with pytest.raises(ValidationError) as exc_info:
                AIInteractionFilterParams(fromDate=from_date, toDate=to_date)

            error_msg = str(exc_info.value)
            assert "fromDate must be before toDate" in error_msg

        def test_valid_date_range(self):
            """Test valid date range."""
            from_date = datetime(2024, 1, 1)
            to_date = datetime(2024, 3, 1)

            params = AIInteractionFilterParams(fromDate=from_date, toDate=to_date)
            assert params.from_date == from_date
            assert params.to_date == to_date

    class TestSerialization:
        """Test JSON serialization/deserialization."""

        def test_model_dump(self):
            """Test model_dump works correctly."""
            params = AIInteractionFilterParams(page=2, limit=50)
            dumped = params.model_dump()
            assert dumped["page"] == 2
            assert dumped["limit"] == 50


# ============================================================================
# Edge Cases and Integration Tests
# ============================================================================
class TestEdgeCases:
    """Test edge cases and boundary conditions."""

    def test_unicode_in_queries(self):
        """Test Unicode characters in queries."""
        data = {
            "id": "ai_int_abc123def",
            "userId": "usr_12345abcde",
            "query": "¿Cuál es la diferencia entre presente perfecto y pasado simple? 🚀",
            "response": "El presente perfecto conecta acciones pasadas con el presente...",
            "metadata": {
                "model": "test",
                "tokensUsed": 100,
                "processingTime": 100,
                "language": "es",
                "responseFormat": "text",
            },
            "createdAt": datetime.now(),
        }

        instance = AIInteraction(**data)
        assert "🚀" in instance.query

    def test_very_long_session(self):
        """Test session with many interactions."""
        session = AIConversationSession(
            id="ai_sesh_xyz789",
            userId="usr_12345abcde",
            startedAt=datetime.now(),
            lastActivityAt=datetime.now(),
            totalInteractions=999999,
            totalTokensUsed=99999999,
            status="active",
        )

        assert session.total_interactions == 999999

    def test_extremely_long_query_at_boundary(self):
        """Test query at maximum length (2000 characters)."""
        query = "a" * 2000
        data = {
            "id": "ai_int_abc123def",
            "userId": "usr_12345abcde",
            "query": query,
            "response": "Short response",
            "metadata": {
                "model": "test",
                "tokensUsed": 100,
                "processingTime": 100,
                "language": "en",
                "responseFormat": "text",
            },
            "createdAt": datetime.now(),
        }

        instance = AIInteraction(**data)
        assert len(instance.query) == 2000

    def test_multiple_sources(self):
        """Test interaction with multiple sources."""
        sources = [
            {"resourceId": f"res_{i}", "title": f"Source {i}", "relevance": 0.5}
            for i in range(10)
        ]

        data = {
            "id": "ai_int_abc123def",
            "userId": "usr_12345abcde",
            "query": "Test query",
            "response": "Test response",
            "metadata": {
                "model": "test",
                "tokensUsed": 100,
                "processingTime": 100,
                "language": "en",
                "responseFormat": "text",
            },
            "sources": sources,
            "createdAt": datetime.now(),
        }

        instance = AIInteraction(**data)
        assert len(instance.sources) == 10

    def test_negative_timestamp(self):
        """Test handling of negative timestamps (should fail)."""
        data = {
            "id": "ai_int_abc123def",
            "userId": "usr_12345abcde",
            "query": "Test",
            "response": "Test",
            "metadata": {
                "model": "test",
                "tokensUsed": 100,
                "processingTime": -100,  # Negative processing time
                "language": "en",
                "responseFormat": "text",
            },
            "createdAt": datetime.now(),
        }

        with pytest.raises(ValidationError):
            AIInteraction(**data)

    def test_empty_string_for_required_field(self):
        """Test empty string for required field."""
        data = {
            "id": "ai_int_abc123def",
            "userId": "usr_12345abcde",
            "query": "",  # Empty query should fail
            "response": "Test response",
            "metadata": {
                "model": "test",
                "tokensUsed": 100,
                "processingTime": 100,
                "language": "en",
                "responseFormat": "text",
            },
            "createdAt": datetime.now(),
        }

        with pytest.raises(ValidationError):
            AIInteraction(**data)

    def test_null_values_for_optional_fields(self):
        """Test null values for optional fields are accepted."""
        data = {
            "id": "ai_int_abc123def",
            "userId": "usr_12345abcde",
            "query": "Test query",
            "response": "Test response",
            "metadata": {
                "model": "test",
                "tokensUsed": 100,
                "processingTime": 100,
                "language": "en",
                "responseFormat": "text",
            },
            "createdAt": datetime.now(),
            "sessionId": None,
            "context": None,
            "feedback": None,
        }

        instance = AIInteraction(**data)
        assert instance.session_id is None
        assert instance.context is None
        assert instance.feedback is None


# ============================================================================
# Error Message Tests
# ============================================================================
class TestErrorMessages:
    """Test validation error messages are clear."""

    def test_language_error_message(self):
        """Test language validation error message."""
        with pytest.raises(ValidationError) as exc_info:
            AIInteractionMetadata(
                model="test",
                tokensUsed=100,
                processingTime=100,
                language="de",
                responseFormat="text",
            )

        error_msg = str(exc_info.value)
        assert "Language must be one of:" in error_msg

    def test_status_error_message(self):
        """Test status validation error message."""
        with pytest.raises(ValidationError) as exc_info:
            AIConversationSession(
                id="ai_sesh_xyz",
                userId="usr_123",
                startedAt=datetime.now(),
                lastActivityAt=datetime.now(),
                status="invalid",
            )

        error_msg = str(exc_info.value)
        assert "Status must be one of:" in error_msg

    def test_confidence_error_message(self):
        """Test confidence validation error message."""
        with pytest.raises(ValidationError) as exc_info:
            AIInteractionMetadata(
                model="test",
                tokensUsed=100,
                processingTime=100,
                language="en",
                responseFormat="text",
                confidence=1.5,
            )

        error_msg = str(exc_info.value)
        assert "confidence" in error_msg.lower()

    def test_date_range_error_message(self):
        """Test date range validation error message."""
        with pytest.raises(ValidationError) as exc_info:
            AIInteractionFilterParams(
                fromDate=datetime(2024, 3, 1), toDate=datetime(2024, 1, 1)
            )

        error_msg = str(exc_info.value)
        assert "fromDate must be before toDate" in error_msg
