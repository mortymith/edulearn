"""
Comprehensive test suite for Resource Management Pydantic schemas
Generated: 2026-03-30
Test coverage includes:
- Resource
- ContentSection
- DownloadFormat
- ResourceMetadata
- ResourceDetail
- Review
- ResourceListResponse
- ResourceContribution
- ContributionData
- ResourceContributionResponse
- ResourceFilterParams
- AIQueryContext
- AIQueryRequest
- AIQuerySource
- AIQueryMetadata
- AIQueryData
- AIQueryResponse
- PaymentWebhookPayload
"""

import json
from datetime import datetime

import pytest
from app.schemas.resources import (
    AIQueryContext,
    AIQueryData,
    AIQueryMetadata,
    AIQueryRequest,
    AIQueryResponse,
    AIQuerySource,
    ContentSection,
    ContributionData,
    DownloadFormat,
    Pagination,
    PaymentWebhookPayload,
    Resource,
    ResourceContribution,
    ResourceContributionResponse,
    ResourceDetail,
    ResourceFilterParams,
    ResourceListResponse,
    ResourceMetadata,
    Review,
)
from pydantic import ValidationError


# =============================================================================
# Fixtures
# =============================================================================
@pytest.fixture
def valid_resource_data():
    """Provide valid Resource data."""
    return {
        "id": "res_grammar_123",
        "title": "English Grammar Mastery: Present Perfect",
        "description": "Comprehensive guide to present perfect tense with exercises",
        "type": "video",
        "educationLevel": "college",
        "examType": "TOEFL",
        "subject": "English Grammar",
        "courseId": "crs_english_101",
        "tags": ["grammar", "present-perfect", "intermediate"],
        "thumbnail": "https://cdn.edulearn.com/resources/thumbnails/grammar-123.jpg",
        "fileSize": 15728640,
        "duration": 15,
        "author": "Dr. Sarah Johnson",
        "version": "2.1.0",
        "createdAt": datetime(2024, 1, 15, 10, 30, 0),
        "updatedAt": datetime(2024, 2, 20, 14, 25, 0),
        "popularity": 15420,
        "rating": 4.7,
        "ratingCount": 325,
        "isBookmarked": True,
        "isDownloaded": False,
        "accessType": "premium",
        "difficulty": "intermediate",
        "language": "en",
    }


@pytest.fixture
def valid_content_section():
    """Provide valid ContentSection data."""
    return {
        "id": "sec_1",
        "title": "Introduction",
        "type": "section",
        "url": "https://cdn.edulearn.com/content/intro.html",
        "order": 0,
    }


@pytest.fixture
def valid_download_format():
    """Provide valid DownloadFormat data."""
    return {
        "format": "pdf",
        "size": 15728640,
        "url": "https://cdn.edulearn.com/resources/grammar-123.pdf",
    }


@pytest.fixture
def valid_review_data():
    """Provide valid Review data."""
    return {
        "id": "rev_abc123",
        "userId": "usr_12345abcde",
        "displayName": "John D.",
        "rating": 4,
        "comment": "Excellent resource! Very helpful.",
        "createdAt": datetime(2024, 2, 15, 10, 30, 0),
        "updatedAt": None,
        "helpfulCount": 12,
    }


@pytest.fixture
def valid_contribution_data():
    """Provide valid ResourceContribution data."""
    return {
        "title": "Advanced Calculus Exercises",
        "description": "Collection of advanced calculus exercises",
        "type": "exercise",
        "educationLevel": "college",
        "examType": "GRE",
        "subject": "Calculus",
        "tags": ["calculus", "derivatives", "limits"],
        "externalUrl": "https://example.com/calculus-exercises.pdf",
        "notes": "This is a collection of exercises for advanced calculus students",
        "license": "creative_commons",
    }


@pytest.fixture
def valid_ai_query_request():
    """Provide valid AIQueryRequest data."""
    return {
        "query": "Explain the difference between present perfect and past simple",
        "context": {
            "courseId": "crs_english_101",
            "resourceId": "res_grammar_123",
            "pageNumber": 45,
            "selectedText": "The present perfect tense connects past actions to the present",
            "previousQueryId": "aiq_previous123",
        },
        "language": "en",
        "responseFormat": "markdown",
        "includeSources": True,
        "stepByStep": True,
    }


@pytest.fixture
def valid_pagination():
    """Provide valid Pagination data."""
    return Pagination(
        page=1,
        limit=20,
        totalPages=5,
        totalItems=97,
        hasNext=True,
        hasPrev=False,
    )


# =============================================================================
# Resource Tests
# =============================================================================
class TestResource:
    """Test suite for Resource schema."""

    class TestFieldValidation:
        """Test field validation."""

        def test_valid_resource(self, valid_resource_data):
            """Test valid resource data."""
            instance = Resource(**valid_resource_data)
            assert instance.id == "res_grammar_123"
            assert instance.type == "video"

        @pytest.mark.parametrize(
            "resource_id,is_valid",
            [
                ("res_grammar_123", True),
                ("res_abc123", True),
                ("invalid", False),
                ("resource_123", False),
                ("", False),
            ],
        )
        def test_id_pattern(self, resource_id, is_valid, valid_resource_data):
            """Test resource_id pattern validation."""
            data = valid_resource_data.copy()
            data["id"] = resource_id

            if is_valid:
                instance = Resource(**data)
                assert instance.id == resource_id
            else:
                with pytest.raises(ValidationError):
                    Resource(**data)

        @pytest.mark.parametrize(
            "resource_type,is_valid",
            [
                ("video", True),
                ("pdf", True),
                ("quiz", True),
                ("exercise", True),
                ("interactive", True),
                ("audio", True),
                ("invalid", False),
                ("", False),
            ],
        )
        def test_type_validation(self, resource_type, is_valid, valid_resource_data):
            """Test resource type allowed values."""
            data = valid_resource_data.copy()
            data["type"] = resource_type

            if is_valid:
                instance = Resource(**data)
                assert instance.type == resource_type
            else:
                with pytest.raises(ValidationError):
                    Resource(**data)

        @pytest.mark.parametrize(
            "access_type,is_valid",
            [
                ("free", True),
                ("premium", True),
                ("enrolled_only", True),
                ("invalid", False),
                ("", False),
            ],
        )
        def test_access_type_validation(
            self, access_type, is_valid, valid_resource_data
        ):
            """Test access type allowed values."""
            data = valid_resource_data.copy()
            data["accessType"] = access_type

            if is_valid:
                instance = Resource(**data)
                assert instance.access_type == access_type
            else:
                with pytest.raises(ValidationError):
                    Resource(**data)

        @pytest.mark.parametrize(
            "difficulty,is_valid",
            [
                ("beginner", True),
                ("intermediate", True),
                ("advanced", True),
                ("expert", True),
                (None, True),
                ("invalid", False),
                ("", False),
            ],
        )
        def test_difficulty_validation(self, difficulty, is_valid, valid_resource_data):
            """Test difficulty allowed values."""
            data = valid_resource_data.copy()
            if difficulty is not None:
                data["difficulty"] = difficulty
            else:
                data.pop("difficulty", None)

            if is_valid:
                instance = Resource(**data)
                if difficulty is not None:
                    assert instance.difficulty == difficulty
            else:
                with pytest.raises(ValidationError):
                    Resource(**data)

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
        def test_language_validation(self, language, is_valid, valid_resource_data):
            """Test language allowed values."""
            data = valid_resource_data.copy()
            data["language"] = language

            if is_valid:
                instance = Resource(**data)
                assert instance.language == language
            else:
                with pytest.raises(ValidationError):
                    Resource(**data)

        @pytest.mark.parametrize(
            "rating,is_valid",
            [
                (0, True),
                (4.7, True),
                (5, True),
                (None, True),
                (-0.1, False),
                (5.1, False),
            ],
        )
        def test_rating_range(self, rating, is_valid, valid_resource_data):
            """Test rating must be between 0 and 5."""
            data = valid_resource_data.copy()
            if rating is not None:
                data["rating"] = rating
            else:
                data.pop("rating", None)

            if is_valid:
                instance = Resource(**data)
                if rating is not None:
                    assert instance.rating == rating
            else:
                with pytest.raises(ValidationError):
                    Resource(**data)

        def test_version_format(self, valid_resource_data):
            """Test version must follow semver format."""
            data = valid_resource_data.copy()
            data["version"] = "1.0"

            with pytest.raises(ValidationError):
                Resource(**data)

    class TestTagsValidation:
        """Test tags field validation."""

        def test_tags_cleaned_and_lowercased(self, valid_resource_data):
            """Test tags are stripped and lowercased."""
            data = valid_resource_data.copy()
            data["tags"] = ["  Grammar  ", "  Writing  "]

            instance = Resource(**data)
            assert instance.tags == ["grammar", "writing"]

        def test_tags_max_length(self, valid_resource_data):
            """Test tags max_length constraint."""
            data = valid_resource_data.copy()
            data["tags"] = ["tag"] * 21

            with pytest.raises(ValidationError):
                Resource(**data)

        def test_tags_empty_string(self, valid_resource_data):
            """Test tags cannot be empty."""
            data = valid_resource_data.copy()
            data["tags"] = ["valid", " "]

            with pytest.raises(ValidationError):
                Resource(**data)

        def test_tags_empty_list(self, valid_resource_data):
            """Test tags with empty list is valid."""
            data = valid_resource_data.copy()
            data["tags"] = []

            instance = Resource(**data)
            assert instance.tags == []

    class TestDefaultValues:
        """Test default values."""

        def test_version_default(self, valid_resource_data):
            """Test version defaults to 1.0.0."""
            data = valid_resource_data.copy()
            data.pop("version", None)

            instance = Resource(**data)
            assert instance.version == "1.0.0"

        def test_language_default(self, valid_resource_data):
            """Test language defaults to en."""
            data = valid_resource_data.copy()
            data.pop("language", None)

            instance = Resource(**data)
            assert instance.language == "en"

        def test_is_bookmarked_default(self, valid_resource_data):
            """Test is_bookmarked defaults to False."""
            data = valid_resource_data.copy()
            data.pop("isBookmarked", None)

            instance = Resource(**data)
            assert instance.is_bookmarked is False

        def test_is_downloaded_default(self, valid_resource_data):
            """Test is_downloaded defaults to False."""
            data = valid_resource_data.copy()
            data.pop("isDownloaded", None)

            instance = Resource(**data)
            assert instance.is_downloaded is False

        def test_popularity_default(self, valid_resource_data):
            """Test popularity defaults to 0."""
            data = valid_resource_data.copy()
            data.pop("popularity", None)

            instance = Resource(**data)
            assert instance.popularity == 0

        def test_rating_count_default(self, valid_resource_data):
            """Test rating_count defaults to 0."""
            data = valid_resource_data.copy()
            data.pop("ratingCount", None)

            instance = Resource(**data)
            assert instance.rating_count == 0

    class TestSerialization:
        """Test serialization methods."""

        def test_model_dump(self, valid_resource_data):
            """Test model_dump serialization."""
            instance = Resource(**valid_resource_data)
            dumped = instance.model_dump(by_alias=True)

            assert dumped["id"] == "res_grammar_123"
            assert "createdAt" in dumped

        def test_model_dump_json(self, valid_resource_data):
            """Test model_dump_json serialization."""
            instance = Resource(**valid_resource_data)
            json_str = instance.model_dump_json(by_alias=True)
            parsed = json.loads(json_str)

            assert parsed["id"] == "res_grammar_123"
            assert "createdAt" in parsed

        def test_model_dump_by_alias(self, valid_resource_data):
            """Test model_dump with by_alias=True."""
            instance = Resource(**valid_resource_data)
            dumped = instance.model_dump(by_alias=True)

            assert "educationLevel" in dumped
            assert "examType" in dumped
            assert "accessType" in dumped
            assert "courseId" in dumped

        def test_model_validate_json(self, valid_resource_data):
            """Test creating model from JSON string."""
            json_data = json.loads(json.dumps(valid_resource_data, default=str))
            json_str = json.dumps(json_data)

            instance = Resource.model_validate_json(json_str)
            assert instance.id == valid_resource_data["id"]

    class TestEdgeCases:
        """Test edge cases and boundary conditions."""

        def test_resource_with_max_length_title(self, valid_resource_data):
            """Test resource with maximum length title."""
            data = valid_resource_data.copy()
            data["title"] = "a" * 300

            instance = Resource(**data)
            assert len(instance.title) == 300

        def test_resource_with_over_max_length_title(self, valid_resource_data):
            """Test resource with over maximum length title."""
            data = valid_resource_data.copy()
            data["title"] = "a" * 301

            with pytest.raises(ValidationError):
                Resource(**data)

        def test_resource_with_max_length_description(self, valid_resource_data):
            """Test resource with maximum length description."""
            data = valid_resource_data.copy()
            data["description"] = "a" * 2000

            instance = Resource(**data)
            assert len(instance.description) == 2000

        def test_resource_with_unicode_characters(self, valid_resource_data):
            """Test Unicode characters in resource."""
            data = valid_resource_data.copy()
            data["title"] = "English Grammar 🚀"

            instance = Resource(**data)
            assert "🚀" in instance.title

        def test_resource_with_negative_file_size(self, valid_resource_data):
            """Test resource with negative file size."""
            data = valid_resource_data.copy()
            data["fileSize"] = -1

            with pytest.raises(ValidationError):
                Resource(**data)

        def test_resource_with_zero_file_size(self, valid_resource_data):
            """Test resource with zero file size is valid."""
            data = valid_resource_data.copy()
            data["fileSize"] = 0

            instance = Resource(**data)
            assert instance.file_size == 0

        def test_resource_with_negative_duration(self, valid_resource_data):
            """Test resource with negative duration."""
            data = valid_resource_data.copy()
            data["duration"] = -1

            with pytest.raises(ValidationError):
                Resource(**data)

        def test_resource_with_zero_duration(self, valid_resource_data):
            """Test resource with zero duration is valid."""
            data = valid_resource_data.copy()
            data["duration"] = 0

            instance = Resource(**data)
            assert instance.duration == 0

        def test_resource_with_negative_pages(self, valid_resource_data):
            """Test resource with negative pages."""
            data = valid_resource_data.copy()
            data["pages"] = 0

            with pytest.raises(ValidationError):
                Resource(**data)

        def test_resource_with_valid_pages(self, valid_resource_data):
            """Test resource with valid pages."""
            data = valid_resource_data.copy()
            data["pages"] = 1

            instance = Resource(**data)
            assert instance.pages == 1

        def test_resource_with_negative_popularity(self, valid_resource_data):
            """Test resource with negative popularity."""
            data = valid_resource_data.copy()
            data["popularity"] = -1

            with pytest.raises(ValidationError):
                Resource(**data)

        def test_resource_with_negative_rating_count(self, valid_resource_data):
            """Test resource with negative rating count."""
            data = valid_resource_data.copy()
            data["ratingCount"] = -1

            with pytest.raises(ValidationError):
                Resource(**data)


# =============================================================================
# ContentSection Tests
# =============================================================================
class TestContentSection:
    """Test suite for ContentSection schema."""

    def test_valid_content_section(self, valid_content_section):
        """Test valid content section."""
        instance = ContentSection(**valid_content_section)
        assert instance.type == "section"

    @pytest.mark.parametrize(
        "section_type,is_valid",
        [
            ("section", True),
            ("chapter", True),
            ("page", True),
            ("attachment", True),
            ("invalid", False),
            ("", False),
        ],
    )
    def test_type_validation(self, section_type, is_valid, valid_content_section):
        """Test section type allowed values."""
        data = valid_content_section.copy()
        data["type"] = section_type

        if is_valid:
            instance = ContentSection(**data)
            assert instance.type == section_type
        else:
            with pytest.raises(ValidationError):
                ContentSection(**data)

    def test_order_zero_is_valid(self, valid_content_section):
        """Test order zero is valid."""
        data = valid_content_section.copy()
        data["order"] = 0

        instance = ContentSection(**data)
        assert instance.order == 0

    def test_order_negative_is_invalid(self, valid_content_section):
        """Test order negative is invalid."""
        data = valid_content_section.copy()
        data["order"] = -1

        with pytest.raises(ValidationError):
            ContentSection(**data)

    def test_url_optional(self, valid_content_section):
        """Test URL is optional."""
        data = valid_content_section.copy()
        data.pop("url", None)

        instance = ContentSection(**data)
        assert instance.url is None

    def test_invalid_url(self, valid_content_section):
        """Test invalid URL."""
        data = valid_content_section.copy()
        data["url"] = "not-a-valid-url"

        with pytest.raises(ValidationError):
            ContentSection(**data)


# =============================================================================
# DownloadFormat Tests
# =============================================================================
class TestDownloadFormat:
    """Test suite for DownloadFormat schema."""

    def test_valid_download_format(self, valid_download_format):
        """Test valid download format."""
        instance = DownloadFormat(**valid_download_format)
        assert instance.format == "pdf"

    @pytest.mark.parametrize(
        "file_format,is_valid",
        [
            ("pdf", True),
            ("epub", True),
            ("mobi", True),
            ("mp4", True),
            ("mp3", True),
            ("invalid", False),
            ("", False),
        ],
    )
    def test_format_validation(self, file_format, is_valid, valid_download_format):
        """Test format allowed values."""
        data = valid_download_format.copy()
        data["format"] = file_format

        if is_valid:
            instance = DownloadFormat(**data)
            assert instance.format == file_format
        else:
            with pytest.raises(ValidationError):
                DownloadFormat(**data)

    @pytest.mark.parametrize(
        "size,is_valid",
        [
            (0, True),
            (15728640, True),
            (-1, False),
        ],
    )
    def test_size_validation(self, size, is_valid, valid_download_format):
        """Test size must be >= 0."""
        data = valid_download_format.copy()
        data["size"] = size

        if is_valid:
            instance = DownloadFormat(**data)
            assert instance.size == size
        else:
            with pytest.raises(ValidationError):
                DownloadFormat(**data)

    def test_invalid_url(self, valid_download_format):
        """Test invalid URL."""
        data = valid_download_format.copy()
        data["url"] = "not-a-valid-url"

        with pytest.raises(ValidationError):
            DownloadFormat(**data)


# =============================================================================
# ResourceMetadata Tests
# =============================================================================
class TestResourceMetadata:
    """Test suite for ResourceMetadata schema."""

    @pytest.mark.parametrize(
        "isbn,is_valid",
        [
            ("9783161484100", True),
            ("3161484100", True),
            ("978-3-16-148410-0", False),
            (None, True),
            ("invalid", False),
            ("", False),
        ],
    )
    def test_isbn_validation(self, isbn, is_valid):
        """Test ISBN pattern validation."""
        data = {"isbn": isbn} if isbn is not None else {}

        if is_valid:
            instance = ResourceMetadata(**data)
            if isbn is not None:
                assert instance.isbn == isbn
        else:
            with pytest.raises(ValidationError):
                ResourceMetadata(**data)

    @pytest.mark.parametrize(
        "year,is_valid",
        [
            (1900, True),
            (2024, True),
            (2100, True),
            (1899, False),
            (2101, False),
        ],
    )
    def test_publication_year_range(self, year, is_valid):
        """Test publication_year must be between 1900 and 2100."""
        data = {"publicationYear": year}

        if is_valid:
            instance = ResourceMetadata(**data)
            assert instance.publication_year == year
        else:
            with pytest.raises(ValidationError):
                ResourceMetadata(**data)

    def test_publisher_optional(self):
        """Test publisher is optional."""
        instance = ResourceMetadata()
        assert instance.publisher is None

    def test_edition_optional(self):
        """Test edition is optional."""
        instance = ResourceMetadata()
        assert instance.edition is None


# =============================================================================
# Review Tests
# =============================================================================
class TestReview:
    """Test suite for Review schema."""

    def test_valid_review(self, valid_review_data):
        """Test valid review."""
        instance = Review(**valid_review_data)
        assert instance.rating == 4

    @pytest.mark.parametrize(
        "rating,is_valid",
        [
            (1, True),
            (3, True),
            (5, True),
            (0, False),
            (6, False),
        ],
    )
    def test_rating_range(self, rating, is_valid, valid_review_data):
        """Test rating must be between 1 and 5."""
        data = valid_review_data.copy()
        data["rating"] = rating

        if is_valid:
            instance = Review(**data)
            assert instance.rating == rating
        else:
            with pytest.raises(ValidationError):
                Review(**data)

    def test_helpful_count_validation(self, valid_review_data):
        """Test helpful_count must be >= 0."""
        data = valid_review_data.copy()
        data["helpfulCount"] = -1

        with pytest.raises(ValidationError):
            Review(**data)

    def test_helpful_count_zero_is_valid(self, valid_review_data):
        """Test helpful_count zero is valid."""
        data = valid_review_data.copy()
        data["helpfulCount"] = 0

        instance = Review(**data)
        assert instance.helpful_count == 0

    def test_comment_optional(self, valid_review_data):
        """Test comment is optional."""
        data = valid_review_data.copy()
        data.pop("comment", None)

        instance = Review(**data)
        assert instance.comment is None

    def test_comment_max_length(self, valid_review_data):
        """Test comment max_length constraint."""
        data = valid_review_data.copy()
        data["comment"] = "a" * 2000

        instance = Review(**data)
        assert len(instance.comment) == 2000

    def test_comment_over_max_length(self, valid_review_data):
        """Test comment over max_length."""
        data = valid_review_data.copy()
        data["comment"] = "a" * 2001

        with pytest.raises(ValidationError):
            Review(**data)

    def test_display_name_max_length(self, valid_review_data):
        """Test display_name max_length constraint."""
        data = valid_review_data.copy()
        data["displayName"] = "a" * 50

        instance = Review(**data)
        assert len(instance.display_name) == 50

    def test_display_name_over_max_length(self, valid_review_data):
        """Test display_name over max_length."""
        data = valid_review_data.copy()
        data["displayName"] = "a" * 51

        with pytest.raises(ValidationError):
            Review(**data)

    def test_updated_at_optional(self, valid_review_data):
        """Test updated_at is optional."""
        data = valid_review_data.copy()
        data.pop("updatedAt", None)

        instance = Review(**data)
        assert instance.updated_at is None


# =============================================================================
# ResourceListResponse Tests
# =============================================================================
class TestResourceListResponse:
    """Test suite for ResourceListResponse schema."""

    def test_valid_response(self, valid_resource_data, valid_pagination):
        """Test valid list response."""
        response = ResourceListResponse(
            success=True,
            data=[Resource(**valid_resource_data)],
            pagination=valid_pagination,
        )

        assert response.success is True
        assert len(response.data) == 1

    def test_success_default_true(self, valid_resource_data, valid_pagination):
        """Test success defaults to True."""
        response = ResourceListResponse(
            data=[Resource(**valid_resource_data)],
            pagination=valid_pagination,
        )

        assert response.success is True

    def test_filters_optional(self, valid_resource_data, valid_pagination):
        """Test filters is optional."""
        response = ResourceListResponse(
            data=[Resource(**valid_resource_data)],
            pagination=valid_pagination,
        )

        assert response.filters is None

    def test_links_optional(self, valid_resource_data, valid_pagination):
        """Test links is optional."""
        response = ResourceListResponse(
            data=[Resource(**valid_resource_data)],
            pagination=valid_pagination,
        )

        assert response.links is None

    def test_empty_data_list(self, valid_pagination):
        """Test empty data list is valid."""
        response = ResourceListResponse(
            data=[],
            pagination=valid_pagination,
        )

        assert len(response.data) == 0

    def test_serialization(self, valid_resource_data, valid_pagination):
        """Test serialization."""
        response = ResourceListResponse(
            success=True,
            data=[Resource(**valid_resource_data)],
            pagination=valid_pagination,
        )

        json_str = response.model_dump_json()
        parsed = json.loads(json_str)

        assert parsed["success"] is True
        assert len(parsed["data"]) == 1


# =============================================================================
# ResourceContribution Tests
# =============================================================================
class TestResourceContribution:
    """Test suite for ResourceContribution schema."""

    class TestFieldValidation:
        """Test field validation."""

        def test_valid_contribution(self, valid_contribution_data):
            """Test valid contribution."""
            instance = ResourceContribution(**valid_contribution_data)
            assert instance.type == "exercise"
            assert instance.license == "creative_commons"

        @pytest.mark.parametrize(
            "contrib_type,is_valid",
            [
                ("pdf", True),
                ("video", True),
                ("quiz", True),
                ("exercise", True),
                ("interactive", True),
                ("invalid", False),
                ("", False),
            ],
        )
        def test_type_validation(self, contrib_type, is_valid, valid_contribution_data):
            """Test contribution type allowed values."""
            data = valid_contribution_data.copy()
            data["type"] = contrib_type

            if is_valid:
                instance = ResourceContribution(**data)
                assert instance.type == contrib_type
            else:
                with pytest.raises(ValidationError):
                    ResourceContribution(**data)

        @pytest.mark.parametrize(
            "license_type,is_valid",
            [
                ("original", True),
                ("public_domain", True),
                ("creative_commons", True),
                ("fair_use", True),
                ("invalid", False),
                ("", False),
            ],
        )
        def test_license_validation(
            self, license_type, is_valid, valid_contribution_data
        ):
            """Test license allowed values."""
            data = valid_contribution_data.copy()
            data["license"] = license_type

            if is_valid:
                instance = ResourceContribution(**data)
                assert instance.license == license_type
            else:
                with pytest.raises(ValidationError):
                    ResourceContribution(**data)

    class TestTagsValidation:
        """Test tags validation."""

        def test_tags_cleaned_and_lowercased(self, valid_contribution_data):
            """Test tags are stripped and lowercased."""
            data = valid_contribution_data.copy()
            data["tags"] = ["  Calculus  ", "  Derivatives  "]

            instance = ResourceContribution(**data)
            assert instance.tags == ["calculus", "derivatives"]

        def test_tags_max_count(self, valid_contribution_data):
            """Test tags max count."""
            data = valid_contribution_data.copy()
            data["tags"] = ["tag"] * 21

            with pytest.raises(ValidationError):
                ResourceContribution(**data)

        def test_tags_empty_string(self, valid_contribution_data):
            """Test tags cannot contain empty strings."""
            data = valid_contribution_data.copy()
            data["tags"] = ["valid", " "]

            with pytest.raises(ValidationError):
                ResourceContribution(**data)

        def test_tags_max_length_per_tag(self, valid_contribution_data):
            """Test tags max length per tag."""
            data = valid_contribution_data.copy()
            data["tags"] = ["a" * 51]

            with pytest.raises(ValidationError):
                ResourceContribution(**data)

    class TestModelValidators:
        """Test model-level validators."""

        def test_either_file_or_url_required(self, valid_contribution_data):
            """Test either file or external_url must be provided."""
            data = valid_contribution_data.copy()
            data.pop("externalUrl", None)

            with pytest.raises(ValidationError) as exc_info:
                ResourceContribution(**data)

            error_msg = str(exc_info.value)
            assert "Either file or externalUrl must be provided" in error_msg

        def test_both_file_and_url_not_allowed(self, valid_contribution_data):
            """Test cannot provide both file and external_url."""
            data = valid_contribution_data.copy()
            data["file"] = b"test file content"

            with pytest.raises(ValidationError) as exc_info:
                ResourceContribution(**data)

            error_msg = str(exc_info.value)
            assert "Cannot provide both file and externalUrl" in error_msg

        def test_file_only_is_valid(self, valid_contribution_data):
            """Test file only is valid."""
            data = valid_contribution_data.copy()
            data.pop("externalUrl", None)
            data["file"] = b"test file content"

            instance = ResourceContribution(**data)
            assert instance.file == b"test file content"

        def test_url_only_is_valid(self, valid_contribution_data):
            """Test URL only is valid."""
            data = valid_contribution_data.copy()

            instance = ResourceContribution(**data)
            assert instance.external_url is not None

    class TestEdgeCases:
        """Test edge cases."""

        def test_title_min_length(self, valid_contribution_data):
            """Test title minimum length."""
            data = valid_contribution_data.copy()
            data["title"] = "a"

            instance = ResourceContribution(**data)
            assert len(instance.title) == 1

        def test_title_empty_string(self, valid_contribution_data):
            """Test title empty string is invalid."""
            data = valid_contribution_data.copy()
            data["title"] = ""

            with pytest.raises(ValidationError):
                ResourceContribution(**data)

        def test_title_max_length(self, valid_contribution_data):
            """Test title maximum length."""
            data = valid_contribution_data.copy()
            data["title"] = "a" * 200

            instance = ResourceContribution(**data)
            assert len(instance.title) == 200

        def test_title_over_max_length(self, valid_contribution_data):
            """Test title over maximum length."""
            data = valid_contribution_data.copy()
            data["title"] = "a" * 201

            with pytest.raises(ValidationError):
                ResourceContribution(**data)

        def test_description_max_length(self, valid_contribution_data):
            """Test description maximum length."""
            data = valid_contribution_data.copy()
            data["description"] = "a" * 2000

            instance = ResourceContribution(**data)
            assert len(instance.description) == 2000

        def test_description_over_max_length(self, valid_contribution_data):
            """Test description over maximum length."""
            data = valid_contribution_data.copy()
            data["description"] = "a" * 2001

            with pytest.raises(ValidationError):
                ResourceContribution(**data)

        def test_notes_max_length(self, valid_contribution_data):
            """Test notes maximum length."""
            data = valid_contribution_data.copy()
            data["notes"] = "a" * 500

            instance = ResourceContribution(**data)
            assert len(instance.notes) == 500

        def test_notes_over_max_length(self, valid_contribution_data):
            """Test notes over maximum length."""
            data = valid_contribution_data.copy()
            data["notes"] = "a" * 501

            with pytest.raises(ValidationError):
                ResourceContribution(**data)

        def test_invalid_external_url(self, valid_contribution_data):
            """Test invalid external URL."""
            data = valid_contribution_data.copy()
            data["externalUrl"] = "not-a-valid-url"

            with pytest.raises(ValidationError):
                ResourceContribution(**data)


# =============================================================================
# ContributionData Tests
# =============================================================================
class TestContributionData:
    """Test suite for ContributionData schema."""

    def test_valid_contribution_data(self):
        """Test valid contribution data."""
        instance = ContributionData(
            contributionId="cont_abc123def",
            status="pending",
            estimatedReviewTime="48 hours",
            trackingUrl="https://api.edulearn.com/v1/resources/contributions/cont_abc123def",
        )

        assert instance.contribution_id == "cont_abc123def"

    @pytest.mark.parametrize(
        "status,is_valid",
        [
            ("pending", True),
            ("under_review", True),
            ("approved", True),
            ("rejected", True),
            ("invalid", False),
            ("", False),
        ],
    )
    def test_status_validation(self, status, is_valid):
        """Test status allowed values."""
        if is_valid:
            instance = ContributionData(
                contributionId="cont_123",
                status=status,
                trackingUrl="https://example.com",
            )
            assert instance.status == status
        else:
            with pytest.raises(ValidationError):
                ContributionData(
                    contributionId="cont_123",
                    status=status,
                    trackingUrl="https://example.com",
                )

    def test_estimated_review_time_optional(self):
        """Test estimated_review_time is optional."""
        instance = ContributionData(
            contributionId="cont_123",
            status="pending",
            trackingUrl="https://example.com",
        )

        assert instance.estimated_review_time is None

    def test_invalid_tracking_url(self):
        """Test invalid tracking URL."""
        with pytest.raises(ValidationError):
            ContributionData(
                contributionId="cont_123",
                status="pending",
                trackingUrl="not-a-valid-url",
            )

    def test_invalid_contribution_id_pattern(self):
        """Test invalid contribution_id pattern."""
        with pytest.raises(ValidationError):
            ContributionData(
                contributionId="invalid",
                status="pending",
                trackingUrl="https://example.com",
            )


# =============================================================================
# ResourceContributionResponse Tests
# =============================================================================
class TestResourceContributionResponse:
    """Test suite for ResourceContributionResponse schema."""

    def test_valid_response(self):
        """Test valid contribution response."""
        data = ContributionData(
            contributionId="cont_abc123def",
            status="pending",
            trackingUrl="https://example.com",
        )

        response = ResourceContributionResponse(
            success=True,
            message="Resource submitted for review",
            data=data,
        )

        assert response.success is True

    def test_success_default_true(self):
        """Test success defaults to True."""
        data = ContributionData(
            contributionId="cont_abc123def",
            status="pending",
            trackingUrl="https://example.com",
        )

        response = ResourceContributionResponse(
            message="Resource submitted for review",
            data=data,
        )

        assert response.success is True

    def test_message_default(self):
        """Test message default value."""
        data = ContributionData(
            contributionId="cont_abc123def",
            status="pending",
            trackingUrl="https://example.com",
        )

        response = ResourceContributionResponse(
            data=data,
        )

        assert response.message == "Resource submitted for review"

    def test_serialization(self):
        """Test serialization."""
        data = ContributionData(
            contributionId="cont_abc123def",
            status="pending",
            trackingUrl="https://example.com",
        )

        response = ResourceContributionResponse(
            success=True,
            message="Resource submitted for review",
            data=data,
        )

        json_str = response.model_dump_json()
        parsed = json.loads(json_str)

        assert parsed["success"] is True
        assert parsed["message"] == "Resource submitted for review"


# =============================================================================
# ResourceFilterParams Tests
# =============================================================================
class TestResourceFilterParams:
    """Test suite for ResourceFilterParams schema."""

    class TestFieldValidation:
        """Test field validation."""

        def test_default_values(self):
            """Test default values."""
            params = ResourceFilterParams()
            assert params.page == 1
            assert params.limit == 20
            assert params.sort_by == "createdAt"
            assert params.sort_order == "desc"

        @pytest.mark.parametrize(
            "resource_type,is_valid",
            [
                ("video", True),
                ("pdf", True),
                ("quiz", True),
                ("exercise", True),
                ("interactive", True),
                ("audio", True),
                (None, True),
                ("invalid", False),
                ("", False),
            ],
        )
        def test_resource_type_validation(self, resource_type, is_valid):
            """Test resource_type allowed values."""
            data = {"resourceType": resource_type} if resource_type is not None else {}

            if is_valid:
                params = ResourceFilterParams(**data)
                if resource_type is not None:
                    assert params.resource_type == resource_type
            else:
                with pytest.raises(ValidationError):
                    ResourceFilterParams(**data)

        @pytest.mark.parametrize(
            "difficulty,is_valid",
            [
                ("beginner", True),
                ("intermediate", True),
                ("advanced", True),
                ("expert", True),
                (None, True),
                ("invalid", False),
                ("", False),
            ],
        )
        def test_difficulty_validation(self, difficulty, is_valid):
            """Test difficulty allowed values."""
            data = {"difficulty": difficulty} if difficulty is not None else {}

            if is_valid:
                params = ResourceFilterParams(**data)
                if difficulty is not None:
                    assert params.difficulty == difficulty
            else:
                with pytest.raises(ValidationError):
                    ResourceFilterParams(**data)

        @pytest.mark.parametrize(
            "access_type,is_valid",
            [
                ("free", True),
                ("premium", True),
                ("enrolled_only", True),
                (None, True),
                ("invalid", False),
                ("", False),
            ],
        )
        def test_access_type_validation(self, access_type, is_valid):
            """Test access_type allowed values."""
            data = {"accessType": access_type} if access_type is not None else {}

            if is_valid:
                params = ResourceFilterParams(**data)
                if access_type is not None:
                    assert params.access_type == access_type
            else:
                with pytest.raises(ValidationError):
                    ResourceFilterParams(**data)

        @pytest.mark.parametrize(
            "sort_by,is_valid",
            [
                ("title", True),
                ("createdAt", True),
                ("popularity", True),
                ("rating", True),
                ("relevance", True),
                ("invalid", False),
                ("", False),
            ],
        )
        def test_sort_by_validation(self, sort_by, is_valid):
            """Test sort_by allowed values."""
            data = {"sortBy": sort_by}

            if is_valid:
                params = ResourceFilterParams(**data)
                assert params.sort_by == sort_by
            else:
                with pytest.raises(ValidationError):
                    ResourceFilterParams(**data)

        @pytest.mark.parametrize(
            "sort_order,is_valid",
            [
                ("asc", True),
                ("desc", True),
                ("invalid", False),
                ("", False),
            ],
        )
        def test_sort_order_validation(self, sort_order, is_valid):
            """Test sort_order allowed values."""
            data = {"sortOrder": sort_order}

            if is_valid:
                params = ResourceFilterParams(**data)
                assert params.sort_order == sort_order
            else:
                with pytest.raises(ValidationError):
                    ResourceFilterParams(**data)

    class TestEdgeCases:
        """Test edge cases."""

        def test_page_minimum(self):
            """Test page minimum value."""
            params = ResourceFilterParams(page=1)
            assert params.page == 1

        def test_page_below_minimum(self):
            """Test page below minimum."""
            with pytest.raises(ValidationError):
                ResourceFilterParams(page=0)

        def test_limit_minimum(self):
            """Test limit minimum value."""
            params = ResourceFilterParams(limit=1)
            assert params.limit == 1

        def test_limit_maximum(self):
            """Test limit maximum value."""
            params = ResourceFilterParams(limit=100)
            assert params.limit == 100

        def test_limit_above_maximum(self):
            """Test limit above maximum."""
            with pytest.raises(ValidationError):
                ResourceFilterParams(limit=101)

        def test_search_max_length(self):
            """Test search max_length."""
            params = ResourceFilterParams(search="a" * 200)
            assert len(params.search) == 200

        def test_search_over_max_length(self):
            """Test search over max_length."""
            with pytest.raises(ValidationError):
                ResourceFilterParams(search="a" * 201)

        def test_subject_max_length(self):
            """Test subject max_length."""
            params = ResourceFilterParams(subject="a" * 100)
            assert len(params.subject) == 100

        def test_subject_over_max_length(self):
            """Test subject over max_length."""
            with pytest.raises(ValidationError):
                ResourceFilterParams(subject="a" * 101)

        def test_invalid_course_id_pattern(self):
            """Test invalid course_id pattern."""
            with pytest.raises(ValidationError):
                ResourceFilterParams(courseId="invalid")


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

    def test_valid_request(self, valid_ai_query_request):
        """Test valid AI query request."""
        instance = AIQueryRequest(**valid_ai_query_request)
        assert (
            instance.query
            == "Explain the difference between present perfect and past simple"
        )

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

        def test_serialization(self, valid_ai_query_request):
            """Test serialization."""
            instance = AIQueryRequest(**valid_ai_query_request)

            json_str = instance.model_dump_json(by_alias=True)
            parsed = json.loads(json_str)

            assert parsed["query"] == valid_ai_query_request["query"]
            assert "context" in parsed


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


# =============================================================================
# PaymentWebhookPayload Tests
# =============================================================================
class TestPaymentWebhookPayload:
    """Test suite for PaymentWebhookPayload schema."""

    @pytest.mark.parametrize(
        "provider,is_valid",
        [
            ("stripe", True),
            ("paypal", True),
            ("apple_pay", True),
            ("google_pay", True),
            ("invalid", False),
            ("", False),
        ],
    )
    def test_provider_validation(self, provider, is_valid):
        """Test provider allowed values."""
        data = {
            "provider": provider,
            "event": "payment_intent.succeeded",
            "data": {"id": "pi_123"},
        }

        if is_valid:
            instance = PaymentWebhookPayload(**data)
            assert instance.provider == provider
        else:
            with pytest.raises(ValidationError):
                PaymentWebhookPayload(**data)

    def test_event_max_length(self):
        """Test event max_length constraint."""
        long_event = "a" * 101

        with pytest.raises(ValidationError):
            PaymentWebhookPayload(
                provider="stripe",
                event=long_event,
                data={},
            )

    def test_event_valid_length(self):
        """Test event valid length."""
        event = "a" * 100

        instance = PaymentWebhookPayload(
            provider="stripe",
            event=event,
            data={},
        )

        assert len(instance.event) == 100

    def test_data_required(self):
        """Test data is required."""
        with pytest.raises(ValidationError):
            PaymentWebhookPayload(
                provider="stripe",
                event="test",
            )

    def test_serialization(self):
        """Test serialization."""
        instance = PaymentWebhookPayload(
            provider="stripe",
            event="payment_intent.succeeded",
            data={"id": "pi_123"},
        )

        json_str = instance.model_dump_json()
        parsed = json.loads(json_str)

        assert parsed["provider"] == "stripe"
        assert parsed["event"] == "payment_intent.succeeded"


# =============================================================================
# ResourceDetail Tests
# =============================================================================
class TestResourceDetail:
    """Test suite for ResourceDetail schema."""

    def test_valid_resource_detail(self, valid_resource_data):
        """Test valid resource detail."""
        instance = ResourceDetail(**valid_resource_data)
        assert instance.id == "res_grammar_123"

    def test_content_optional(self, valid_resource_data):
        """Test content is optional."""
        instance = ResourceDetail(**valid_resource_data)
        assert instance.content is None

    def test_prerequisites_default_empty_list(self, valid_resource_data):
        """Test prerequisites defaults to empty list."""
        instance = ResourceDetail(**valid_resource_data)
        assert instance.prerequisites == []

    def test_related_resources_default_empty_list(self, valid_resource_data):
        """Test related_resources defaults to empty list."""
        instance = ResourceDetail(**valid_resource_data)
        assert instance.related_resources == []

    def test_reviews_default_empty_list(self, valid_resource_data):
        """Test reviews defaults to empty list."""
        instance = ResourceDetail(**valid_resource_data)
        assert instance.reviews == []

    def test_metadata_optional(self, valid_resource_data):
        """Test metadata is optional."""
        instance = ResourceDetail(**valid_resource_data)
        assert instance.metadata is None

    def test_download_formats_default_empty_list(self, valid_resource_data):
        """Test download_formats defaults to empty list."""
        instance = ResourceDetail(**valid_resource_data)
        assert instance.download_formats == []

    def test_with_content_sections(self, valid_resource_data, valid_content_section):
        """Test with content sections."""
        data = valid_resource_data.copy()
        data["content"] = [valid_content_section]

        instance = ResourceDetail(**data)
        assert len(instance.content) == 1

    def test_with_metadata(self, valid_resource_data):
        """Test with metadata."""
        data = valid_resource_data.copy()
        data["metadata"] = {
            "isbn": "9783161484100",
            "publisher": "Test Publisher",
            "publicationYear": 2024,
        }

        instance = ResourceDetail(**data)
        assert instance.metadata.isbn == "9783161484100"

    def test_serialization(self, valid_resource_data):
        """Test serialization."""
        instance = ResourceDetail(**valid_resource_data)

        json_str = instance.model_dump_json()
        parsed = json.loads(json_str)

        assert parsed["id"] == "res_grammar_123"


# =============================================================================
# Error Message Tests
# =============================================================================
class TestErrorMessages:
    """Test validation error messages are clear."""

    def test_resource_type_error_message(self):
        """Test resource type validation error message."""
        with pytest.raises(ValidationError) as exc_info:
            Resource(
                id="res_123",
                title="Test",
                type="invalid",
                accessType="free",
                createdAt=datetime.now(),
            )

        error_msg = str(exc_info.value)
        assert "Resource type must be one of:" in error_msg

    def test_contribution_file_or_url_error(self):
        """Test contribution file/url error message."""
        with pytest.raises(ValidationError) as exc_info:
            ResourceContribution(
                title="Test",
                type="pdf",
                license="original",
            )

        error_msg = str(exc_info.value)
        assert "Either file or externalUrl must be provided" in error_msg

    def test_ai_query_language_error(self):
        """Test AI query language error message."""
        with pytest.raises(ValidationError) as exc_info:
            AIQueryRequest(query="test", language="de")

        error_msg = str(exc_info.value)
        assert "Language must be one of:" in error_msg

    def test_payment_provider_error(self):
        """Test payment provider error message."""
        with pytest.raises(ValidationError) as exc_info:
            PaymentWebhookPayload(
                provider="invalid",
                event="test",
                data={},
            )

        error_msg = str(exc_info.value)
        assert "Provider must be one of:" in error_msg

    def test_rating_range_error_message(self):
        """Test rating range error message."""
        with pytest.raises(ValidationError) as exc_info:
            Review(
                id="rev_123",
                userId="usr_123",
                displayName="Test",
                rating=6,
                createdAt=datetime.now(),
            )

        error_msg = str(exc_info.value)
        assert "less than or equal to 5" in error_msg or "le=5" in error_msg

    def test_query_length_error_message(self):
        """Test query length error message."""
        with pytest.raises(ValidationError) as exc_info:
            AIQueryRequest(query="ab")

        error_msg = str(exc_info.value)
        assert (
            "String should have at least 3 characters" in error_msg
            or "min_length" in error_msg
        )


# =============================================================================
# Integration Tests
# =============================================================================
class TestIntegration:
    """Integration tests for multiple schemas."""

    def test_resource_list_with_filters(self, valid_resource_data, valid_pagination):
        """Test resource list with filters."""
        response = ResourceListResponse(
            success=True,
            data=[Resource(**valid_resource_data)],
            pagination=valid_pagination,
            filters={"educationLevel": "college", "difficulty": "intermediate"},
        )

        assert response.filters is not None
        assert response.filters["educationLevel"] == "college"

    def test_ai_query_with_context_and_sources(
        self, valid_ai_query_request, valid_resource_data
    ):
        """Test AI query with context and sources."""
        _ = AIQueryRequest(**valid_ai_query_request)

        source = AIQuerySource(
            resourceId="res_grammar_123",
            title="English Grammar Guide",
            pageNumber=45,
            relevance=0.95,
        )

        data = AIQueryData(
            answer="Test answer",
            sources=[source],
            confidence=0.95,
        )

        response = AIQueryResponse(
            success=True,
            data=data,
            processingTime=100,
            queryId="aiq_123",
        )

        assert response.data.sources is not None
        assert len(response.data.sources) == 1

    def test_contribution_to_response_flow(self, valid_contribution_data):
        """Test contribution to response flow."""
        _ = ResourceContribution(**valid_contribution_data)

        contribution_data = ContributionData(
            contributionId="cont_123",
            status="pending",
            trackingUrl="https://example.com",
        )

        response = ResourceContributionResponse(
            success=True,
            message="Resource submitted",
            data=contribution_data,
        )

        assert response.success is True
        assert response.data.status == "pending"

    def test_full_resource_detail_with_reviews(
        self, valid_resource_data, valid_review_data
    ):
        """Test full resource detail with reviews."""
        data = valid_resource_data.copy()
        data["reviews"] = [valid_review_data]

        instance = ResourceDetail(**data)
        assert len(instance.reviews) == 1
        assert instance.reviews[0].rating == 4

    def test_model_rebuild_forward_reference(self, valid_resource_data):
        """Test that ResourceDetail.model_rebuild() works correctly."""
        data = valid_resource_data.copy()
        data["reviews"] = []

        instance = ResourceDetail(**data)
        assert instance.reviews == []
