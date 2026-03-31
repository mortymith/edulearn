"""
Comprehensive test suite for Common Pydantic schemas

Generated: 2026-03-30
Test coverage includes:
- ProblemDetailError
- ProblemDetail
- Pagination
- PaginatedLinks
- SuccessResponse
- ListResponse
- PhoneNumberStr (custom type)
- ObjectIdStr (custom type)
- TimestampMixin
- AuditFields

Best Practices:
- All tests use pytest fixtures for reusable data
- Descriptive, PEP 8 compliant test function names
- Comprehensive edge case coverage
- Serialization/deserialization validation
"""

import json
from datetime import datetime

import pytest

# Import schemas - adjust path as needed for your project structure
from app.schemas.common import (
    AuditFields,
    ListResponse,
    ObjectIdStr,
    PaginatedLinks,
    Pagination,
    PhoneNumberStr,
    ProblemDetail,
    ProblemDetailError,
    SuccessResponse,
    TimestampMixin,
)
from pydantic import BaseModel, ValidationError

# =============================================================================
# Fixtures
# =============================================================================


@pytest.fixture
def valid_problem_detail_error():
    """Provide valid ProblemDetailError data."""
    return {
        "field": "password",
        "message": "Password must contain at least one uppercase letter",
        "code": "PASSWORD_TOO_WEAK",
    }


@pytest.fixture
def valid_problem_detail():
    """Provide valid ProblemDetail data."""
    return {
        "type": "https://api.edulearn.com/errors/validation-error",
        "title": "Validation Error",
        "status": 400,
        "detail": "The request contains invalid fields",
        "instance": "/auth/register",
        "errors": [
            {
                "field": "password",
                "message": "Password must contain at least one uppercase letter",
                "code": "PASSWORD_TOO_WEAK",
            }
        ],
        "timestamp": datetime(2024, 3, 20, 15, 30, 0),
        "requestId": "req_abc123def456",
    }


@pytest.fixture
def valid_pagination_data():
    """Provide valid Pagination data."""
    return {
        "page": 1,
        "limit": 20,
        "totalPages": 5,
        "totalItems": 97,
        "hasNext": True,
        "hasPrev": False,
    }


@pytest.fixture
def valid_paginated_links():
    """Provide valid PaginatedLinks data."""
    return {
        "self": "/v1/resources?page=1&limit=20",
        "next": "/v1/resources?page=2&limit=20",
        "prev": "/v1/resources?page=1&limit=20",
        "first": "/v1/resources?page=1&limit=20",
        "last": "/v1/resources?page=5&limit=20",
    }


@pytest.fixture
def valid_timestamp():
    """Provide a valid timestamp for testing."""
    return datetime(2024, 3, 20, 15, 30, 0)


@pytest.fixture
def valid_request_id():
    """Provide a valid request ID for testing."""
    return "req_abc123def456"


# =============================================================================
# ProblemDetailError Tests
# =============================================================================


class TestProblemDetailError:
    """Test suite for ProblemDetailError schema."""

    def test_valid_error(self, valid_problem_detail_error):
        """Test valid problem detail error."""
        instance = ProblemDetailError(**valid_problem_detail_error)
        assert instance.field == "password"
        assert instance.message == "Password must contain at least one uppercase letter"
        assert instance.code == "PASSWORD_TOO_WEAK"

    def test_required_fields(self):
        """Test required fields validation."""
        with pytest.raises(ValidationError):
            ProblemDetailError(field="password")

        with pytest.raises(ValidationError):
            ProblemDetailError(message="Error message")

    def test_optional_code_field(self):
        """Test code field is optional."""
        instance = ProblemDetailError(field="email", message="Invalid email format")
        assert instance.code is None

    def test_empty_string_field(self):
        """Test empty string in field name."""
        instance = ProblemDetailError(field="", message="Field cannot be empty")
        assert instance.field == ""

    def test_empty_string_message(self):
        """Test empty string in message."""
        instance = ProblemDetailError(field="test", message="")
        assert instance.message == ""

    def test_long_message(self):
        """Test very long error message."""
        long_message = "a" * 10000
        instance = ProblemDetailError(field="test", message=long_message)
        assert len(instance.message) == 10000

    def test_unicode_in_message(self):
        """Test Unicode characters in error message."""
        instance = ProblemDetailError(
            field="name",
            message="El nombre debe contener solo letras 🚀",
            code="INVALID_NAME",
        )
        assert "🚀" in instance.message

    def test_special_characters_in_field(self):
        """Test special characters in field name."""
        instance = ProblemDetailError(
            field="user[email]", message="Invalid email format"
        )
        assert instance.field == "user[email]"

    def test_model_dump(self, valid_problem_detail_error):
        """Test model_dump serialization."""
        instance = ProblemDetailError(**valid_problem_detail_error)
        dumped = instance.model_dump()
        assert dumped["field"] == "password"
        assert (
            dumped["message"] == "Password must contain at least one uppercase letter"
        )
        assert dumped["code"] == "PASSWORD_TOO_WEAK"

    def test_model_dump_json(self, valid_problem_detail_error):
        """Test model_dump_json serialization."""
        instance = ProblemDetailError(**valid_problem_detail_error)
        json_str = instance.model_dump_json(by_alias=True)
        parsed = json.loads(json_str)
        assert parsed["field"] == "password"
        assert "message" in parsed


# =============================================================================
# ProblemDetail Tests
# =============================================================================


class TestProblemDetail:
    """Test suite for ProblemDetail schema."""

    class TestFieldValidation:
        """Test field validation."""

        def test_valid_problem_detail(self, valid_problem_detail):
            """Test valid problem detail."""
            instance = ProblemDetail(**valid_problem_detail)
            assert instance.type == "https://api.edulearn.com/errors/validation-error"
            assert instance.title == "Validation Error"
            assert instance.status == 400

        @pytest.mark.parametrize(
            "status,is_valid",
            [
                (100, True),
                (200, True),
                (400, True),
                (500, True),
                (599, True),
                (99, False),
                (600, False),
            ],
        )
        def test_status_range(self, status, is_valid):
            """Test status must be between 100 and 599."""
            data = {
                "type": "https://api.edulearn.com/errors/test",
                "title": "Test Error",
                "status": status,
            }

            if is_valid:
                instance = ProblemDetail(**data)
                assert instance.status == status
            else:
                with pytest.raises(ValidationError):
                    ProblemDetail(**data)

        def test_required_fields(self):
            """Test required fields validation."""
            with pytest.raises(ValidationError):
                ProblemDetail(title="Test", status=400)

            with pytest.raises(ValidationError):
                ProblemDetail(type="https://test.com/error", status=400)

            with pytest.raises(ValidationError):
                ProblemDetail(type="https://test.com/error", title="Test")

        def test_status_boundary_min(self):
            """Test status at minimum boundary (100)."""
            instance = ProblemDetail(
                type="https://test.com/error", title="Test", status=100
            )
            assert instance.status == 100

        def test_status_boundary_max(self):
            """Test status at maximum boundary (599)."""
            instance = ProblemDetail(
                type="https://test.com/error", title="Test", status=599
            )
            assert instance.status == 599

        def test_status_below_minimum(self):
            """Test status below minimum raises ValidationError."""
            with pytest.raises(ValidationError) as exc_info:
                ProblemDetail(type="https://test.com/error", title="Test", status=99)
            assert "status" in str(exc_info.value).lower()

        def test_status_above_maximum(self):
            """Test status above maximum raises ValidationError."""
            with pytest.raises(ValidationError) as exc_info:
                ProblemDetail(type="https://test.com/error", title="Test", status=600)
            assert "status" in str(exc_info.value).lower()

    class TestNestedErrors:
        """Test nested errors list."""

        def test_nested_errors_validation(self, valid_problem_detail_error):
            """Test nested errors validation."""
            data = {
                "type": "https://api.edulearn.com/errors/test",
                "title": "Test",
                "status": 400,
                "errors": [valid_problem_detail_error],
            }

            instance = ProblemDetail(**data)
            assert len(instance.errors) == 1
            assert isinstance(instance.errors[0], ProblemDetailError)

        def test_invalid_nested_error(self):
            """Test nested error validation propagates."""
            data = {
                "type": "https://api.edulearn.com/errors/test",
                "title": "Test",
                "status": 400,
                "errors": [{"field": "test"}],  # Missing message
            }

            with pytest.raises(ValidationError) as exc_info:
                ProblemDetail(**data)

            errors = exc_info.value.errors()
            assert any("errors" in str(error["loc"]) for error in errors)

        def test_multiple_nested_errors(self):
            """Test multiple nested errors."""
            data = {
                "type": "https://api.edulearn.com/errors/test",
                "title": "Test",
                "status": 422,
                "errors": [
                    {"field": "email", "message": "Invalid email"},
                    {"field": "password", "message": "Too weak"},
                    {"field": "username", "message": "Taken"},
                ],
            }

            instance = ProblemDetail(**data)
            assert len(instance.errors) == 3

        def test_empty_errors_list(self):
            """Test empty errors list is valid."""
            data = {
                "type": "https://api.edulearn.com/errors/test",
                "title": "Test",
                "status": 400,
                "errors": [],
            }

            instance = ProblemDetail(**data)
            assert instance.errors == []

    class TestOptionalFields:
        """Test optional fields."""

        def test_optional_fields_can_be_none(self):
            """Test optional fields are optional."""
            data = {
                "type": "https://api.edulearn.com/errors/test",
                "title": "Test",
                "status": 400,
            }

            instance = ProblemDetail(**data)
            assert instance.detail is None
            assert instance.instance is None
            assert instance.errors is None
            assert instance.timestamp is None
            assert instance.request_id is None

        def test_detail_field_optional(self):
            """Test detail field can be omitted."""
            instance = ProblemDetail(
                type="https://test.com/error", title="Test", status=400
            )
            assert instance.detail is None

        def test_instance_field_optional(self):
            """Test instance field can be omitted."""
            instance = ProblemDetail(
                type="https://test.com/error", title="Test", status=400
            )
            assert instance.instance is None

    class TestAliasBehavior:
        """Test field aliases work correctly."""

        def test_aliases_work_with_field_names(self):
            """Test using Python field names."""
            instance = ProblemDetail(
                type="https://test.com/error",
                title="Test",
                status=400,
                request_id="req_123",
            )
            assert instance.request_id == "req_123"

        def test_aliases_work_with_alias_names(self, valid_problem_detail):
            """Test using JSON alias names."""
            instance = ProblemDetail(**valid_problem_detail)
            assert instance.request_id == valid_problem_detail["requestId"]

        def test_populate_by_name_enabled(self):
            """Test both field name and alias work for input."""
            # Using Python field name
            instance1 = ProblemDetail(
                type="https://test.com/error",
                title="Test",
                status=400,
                request_id="req_123",
            )
            # Using JSON alias
            instance2 = ProblemDetail(
                type="https://test.com/error",
                title="Test",
                status=400,
                requestId="req_456",
            )
            assert instance1.request_id == "req_123"
            assert instance2.request_id == "req_456"

    class TestSerialization:
        """Test serialization behavior."""

        def test_model_dump_with_aliases(self, valid_problem_detail):
            """Test model_dump includes aliases."""
            instance = ProblemDetail(**valid_problem_detail)
            dumped = instance.model_dump(by_alias=True)
            assert "requestId" in dumped
            assert dumped["requestId"] == "req_abc123def456"

        def test_model_dump_json(self, valid_problem_detail):
            """Test model_dump_json serialization."""
            instance = ProblemDetail(**valid_problem_detail)
            json_str = instance.model_dump_json(by_alias=True)
            parsed = json.loads(json_str)
            assert parsed["type"] == valid_problem_detail["type"]
            assert parsed["status"] == valid_problem_detail["status"]
            assert "requestId" in parsed

        def test_model_validate_json(self, valid_problem_detail):
            """Test creating model from JSON string."""
            json_data = valid_problem_detail.copy()
            if isinstance(json_data["timestamp"], datetime):
                json_data["timestamp"] = json_data["timestamp"].isoformat()
            json_str = json.dumps(json_data)

            instance = ProblemDetail.model_validate_json(json_str)
            assert instance.type == valid_problem_detail["type"]
            assert isinstance(instance.timestamp, datetime)

        def test_round_trip_serialization(self, valid_problem_detail):
            """Test round-trip serialization/deserialization."""
            instance1 = ProblemDetail(**valid_problem_detail)
            json_str = instance1.model_dump_json(by_alias=True)
            instance2 = ProblemDetail.model_validate_json(json_str)

            assert instance1.type == instance2.type
            assert instance1.status == instance2.status
            assert instance1.request_id == instance2.request_id


# =============================================================================
# Pagination Tests
# =============================================================================


class TestPagination:
    """Test suite for Pagination schema."""

    class TestFieldValidation:
        """Test field validation."""

        def test_valid_pagination(self, valid_pagination_data):
            """Test valid pagination data."""
            instance = Pagination(**valid_pagination_data)
            assert instance.page == 1
            assert instance.limit == 20
            assert instance.total_pages == 5
            assert instance.total_items == 97
            assert instance.has_next is True
            assert instance.has_prev is False

        @pytest.mark.parametrize(
            "page,is_valid",
            [
                (1, True),
                (10, True),
                (0, False),
                (-1, False),
            ],
        )
        def test_page_range(self, page, is_valid):
            """Test page must be >= 1."""
            data = {
                "page": page,
                "limit": 20,
                "totalPages": 5,
                "totalItems": 100,
                "hasNext": True,
                "hasPrev": page > 1,
            }

            if is_valid:
                instance = Pagination(**data)
                assert instance.page == page
            else:
                with pytest.raises(ValidationError):
                    Pagination(**data)

        @pytest.mark.parametrize(
            "limit,is_valid",
            [
                (1, True),
                (50, True),
                (100, True),
                (0, False),
                (101, False),
            ],
        )
        def test_limit_range(self, limit, is_valid):
            """Test limit must be between 1 and 100."""
            data = {
                "page": 1,
                "limit": limit,
                "totalPages": 5,
                "totalItems": 100,
                "hasNext": True,
                "hasPrev": False,
            }

            if is_valid:
                instance = Pagination(**data)
                assert instance.limit == limit
            else:
                with pytest.raises(ValidationError):
                    Pagination(**data)

        @pytest.mark.parametrize(
            "total_pages,total_items,limit,is_valid",
            [
                (5, 97, 20, True),  # 97/20 = 4.85 → 5 pages
                (0, 0, 20, True),  # No items
                (1, 10, 20, True),  # Less than one page
                (-1, 100, 20, False),  # Negative pages
            ],
        )
        def test_total_pages_ge_0(self, total_pages, total_items, limit, is_valid):
            """Test total_pages must be >= 0."""
            data = {
                "page": 1,
                "limit": limit,
                "totalPages": total_pages,
                "totalItems": total_items,
                "hasNext": total_pages > 1,
                "hasPrev": False,
            }

            if is_valid:
                instance = Pagination(**data)
                assert instance.total_pages == total_pages
                assert instance.total_pages >= 0
            else:
                instance = Pagination(**data)
                assert instance.total_pages >= 0

        def test_page_boundary_min(self):
            """Test page at minimum boundary (1)."""
            instance = Pagination(
                page=1,
                limit=20,
                totalPages=5,
                totalItems=100,
                hasNext=True,
                hasPrev=False,
            )
            assert instance.page == 1

        def test_limit_boundary_min(self):
            """Test limit at minimum boundary (1)."""
            instance = Pagination(
                page=1,
                limit=1,
                totalPages=100,
                totalItems=100,
                hasNext=True,
                hasPrev=False,
            )
            assert instance.limit == 1

        def test_limit_boundary_max(self):
            """Test limit at maximum boundary (100)."""
            instance = Pagination(
                page=1,
                limit=100,
                totalPages=1,
                totalItems=100,
                hasNext=False,
                hasPrev=False,
            )
            assert instance.limit == 100

        def test_page_zero_raises_error(self):
            """Test page=0 raises ValidationError."""
            with pytest.raises(ValidationError) as exc_info:
                Pagination(
                    page=0,
                    limit=20,
                    totalPages=5,
                    totalItems=100,
                    hasNext=True,
                    hasPrev=False,
                )
            assert "page" in str(exc_info.value).lower()

        def test_limit_zero_raises_error(self):
            """Test limit=0 raises ValidationError."""
            with pytest.raises(ValidationError) as exc_info:
                Pagination(
                    page=1,
                    limit=0,
                    totalPages=5,
                    totalItems=100,
                    hasNext=True,
                    hasPrev=False,
                )
            assert "limit" in str(exc_info.value).lower()

        def test_limit_exceeds_max_raises_error(self):
            """Test limit>100 raises ValidationError."""
            with pytest.raises(ValidationError) as exc_info:
                Pagination(
                    page=1,
                    limit=200,
                    totalPages=5,
                    totalItems=100,
                    hasNext=True,
                    hasPrev=False,
                )
            assert "limit" in str(exc_info.value).lower()

    class TestAutomaticCorrection:
        """Test automatic total_pages correction."""

        def test_total_pages_auto_corrected(self):
            """Test total_pages is auto-corrected when inconsistent."""
            instance = Pagination(
                page=1,
                limit=20,
                totalPages=3,  # Should be 5
                totalItems=97,
                hasNext=True,
                hasPrev=False,
            )

            # Should be corrected to 5
            assert instance.total_pages == 5

        def test_total_pages_not_corrected_when_consistent(self):
            """Test total_pages not corrected when already correct."""
            instance = Pagination(
                page=1,
                limit=20,
                totalPages=5,
                totalItems=97,
                hasNext=True,
                hasPrev=False,
            )

            assert instance.total_pages == 5

        def test_zero_items_calculation(self):
            """Test total_pages calculation with zero items."""
            instance = Pagination(
                page=1,
                limit=20,
                totalPages=1,  # Should be 0
                totalItems=0,
                hasNext=False,
                hasPrev=False,
            )

            assert instance.total_pages == 0

        def test_exact_division(self):
            """Test total_pages with exact division."""
            instance = Pagination(
                page=1,
                limit=20,
                totalPages=5,
                totalItems=100,
                hasNext=True,
                hasPrev=False,
            )
            assert instance.total_pages == 5

        def test_remainder_division(self):
            """Test total_pages with remainder."""
            instance = Pagination(
                page=1,
                limit=20,
                totalPages=6,  # 101/20 = 5.05 → 6
                totalItems=101,
                hasNext=True,
                hasPrev=False,
            )
            assert instance.total_pages == 6

    class TestHasPrevHasNext:
        """Test has_prev and has_next consistency."""

        def test_has_next_true_when_more_pages(self):
            """Test has_next is True when there are more pages."""
            instance = Pagination(
                page=1,
                limit=20,
                totalPages=5,
                totalItems=100,
                hasNext=True,
                hasPrev=False,
            )

            assert instance.has_next is True
            assert instance.has_prev is False

        def test_has_next_false_on_last_page(self):
            """Test has_next is False on last page."""
            instance = Pagination(
                page=5,
                limit=20,
                totalPages=5,
                totalItems=100,
                hasNext=False,
                hasPrev=True,
            )

            assert instance.has_next is False
            assert instance.has_prev is True

        def test_has_prev_true_on_second_page(self):
            """Test has_prev is True on second page."""
            instance = Pagination(
                page=2,
                limit=20,
                totalPages=5,
                totalItems=100,
                hasNext=True,
                hasPrev=True,
            )

            assert instance.has_prev is True

        def test_has_prev_false_on_first_page(self):
            """Test has_prev is False on first page."""
            instance = Pagination(
                page=1,
                limit=20,
                totalPages=5,
                totalItems=100,
                hasNext=True,
                hasPrev=False,
            )

            assert instance.has_prev is False

        def test_single_page_no_navigation(self):
            """Test single page has no navigation."""
            instance = Pagination(
                page=1,
                limit=20,
                totalPages=1,
                totalItems=15,
                hasNext=False,
                hasPrev=False,
            )

            assert instance.has_next is False
            assert instance.has_prev is False

    class TestAliasBehavior:
        """Test field aliases work correctly."""

        def test_aliases_work_with_field_names(self):
            """Test using Python field names."""
            instance = Pagination(
                page=1,
                limit=20,
                total_pages=5,
                total_items=100,
                has_next=True,
                has_prev=False,
            )
            assert instance.total_pages == 5
            assert instance.total_items == 100

        def test_aliases_work_with_alias_names(self, valid_pagination_data):
            """Test using JSON alias names."""
            instance = Pagination(**valid_pagination_data)
            assert instance.total_pages == valid_pagination_data["totalPages"]
            assert instance.total_items == valid_pagination_data["totalItems"]

        def test_populate_by_name_enabled(self):
            """Test both field name and alias work for input."""
            # Using Python field names
            instance1 = Pagination(
                page=1,
                limit=20,
                total_pages=5,
                total_items=100,
                has_next=True,
                has_prev=False,
            )
            # Using JSON aliases
            instance2 = Pagination(
                page=1,
                limit=20,
                totalPages=5,
                totalItems=100,
                hasNext=True,
                hasPrev=False,
            )
            assert instance1.total_pages == instance2.total_pages
            assert instance1.total_items == instance2.total_items

    class TestSerialization:
        """Test serialization behavior."""

        def test_model_dump_with_aliases(self, valid_pagination_data):
            """Test model_dump includes aliases."""
            instance = Pagination(**valid_pagination_data)
            dumped = instance.model_dump(by_alias=True)
            assert "totalPages" in dumped
            assert "totalItems" in dumped
            assert "hasNext" in dumped
            assert "hasPrev" in dumped

        def test_model_dump_without_aliases(self, valid_pagination_data):
            """Test model_dump without aliases."""
            instance = Pagination(**valid_pagination_data)
            dumped = instance.model_dump(by_alias=False)
            assert "total_pages" in dumped
            assert "total_items" in dumped
            assert "has_next" in dumped
            assert "has_prev" in dumped

        def test_model_dump_json(self, valid_pagination_data):
            """Test model_dump_json serialization."""
            instance = Pagination(**valid_pagination_data)
            json_str = instance.model_dump_json(by_alias=True)
            parsed = json.loads(json_str)
            assert parsed["page"] == 1
            assert parsed["totalPages"] == 5

        def test_round_trip_serialization(self, valid_pagination_data):
            """Test round-trip serialization/deserialization."""
            instance1 = Pagination(**valid_pagination_data)
            json_str = instance1.model_dump_json(by_alias=True)
            instance2 = Pagination.model_validate_json(json_str)

            assert instance1.page == instance2.page
            assert instance1.limit == instance2.limit
            assert instance1.total_pages == instance2.total_pages

    class TestEdgeCases:
        """Test edge cases and boundary conditions."""

        def test_pagination_with_zero_total_items(self):
            """Test pagination with zero items."""
            instance = Pagination(
                page=1,
                limit=20,
                totalPages=0,
                totalItems=0,
                hasNext=False,
                hasPrev=False,
            )

            assert instance.total_pages == 0
            assert instance.total_items == 0

        def test_pagination_with_max_values(self):
            """Test pagination with maximum values."""
            instance = Pagination(
                page=999999,
                limit=100,
                totalPages=10000,
                totalItems=1000000,
                hasNext=False,
                hasPrev=True,
            )

            assert instance.page == 999999
            assert instance.limit == 100

        def test_pagination_with_large_page_number(self):
            """Test pagination with very large page number."""
            instance = Pagination(
                page=1000000,
                limit=1,
                totalPages=1000000,
                totalItems=1000000,
                hasNext=False,
                hasPrev=True,
            )
            assert instance.page == 1000000

        def test_pagination_with_single_item(self):
            """Test pagination with single item."""
            instance = Pagination(
                page=1,
                limit=20,
                totalPages=1,
                totalItems=1,
                hasNext=False,
                hasPrev=False,
            )
            assert instance.total_items == 1
            assert instance.total_pages == 1


# =============================================================================
# PaginatedLinks Tests
# =============================================================================


class TestPaginatedLinks:
    """Test suite for PaginatedLinks schema."""

    def test_valid_links(self, valid_paginated_links):
        """Test valid paginated links."""
        instance = PaginatedLinks(**valid_paginated_links)
        assert instance.self == "/v1/resources?page=1&limit=20"
        assert instance.next == "/v1/resources?page=2&limit=20"

    def test_self_required(self):
        """Test self field is required."""
        with pytest.raises(ValidationError):
            PaginatedLinks(next="/page/2")

    def test_optional_links_can_be_none(self):
        """Test optional links can be None."""
        instance = PaginatedLinks(self="/page/1")
        assert instance.next is None
        assert instance.prev is None
        assert instance.first is None
        assert instance.last is None

    def test_all_links_provided(self, valid_paginated_links):
        """Test all links provided."""
        instance = PaginatedLinks(**valid_paginated_links)
        assert instance.self is not None
        assert instance.next is not None
        assert instance.prev is not None
        assert instance.first is not None
        assert instance.last is not None

    def test_only_self_link(self):
        """Test only self link provided (single page)."""
        instance = PaginatedLinks(self="/page/1")
        assert instance.self == "/page/1"
        assert instance.next is None
        assert instance.prev is None

    def test_special_characters_in_links(self):
        """Test special characters in pagination links."""
        instance = PaginatedLinks(
            self="/v1/resources?filter=active&page=1",
            next="/v1/resources?filter=active&page=2",
        )

        assert "filter=active" in instance.self
        assert "filter=active" in instance.next

    def test_unicode_in_links(self):
        """Test Unicode characters in links."""
        instance = PaginatedLinks(
            self="/v1/resources?search=测试", next="/v1/resources?search=测试&page=2"
        )
        assert "测试" in instance.self

    def test_model_dump(self, valid_paginated_links):
        """Test model_dump serialization."""
        instance = PaginatedLinks(**valid_paginated_links)
        dumped = instance.model_dump()
        assert dumped["self"] == "/v1/resources?page=1&limit=20"
        assert dumped["next"] == "/v1/resources?page=2&limit=20"

    def test_model_dump_json(self, valid_paginated_links):
        """Test model_dump_json serialization."""
        instance = PaginatedLinks(**valid_paginated_links)
        json_str = instance.model_dump_json(by_alias=True)
        parsed = json.loads(json_str)
        assert parsed["self"] == "/v1/resources?page=1&limit=20"
        assert "next" in parsed


# =============================================================================
# SuccessResponse Tests
# =============================================================================


class TestSuccessResponse:
    """Test suite for SuccessResponse schema."""

    def test_valid_success_response(self, valid_timestamp, valid_request_id):
        """Test valid success response."""
        response = SuccessResponse(
            success=True,
            message="Operation completed",
            timestamp=valid_timestamp,
            request_id=valid_request_id,
        )

        assert response.success is True
        assert response.message == "Operation completed"
        assert response.request_id == valid_request_id

    def test_success_must_be_true(self):
        """Test success must be True."""
        with pytest.raises(ValidationError) as exc_info:
            SuccessResponse(success=False)

        error_msg = str(exc_info.value)
        assert "Success must be True" in error_msg

    def test_message_optional(self):
        """Test message is optional."""
        response = SuccessResponse(success=True)
        assert response.message is None

    def test_timestamp_optional(self):
        """Test timestamp is optional."""
        response = SuccessResponse(success=True)
        assert response.timestamp is None

    def test_request_id_optional(self):
        """Test request_id is optional."""
        response = SuccessResponse(success=True)
        assert response.request_id is None

    def test_empty_message(self):
        """Test empty string message is valid."""
        response = SuccessResponse(success=True, message="")
        assert response.message == ""

    def test_long_message(self):
        """Test very long message."""
        long_message = "a" * 10000
        response = SuccessResponse(success=True, message=long_message)
        assert len(response.message) == 10000

    def test_unicode_in_message(self):
        """Test Unicode characters in message."""
        response = SuccessResponse(success=True, message="操作成功完成 🎉")
        assert "🎉" in response.message

    class TestAliasBehavior:
        """Test field aliases work correctly."""

        def test_aliases_work_with_field_names(self):
            """Test using Python field names."""
            response = SuccessResponse(success=True, request_id="req_123")
            assert response.request_id == "req_123"

        def test_aliases_work_with_alias_names(self):
            """Test using JSON alias names."""
            response = SuccessResponse(success=True, requestId="req_123")
            assert response.request_id == "req_123"

        def test_populate_by_name_enabled(self):
            """Test both field name and alias work for input."""
            response1 = SuccessResponse(success=True, request_id="req_1")
            response2 = SuccessResponse(success=True, requestId="req_2")
            assert response1.request_id == "req_1"
            assert response2.request_id == "req_2"

    class TestSerialization:
        """Test serialization behavior."""

        def test_model_dump_with_aliases(self, valid_request_id):
            """Test model_dump includes aliases."""
            response = SuccessResponse(success=True, request_id=valid_request_id)
            dumped = response.model_dump(by_alias=True)
            assert "requestId" in dumped
            assert dumped["requestId"] == valid_request_id

        def test_model_dump_json(self, valid_request_id):
            """Test model_dump_json serialization."""
            response = SuccessResponse(
                success=True, message="Success", request_id=valid_request_id
            )
            json_str = response.model_dump_json(by_alias=True)
            parsed = json.loads(json_str)
            assert parsed["success"] is True
            assert "requestId" in parsed

        def test_round_trip_serialization(self, valid_request_id):
            """Test round-trip serialization/deserialization."""
            response1 = SuccessResponse(
                success=True, message="Test", request_id=valid_request_id
            )
            json_str = response1.model_dump_json(by_alias=True)
            response2 = SuccessResponse.model_validate_json(json_str)

            assert response1.success == response2.success
            assert response1.message == response2.message
            assert response1.request_id == response2.request_id


# =============================================================================
# ListResponse Tests
# =============================================================================


class TestListResponse:
    """Test suite for ListResponse schema."""

    def test_valid_list_response(self, valid_pagination_data):
        """Test valid list response."""
        pagination = Pagination(**valid_pagination_data)

        response = ListResponse(
            success=True, data=[{"id": 1, "name": "Item 1"}], pagination=pagination
        )

        assert response.success is True
        assert len(response.data) == 1
        assert response.pagination.page == 1

    def test_data_required(self):
        """Test data field is required."""
        with pytest.raises(ValidationError):
            ListResponse(
                success=True,
                pagination=Pagination(
                    page=1,
                    limit=20,
                    totalPages=1,
                    totalItems=0,
                    hasNext=False,
                    hasPrev=False,
                ),
            )

    def test_pagination_required(self):
        """Test pagination field is required."""
        with pytest.raises(ValidationError):
            ListResponse(success=True, data=[])

    def test_filters_optional(self, valid_pagination_data):
        """Test filters is optional."""
        pagination = Pagination(**valid_pagination_data)

        response = ListResponse(
            success=True, data=[], pagination=pagination, filters={"status": "active"}
        )

        assert response.filters == {"status": "active"}

    def test_links_optional(self, valid_pagination_data, valid_paginated_links):
        """Test links is optional."""
        pagination = Pagination(**valid_pagination_data)
        links = PaginatedLinks(**valid_paginated_links)

        response = ListResponse(
            success=True, data=[], pagination=pagination, _links=links
        )

        assert response.links is not None
        assert response.links.self == "/v1/resources?page=1&limit=20"

    def test_empty_data_list(self, valid_pagination_data):
        """Test empty data list is valid."""
        pagination = Pagination(**valid_pagination_data)
        response = ListResponse(success=True, data=[], pagination=pagination)
        assert response.data == []

    def test_large_data_list(self, valid_pagination_data):
        """Test large data list."""
        pagination = Pagination(**valid_pagination_data)
        large_data = [{"id": i} for i in range(1000)]
        response = ListResponse(success=True, data=large_data, pagination=pagination)
        assert len(response.data) == 1000

    def test_complex_data_objects(self, valid_pagination_data):
        """Test complex data objects in list."""
        pagination = Pagination(**valid_pagination_data)
        complex_data = [
            {"id": 1, "nested": {"key": "value"}},
            {"id": 2, "array": [1, 2, 3]},
        ]
        response = ListResponse(success=True, data=complex_data, pagination=pagination)
        assert len(response.data) == 2

    def test_filters_with_complex_values(self, valid_pagination_data):
        """Test filters with complex values."""
        pagination = Pagination(**valid_pagination_data)
        response = ListResponse(
            success=True,
            data=[],
            pagination=pagination,
            filters={"status": "active", "tags": ["tag1", "tag2"], "count": 5},
        )
        assert response.filters["status"] == "active"
        assert response.filters["tags"] == ["tag1", "tag2"]

    class TestAliasBehavior:
        """Test field aliases work correctly."""

        def test_aliases_work_with_field_names(self, valid_pagination_data):
            """Test using Python field names."""
            pagination = Pagination(**valid_pagination_data)

            response = ListResponse(
                success=True, data=[], pagination=pagination, links=None
            )
            assert response.links is None

        def test_aliases_work_with_alias_names(
            self, valid_pagination_data, valid_paginated_links
        ):
            """Test using JSON alias names."""
            pagination = Pagination(**valid_pagination_data)
            links = PaginatedLinks(**valid_paginated_links)

            response = ListResponse(
                success=True, data=[], pagination=pagination, _links=links
            )
            assert response.links is not None

    class TestSerialization:
        """Test serialization behavior."""

        def test_model_dump_json(self, valid_pagination_data):
            """Test model_dump_json serialization."""
            pagination = Pagination(**valid_pagination_data)
            response = ListResponse(
                success=True, data=[{"id": 1}], pagination=pagination
            )

            json_str = response.model_dump_json()
            parsed = json.loads(json_str)

            assert parsed["success"] is True
            assert "pagination" in parsed
            assert len(parsed["data"]) == 1

        def test_round_trip_serialization(self, valid_pagination_data):
            """Test round-trip serialization/deserialization."""
            pagination = Pagination(**valid_pagination_data)
            response1 = ListResponse(
                success=True, data=[{"id": 1}], pagination=pagination
            )
            json_str = response1.model_dump_json()
            response2 = ListResponse.model_validate_json(json_str)

            assert response1.success == response2.success
            assert len(response1.data) == len(response2.data)
            assert response1.pagination.page == response2.pagination.page


# =============================================================================
# PhoneNumberStr Custom Type Tests
# =============================================================================


class TestPhoneNumberStr:
    """Test suite for PhoneNumberStr custom type."""

    class TestModelForTypeTesting(BaseModel):
        """Test model using PhoneNumberStr."""

        phone: PhoneNumberStr

    @pytest.mark.parametrize(
        "phone_number,is_valid",
        [
            ("+1234567890", True),
            ("+441234567890", True),
            ("+919876543210", True),
            ("+123456789012345", True),  # 15 digits max
            ("1234567890", False),  # Missing plus
            ("+1", False),  # Too short (need at least 2 digits after plus)
            ("+1234567890123456", False),  # Too long (16 digits)
            ("+abc", False),  # Invalid characters
            ("", False),  # Empty string
            (None, False),  # None not allowed
        ],
    )
    def test_phone_validation(self, phone_number, is_valid):
        """Test phone number validation."""
        if is_valid:
            instance = self.TestModelForTypeTesting(phone=phone_number)
            assert instance.phone == phone_number
        else:
            with pytest.raises(ValidationError):
                self.TestModelForTypeTesting(phone=phone_number)

    def test_phone_strip_whitespace(self):
        """Test phone number whitespace is stripped."""
        instance = self.TestModelForTypeTesting(phone="  +1234567890   ")
        assert instance.phone == "+1234567890"

    def test_phone_leading_zeros_after_plus(self):
        """Test phone number with leading zeros after plus is invalid."""
        with pytest.raises(ValidationError):
            self.TestModelForTypeTesting(phone="+01234567890")

    def test_phone_minimum_length(self):
        """Test phone number minimum length (+ and 1 digit)."""
        instance = self.TestModelForTypeTesting(phone="+12")
        assert instance.phone == "+12"

    def test_phone_maximum_length(self):
        """Test phone number maximum length (+ and 15 digits)."""
        instance = self.TestModelForTypeTesting(phone="+123456789012345")
        assert instance.phone == "+123456789012345"

    def test_phone_with_spaces_invalid(self):
        """Test phone number with internal spaces is invalid."""
        with pytest.raises(ValidationError):
            self.TestModelForTypeTesting(phone="+1 234 567 890")

    def test_phone_with_dashes_invalid(self):
        """Test phone number with dashes is invalid."""
        with pytest.raises(ValidationError):
            self.TestModelForTypeTesting(phone="+1-234-567-890")

    def test_phone_error_message(self):
        """Test phone number validation error message."""
        with pytest.raises(ValidationError) as exc_info:
            self.TestModelForTypeTesting(phone="1234567890")

        error_msg = str(exc_info.value)
        assert "E.164 format" in error_msg

    def test_model_dump(self):
        """Test model_dump serialization."""
        instance = self.TestModelForTypeTesting(phone="+1234567890")
        dumped = instance.model_dump()
        assert dumped["phone"] == "+1234567890"

    def test_model_dump_json(self):
        """Test model_dump_json serialization."""
        instance = self.TestModelForTypeTesting(phone="+1234567890")
        json_str = instance.model_dump_json()
        parsed = json.loads(json_str)
        assert parsed["phone"] == "+1234567890"


# =============================================================================
# ObjectIdStr Custom Type Tests
# =============================================================================


class TestObjectIdStr:
    """Test suite for ObjectIdStr custom type."""

    class TestModelForTypeTesting(BaseModel):
        """Test model using ObjectIdStr."""

        object_id: ObjectIdStr

    @pytest.mark.parametrize(
        "object_id,is_valid",
        [
            ("507f1f77bcf86cd799439011", True),  # 24 hex chars
            ("000000000000000000000000", True),  # All zeros
            ("ffffffffffffffffffffffff", True),  # All f's
            ("507f1f77bcf86cd79943901", False),  # Too short (23 chars)
            ("507f1f77bcf86cd7994390111", False),  # Too long (25 chars)
            ("507f1f77bcf86cd79943901g", False),  # Invalid hex char (g)
            ("", False),  # Empty string
            (None, False),  # None not allowed
        ],
    )
    def test_object_id_validation(self, object_id, is_valid):
        """Test ObjectId validation."""
        if is_valid:
            instance = self.TestModelForTypeTesting(object_id=object_id)
            assert instance.object_id == object_id
        else:
            with pytest.raises(ValidationError):
                self.TestModelForTypeTesting(object_id=object_id)

    def test_object_id_uppercase_hex(self):
        """Test ObjectId with uppercase hex characters is invalid."""
        with pytest.raises(ValidationError):
            self.TestModelForTypeTesting(object_id="507F1F77BCF86CD799439011")

    def test_object_id_with_spaces(self):
        """Test ObjectId with spaces is invalid."""
        with pytest.raises(ValidationError):
            self.TestModelForTypeTesting(object_id="507f1f77bcf86cd799439011 ")

    def test_object_id_exact_length(self):
        """Test ObjectId must be exactly 24 characters."""
        instance = self.TestModelForTypeTesting(object_id="507f1f77bcf86cd799439011")
        assert len(instance.object_id) == 24

    def test_object_id_error_message(self):
        """Test ObjectId validation error message."""
        with pytest.raises(ValidationError) as exc_info:
            self.TestModelForTypeTesting(object_id="invalid")

        error_msg = str(exc_info.value)
        assert "ObjectId" in error_msg

    def test_model_dump(self):
        """Test model_dump serialization."""
        instance = self.TestModelForTypeTesting(object_id="507f1f77bcf86cd799439011")
        dumped = instance.model_dump()
        assert dumped["object_id"] == "507f1f77bcf86cd799439011"

    def test_model_dump_json(self):
        """Test model_dump_json serialization."""
        instance = self.TestModelForTypeTesting(object_id="507f1f77bcf86cd799439011")
        json_str = instance.model_dump_json()
        parsed = json.loads(json_str)
        assert parsed["object_id"] == "507f1f77bcf86cd799439011"


# =============================================================================
# TimestampMixin Tests
# =============================================================================


class TestTimestampMixin:
    """Test suite for TimestampMixin."""

    class TestModelWithMixin(TimestampMixin):
        """Test model using TimestampMixin."""

        name: str

    def test_timestamp_fields_optional(self):
        """Test timestamp fields are optional."""
        instance = self.TestModelWithMixin(name="Test")
        assert instance.created_at is None
        assert instance.updated_at is None

    def test_timestamp_fields_can_be_set(self, valid_timestamp):
        """Test timestamp fields can be set."""
        instance = self.TestModelWithMixin(
            name="Test", created_at=valid_timestamp, updated_at=valid_timestamp
        )
        assert instance.created_at == valid_timestamp
        assert instance.updated_at == valid_timestamp

    def test_alias_behavior(self, valid_timestamp):
        """Test alias behavior."""
        instance = self.TestModelWithMixin(
            name="Test", createdAt=valid_timestamp, updatedAt=valid_timestamp
        )
        assert instance.created_at == valid_timestamp
        assert instance.updated_at == valid_timestamp

    def test_only_created_at(self, valid_timestamp):
        """Test only created_at is set."""
        instance = self.TestModelWithMixin(name="Test", created_at=valid_timestamp)
        assert instance.created_at == valid_timestamp
        assert instance.updated_at is None

    def test_only_updated_at(self, valid_timestamp):
        """Test only updated_at is set."""
        instance = self.TestModelWithMixin(name="Test", updated_at=valid_timestamp)
        assert instance.created_at is None
        assert instance.updated_at == valid_timestamp

    def test_model_dump_with_aliases(self, valid_timestamp):
        """Test model_dump includes aliases."""
        instance = self.TestModelWithMixin(
            name="Test", created_at=valid_timestamp, updated_at=valid_timestamp
        )
        dumped = instance.model_dump(by_alias=True)
        assert "createdAt" in dumped
        assert "updatedAt" in dumped

    def test_model_dump_json(self, valid_timestamp):
        """Test model_dump_json serialization."""
        instance = self.TestModelWithMixin(name="Test", created_at=valid_timestamp)
        json_str = instance.model_dump_json(by_alias=True)
        parsed = json.loads(json_str)
        assert "createdAt" in parsed or "created_at" in parsed


# =============================================================================
# AuditFields Tests
# =============================================================================


class TestAuditFields:
    """Test suite for AuditFields."""

    def test_required_fields(self):
        """Test created_at is required."""
        with pytest.raises(ValidationError):
            AuditFields(created_by="usr_123")

    def test_valid_audit_fields(self, valid_timestamp):
        """Test valid audit fields."""
        instance = AuditFields(
            created_by="usr_12345abcde",
            created_at=valid_timestamp,
            updated_at=valid_timestamp,
            published_at=valid_timestamp,
        )

        assert instance.created_by == "usr_12345abcde"
        assert instance.created_at == valid_timestamp
        assert instance.updated_at == valid_timestamp
        assert instance.published_at == valid_timestamp

    def test_optional_fields_can_be_none(self, valid_timestamp):
        """Test optional fields can be None."""
        instance = AuditFields(
            created_at=valid_timestamp,
            created_by=None,
            updated_at=None,
            published_at=None,
        )

        assert instance.created_by is None
        assert instance.updated_at is None
        assert instance.published_at is None

    def test_alias_behavior(self, valid_timestamp):
        """Test alias behavior."""
        instance = AuditFields(
            createdBy="usr_123",
            createdAt=valid_timestamp,
            updatedAt=valid_timestamp,
            publishedAt=valid_timestamp,
        )

        assert instance.created_by == "usr_123"
        assert instance.created_at == valid_timestamp
        assert instance.updated_at == valid_timestamp
        assert instance.published_at == valid_timestamp

    def test_only_required_field(self, valid_timestamp):
        """Test only required field (created_at) is provided."""
        instance = AuditFields(created_at=valid_timestamp)
        assert instance.created_at == valid_timestamp
        assert instance.created_by is None
        assert instance.updated_at is None
        assert instance.published_at is None

    def test_model_dump_with_aliases(self, valid_timestamp):
        """Test model_dump includes aliases."""
        instance = AuditFields(created_by="usr_123", created_at=valid_timestamp)
        dumped = instance.model_dump(by_alias=True)
        assert "createdBy" in dumped
        assert "createdAt" in dumped

    def test_model_dump_json(self, valid_timestamp):
        """Test model_dump_json serialization."""
        instance = AuditFields(created_by="usr_123", created_at=valid_timestamp)
        json_str = instance.model_dump_json(by_alias=True)
        parsed = json.loads(json_str)
        assert "createdAt" in parsed or "created_at" in parsed


# =============================================================================
# Integration Tests
# =============================================================================


class TestIntegration:
    """Integration tests combining multiple schemas."""

    def test_error_response_with_multiple_errors(
        self, valid_timestamp, valid_request_id
    ):
        """Test problem detail with multiple field errors."""
        errors = [
            ProblemDetailError(
                field="password", message="Password too weak", code="WEAK"
            ),
            ProblemDetailError(
                field="email", message="Email already exists", code="DUPLICATE"
            ),
        ]

        error_response = ProblemDetail(
            type="https://api.edulearn.com/errors/validation",
            title="Validation Error",
            status=422,
            detail="Multiple validation errors",
            errors=errors,
            timestamp=valid_timestamp,
            request_id=valid_request_id,
        )

        assert len(error_response.errors) == 2
        assert error_response.errors[0].field == "password"
        assert error_response.errors[1].field == "email"

    def test_paginated_response_with_links(
        self, valid_pagination_data, valid_paginated_links
    ):
        """Test list response with HATEOAS links."""
        pagination = Pagination(**valid_pagination_data)
        links = PaginatedLinks(**valid_paginated_links)

        response = ListResponse(
            success=True,
            data=[{"id": 1}, {"id": 2}],
            pagination=pagination,
            _links=links,
        )

        assert response.success is True
        assert len(response.data) == 2
        assert response.pagination.total_pages == 5
        assert response.links.next == "/v1/resources?page=2&limit=20"

    def test_success_response_with_request_id(self, valid_timestamp, valid_request_id):
        """Test success response with tracking."""
        response = SuccessResponse(
            success=True,
            message="User registered successfully",
            timestamp=valid_timestamp,
            request_id=valid_request_id,
        )

        assert response.success is True
        assert response.request_id == valid_request_id

    def test_full_error_response_serialization(self, valid_timestamp, valid_request_id):
        """Test full error response serialization."""
        errors = [
            ProblemDetailError(field="email", message="Invalid", code="INVALID"),
        ]
        error_response = ProblemDetail(
            type="https://api.edulearn.com/errors/validation",
            title="Validation Error",
            status=422,
            errors=errors,
            timestamp=valid_timestamp,
            request_id=valid_request_id,
        )

        json_str = error_response.model_dump_json(by_alias=True)
        parsed = json.loads(json_str)

        assert parsed["status"] == 422
        assert len(parsed["errors"]) == 1
        assert "requestId" in parsed

    def test_full_list_response_serialization(
        self, valid_pagination_data, valid_paginated_links
    ):
        """Test full list response serialization."""
        pagination = Pagination(**valid_pagination_data)
        links = PaginatedLinks(**valid_paginated_links)

        response = ListResponse(
            success=True,
            data=[{"id": 1, "name": "Item"}],
            pagination=pagination,
            _links=links,
            filters={"status": "active"},
        )

        json_str = response.model_dump_json(by_alias=True)
        parsed = json.loads(json_str)

        assert parsed["success"] is True
        assert "pagination" in parsed
        assert "_links" in parsed or "links" in parsed
        assert parsed["filters"]["status"] == "active"


# =============================================================================
# Error Message Tests
# =============================================================================


class TestErrorMessages:
    """Test validation error messages are clear."""

    def test_pagination_page_error_message(self):
        """Test page validation error message."""
        with pytest.raises(ValidationError) as exc_info:
            Pagination(
                page=0,
                limit=20,
                totalPages=5,
                totalItems=100,
                hasNext=True,
                hasPrev=False,
            )

        error_msg = str(exc_info.value)
        assert "page" in error_msg.lower()

    def test_pagination_limit_error_message(self):
        """Test limit validation error message."""
        with pytest.raises(ValidationError) as exc_info:
            Pagination(
                page=1,
                limit=200,
                totalPages=5,
                totalItems=100,
                hasNext=True,
                hasPrev=False,
            )

        error_msg = str(exc_info.value)
        assert "limit" in error_msg.lower()

    def test_success_response_error_message(self):
        """Test success response validation error message."""
        with pytest.raises(ValidationError) as exc_info:
            SuccessResponse(success=False)

        error_msg = str(exc_info.value)
        assert "Success must be True" in error_msg

    def test_phone_number_error_message(self):
        """Test phone number validation error message."""

        class TestModel(BaseModel):
            phone: PhoneNumberStr

        with pytest.raises(ValidationError) as exc_info:
            TestModel(phone="1234567890")

        error_msg = str(exc_info.value)
        assert "E.164 format" in error_msg

    def test_object_id_error_message(self):
        """Test ObjectId validation error message."""

        class TestModel(BaseModel):
            oid: ObjectIdStr

        with pytest.raises(ValidationError) as exc_info:
            TestModel(oid="invalid")

        error_msg = str(exc_info.value)
        assert "ObjectId" in error_msg

    def test_problem_detail_status_error_message(self):
        """Test ProblemDetail status validation error message."""
        with pytest.raises(ValidationError) as exc_info:
            ProblemDetail(type="https://test.com/error", title="Test", status=99)

        error_msg = str(exc_info.value)
        assert "status" in error_msg.lower()

    def test_problem_detail_required_field_error_message(self):
        """Test ProblemDetail required field error message."""
        with pytest.raises(ValidationError) as exc_info:
            ProblemDetail(title="Test", status=400)

        error_msg = str(exc_info.value)
        assert "type" in error_msg.lower()
