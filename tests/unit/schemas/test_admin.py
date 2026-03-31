"""
Comprehensive test suite for Admin Analytics Pydantic schemas
Generated: 2026-03-30

Test coverage includes:
- PeriodRange
- AnalyticsSummary
- UserTrendDataPoint, RevenueTrendDataPoint, EngagementTrendDataPoint
- AnalyticsTrends
- TopResource
- UserRetention
- AIUsageMetrics
- AnalyticsDashboard
- AnalyticsQueryParams
"""

import json
from datetime import date, datetime, timedelta

import pytest
from app.schemas.admin import (
    AIUsageMetrics,
    AnalyticsDashboard,
    AnalyticsQueryParams,
    AnalyticsSummary,
    AnalyticsTrends,
    EngagementTrendDataPoint,
    PeriodRange,
    RevenueTrendDataPoint,
    TopResource,
    UserRetention,
    UserTrendDataPoint,
)
from pydantic import ValidationError

# ============================================================================
# Fixtures
# ============================================================================


@pytest.fixture
def valid_period_data():
    """Provide valid PeriodRange data."""
    return {
        "from": datetime(2024, 1, 1, 0, 0, 0),
        "to": datetime(2024, 3, 1, 0, 0, 0),
    }


@pytest.fixture
def valid_summary_data():
    """Provide valid AnalyticsSummary data."""
    return {
        "totalUsers": 125000,
        "newUsers": 5432,
        "activeUsers": 32450,
        "totalDownloads": 345678,
        "totalPurchases": 12345,
        "revenue": 987654.32,
        "avgRating": 4.7,
        "completionRate": 0.68,
    }


@pytest.fixture
def valid_user_trend_data():
    """Provide valid UserTrendDataPoint data."""
    return {
        "date": date(2024, 1, 1),
        "count": 1000,
    }


@pytest.fixture
def valid_revenue_trend_data():
    """Provide valid RevenueTrendDataPoint data."""
    return {
        "date": date(2024, 1, 1),
        "amount": 15000.00,
    }


@pytest.fixture
def valid_engagement_trend_data():
    """Provide valid EngagementTrendDataPoint data."""
    return {
        "date": date(2024, 1, 1),
        "avgSessionMinutes": 45.5,
        "avgQuizzesTaken": 3.5,
        "avgResourcesAccessed": 12.8,
    }


@pytest.fixture
def valid_top_resource_data():
    """Provide valid TopResource data."""
    return {
        "resourceId": "res_grammar_123",
        "title": "English Grammar Mastery",
        "downloads": 15420,
        "rating": 4.7,
        "views": 25000,
        "completions": 12345,
    }


@pytest.fixture
def valid_retention_data():
    """Provide valid UserRetention data."""
    return {
        "day1": 0.75,
        "day7": 0.45,
        "day30": 0.28,
        "day90": 0.15,
    }


@pytest.fixture
def valid_ai_usage_data():
    """Provide valid AIUsageMetrics data."""
    return {
        "totalQueries": 125000,
        "avgResponseTime": 1250,
        "topTopics": ["grammar", "vocabulary", "pronunciation"],
        "uniqueUsers": 8500,
        "avgQueriesPerUser": 14.7,
    }


@pytest.fixture
def valid_dashboard_data(valid_period_data, valid_summary_data, valid_retention_data):
    """Provide valid AnalyticsDashboard data."""
    return {
        "period": valid_period_data,
        "summary": valid_summary_data,
        "trends": {
            "users": [{"date": date(2024, 1, 1), "count": 1000}],
            "revenue": [{"date": date(2024, 1, 1), "amount": 15000}],
            "engagement": [
                {
                    "date": date(2024, 1, 1),
                    "avgSessionMinutes": 45.5,
                    "avgQuizzesTaken": 3.5,
                    "avgResourcesAccessed": 12.8,
                }
            ],
        },
        "topResources": [
            {
                "resourceId": "res_grammar_123",
                "title": "English Grammar Mastery",
                "downloads": 15420,
                "rating": 4.7,
            }
        ],
        "userRetention": valid_retention_data,
        "aiUsage": {
            "totalQueries": 125000,
            "avgResponseTime": 1250,
            "topTopics": ["grammar"],
        },
    }


# ============================================================================
# PeriodRange Tests
# ============================================================================


class TestPeriodRange:
    """Test suite for PeriodRange schema."""

    class TestFieldValidation:
        """Test field validation."""

        def test_valid_period_range(self, valid_period_data):
            """Test valid period range."""
            instance = PeriodRange(**valid_period_data)
            assert instance.from_date == valid_period_data["from"]
            assert instance.to_date == valid_period_data["to"]

        def test_end_date_before_start_date_raises_error(self):
            """Test error when end date is before start date."""
            data = {
                "from": datetime(2024, 3, 1),
                "to": datetime(2024, 1, 1),
            }

            with pytest.raises(ValidationError) as exc_info:
                PeriodRange(**data)

            error_msg = str(exc_info.value)
            assert "End date must be after start date" in error_msg

        def test_equal_dates_are_valid(self):
            """Test equal from and to dates are valid."""
            data = {
                "from": datetime(2024, 1, 1),
                "to": datetime(2024, 1, 1),
            }

            instance = PeriodRange(**data)
            assert instance.from_date == instance.to_date

    class TestAliasBehavior:
        """Test field aliases work correctly."""

        def test_aliases_work_with_field_names(self):
            """Test using Python field names (populate_by_name=True)."""
            instance = PeriodRange(
                from_date=datetime(2024, 1, 1), to_date=datetime(2024, 3, 1)
            )
            assert instance.from_date == datetime(2024, 1, 1)

        def test_aliases_work_with_alias_names(self):
            """Test using JSON alias names via dict unpacking.

            BUG FIX 2: `from` is a Python reserved keyword and cannot be used
            as a bare keyword argument.  The correct approach is to unpack a
            dict so Pydantic receives the alias key as a string.
            """
            instance = PeriodRange(
                **{"from": datetime(2024, 1, 1), "to": datetime(2024, 3, 1)}
            )
            assert instance.from_date == datetime(2024, 1, 1)

        def test_model_dump_by_alias(self):
            """Test model_dump with by_alias=True."""
            instance = PeriodRange(
                from_date=datetime(2024, 1, 1), to_date=datetime(2024, 3, 1)
            )
            dumped = instance.model_dump(by_alias=True)
            assert "from" in dumped
            assert "to" in dumped

    class TestSerialization:
        """Test serialization behaviour."""

        def test_model_dump_uses_python_names_by_default(self):
            """model_dump() without by_alias should use Python field names."""
            instance = PeriodRange(
                from_date=datetime(2024, 1, 1),
                to_date=datetime(2024, 3, 1),
            )
            dumped = instance.model_dump()
            assert "from_date" in dumped
            assert "to_date" in dumped

        def test_model_dump_json_roundtrip(self):
            """JSON serialise then parse back gives identical datetimes."""
            instance = PeriodRange(
                from_date=datetime(2024, 1, 1, 12, 0, 0),
                to_date=datetime(2024, 3, 1, 18, 30, 0),
            )
            json_str = instance.model_dump_json(by_alias=True)
            parsed = json.loads(json_str)
            assert "from" in parsed
            assert "to" in parsed
            # Datetimes are serialised as ISO strings
            assert "2024-01-01" in parsed["from"]
            assert "2024-03-01" in parsed["to"]

        def test_model_validate_from_dict(self, valid_period_data):
            """model_validate works with alias keys."""
            instance = PeriodRange.model_validate(valid_period_data)
            assert instance.from_date == valid_period_data["from"]

    class TestEdgeCases:
        """Edge cases for PeriodRange."""

        def test_missing_from_date_raises_error(self):
            """Omitting from/from_date must raise ValidationError."""
            with pytest.raises(ValidationError):
                PeriodRange(to_date=datetime(2024, 3, 1))

        def test_missing_to_date_raises_error(self):
            """Omitting to/to_date must raise ValidationError."""
            with pytest.raises(ValidationError):
                PeriodRange(from_date=datetime(2024, 1, 1))

        def test_none_dates_raise_error(self):
            """None values for required datetime fields must raise ValidationError."""
            with pytest.raises(ValidationError):
                PeriodRange(from_date=None, to_date=datetime(2024, 3, 1))

        def test_single_second_gap_is_valid(self):
            """A gap of exactly one second between dates is valid."""
            base = datetime(2024, 6, 15, 12, 0, 0)
            instance = PeriodRange(from_date=base, to_date=base + timedelta(seconds=1))
            assert instance.to_date > instance.from_date


# ============================================================================
# AnalyticsSummary Tests
# ============================================================================


class TestAnalyticsSummary:
    """Test suite for AnalyticsSummary schema."""

    class TestFieldValidation:
        """Test numeric field constraints."""

        # BUG FIX 3: The original parametrize used camelCase alias keys
        # (e.g. "totalUsers") as the argument to `getattr`.  Pydantic stores
        # values under the Python attribute name, so the correct key for
        # `getattr` is the snake_case name.  A lookup table maps alias → attr.
        _ALIAS_TO_ATTR = {
            "totalUsers": "total_users",
            "newUsers": "new_users",
            "activeUsers": "active_users",
            "totalDownloads": "total_downloads",
            "totalPurchases": "total_purchases",
            "revenue": "revenue",
            "avgRating": "avg_rating",
            "completionRate": "completion_rate",
        }

        @pytest.mark.parametrize(
            "field,value,is_valid",
            [
                ("totalUsers", 0, True),
                ("totalUsers", 1000, True),
                ("totalUsers", -1, False),
                ("newUsers", 0, True),
                ("newUsers", -1, False),
                ("activeUsers", 0, True),
                ("activeUsers", -1, False),
                ("totalDownloads", 0, True),
                ("totalDownloads", -1, False),
                ("totalPurchases", 0, True),
                ("totalPurchases", -1, False),
                ("revenue", 0, True),
                ("revenue", 1000.50, True),
                ("revenue", -0.01, False),
                ("avgRating", 0, True),
                ("avgRating", 2.5, True),
                ("avgRating", 5, True),
                ("avgRating", -0.1, False),
                ("avgRating", 5.1, False),
                ("completionRate", 0, True),
                ("completionRate", 0.5, True),
                ("completionRate", 1, True),
                ("completionRate", -0.1, False),
                ("completionRate", 1.1, False),
            ],
        )
        def test_numeric_field_constraints(self, field, value, is_valid):
            """Test numeric field constraints."""
            data = {
                "totalUsers": 100,
                "newUsers": 10,
                "activeUsers": 50,
                "totalDownloads": 1000,
                "totalPurchases": 100,
                "revenue": 1000.0,
                "avgRating": 4.5,
                "completionRate": 0.75,
            }
            data[field] = value

            if is_valid:
                instance = AnalyticsSummary(**data)
                attr_name = self._ALIAS_TO_ATTR[field]
                assert getattr(instance, attr_name) == value
            else:
                with pytest.raises(ValidationError):
                    AnalyticsSummary(**data)

    class TestAliasBehavior:
        """Test field aliases work correctly."""

        def test_aliases_work_with_field_names(self, valid_summary_data):
            """Test using Python field names."""
            instance = AnalyticsSummary(
                total_users=valid_summary_data["totalUsers"],
                new_users=valid_summary_data["newUsers"],
                active_users=valid_summary_data["activeUsers"],
                total_downloads=valid_summary_data["totalDownloads"],
                total_purchases=valid_summary_data["totalPurchases"],
                revenue=valid_summary_data["revenue"],
                avg_rating=valid_summary_data["avgRating"],
                completion_rate=valid_summary_data["completionRate"],
            )
            assert instance.total_users == valid_summary_data["totalUsers"]

        def test_aliases_work_with_alias_names(self, valid_summary_data):
            """Test using JSON alias names."""
            instance = AnalyticsSummary(**valid_summary_data)
            assert instance.total_users == valid_summary_data["totalUsers"]

    class TestSerialization:
        """Test serialization/deserialization."""

        def test_model_dump_by_alias(self, valid_summary_data):
            """Test model_dump with by_alias=True."""
            instance = AnalyticsSummary(**valid_summary_data)
            dumped = instance.model_dump(by_alias=True)

            assert "totalUsers" in dumped
            assert "newUsers" in dumped
            assert "activeUsers" in dumped
            assert "avgRating" in dumped
            assert "completionRate" in dumped

        def test_model_dump_without_alias(self, valid_summary_data):
            """model_dump() uses Python attribute names by default."""
            instance = AnalyticsSummary(**valid_summary_data)
            dumped = instance.model_dump()

            assert "total_users" in dumped
            assert "avg_rating" in dumped
            assert "completion_rate" in dumped
            # Alias keys must NOT appear
            assert "totalUsers" not in dumped

        def test_model_dump_json_contains_all_fields(self, valid_summary_data):
            """model_dump_json with by_alias produces valid JSON with all fields."""
            instance = AnalyticsSummary(**valid_summary_data)
            json_str = instance.model_dump_json(by_alias=True)
            parsed = json.loads(json_str)

            assert parsed["totalUsers"] == valid_summary_data["totalUsers"]
            assert parsed["revenue"] == valid_summary_data["revenue"]
            assert parsed["avgRating"] == pytest.approx(valid_summary_data["avgRating"])

        def test_model_validate_roundtrip(self, valid_summary_data):
            """model_validate on a dumped dict reproduces the same instance."""
            instance = AnalyticsSummary(**valid_summary_data)
            dumped = instance.model_dump(by_alias=True)
            restored = AnalyticsSummary.model_validate(dumped)
            assert restored.total_users == instance.total_users
            assert restored.revenue == instance.revenue

    class TestEdgeCases:
        """Edge cases for AnalyticsSummary."""

        def test_zero_values_for_all_fields(self):
            """All zero values satisfy ge=0 constraints."""
            instance = AnalyticsSummary(
                total_users=0,
                new_users=0,
                active_users=0,
                total_downloads=0,
                total_purchases=0,
                revenue=0.0,
                avg_rating=0.0,
                completion_rate=0.0,
            )
            assert instance.total_users == 0
            assert instance.revenue == 0.0

        def test_boundary_max_values(self):
            """avg_rating=5 and completion_rate=1 are valid upper boundaries."""
            instance = AnalyticsSummary(
                total_users=1,
                new_users=1,
                active_users=1,
                total_downloads=1,
                total_purchases=1,
                revenue=0.01,
                avg_rating=5.0,
                completion_rate=1.0,
            )
            assert instance.avg_rating == 5.0
            assert instance.completion_rate == 1.0

        def test_missing_required_field_raises_error(self, valid_summary_data):
            """Omitting a required field must raise ValidationError."""
            data = dict(valid_summary_data)
            del data["revenue"]
            with pytest.raises(ValidationError) as exc_info:
                AnalyticsSummary(**data)
            assert "revenue" in str(exc_info.value)


# ============================================================================
# Trend Data Point Tests
# ============================================================================


class TestUserTrendDataPoint:
    """Test suite for UserTrendDataPoint schema."""

    def test_valid_data_point(self, valid_user_trend_data):
        """Test valid user trend data point."""
        instance = UserTrendDataPoint(**valid_user_trend_data)
        assert instance.entry_date == valid_user_trend_data["date"]
        assert instance.count == valid_user_trend_data["count"]

    @pytest.mark.parametrize(
        "count,is_valid",
        [
            (0, True),
            (100, True),
            (-1, False),
        ],
    )
    def test_count_validation(self, count, is_valid):
        """Test count must be non-negative."""
        data = {"date": date(2024, 1, 1), "count": count}

        if is_valid:
            instance = UserTrendDataPoint(**data)
            assert instance.count == count
        else:
            with pytest.raises(ValidationError):
                UserTrendDataPoint(**data)

    def test_alias_behavior(self):
        """Test date alias works and model_dump respects by_alias."""
        instance = UserTrendDataPoint(date=date(2024, 1, 1), count=100)
        assert instance.entry_date == date(2024, 1, 1)

        dumped = instance.model_dump(by_alias=True)
        assert "date" in dumped
        assert "entry_date" not in dumped

    def test_python_field_name_accepted(self):
        """populate_by_name=True lets callers use entry_date= instead of date=."""
        instance = UserTrendDataPoint(entry_date=date(2024, 6, 1), count=50)
        assert instance.entry_date == date(2024, 6, 1)

    def test_model_dump_json_roundtrip(self, valid_user_trend_data):
        """JSON serialisation and parse-back preserves date and count."""
        instance = UserTrendDataPoint(**valid_user_trend_data)
        json_str = instance.model_dump_json(by_alias=True)
        parsed = json.loads(json_str)
        assert parsed["date"] == "2024-01-01"
        assert parsed["count"] == valid_user_trend_data["count"]

    def test_missing_count_raises_error(self):
        """Omitting count must raise ValidationError."""
        with pytest.raises(ValidationError):
            UserTrendDataPoint(date=date(2024, 1, 1))

    def test_missing_date_raises_error(self):
        """Omitting date must raise ValidationError."""
        with pytest.raises(ValidationError):
            UserTrendDataPoint(count=100)


class TestRevenueTrendDataPoint:
    """Test suite for RevenueTrendDataPoint schema."""

    def test_valid_data_point(self, valid_revenue_trend_data):
        """Test valid revenue trend data point."""
        instance = RevenueTrendDataPoint(**valid_revenue_trend_data)
        assert instance.entry_date == valid_revenue_trend_data["date"]
        assert instance.amount == valid_revenue_trend_data["amount"]

    @pytest.mark.parametrize(
        "amount,is_valid",
        [
            (0, True),
            (100.50, True),
            (-0.01, False),
        ],
    )
    def test_amount_validation(self, amount, is_valid):
        """Test amount must be non-negative."""
        data = {"date": date(2024, 1, 1), "amount": amount}

        if is_valid:
            instance = RevenueTrendDataPoint(**data)
            assert instance.amount == amount
        else:
            with pytest.raises(ValidationError):
                RevenueTrendDataPoint(**data)

    def test_alias_behavior(self):
        """Test date alias works and model_dump respects by_alias."""
        instance = RevenueTrendDataPoint(date=date(2024, 1, 1), amount=500.0)
        assert instance.entry_date == date(2024, 1, 1)
        dumped = instance.model_dump(by_alias=True)
        assert "date" in dumped

    def test_python_field_name_accepted(self):
        """populate_by_name=True lets callers use entry_date= instead of date=."""
        instance = RevenueTrendDataPoint(entry_date=date(2024, 6, 1), amount=999.99)
        assert instance.entry_date == date(2024, 6, 1)

    def test_model_dump_json_roundtrip(self, valid_revenue_trend_data):
        """JSON serialisation and parse-back preserves date and amount."""
        instance = RevenueTrendDataPoint(**valid_revenue_trend_data)
        json_str = instance.model_dump_json(by_alias=True)
        parsed = json.loads(json_str)
        assert parsed["date"] == "2024-01-01"
        assert parsed["amount"] == pytest.approx(valid_revenue_trend_data["amount"])


class TestEngagementTrendDataPoint:
    """Test suite for EngagementTrendDataPoint schema."""

    class TestFieldValidation:
        """Test field validation."""

        def test_valid_data_point(self, valid_engagement_trend_data):
            """Test valid engagement trend data point.

            BUG FIX (schema): The field was previously spelled `entrty_date`
            (typo). After the schema fix this assertion correctly uses
            `entry_date`.
            """
            instance = EngagementTrendDataPoint(**valid_engagement_trend_data)
            assert instance.entry_date == valid_engagement_trend_data["date"]
            assert (
                instance.avg_session_minutes
                == valid_engagement_trend_data["avgSessionMinutes"]
            )
            assert (
                instance.avg_quizzes_taken
                == valid_engagement_trend_data["avgQuizzesTaken"]
            )
            assert (
                instance.avg_resources_accessed
                == valid_engagement_trend_data["avgResourcesAccessed"]
            )

        @pytest.mark.parametrize(
            "avg_session,is_valid",
            [
                (0, True),
                (45.5, True),
                (-0.1, False),
            ],
        )
        def test_avg_session_minutes_validation(self, avg_session, is_valid):
            """Test avg_session_minutes must be non-negative."""
            data = {
                "date": date(2024, 1, 1),
                "avgSessionMinutes": avg_session,
            }

            if is_valid:
                instance = EngagementTrendDataPoint(**data)
                assert instance.avg_session_minutes == avg_session
            else:
                with pytest.raises(ValidationError):
                    EngagementTrendDataPoint(**data)

        def test_optional_fields_can_be_none(self):
            """Test avg_quizzes_taken and avg_resources_accessed can be None."""
            data = {
                "date": date(2024, 1, 1),
                "avgSessionMinutes": 45.5,
            }

            instance = EngagementTrendDataPoint(**data)
            assert instance.avg_quizzes_taken is None
            assert instance.avg_resources_accessed is None

    class TestAliasBehavior:
        """Test field aliases work correctly."""

        def test_alias_behavior_with_alias_names(self):
            """Test aliases work when using alias-key names."""
            instance = EngagementTrendDataPoint(
                date=date(2024, 1, 1),
                avgSessionMinutes=45.5,
                avgQuizzesTaken=3.5,
            )
            assert instance.entry_date == date(2024, 1, 1)

        def test_alias_behavior_with_python_field_names(self):
            """Test populate_by_name=True allows Python snake_case kwargs.

            BUG FIX (schema + test): The schema was missing populate_by_name=True
            so Python field names were rejected at runtime. This test verifies
            the fix works end-to-end.
            """
            instance = EngagementTrendDataPoint(
                entry_date=date(2024, 1, 1),
                avg_session_minutes=45.5,
                avg_quizzes_taken=3.5,
            )
            assert instance.entry_date == date(2024, 1, 1)
            assert instance.avg_session_minutes == 45.5

        def test_model_dump_by_alias(self, valid_engagement_trend_data):
            """model_dump(by_alias=True) outputs camelCase alias keys."""
            instance = EngagementTrendDataPoint(**valid_engagement_trend_data)
            dumped = instance.model_dump(by_alias=True)
            assert "date" in dumped
            assert "avgSessionMinutes" in dumped
            assert "avgQuizzesTaken" in dumped

    class TestSerialization:
        """Test serialization behaviour."""

        def test_model_dump_json_roundtrip(self, valid_engagement_trend_data):
            """JSON serialisation and parse-back preserves all fields."""
            instance = EngagementTrendDataPoint(**valid_engagement_trend_data)
            json_str = instance.model_dump_json(by_alias=True)
            parsed = json.loads(json_str)
            assert parsed["date"] == "2024-01-01"
            assert parsed["avgSessionMinutes"] == pytest.approx(45.5)
            assert parsed["avgQuizzesTaken"] == pytest.approx(3.5)

        def test_none_optional_fields_serialise_as_null(self):
            """Optional fields set to None appear as null in JSON output."""
            instance = EngagementTrendDataPoint(
                date=date(2024, 1, 1),
                avgSessionMinutes=30.0,
            )
            json_str = instance.model_dump_json(by_alias=True)
            parsed = json.loads(json_str)
            assert parsed["avgQuizzesTaken"] is None
            assert parsed["avgResourcesAccessed"] is None


# ============================================================================
# AnalyticsTrends Tests
# ============================================================================


class TestAnalyticsTrends:
    """Test suite for AnalyticsTrends schema."""

    def test_empty_trends(self):
        """Test empty trends data."""
        instance = AnalyticsTrends()
        assert instance.users == []
        assert instance.revenue == []
        assert instance.engagement == []

    def test_with_data(
        self,
        valid_user_trend_data,
        valid_revenue_trend_data,
        valid_engagement_trend_data,
    ):
        """Test trends with data."""
        instance = AnalyticsTrends(
            users=[UserTrendDataPoint(**valid_user_trend_data)],
            revenue=[RevenueTrendDataPoint(**valid_revenue_trend_data)],
            engagement=[EngagementTrendDataPoint(**valid_engagement_trend_data)],
        )

        assert len(instance.users) == 1
        assert len(instance.revenue) == 1
        assert len(instance.engagement) == 1

    def test_default_factory(self):
        """Test default factory creates empty lists."""
        instance = AnalyticsTrends()
        assert instance.users == []
        assert instance.revenue == []
        assert instance.engagement == []

    def test_multiple_data_points_preserved(self, valid_user_trend_data):
        """Multiple trend points are all stored in order."""
        points = [
            UserTrendDataPoint(date=date(2024, 1, i + 1), count=i * 100)
            for i in range(5)
        ]
        instance = AnalyticsTrends(users=points)
        assert len(instance.users) == 5
        assert instance.users[0].count == 0
        assert instance.users[4].count == 400

    def test_model_dump_json_empty_trends(self):
        """Empty trend lists serialise as empty JSON arrays."""
        instance = AnalyticsTrends()
        parsed = json.loads(instance.model_dump_json())
        assert parsed["users"] == []
        assert parsed["revenue"] == []
        assert parsed["engagement"] == []

    def test_raw_dicts_are_coerced_to_models(self):
        """Pydantic should coerce raw dicts into the correct nested models."""
        instance = AnalyticsTrends(
            users=[{"date": "2024-01-01", "count": 42}],
        )
        assert isinstance(instance.users[0], UserTrendDataPoint)
        assert instance.users[0].count == 42


# ============================================================================
# TopResource Tests
# ============================================================================


class TestTopResource:
    """Test suite for TopResource schema."""

    class TestFieldValidation:
        """Test field validation."""

        def test_valid_top_resource(self, valid_top_resource_data):
            """Test valid top resource data."""
            instance = TopResource(**valid_top_resource_data)
            assert instance.resource_id == valid_top_resource_data["resourceId"]
            assert instance.title == valid_top_resource_data["title"]
            assert instance.downloads == valid_top_resource_data["downloads"]

        @pytest.mark.parametrize(
            "resource_id,is_valid",
            [
                ("res_grammar_123", True),
                ("res_abc123", True),
                ("resource_123", False),  # Wrong prefix
                ("res_", False),  # No content after prefix
                ("", False),
            ],
        )
        def test_resource_id_pattern_validation(self, resource_id, is_valid):
            """Test resource_id regex pattern."""
            data = {
                "resourceId": resource_id,
                "title": "Test Resource",
                "downloads": 100,
            }

            if is_valid:
                instance = TopResource(**data)
                assert instance.resource_id == resource_id
            else:
                with pytest.raises(ValidationError):
                    TopResource(**data)

        @pytest.mark.parametrize(
            "downloads,is_valid",
            [
                (0, True),
                (1000, True),
                (-1, False),
            ],
        )
        def test_downloads_validation(self, downloads, is_valid):
            """Test downloads must be non-negative."""
            data = {
                "resourceId": "res_test_123",
                "title": "Test Resource",
                "downloads": downloads,
            }

            if is_valid:
                instance = TopResource(**data)
                assert instance.downloads == downloads
            else:
                with pytest.raises(ValidationError):
                    TopResource(**data)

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
        def test_rating_validation(self, rating, is_valid):
            """Test rating range validation."""
            data = {
                "resourceId": "res_test_123",
                "title": "Test Resource",
                "downloads": 100,
                "rating": rating,
            }

            if is_valid:
                instance = TopResource(**data)
                if rating is not None:
                    assert instance.rating == rating
                else:
                    assert instance.rating is None
            else:
                with pytest.raises(ValidationError):
                    TopResource(**data)

        def test_optional_fields_can_be_none(self):
            """Test optional fields can be None."""
            data = {
                "resourceId": "res_test_123",
                "title": "Test Resource",
                "downloads": 100,
            }

            instance = TopResource(**data)
            assert instance.rating is None
            assert instance.views is None
            assert instance.completions is None

    class TestSerialization:
        """Test serialization behaviour."""

        def test_model_dump_by_alias(self, valid_top_resource_data):
            """model_dump(by_alias=True) uses camelCase keys."""
            instance = TopResource(**valid_top_resource_data)
            dumped = instance.model_dump(by_alias=True)
            assert "resourceId" in dumped
            assert dumped["resourceId"] == valid_top_resource_data["resourceId"]

        def test_model_dump_json_roundtrip(self, valid_top_resource_data):
            """JSON serialise then validate reproduces the same instance."""
            instance = TopResource(**valid_top_resource_data)
            json_str = instance.model_dump_json(by_alias=True)
            restored = TopResource.model_validate_json(json_str)
            assert restored.resource_id == instance.resource_id
            assert restored.downloads == instance.downloads

        def test_none_optional_fields_in_dump(self):
            """None optional fields appear in dump output as None."""
            instance = TopResource(
                resourceId="res_minimal_1",
                title="Minimal",
                downloads=0,
            )
            dumped = instance.model_dump()
            assert dumped["rating"] is None
            assert dumped["views"] is None
            assert dumped["completions"] is None

    class TestEdgeCases:
        """Edge cases for TopResource."""

        def test_empty_title_is_accepted(self):
            """An empty string title is technically valid (no min_length set)."""
            instance = TopResource(
                resourceId="res_emptytitle_1",
                title="",
                downloads=0,
            )
            assert instance.title == ""

        def test_resource_id_with_mixed_case(self):
            """Pattern allows uppercase letters after the prefix."""
            instance = TopResource(
                resourceId="res_GrammarABC",
                title="Mixed Case",
                downloads=10,
            )
            assert instance.resource_id == "res_GrammarABC"

        def test_views_and_completions_constraints(self):
            """views and completions must be non-negative when provided."""
            with pytest.raises(ValidationError):
                TopResource(
                    resourceId="res_abc123",
                    title="Bad Views",
                    downloads=0,
                    views=-1,
                )


# ============================================================================
# UserRetention Tests
# ============================================================================


class TestUserRetention:
    """Test suite for UserRetention schema."""

    class TestFieldValidation:
        """Test retention rate validation."""

        def test_valid_retention(self, valid_retention_data):
            """Test valid retention data."""
            instance = UserRetention(**valid_retention_data)
            assert instance.day1 == 0.75
            assert instance.day7 == 0.45
            assert instance.day30 == 0.28
            assert instance.day90 == 0.15

        @pytest.mark.parametrize(
            "field,value,is_valid",
            [
                ("day1", 0, True),
                ("day1", 0.5, True),
                ("day1", 1, True),
                ("day1", -0.1, False),
                ("day1", 1.1, False),
                ("day7", 0.45, True),
                ("day7", -0.1, False),
                ("day30", 0.28, True),
                ("day30", 1.1, False),
                ("day90", 0.15, True),
                ("day90", -0.1, False),
            ],
        )
        def test_retention_rate_constraints(self, field, value, is_valid):
            """Test retention rates must be between 0 and 1."""
            data = {
                "day1": 0.5,
                "day7": 0.5,
                "day30": 0.5,
                "day90": 0.5,
            }
            data[field] = value

            if is_valid:
                instance = UserRetention(**data)
                assert getattr(instance, field) == value
            else:
                with pytest.raises(ValidationError):
                    UserRetention(**data)

    class TestSerialization:
        """Test serialization/deserialization."""

        def test_model_dump(self, valid_retention_data):
            """Test model dump."""
            instance = UserRetention(**valid_retention_data)
            dumped = instance.model_dump()

            assert dumped["day1"] == 0.75
            assert dumped["day7"] == 0.45

        def test_model_dump_json_roundtrip(self, valid_retention_data):
            """JSON serialise then validate reproduces the same values."""
            instance = UserRetention(**valid_retention_data)
            json_str = instance.model_dump_json()
            restored = UserRetention.model_validate_json(json_str)
            assert restored.day1 == instance.day1
            assert restored.day90 == instance.day90

        def test_model_validate_from_dict(self, valid_retention_data):
            """model_validate works with a plain dict."""
            instance = UserRetention.model_validate(valid_retention_data)
            assert instance.day1 == valid_retention_data["day1"]

    class TestEdgeCases:
        """Edge cases for UserRetention."""

        def test_all_zero_rates_are_valid(self):
            """Zero retention rates are valid (ge=0)."""
            instance = UserRetention(day1=0, day7=0, day30=0, day90=0)
            assert instance.day1 == 0.0

        def test_all_one_rates_are_valid(self):
            """Retention rate of exactly 1 is valid (le=1)."""
            instance = UserRetention(day1=1, day7=1, day30=1, day90=1)
            assert instance.day90 == 1.0

        def test_missing_required_field_raises_error(self):
            """Omitting a required retention field must raise ValidationError."""
            with pytest.raises(ValidationError) as exc_info:
                UserRetention(day1=0.5, day7=0.4, day30=0.3)
            assert "day90" in str(exc_info.value)


# ============================================================================
# AIUsageMetrics Tests
# ============================================================================


class TestAIUsageMetrics:
    """Test suite for AIUsageMetrics schema."""

    class TestFieldValidation:
        """Test field validation."""

        def test_valid_ai_usage(self, valid_ai_usage_data):
            """Test valid AI usage data."""
            instance = AIUsageMetrics(**valid_ai_usage_data)
            assert instance.total_queries == 125000
            assert instance.avg_response_time == 1250
            assert instance.top_topics == ["grammar", "vocabulary", "pronunciation"]

        @pytest.mark.parametrize(
            "total_queries,is_valid",
            [
                (0, True),
                (125000, True),
                (-1, False),
            ],
        )
        def test_total_queries_validation(self, total_queries, is_valid):
            """Test total_queries must be non-negative."""
            data = {
                "totalQueries": total_queries,
                "avgResponseTime": 1250,
            }

            if is_valid:
                instance = AIUsageMetrics(**data)
                assert instance.total_queries == total_queries
            else:
                with pytest.raises(ValidationError):
                    AIUsageMetrics(**data)

        @pytest.mark.parametrize(
            "avg_response_time,is_valid",
            [
                (0, True),
                (1250, True),
                (-1, False),
            ],
        )
        def test_avg_response_time_validation(self, avg_response_time, is_valid):
            """Test avg_response_time must be non-negative."""
            data = {
                "totalQueries": 1000,
                "avgResponseTime": avg_response_time,
            }

            if is_valid:
                instance = AIUsageMetrics(**data)
                assert instance.avg_response_time == avg_response_time
            else:
                with pytest.raises(ValidationError):
                    AIUsageMetrics(**data)

        def test_top_topics_max_length(self):
            """Test top_topics max_length constraint."""
            topics = ["topic1"] * 21  # 21 topics exceeds max_length=20

            with pytest.raises(ValidationError) as exc_info:
                AIUsageMetrics(totalQueries=1000, avgResponseTime=100, topTopics=topics)

            error_msg = str(exc_info.value)
            assert "top_topics" in error_msg.lower() or "topTopics" in error_msg

        def test_optional_fields_can_be_none(self):
            """Test optional fields can be None."""
            data = {
                "totalQueries": 1000,
                "avgResponseTime": 100,
            }

            instance = AIUsageMetrics(**data)
            assert instance.unique_users is None
            assert instance.avg_queries_per_user is None

    class TestAliasBehavior:
        """Test field aliases work correctly."""

        def test_aliases_work_with_field_names(self):
            """Test using Python field names."""
            instance = AIUsageMetrics(
                total_queries=1000, avg_response_time=100, top_topics=["grammar"]
            )
            assert instance.total_queries == 1000

        def test_aliases_work_with_alias_names(self, valid_ai_usage_data):
            """Test using JSON alias names."""
            instance = AIUsageMetrics(**valid_ai_usage_data)
            assert instance.total_queries == valid_ai_usage_data["totalQueries"]

    class TestSerialization:
        """Test serialization behaviour."""

        def test_model_dump_by_alias(self, valid_ai_usage_data):
            """model_dump(by_alias=True) uses camelCase keys."""
            instance = AIUsageMetrics(**valid_ai_usage_data)
            dumped = instance.model_dump(by_alias=True)
            assert "totalQueries" in dumped
            assert "avgResponseTime" in dumped
            assert "topTopics" in dumped

        def test_model_dump_json_roundtrip(self, valid_ai_usage_data):
            """JSON serialise then validate reproduces the same instance."""
            instance = AIUsageMetrics(**valid_ai_usage_data)
            json_str = instance.model_dump_json(by_alias=True)
            restored = AIUsageMetrics.model_validate_json(json_str)
            assert restored.total_queries == instance.total_queries
            assert restored.top_topics == instance.top_topics

    class TestEdgeCases:
        """Edge cases for AIUsageMetrics."""

        def test_empty_top_topics_list(self):
            """An empty topTopics list is valid (default is empty list)."""
            instance = AIUsageMetrics(totalQueries=0, avgResponseTime=0, topTopics=[])
            assert instance.top_topics == []

        def test_exactly_twenty_topics_is_valid(self):
            """Exactly max_length=20 topics should be accepted."""
            topics = [f"topic{i}" for i in range(20)]
            instance = AIUsageMetrics(
                totalQueries=1000,
                avgResponseTime=100,
                topTopics=topics,
            )
            assert len(instance.top_topics) == 20

        def test_unique_users_must_be_non_negative(self):
            """unique_users with a negative value must raise ValidationError."""
            with pytest.raises(ValidationError):
                AIUsageMetrics(
                    totalQueries=100,
                    avgResponseTime=100,
                    uniqueUsers=-1,
                )


# ============================================================================
# AnalyticsDashboard Tests
# ============================================================================


class TestAnalyticsDashboard:
    """Test suite for AnalyticsDashboard schema."""

    def test_valid_dashboard(self, valid_dashboard_data):
        """Test valid dashboard data."""
        instance = AnalyticsDashboard(**valid_dashboard_data)

        assert isinstance(instance.period, PeriodRange)
        assert isinstance(instance.summary, AnalyticsSummary)
        assert isinstance(instance.trends, AnalyticsTrends)
        assert len(instance.top_resources) == 1
        assert isinstance(instance.user_retention, UserRetention)
        assert isinstance(instance.ai_usage, AIUsageMetrics)

    def test_ai_usage_optional(self, valid_dashboard_data):
        """Test ai_usage is optional."""
        data = valid_dashboard_data.copy()
        del data["aiUsage"]

        instance = AnalyticsDashboard(**data)
        assert instance.ai_usage is None

    def test_nested_model_validation_propagates(self, valid_dashboard_data):
        """Test nested model validation errors propagate."""
        data = valid_dashboard_data.copy()
        data["summary"]["revenue"] = -100  # Invalid revenue

        with pytest.raises(ValidationError) as exc_info:
            AnalyticsDashboard(**data)

        errors = exc_info.value.errors()
        assert any("summary" in str(error["loc"]) for error in errors)
        assert any("revenue" in str(error["loc"]) for error in errors)

    def test_invalid_top_resource_in_list(self, valid_dashboard_data):
        """Test invalid resource in top_resources list."""
        data = valid_dashboard_data.copy()
        data["topResources"][0]["resourceId"] = "invalid_id"  # Invalid pattern

        with pytest.raises(ValidationError) as exc_info:
            AnalyticsDashboard(**data)

        errors = exc_info.value.errors()
        assert any("topResources" in str(error["loc"]) for error in errors)

    def test_empty_top_resources_list_is_valid(self, valid_dashboard_data):
        """An empty topResources list is valid."""
        data = {**valid_dashboard_data, "topResources": []}
        instance = AnalyticsDashboard(**data)
        assert instance.top_resources == []

    def test_multiple_top_resources(self, valid_dashboard_data):
        """Multiple resources in topResources are all stored."""
        extra = {
            "resourceId": "res_extra_99",
            "title": "Extra Resource",
            "downloads": 500,
        }
        data = {
            **valid_dashboard_data,
            "topResources": [
                valid_dashboard_data["topResources"][0],
                extra,
            ],
        }
        instance = AnalyticsDashboard(**data)
        assert len(instance.top_resources) == 2

    class TestAliasBehavior:
        """Test field aliases work correctly."""

        def test_aliases_work_with_field_names(self, valid_dashboard_data):
            """Test using Python field names."""
            period_data = valid_dashboard_data["period"]
            summary_data = valid_dashboard_data["summary"]
            retention_data = valid_dashboard_data["userRetention"]

            instance = AnalyticsDashboard(
                period=PeriodRange(
                    from_date=period_data["from"], to_date=period_data["to"]
                ),
                summary=AnalyticsSummary(
                    total_users=summary_data["totalUsers"],
                    new_users=summary_data["newUsers"],
                    active_users=summary_data["activeUsers"],
                    total_downloads=summary_data["totalDownloads"],
                    total_purchases=summary_data["totalPurchases"],
                    revenue=summary_data["revenue"],
                    avg_rating=summary_data["avgRating"],
                    completion_rate=summary_data["completionRate"],
                ),
                trends=AnalyticsTrends(),
                top_resources=[],
                user_retention=UserRetention(
                    day1=retention_data["day1"],
                    day7=retention_data["day7"],
                    day30=retention_data["day30"],
                    day90=retention_data["day90"],
                ),
            )

            assert instance.period.from_date == period_data["from"]
            assert instance.summary.total_users == summary_data["totalUsers"]

        def test_aliases_work_with_alias_names(self, valid_dashboard_data):
            """Test using JSON alias names."""
            instance = AnalyticsDashboard(**valid_dashboard_data)
            assert instance.period.from_date == valid_dashboard_data["period"]["from"]

    class TestSerialization:
        """Test serialization behaviour."""

        def test_model_dump_by_alias(self, valid_dashboard_data):
            """model_dump(by_alias=True) propagates aliases through nested models."""
            instance = AnalyticsDashboard(**valid_dashboard_data)
            dumped = instance.model_dump(by_alias=True)
            assert "topResources" in dumped
            assert "userRetention" in dumped
            assert "aiUsage" in dumped

        def test_model_dump_json_roundtrip(self, valid_dashboard_data):
            """Full dashboard JSON roundtrip preserves summary and retention values."""
            instance = AnalyticsDashboard(**valid_dashboard_data)
            json_str = instance.model_dump_json(by_alias=True)
            restored = AnalyticsDashboard.model_validate_json(json_str)
            assert restored.summary.total_users == instance.summary.total_users
            assert restored.user_retention.day1 == instance.user_retention.day1


# ============================================================================
# AnalyticsQueryParams Tests
# ============================================================================


class TestAnalyticsQueryParams:
    """Test suite for AnalyticsQueryParams schema."""

    class TestFieldValidation:
        """Test field validation."""

        def test_valid_params(self):
            """Test valid query parameters."""
            data = {
                "fromDate": datetime(2024, 1, 1),
                "toDate": datetime(2024, 3, 1),
                "interval": "daily",
            }

            instance = AnalyticsQueryParams(**data)
            assert instance.from_date == datetime(2024, 1, 1)
            assert instance.to_date == datetime(2024, 3, 1)
            assert instance.interval == "daily"

        @pytest.mark.parametrize(
            "interval,is_valid",
            [
                ("hourly", True),
                ("daily", True),
                ("weekly", True),
                ("monthly", True),
                ("yearly", False),
                ("invalid", False),
            ],
        )
        def test_interval_validation(self, interval, is_valid):
            """Test interval must be one of allowed values."""
            data = {
                "fromDate": datetime(2024, 1, 1),
                "toDate": datetime(2024, 3, 1),
                "interval": interval,
            }

            if is_valid:
                instance = AnalyticsQueryParams(**data)
                assert instance.interval == interval
            else:
                with pytest.raises(ValidationError):
                    AnalyticsQueryParams(**data)

        def test_metrics_validation(self):
            """Test metrics must be from allowed list."""
            data = {
                "fromDate": datetime(2024, 1, 1),
                "toDate": datetime(2024, 3, 1),
                "metrics": ["users", "revenue", "invalid_metric"],
            }

            with pytest.raises(ValidationError) as exc_info:
                AnalyticsQueryParams(**data)

            error_msg = str(exc_info.value)
            assert "invalid_metric" in error_msg

        def test_metrics_can_be_none(self):
            """Test metrics can be None."""
            data = {
                "fromDate": datetime(2024, 1, 1),
                "toDate": datetime(2024, 3, 1),
            }

            instance = AnalyticsQueryParams(**data)
            assert instance.metrics is None

        def test_metrics_max_length(self):
            """Test metrics max_length constraint.

            BUG FIX 4: The original test used `["m1"] * 11` (all invalid metric
            names), causing the metric-name validator to fire before the length
            check.  Replaced with 11 copies of a valid metric name so the
            correct max_length violation is triggered.
            """
            data = {
                "fromDate": datetime(2024, 1, 1),
                "toDate": datetime(2024, 3, 1),
                "metrics": ["users"] * 11,  # 11 valid names → exceeds max_length=10
            }

            with pytest.raises(ValidationError) as exc_info:
                AnalyticsQueryParams(**data)

            error_msg = str(exc_info.value)
            assert "metrics" in error_msg.lower()

        def test_all_valid_metric_names_accepted(self):
            """All allowed metric names are accepted individually."""
            allowed = ["users", "revenue", "engagement", "content", "ai", "performance"]
            data = {
                "fromDate": datetime(2024, 1, 1),
                "toDate": datetime(2024, 3, 1),
                "metrics": allowed,
            }
            instance = AnalyticsQueryParams(**data)
            assert instance.metrics == allowed

        def test_default_interval_is_daily(self):
            """Omitting interval defaults to 'daily'."""
            instance = AnalyticsQueryParams(
                fromDate=datetime(2024, 1, 1),
                toDate=datetime(2024, 3, 1),
            )
            assert instance.interval == "daily"

    class TestModelValidators:
        """Test model-level validators."""

        def test_date_range_validation(self):
            """Test from_date must be before to_date."""
            data = {
                "fromDate": datetime(2024, 3, 1),
                "toDate": datetime(2024, 1, 1),
            }

            with pytest.raises(ValidationError) as exc_info:
                AnalyticsQueryParams(**data)

            error_msg = str(exc_info.value)
            assert "fromDate must be before toDate" in error_msg

        def test_equal_dates_are_valid(self):
            """Test equal from and to dates are valid."""
            data = {
                "fromDate": datetime(2024, 1, 1),
                "toDate": datetime(2024, 1, 1),
            }

            instance = AnalyticsQueryParams(**data)
            assert instance.from_date == instance.to_date

    class TestAliasBehavior:
        """Test field aliases work correctly."""

        def test_aliases_work_with_field_names(self):
            """Test using Python field names."""
            instance = AnalyticsQueryParams(
                from_date=datetime(2024, 1, 1),
                to_date=datetime(2024, 3, 1),
                interval="daily",
            )
            assert instance.from_date == datetime(2024, 1, 1)

        def test_aliases_work_with_alias_names(self):
            """Test using JSON alias names."""
            instance = AnalyticsQueryParams(
                fromDate=datetime(2024, 1, 1),
                toDate=datetime(2024, 3, 1),
                interval="daily",
            )
            assert instance.from_date == datetime(2024, 1, 1)

        def test_model_dump_by_alias(self):
            """Test model_dump with by_alias=True."""
            instance = AnalyticsQueryParams(
                fromDate=datetime(2024, 1, 1),
                toDate=datetime(2024, 3, 1),
                interval="daily",
            )
            dumped = instance.model_dump(by_alias=True)

            assert "fromDate" in dumped
            assert "toDate" in dumped
            assert "interval" in dumped

    class TestSerialization:
        """Test serialization behaviour."""

        def test_model_dump_json_roundtrip(self):
            """JSON serialise then validate reproduces the same params."""
            instance = AnalyticsQueryParams(
                fromDate=datetime(2024, 1, 1),
                toDate=datetime(2024, 3, 1),
                interval="weekly",
                metrics=["users", "revenue"],
            )
            json_str = instance.model_dump_json(by_alias=True)
            restored = AnalyticsQueryParams.model_validate_json(json_str)
            assert restored.interval == instance.interval
            assert restored.metrics == instance.metrics


# ============================================================================
# Edge Cases and Integration Tests
# ============================================================================


class TestEdgeCases:
    """Test edge cases and boundary conditions."""

    def test_date_boundary_values(self):
        """Test date boundary values."""
        instance = PeriodRange(
            from_date=datetime(1970, 1, 1), to_date=datetime(9999, 12, 31)
        )
        assert instance.from_date == datetime(1970, 1, 1)

    def test_extreme_numeric_values(self):
        """Test extreme numeric values."""
        data = {
            "totalUsers": 2**31 - 1,  # Max int
            "newUsers": 0,
            "activeUsers": 0,
            "totalDownloads": 0,
            "totalPurchases": 0,
            "revenue": 1e15,  # Very large number
            "avgRating": 5.0,
            "completionRate": 1.0,
        }

        instance = AnalyticsSummary(**data)
        assert instance.total_users == 2**31 - 1

    def test_unicode_in_topics(self):
        """Test Unicode characters in topics."""
        instance = AIUsageMetrics(
            totalQueries=1000,
            avgResponseTime=100,
            topTopics=["gramática", "vocabulário", "pronúncia 🚀"],
        )
        assert "🚀" in instance.top_topics[2]

    def test_empty_trends_in_dashboard(
        self, valid_period_data, valid_summary_data, valid_retention_data
    ):
        """Test dashboard with empty trends."""
        data = {
            "period": valid_period_data,
            "summary": valid_summary_data,
            "trends": {},  # Empty trends — defaults kick in
            "topResources": [],
            "userRetention": valid_retention_data,
        }

        instance = AnalyticsDashboard(**data)
        assert instance.trends.users == []
        assert instance.trends.revenue == []
        assert instance.trends.engagement == []

    def test_period_range_one_millisecond_apart(self):
        """Dates differing by one microsecond satisfy the > check."""
        base = datetime(2024, 6, 1, 0, 0, 0)
        instance = PeriodRange(
            from_date=base,
            to_date=base + timedelta(microseconds=1),
        )
        assert instance.to_date > instance.from_date

    def test_very_long_resource_title(self):
        """A very long title string is accepted (no max_length on title)."""
        long_title = "A" * 10_000
        instance = TopResource(
            resourceId="res_longtitle1",
            title=long_title,
            downloads=0,
        )
        assert len(instance.title) == 10_000


# ============================================================================
# Serialization Tests
# ============================================================================


class TestSerialization:
    """Test JSON serialization/deserialization."""

    def test_period_range_serialization(self):
        """Test PeriodRange JSON serialization."""
        instance = PeriodRange(
            from_date=datetime(2024, 1, 1, 12, 30, 0),
            to_date=datetime(2024, 3, 1, 15, 45, 0),
        )

        json_str = instance.model_dump_json(by_alias=True)
        parsed = json.loads(json_str)

        assert "from" in parsed
        assert "to" in parsed
        assert isinstance(parsed["from"], str)

    def test_dashboard_serialization(self, valid_dashboard_data):
        """Test full dashboard JSON serialization."""
        # Convert dates to strings for JSON
        serializable_data = json.loads(json.dumps(valid_dashboard_data, default=str))

        instance = AnalyticsDashboard.model_validate(serializable_data)
        assert (
            instance.summary.total_users
            == valid_dashboard_data["summary"]["totalUsers"]
        )

    def test_model_validate_json(self, valid_dashboard_data):
        """Test creating model from JSON string."""
        # Convert datetime objects to ISO format
        json_data = json.loads(json.dumps(valid_dashboard_data, default=str))
        json_str = json.dumps(json_data)

        instance = AnalyticsDashboard.model_validate_json(json_str)
        assert (
            instance.summary.total_users
            == valid_dashboard_data["summary"]["totalUsers"]
        )

    def test_model_dump_excludes_none_when_requested(self, valid_top_resource_data):
        """model_dump(exclude_none=True) drops None optional fields."""
        # Only required fields
        instance = TopResource(
            resourceId="res_minimal_1",
            title="Minimal",
            downloads=0,
        )
        dumped = instance.model_dump(exclude_none=True)
        assert "rating" not in dumped
        assert "views" not in dumped

    def test_analytics_query_params_json_roundtrip(self):
        """AnalyticsQueryParams survives a full JSON roundtrip."""
        instance = AnalyticsQueryParams(
            fromDate=datetime(2024, 1, 1),
            toDate=datetime(2024, 12, 31),
            interval="monthly",
            metrics=["users", "ai"],
        )
        json_str = instance.model_dump_json(by_alias=True)
        parsed = json.loads(json_str)
        assert parsed["interval"] == "monthly"
        assert "users" in parsed["metrics"]


# ============================================================================
# Error Message Tests
# ============================================================================


class TestErrorMessages:
    """Test validation error messages are clear."""

    def test_period_range_error_message(self):
        """Test PeriodRange error message."""
        with pytest.raises(ValidationError) as exc_info:
            PeriodRange(from_date=datetime(2024, 3, 1), to_date=datetime(2024, 1, 1))

        error_msg = str(exc_info.value)
        assert "End date must be after start date" in error_msg

    def test_interval_error_message(self):
        """Test interval validation error message."""
        with pytest.raises(ValidationError) as exc_info:
            AnalyticsQueryParams(
                fromDate=datetime(2024, 1, 1),
                toDate=datetime(2024, 3, 1),
                interval="invalid",
            )

        error_msg = str(exc_info.value)
        assert "Interval must be one of:" in error_msg

    def test_resource_id_error_message(self):
        """Test resource_id pattern error message."""
        with pytest.raises(ValidationError) as exc_info:
            TopResource(resourceId="invalid_id", title="Test", downloads=100)

        error_msg = str(exc_info.value)
        assert "resourceId" in error_msg or "resource_id" in error_msg

    def test_retention_error_message(self):
        """Test retention rate error message."""
        with pytest.raises(ValidationError) as exc_info:
            UserRetention(day1=1.5, day7=0.5, day30=0.5, day90=0.5)

        error_msg = str(exc_info.value)
        assert "day1" in error_msg.lower()

    def test_invalid_metric_name_error_message(self):
        """Metric name error should mention the offending metric name."""
        with pytest.raises(ValidationError) as exc_info:
            AnalyticsQueryParams(
                fromDate=datetime(2024, 1, 1),
                toDate=datetime(2024, 3, 1),
                metrics=["users", "fakeMetric"],
            )
        assert "fakeMetric" in str(exc_info.value)

    def test_date_range_query_params_error_message(self):
        """fromDate > toDate error should reference the validator message."""
        with pytest.raises(ValidationError) as exc_info:
            AnalyticsQueryParams(
                fromDate=datetime(2024, 6, 1),
                toDate=datetime(2024, 1, 1),
            )
        assert "fromDate must be before toDate" in str(exc_info.value)
