"""
Comprehensive test suite for User Progress Pydantic schemas
Test coverage includes:
OverallProgress
CourseProgress
ActivityItem
ProgressDataPoint
TimeSeriesProgress
UserProgressSummary
ProgressQueryParams
All tests are compatible with Pydantic v2 and pytest 7+
"""

import json
from datetime import datetime

import pytest
from app.schemas.progress import (
    ActivityItem,
    CourseProgress,
    OverallProgress,
    ProgressDataPoint,
    ProgressQueryParams,
    TimeSeriesProgress,
    UserProgressSummary,
)
from pydantic import ValidationError


# ============================================================================
# Fixtures
# ============================================================================
@pytest.fixture
def valid_overall_progress():
    """Provide valid OverallProgress data."""
    return {
        "coursesEnrolled": 5,
        "coursesCompleted": 2,
        "completionRate": 0.4,
        "totalStudyTime": 3240,
        "averageQuizScore": 78.5,
        "streak": 7,
        "totalPoints": 1250,
        "level": 5,
    }


@pytest.fixture
def valid_course_progress():
    """Provide valid CourseProgress data."""
    return {
        "courseId": "crs_english_101",
        "courseTitle": "English Grammar Mastery",
        "enrollmentDate": datetime(2024, 1, 15, 10, 30, 0),
        "completionPercentage": 65,
        "timeSpent": 840,
        "quizScores": [85, 92, 78, 88],
        "lastAccessed": datetime(2024, 3, 19, 14, 25, 0),
        "isCompleted": False,
    }


@pytest.fixture
def valid_activity_item():
    """Provide valid ActivityItem data."""
    return {
        "date": datetime(2024, 3, 19, 10, 30, 0),
        "activityType": "quiz",
        "resourceId": "res_grammar_123",
        "resourceTitle": "Grammar Quiz: Present Perfect",
        "score": 85,
        "timeSpent": 15,
    }


@pytest.fixture
def valid_progress_data_point():
    """Provide valid ProgressDataPoint data."""
    return {
        "period": "2024-W10",
        "studyTime": 240,
        "quizzesCompleted": 3,
        "averageScore": 82.5,
        "resourcesAccessed": 12,
        "coursesProgress": 0.35,
    }


@pytest.fixture
def valid_time_series_progress(valid_progress_data_point):
    """Provide valid TimeSeriesProgress data."""
    return {
        "data": [valid_progress_data_point],
        "granularity": "weekly",
    }


@pytest.fixture
def valid_progress_summary(
    valid_overall_progress,
    valid_course_progress,
    valid_activity_item,
    valid_time_series_progress,
):
    """Provide valid UserProgressSummary data."""
    return {
        "overall": valid_overall_progress,
        "byCourse": [valid_course_progress],
        "recentActivity": [valid_activity_item],
        "timeSeries": valid_time_series_progress,
    }


# ============================================================================
# OverallProgress Tests
# ============================================================================
class TestOverallProgress:
    """Test suite for OverallProgress schema."""

    class TestFieldValidation:
        """Test field validation."""

        def test_valid_overall_progress(self, valid_overall_progress):
            """Test valid overall progress creation."""
            instance = OverallProgress(**valid_overall_progress)
            assert instance.courses_enrolled == 5
            assert instance.courses_completed == 2
            assert instance.completion_rate == 0.4

        @pytest.mark.parametrize(
            "field,value,is_valid",
            [
                ("coursesEnrolled", 0, True),
                ("coursesEnrolled", 100, True),
                ("coursesEnrolled", -1, False),
                ("coursesCompleted", 0, True),
                ("coursesCompleted", -1, False),
                ("totalStudyTime", 0, True),
                ("totalStudyTime", -1, False),
                ("streak", 0, True),
                ("streak", -1, False),
                ("totalPoints", 0, True),
                ("totalPoints", -1, False),
                ("level", 1, True),
                ("level", 100, True),
                ("level", 0, False),
            ],
        )
        def test_numeric_field_constraints(
            self, field, value, is_valid, valid_overall_progress
        ):
            """Test numeric field constraints."""
            data = valid_overall_progress.copy()
            data[field] = value

            if is_valid:
                instance = OverallProgress(**data)
                # Map alias names to python field names
                field_map = {
                    "coursesEnrolled": "courses_enrolled",
                    "coursesCompleted": "courses_completed",
                    "totalStudyTime": "total_study_time",
                    "totalPoints": "total_points",
                    "averageQuizScore": "average_quiz_score",
                    "completionRate": "completion_rate",
                }
                python_field = field_map.get(field, field)
                assert getattr(instance, python_field) == value
            else:
                with pytest.raises(ValidationError):
                    OverallProgress(**data)

        @pytest.mark.parametrize(
            "completion_rate,is_valid",
            [
                (0, True),
                (0.5, True),
                (1, True),
                (-0.1, False),
                (1.1, False),
            ],
        )
        def test_completion_rate_range(
            self, completion_rate, is_valid, valid_overall_progress
        ):
            """Test completion_rate must be between 0 and 1."""
            data = valid_overall_progress.copy()
            data["completionRate"] = completion_rate

            if is_valid and completion_rate is not None:
                data["coursesCompleted"] = int(
                    data["coursesEnrolled"] * completion_rate
                )

            if is_valid:
                instance = OverallProgress(**data)
                assert 0 <= instance.completion_rate <= 1
            else:
                with pytest.raises(ValidationError):
                    OverallProgress(**data)

        @pytest.mark.parametrize(
            "avg_score,is_valid",
            [
                (0, True),
                (78.5, True),
                (100, True),
                (None, True),
                (-0.1, False),
                (100.1, False),
            ],
        )
        def test_average_quiz_score_range(
            self, avg_score, is_valid, valid_overall_progress
        ):
            """Test average_quiz_score must be between 0 and 100."""
            data = valid_overall_progress.copy()
            if avg_score is not None:
                data["averageQuizScore"] = avg_score
            else:
                del data["averageQuizScore"]

            if is_valid:
                instance = OverallProgress(**data)
                if avg_score is not None:
                    assert instance.average_quiz_score == avg_score
            else:
                with pytest.raises(ValidationError):
                    OverallProgress(**data)

    class TestModelValidators:
        """Test model-level validators."""

        def test_completion_rate_auto_corrected(self):
            """Test completion_rate is auto-corrected when inconsistent."""
            instance = OverallProgress(
                courses_enrolled=5,
                courses_completed=2,
                completion_rate=0.5,  # Should be 0.4
                total_study_time=100,
                streak=0,
                total_points=0,
                level=1,
            )

            # Should be auto-corrected to 0.4
            assert instance.completion_rate == 0.4

        def test_completion_rate_correct_when_zero_enrolled(self):
            """Test completion_rate with zero enrolled courses."""
            instance = OverallProgress(
                courses_enrolled=0,
                courses_completed=0,
                completion_rate=0,
                total_study_time=0,
                streak=0,
                total_points=0,
                level=1,
            )

            assert instance.completion_rate == 0

        def test_completion_rate_not_corrected_when_consistent(self):
            """Test completion_rate not corrected when already consistent."""
            instance = OverallProgress(
                courses_enrolled=5,
                courses_completed=2,
                completion_rate=0.4,
                total_study_time=100,
                streak=0,
                total_points=0,
                level=1,
            )

            assert instance.completion_rate == 0.4

    class TestAliasBehavior:
        """Test field aliases work correctly."""

        def test_aliases_work_with_field_names(self):
            """Test using Python field names."""
            instance = OverallProgress(
                courses_enrolled=5,
                courses_completed=2,
                completion_rate=0.4,
                total_study_time=100,
                average_quiz_score=78.5,
                streak=7,
                total_points=1250,
                level=5,
            )
            assert instance.courses_enrolled == 5
            assert instance.average_quiz_score == 78.5

        def test_aliases_work_with_alias_names(self, valid_overall_progress):
            """Test using JSON alias names."""
            instance = OverallProgress(**valid_overall_progress)
            assert (
                instance.courses_enrolled == valid_overall_progress["coursesEnrolled"]
            )

        def test_model_dump_with_alias(self, valid_overall_progress):
            """Test model_dump respects alias configuration."""
            instance = OverallProgress(**valid_overall_progress)
            dumped = instance.model_dump(by_alias=True)
            assert "coursesEnrolled" in dumped
            assert "courses_enrolled" not in dumped

        def test_model_dump_json_serialization(self, valid_overall_progress):
            """Test JSON serialization preserves aliases."""
            instance = OverallProgress(**valid_overall_progress)
            json_str = instance.model_dump_json(by_alias=True)
            parsed = json.loads(json_str)
            assert "coursesEnrolled" in parsed


# ============================================================================
# CourseProgress Tests
# ============================================================================
class TestCourseProgress:
    """Test suite for CourseProgress schema."""

    class TestFieldValidation:
        """Test field validation."""

        def test_valid_course_progress(self, valid_course_progress):
            """Test valid course progress creation."""
            instance = CourseProgress(**valid_course_progress)
            assert instance.course_id == "crs_english_101"
            assert instance.completion_percentage == 65

        @pytest.mark.parametrize(
            "course_id,is_valid",
            [
                ("crs_english_101", True),
                ("crs_123abc", True),
                ("invalid", False),
                ("course_123", False),  # Wrong prefix
                ("", False),  # Empty string
            ],
        )
        def test_course_id_pattern(self, course_id, is_valid, valid_course_progress):
            """Test course_id pattern validation."""
            data = valid_course_progress.copy()
            data["courseId"] = course_id

            if is_valid:
                instance = CourseProgress(**data)
                assert instance.course_id == course_id
            else:
                with pytest.raises(ValidationError):
                    CourseProgress(**data)

        @pytest.mark.parametrize(
            "completion_percentage,is_valid",
            [
                (0, True),
                (50, True),
                (100, True),
                (-1, False),
                (101, False),
            ],
        )
        def test_completion_percentage_range(
            self, completion_percentage, is_valid, valid_course_progress
        ):
            """Test completion_percentage must be between 0 and 100."""
            data = valid_course_progress.copy()
            data["completionPercentage"] = completion_percentage

            if is_valid:
                instance = CourseProgress(**data)
                assert instance.completion_percentage == completion_percentage
            else:
                with pytest.raises(ValidationError):
                    CourseProgress(**data)

        @pytest.mark.parametrize(
            "quiz_scores,is_valid",
            [
                ([85, 90, 95], True),
                ([0, 50, 100], True),
                ([], True),
                (None, True),
                ([85, 101], False),  # Score > 100
                ([-1, 85], False),  # Score < 0
            ],
        )
        def test_quiz_scores_validation(
            self, quiz_scores, is_valid, valid_course_progress
        ):
            """Test quiz_scores must be between 0 and 100."""
            data = valid_course_progress.copy()
            if quiz_scores is not None:
                data["quizScores"] = quiz_scores
            else:
                del data["quizScores"]

            if is_valid:
                instance = CourseProgress(**data)
                if quiz_scores is not None:
                    assert instance.quiz_scores == quiz_scores
            else:
                with pytest.raises(ValidationError):
                    CourseProgress(**data)

        def test_quiz_scores_max_length(self):
            """Test quiz_scores max_length constraint."""
            scores = [85] * 101  # 101 scores exceeds max_length=100

            with pytest.raises(ValidationError):
                CourseProgress(
                    course_id="crs_123",
                    course_title="Test",
                    enrollment_date=datetime.now(),
                    completion_percentage=50,
                    time_spent=100,
                    quiz_scores=scores,
                )

    class TestFieldValidators:
        """Test custom field validators."""

        def test_completion_percentage_auto_corrected_when_completed(self):
            """Test completion_percentage auto-corrected to 100 when is_completed=True."""
            instance = CourseProgress(
                course_id="crs_123",
                course_title="Test",
                enrollment_date=datetime.now(),
                completion_percentage=50,
                time_spent=100,
                is_completed=True,
            )

            assert instance.completion_percentage == 100

        def test_completion_percentage_not_corrected_when_not_completed(self):
            """Test completion_percentage not corrected when not completed."""
            instance = CourseProgress(
                course_id="crs_123",
                course_title="Test",
                enrollment_date=datetime.now(),
                completion_percentage=50,
                time_spent=100,
                is_completed=False,
            )

            assert instance.completion_percentage == 50

    class TestDefaultValues:
        """Test default values."""

        def test_is_completed_default_false(self, valid_course_progress):
            """Test is_completed defaults to False."""
            data = valid_course_progress.copy()
            del data["isCompleted"]

            instance = CourseProgress(**data)
            assert instance.is_completed is False

        def test_last_accessed_optional(self, valid_course_progress):
            """Test last_accessed is optional."""
            data = valid_course_progress.copy()
            del data["lastAccessed"]

            instance = CourseProgress(**data)
            assert instance.last_accessed is None

        def test_quiz_scores_optional(self, valid_course_progress):
            """Test quiz_scores is optional."""
            data = valid_course_progress.copy()
            del data["quizScores"]

            instance = CourseProgress(**data)
            assert instance.quiz_scores is None

    class TestAliasBehavior:
        """Test field aliases work correctly."""

        def test_aliases_work_with_field_names(self):
            """Test using Python field names."""
            instance = CourseProgress(
                course_id="crs_123",
                course_title="Test",
                enrollment_date=datetime.now(),
                completion_percentage=50,
                time_spent=100,
                quiz_scores=[85],
                last_accessed=datetime.now(),
                is_completed=False,
            )
            assert instance.course_id == "crs_123"
            assert instance.completion_percentage == 50

        def test_aliases_work_with_alias_names(self, valid_course_progress):
            """Test using JSON alias names."""
            instance = CourseProgress(**valid_course_progress)
            assert instance.course_id == valid_course_progress["courseId"]

        def test_model_dump_with_alias(self, valid_course_progress):
            """Test model_dump respects alias configuration."""
            instance = CourseProgress(**valid_course_progress)
            dumped = instance.model_dump(by_alias=True)
            assert "courseId" in dumped
            assert "course_id" not in dumped


# ============================================================================
# ActivityItem Tests
# ============================================================================
class TestActivityItem:
    """Test suite for ActivityItem schema."""

    class TestFieldValidation:
        """Test field validation."""

        def test_valid_activity_item(self, valid_activity_item):
            """Test valid activity item creation."""
            instance = ActivityItem(**valid_activity_item)
            assert instance.activity_type == "quiz"
            assert instance.resource_title == "Grammar Quiz: Present Perfect"

        @pytest.mark.parametrize(
            "activity_type,is_valid",
            [
                ("quiz", True),
                ("video", True),
                ("pdf", True),
                ("exercise", True),
                ("interactive", True),
                ("audio", True),
                ("invalid", False),
                ("", False),
                ("QUIZ", False),  # Case sensitive
            ],
        )
        def test_activity_type_validation(
            self, activity_type, is_valid, valid_activity_item
        ):
            """Test activity_type must be from allowed list."""
            data = valid_activity_item.copy()
            data["activityType"] = activity_type

            if is_valid:
                instance = ActivityItem(**data)
                assert instance.activity_type == activity_type
            else:
                with pytest.raises(ValidationError):
                    ActivityItem(**data)

        @pytest.mark.parametrize(
            "score,is_valid",
            [
                (0, True),
                (85, True),
                (100, True),
                (None, True),
                (-1, False),
                (101, False),
            ],
        )
        def test_score_validation(self, score, is_valid, valid_activity_item):
            """Test score must be between 0 and 100."""
            data = valid_activity_item.copy()
            if score is not None:
                data["score"] = score
            else:
                del data["score"]

            if is_valid:
                instance = ActivityItem(**data)
                if score is not None:
                    assert instance.score == score
            else:
                with pytest.raises(ValidationError):
                    ActivityItem(**data)

        @pytest.mark.parametrize(
            "time_spent,is_valid",
            [
                (0, True),
                (15, True),
                (60, True),
                (-1, False),
            ],
        )
        def test_time_spent_validation(self, time_spent, is_valid, valid_activity_item):
            """Test time_spent must be >= 0."""
            data = valid_activity_item.copy()
            data["timeSpent"] = time_spent

            if is_valid:
                instance = ActivityItem(**data)
                assert instance.time_spent == time_spent
            else:
                with pytest.raises(ValidationError):
                    ActivityItem(**data)

        def test_resource_id_pattern(self, valid_activity_item):
            """Test resource_id pattern validation."""
            data = valid_activity_item.copy()
            data["resourceId"] = "invalid"

            with pytest.raises(ValidationError):
                ActivityItem(**data)

    class TestOptionalFields:
        """Test optional fields."""

        def test_resource_id_optional(self, valid_activity_item):
            """Test resource_id is optional."""
            data = valid_activity_item.copy()
            del data["resourceId"]

            instance = ActivityItem(**data)
            assert instance.resource_id is None

        def test_score_optional(self, valid_activity_item):
            """Test score is optional."""
            data = valid_activity_item.copy()
            del data["score"]

            instance = ActivityItem(**data)
            assert instance.score is None

        def test_optional_fields_can_be_none(self):
            """Test all optional fields can be None."""
            instance = ActivityItem(
                date=datetime.now(),
                activity_type="quiz",
                resource_title="Test",
                time_spent=0,
            )
            assert instance.resource_id is None
            assert instance.score is None

    class TestAliasBehavior:
        """Test field aliases work correctly."""

        def test_aliases_work_with_field_names(self):
            """Test using Python field names."""
            instance = ActivityItem(
                date=datetime.now(),
                activity_type="quiz",
                resource_title="Test Quiz",
                time_spent=15,
            )
            assert instance.activity_type == "quiz"

        def test_aliases_work_with_alias_names(self, valid_activity_item):
            """Test using JSON alias names."""
            instance = ActivityItem(**valid_activity_item)
            assert instance.activity_type == valid_activity_item["activityType"]

        def test_model_dump_with_alias(self, valid_activity_item):
            """Test model_dump respects alias configuration."""
            instance = ActivityItem(**valid_activity_item)
            dumped = instance.model_dump(by_alias=True)
            assert "activityType" in dumped
            assert "activity_type" not in dumped


# ============================================================================
# ProgressDataPoint Tests
# ============================================================================
class TestProgressDataPoint:
    """Test suite for ProgressDataPoint schema."""

    class TestFieldValidation:
        """Test field validation."""

        def test_valid_data_point(self, valid_progress_data_point):
            """Test valid progress data point creation."""
            instance = ProgressDataPoint(**valid_progress_data_point)
            assert instance.period == "2024-W10"
            assert instance.study_time == 240

        @pytest.mark.parametrize(
            "field,value,is_valid",
            [
                ("studyTime", 0, True),
                ("studyTime", 100, True),
                ("studyTime", -1, False),
                ("quizzesCompleted", 0, True),
                ("quizzesCompleted", -1, False),
                ("resourcesAccessed", 0, True),
                ("resourcesAccessed", -1, False),
            ],
        )
        def test_numeric_field_constraints(
            self, field, value, is_valid, valid_progress_data_point
        ):
            """Test numeric fields must be >= 0."""
            data = valid_progress_data_point.copy()
            data[field] = value

            if is_valid:
                instance = ProgressDataPoint(**data)
                field_map = {
                    "studyTime": "study_time",
                    "quizzesCompleted": "quizzes_completed",
                    "resourcesAccessed": "resources_accessed",
                }
                python_field = field_map.get(field, field)
                assert getattr(instance, python_field) == value
            else:
                with pytest.raises(ValidationError):
                    ProgressDataPoint(**data)

        @pytest.mark.parametrize(
            "avg_score,is_valid",
            [
                (0, True),
                (82.5, True),
                (100, True),
                (None, True),
                (-0.1, False),
                (100.1, False),
            ],
        )
        def test_average_score_validation(
            self, avg_score, is_valid, valid_progress_data_point
        ):
            """Test average_score must be between 0 and 100."""
            data = valid_progress_data_point.copy()
            if avg_score is not None:
                data["averageScore"] = avg_score
            else:
                del data["averageScore"]

            if is_valid:
                instance = ProgressDataPoint(**data)
                if avg_score is not None:
                    assert instance.average_score == avg_score
            else:
                with pytest.raises(ValidationError):
                    ProgressDataPoint(**data)

        @pytest.mark.parametrize(
            "courses_progress,is_valid",
            [
                (0, True),
                (0.35, True),
                (1, True),
                (None, True),
                (-0.1, False),
                (1.1, False),
            ],
        )
        def test_courses_progress_validation(
            self, courses_progress, is_valid, valid_progress_data_point
        ):
            """Test courses_progress must be between 0 and 1."""
            data = valid_progress_data_point.copy()
            if courses_progress is not None:
                data["coursesProgress"] = courses_progress
            else:
                del data["coursesProgress"]

            if is_valid:
                instance = ProgressDataPoint(**data)
                if courses_progress is not None:
                    assert instance.courses_progress == courses_progress
            else:
                with pytest.raises(ValidationError):
                    ProgressDataPoint(**data)

    class TestAliasBehavior:
        """Test field aliases work correctly."""

        def test_aliases_work_with_field_names(self):
            """Test using Python field names."""
            instance = ProgressDataPoint(
                period="2024-W10",
                study_time=240,
                quizzes_completed=3,
                resources_accessed=12,
            )
            assert instance.study_time == 240

        def test_aliases_work_with_alias_names(self, valid_progress_data_point):
            """Test using JSON alias names."""
            instance = ProgressDataPoint(**valid_progress_data_point)
            assert instance.study_time == valid_progress_data_point["studyTime"]

        def test_model_dump_json_serialization(self, valid_progress_data_point):
            """Test JSON serialization preserves aliases."""
            instance = ProgressDataPoint(**valid_progress_data_point)
            json_str = instance.model_dump_json(by_alias=True)
            parsed = json.loads(json_str)
            assert "studyTime" in parsed
            assert "quizzesCompleted" in parsed


# ============================================================================
# TimeSeriesProgress Tests
# ============================================================================
class TestTimeSeriesProgress:
    """Test suite for TimeSeriesProgress schema."""

    class TestFieldValidation:
        """Test field validation."""

        def test_valid_time_series(self, valid_time_series_progress):
            """Test valid time series progress creation."""
            instance = TimeSeriesProgress(**valid_time_series_progress)
            assert len(instance.data) == 1
            assert instance.granularity == "weekly"

        @pytest.mark.parametrize(
            "granularity,is_valid",
            [
                ("daily", True),
                ("weekly", True),
                ("monthly", True),
                ("yearly", False),
                ("", False),
                ("DAILY", False),  # Case sensitive
            ],
        )
        def test_granularity_validation(self, granularity, is_valid):
            """Test granularity must be from allowed list."""
            data = {
                "data": [],
                "granularity": granularity,
            }

            if is_valid:
                instance = TimeSeriesProgress(**data)
                assert instance.granularity == granularity
            else:
                with pytest.raises(ValidationError):
                    TimeSeriesProgress(**data)

        def test_empty_data_list(self):
            """Test time series with empty data list."""
            instance = TimeSeriesProgress(data=[], granularity="weekly")
            assert instance.data == []

        def test_many_data_points(self, valid_progress_data_point):
            """Test time series with many data points."""
            data_points = [valid_progress_data_point.copy() for _ in range(100)]

            instance = TimeSeriesProgress(data=data_points, granularity="weekly")

            assert len(instance.data) == 100

    class TestAliasBehavior:
        """Test field aliases work correctly."""

        def test_model_dump_with_alias(self, valid_time_series_progress):
            """Test model_dump respects alias configuration."""
            instance = TimeSeriesProgress(**valid_time_series_progress)
            dumped = instance.model_dump(by_alias=True)
            assert "data" in dumped
            assert "granularity" in dumped

        def test_model_dump_json_serialization(self, valid_time_series_progress):
            """Test JSON serialization preserves structure."""
            instance = TimeSeriesProgress(**valid_time_series_progress)
            json_str = instance.model_dump_json()
            parsed = json.loads(json_str)
            assert "data" in parsed
            assert "granularity" in parsed


# ============================================================================
# UserProgressSummary Tests
# ============================================================================
class TestUserProgressSummary:
    """Test suite for UserProgressSummary schema."""

    class TestFieldValidation:
        """Test field validation."""

        def test_valid_progress_summary(self, valid_progress_summary):
            """Test valid progress summary creation."""
            instance = UserProgressSummary(**valid_progress_summary)
            assert isinstance(instance.overall, OverallProgress)
            assert len(instance.by_course) == 1
            assert len(instance.recent_activity) == 1
            assert isinstance(instance.time_series, TimeSeriesProgress)

        def test_recent_activity_max_length(self, valid_activity_item):
            """Test recent_activity max_length constraint."""
            activities = [valid_activity_item.copy() for _ in range(51)]

            with pytest.raises(ValidationError):
                UserProgressSummary(
                    overall=OverallProgress(
                        courses_enrolled=1,
                        courses_completed=0,
                        completion_rate=0,
                        total_study_time=0,
                        streak=0,
                        total_points=0,
                        level=1,
                    ),
                    by_course=[],
                    recent_activity=activities,
                )

        def test_time_series_optional(self, valid_progress_summary):
            """Test time_series is optional."""
            data = valid_progress_summary.copy()
            del data["timeSeries"]

            instance = UserProgressSummary(**data)
            assert instance.time_series is None

        def test_nested_model_validation_propagates(self, valid_progress_summary):
            """Test nested model validation errors propagate."""
            data = valid_progress_summary.copy()
            data["overall"]["coursesEnrolled"] = -1  # Invalid value

            with pytest.raises(ValidationError) as exc_info:
                UserProgressSummary(**data)

            errors = exc_info.value.errors()
            assert any("overall" in str(error["loc"]) for error in errors)

    class TestAliasBehavior:
        """Test field aliases work correctly."""

        def test_aliases_work_with_field_names(
            self, valid_overall_progress, valid_course_progress, valid_activity_item
        ):
            """Test using Python field names."""
            instance = UserProgressSummary(
                overall=OverallProgress(**valid_overall_progress),
                by_course=[CourseProgress(**valid_course_progress)],
                recent_activity=[ActivityItem(**valid_activity_item)],
            )
            assert len(instance.by_course) == 1

        def test_aliases_work_with_alias_names(self, valid_progress_summary):
            """Test using JSON alias names."""
            instance = UserProgressSummary(**valid_progress_summary)
            assert len(instance.by_course) == len(valid_progress_summary["byCourse"])

        def test_model_dump_with_alias(self, valid_progress_summary):
            """Test model_dump respects alias configuration."""
            instance = UserProgressSummary(**valid_progress_summary)
            dumped = instance.model_dump(by_alias=True)

            assert "byCourse" in dumped
            assert "recentActivity" in dumped
            assert "timeSeries" in dumped
            assert "by_course" not in dumped

        def test_model_dump_json_serialization(self, valid_progress_summary):
            """Test JSON serialization preserves structure."""
            instance = UserProgressSummary(**valid_progress_summary)
            json_str = instance.model_dump_json(by_alias=True)
            parsed = json.loads(json_str)

            assert "overall" in parsed
            assert "byCourse" in parsed
            assert "recentActivity" in parsed


# ============================================================================
# ProgressQueryParams Tests
# ============================================================================
class TestProgressQueryParams:
    """Test suite for ProgressQueryParams schema."""

    class TestFieldValidation:
        """Test field validation."""

        def test_default_values(self):
            """Test default values."""
            params = ProgressQueryParams()
            assert params.granularity == "weekly"

        @pytest.mark.parametrize(
            "course_id,is_valid",
            [
                ("crs_english_101", True),
                ("crs_123abc", True),
                (None, True),
                ("invalid", False),
                ("", False),
            ],
        )
        def test_course_id_pattern(self, course_id, is_valid):
            """Test course_id pattern validation."""
            data = {"courseId": course_id} if course_id is not None else {}

            if is_valid:
                params = ProgressQueryParams(**data)
                if course_id is not None:
                    assert params.course_id == course_id
            else:
                with pytest.raises(ValidationError):
                    ProgressQueryParams(**data)

        @pytest.mark.parametrize(
            "granularity,is_valid",
            [
                ("daily", True),
                ("weekly", True),
                ("monthly", True),
                (None, True),
                ("yearly", False),
                ("", False),
            ],
        )
        def test_granularity_validation(self, granularity, is_valid):
            """Test granularity must be from allowed list."""
            data = {"granularity": granularity} if granularity is not None else {}

            if is_valid:
                params = ProgressQueryParams(**data)
                if granularity is not None:
                    assert params.granularity == granularity
            else:
                with pytest.raises(ValidationError):
                    ProgressQueryParams(**data)

    class TestModelValidators:
        """Test model-level validators."""

        def test_date_range_validation(self):
            """Test from_date must be before to_date."""
            with pytest.raises(ValidationError) as exc_info:
                ProgressQueryParams(
                    from_date=datetime(2024, 3, 1), to_date=datetime(2024, 1, 1)
                )

            error_msg = str(exc_info.value)
            assert "fromDate must be before toDate" in error_msg

        def test_valid_date_range(self):
            """Test valid date range."""
            params = ProgressQueryParams(
                from_date=datetime(2024, 1, 1), to_date=datetime(2024, 3, 1)
            )
            assert params.from_date == datetime(2024, 1, 1)
            assert params.to_date == datetime(2024, 3, 1)

        def test_single_date(self):
            """Test only from_date provided."""
            params = ProgressQueryParams(from_date=datetime(2024, 1, 1))
            assert params.from_date == datetime(2024, 1, 1)
            assert params.to_date is None

        def test_only_to_date(self):
            """Test only to_date provided."""
            params = ProgressQueryParams(to_date=datetime(2024, 3, 1))
            assert params.from_date is None
            assert params.to_date == datetime(2024, 3, 1)

    class TestAliasBehavior:
        """Test field aliases work correctly."""

        def test_aliases_work_with_field_names(self):
            """Test using Python field names."""
            params = ProgressQueryParams(
                course_id="crs_123",
                from_date=datetime(2024, 1, 1),
                to_date=datetime(2024, 3, 1),
            )
            assert params.course_id == "crs_123"

        def test_aliases_work_with_alias_names(self):
            """Test using JSON alias names."""
            params = ProgressQueryParams(
                courseId="crs_123",
                fromDate=datetime(2024, 1, 1),
                toDate=datetime(2024, 3, 1),
            )
            assert params.course_id == "crs_123"


# ============================================================================
# Edge Cases and Integration Tests
# ============================================================================
class TestEdgeCases:
    """Test edge cases and boundary conditions."""

    def test_overall_progress_with_zero_courses(self):
        """Test overall progress with no courses."""
        instance = OverallProgress(
            courses_enrolled=0,
            courses_completed=0,
            completion_rate=0,
            total_study_time=0,
            streak=0,
            total_points=0,
            level=1,
        )
        assert instance.courses_enrolled == 0
        assert instance.completion_rate == 0

    def test_completed_course_auto_completion(self):
        """Test course progress auto-corrects to 100% when completed."""
        instance = CourseProgress(
            course_id="crs_123",
            course_title="Test",
            enrollment_date=datetime.now(),
            completion_percentage=50,
            time_spent=100,
            is_completed=True,
        )
        assert instance.completion_percentage == 100

    def test_quiz_scores_with_edge_values(self):
        """Test quiz scores with boundary values."""
        instance = CourseProgress(
            course_id="crs_123",
            course_title="Test",
            enrollment_date=datetime.now(),
            completion_percentage=50,
            time_spent=100,
            quiz_scores=[0, 50, 100],
        )
        assert instance.quiz_scores == [0, 50, 100]

    def test_activity_item_with_zero_time_spent(self):
        """Test activity with zero time spent."""
        instance = ActivityItem(
            date=datetime.now(),
            activity_type="quiz",
            resource_title="Test",
            time_spent=0,
        )
        assert instance.time_spent == 0

    def test_progress_data_point_with_all_optional_none(self):
        """Test progress data point with optional fields as None."""
        instance = ProgressDataPoint(
            period="2024-W10", study_time=100, quizzes_completed=2, resources_accessed=5
        )
        assert instance.average_score is None
        assert instance.courses_progress is None

    def test_time_series_with_many_data_points(self, valid_progress_data_point):
        """Test time series with many data points."""
        data_points = [
            ProgressDataPoint(
                period=f"2024-W{i}",
                study_time=100,
                quizzes_completed=2,
                resources_accessed=10,
            )
            for i in range(52)  # One year of weeks
        ]

        instance = TimeSeriesProgress(data=data_points, granularity="weekly")
        assert len(instance.data) == 52

    def test_unicode_in_titles(self):
        """Test Unicode characters in titles."""
        instance = CourseProgress(
            course_id="crs_123",
            course_title="English Grammar 🚀",
            enrollment_date=datetime.now(),
            completion_percentage=50,
            time_spent=100,
        )
        assert "🚀" in instance.course_title

        activity = ActivityItem(
            date=datetime.now(),
            activity_type="video",
            resource_title="Learning Video 📚",
            time_spent=10,
        )
        assert "📚" in activity.resource_title

    def test_empty_string_resource_title(self):
        """Test empty string in resource_title field."""
        instance = ActivityItem(
            date=datetime.now(), activity_type="quiz", resource_title="", time_spent=10
        )
        assert instance.resource_title == ""

    def test_timestamp_precision(self):
        """Test timestamp with microseconds."""
        now = datetime(2024, 3, 20, 15, 30, 0, 123456)
        instance = ActivityItem(
            date=now, activity_type="quiz", resource_title="Test", time_spent=10
        )
        assert instance.date.microsecond == 123456

    def test_null_values_in_optional_fields(self):
        """Test null values in optional fields."""
        instance = ActivityItem(
            date=datetime.now(),
            activity_type="quiz",
            resource_title="Test",
            time_spent=0,
        )
        assert instance.resource_id is None
        assert instance.score is None


# ============================================================================
# Serialization Tests
# ============================================================================
class TestSerialization:
    """Test JSON serialization/deserialization."""

    def test_overall_progress_serialization(self, valid_overall_progress):
        """Test OverallProgress JSON serialization."""
        instance = OverallProgress(**valid_overall_progress)

        json_str = instance.model_dump_json(by_alias=True)
        parsed = json.loads(json_str)

        assert parsed["coursesEnrolled"] == 5
        assert "coursesEnrolled" in parsed

    def test_course_progress_serialization(self, valid_course_progress):
        """Test CourseProgress JSON serialization."""
        instance = CourseProgress(**valid_course_progress)

        json_str = instance.model_dump_json(by_alias=True)
        parsed = json.loads(json_str)

        assert parsed["courseId"] == "crs_english_101"
        assert "quizScores" in parsed

    def test_activity_item_serialization(self, valid_activity_item):
        """Test ActivityItem JSON serialization."""
        instance = ActivityItem(**valid_activity_item)

        json_str = instance.model_dump_json(by_alias=True)
        parsed = json.loads(json_str)

        assert parsed["activityType"] == "quiz"
        assert "timeSpent" in parsed

    def test_progress_summary_serialization(self, valid_progress_summary):
        """Test UserProgressSummary JSON serialization."""
        instance = UserProgressSummary(**valid_progress_summary)

        json_str = instance.model_dump_json(by_alias=True)
        parsed = json.loads(json_str)

        assert parsed["overall"]["coursesEnrolled"] == 5
        assert "byCourse" in parsed

    def test_model_dump_by_alias(self, valid_progress_summary):
        """Test model_dump with by_alias=True."""
        instance = UserProgressSummary(**valid_progress_summary)
        dumped = instance.model_dump(by_alias=True)

        assert "byCourse" in dumped
        assert "recentActivity" in dumped
        assert "timeSeries" in dumped
        assert "by_course" not in dumped

    def test_model_validate_json(self, valid_progress_summary):
        """Test creating model from JSON string."""
        # Convert datetime objects to ISO format
        json_data = json.loads(json.dumps(valid_progress_summary, default=str))
        json_str = json.dumps(json_data)

        instance = UserProgressSummary.model_validate_json(json_str)
        assert (
            instance.overall.courses_enrolled
            == valid_progress_summary["overall"]["coursesEnrolled"]
        )

    def test_round_trip_serialization(self, valid_progress_summary):
        """Test round-trip serialization preserves data."""
        instance1 = UserProgressSummary(**valid_progress_summary)
        json_str = instance1.model_dump_json()
        instance2 = UserProgressSummary.model_validate_json(json_str)

        assert instance1.overall.courses_enrolled == instance2.overall.courses_enrolled
        assert len(instance1.by_course) == len(instance2.by_course)
        assert len(instance1.recent_activity) == len(instance2.recent_activity)


# ============================================================================
# Error Message Tests
# ============================================================================
class TestErrorMessages:
    """Test validation error messages are clear."""

    def test_activity_type_error_message(self):
        """Test activity type validation error message."""
        with pytest.raises(ValidationError) as exc_info:
            ActivityItem(
                date=datetime.now(),
                activity_type="invalid",
                resource_title="Test",
                time_spent=10,
            )

        error_msg = str(exc_info.value)
        assert "Activity type must be one of:" in error_msg

    def test_completion_percentage_error_message(self):
        """Test completion percentage validation error message."""
        with pytest.raises(ValidationError) as exc_info:
            CourseProgress(
                course_id="crs_123",
                course_title="Test",
                enrollment_date=datetime.now(),
                completion_percentage=150,
                time_spent=100,
            )

        error_msg = str(exc_info.value)
        assert "completion_percentage" in error_msg.lower()

    def test_quiz_score_error_message(self):
        """Test quiz score validation error message."""
        with pytest.raises(ValidationError) as exc_info:
            CourseProgress(
                course_id="crs_123",
                course_title="Test",
                enrollment_date=datetime.now(),
                completion_percentage=50,
                time_spent=100,
                quiz_scores=[85, 150],
            )

        error_msg = str(exc_info.value)
        assert "Quiz scores must be between 0 and 100" in error_msg

    def test_granularity_error_message(self):
        """Test granularity validation error message."""
        with pytest.raises(ValidationError) as exc_info:
            TimeSeriesProgress(data=[], granularity="invalid")

        error_msg = str(exc_info.value)
        assert "Granularity must be one of:" in error_msg

    def test_date_range_error_message(self):
        """Test date range validation error message."""
        with pytest.raises(ValidationError) as exc_info:
            ProgressQueryParams(
                from_date=datetime(2024, 3, 1), to_date=datetime(2024, 1, 1)
            )

        error_msg = str(exc_info.value)
        assert "fromDate must be before toDate" in error_msg

    def test_course_id_pattern_error_message(self):
        """Test course_id pattern validation error message."""
        with pytest.raises(ValidationError) as exc_info:
            CourseProgress(
                course_id="invalid",
                course_title="Test",
                enrollment_date=datetime.now(),
                completion_percentage=50,
                time_spent=100,
            )

        error_msg = str(exc_info.value)
        assert "course_id" in error_msg.lower()

    def test_level_minimum_error_message(self):
        """Test level minimum validation error message."""
        with pytest.raises(ValidationError) as exc_info:
            OverallProgress(
                courses_enrolled=1,
                courses_completed=0,
                completion_rate=0,
                total_study_time=0,
                streak=0,
                total_points=0,
                level=0,
            )

        error_msg = str(exc_info.value)
        assert "level" in error_msg.lower()


# ============================================================================
# Integration Tests
# ============================================================================
class TestIntegration:
    """Integration tests combining multiple schemas."""

    def test_complete_progress_summary_flow(self, valid_progress_summary):
        """Test complete progress summary flow."""
        # Create progress summary
        progress = UserProgressSummary(**valid_progress_summary)

        # Verify overall progress
        assert progress.overall.courses_enrolled >= 0
        assert progress.overall.completion_rate >= 0
        assert progress.overall.completion_rate <= 1

        # Check course progress if present
        if progress.by_course:
            for course in progress.by_course:
                assert course.completion_percentage >= 0
                assert course.completion_percentage <= 100

        # Verify recent activity if present
        if progress.recent_activity:
            for activity in progress.recent_activity:
                assert activity.activity_type in [
                    "quiz",
                    "video",
                    "pdf",
                    "exercise",
                    "interactive",
                    "audio",
                ]

        # Verify time series if present
        if progress.time_series:
            assert progress.time_series.granularity in ["daily", "weekly", "monthly"]

    def test_progress_summary_with_query_params(self, valid_progress_summary):
        """Test progress summary with query parameters."""
        # Create base progress summary
        _ = UserProgressSummary(**valid_progress_summary)

        # Test with different granularities
        params_daily = ProgressQueryParams(granularity="daily")
        params_weekly = ProgressQueryParams(granularity="weekly")
        params_monthly = ProgressQueryParams(granularity="monthly")

        assert params_daily.granularity == "daily"
        assert params_weekly.granularity == "weekly"
        assert params_monthly.granularity == "monthly"

    def test_course_completion_auto_correction_flow(self):
        """Test automatic course completion correction flow."""
        # Start with incomplete course marked as completed
        course = CourseProgress(
            course_id="crs_123",
            course_title="Test",
            enrollment_date=datetime.now(),
            completion_percentage=50,
            time_spent=100,
            is_completed=True,
        )

        # Percentage should be auto-corrected to 100
        assert course.completion_percentage == 100

        # If marked as not completed, percentage stays
        course.is_completed = False
        course = CourseProgress(**course.model_dump())

        assert course.completion_percentage == 100  # Already validated

    def test_full_serialization_round_trip(self, valid_progress_summary):
        """Test full serialization round-trip preserves all data."""
        # Create instance
        original = UserProgressSummary(**valid_progress_summary)

        # Serialize to JSON
        json_str = original.model_dump_json()

        # Deserialize from JSON
        restored = UserProgressSummary.model_validate_json(json_str)

        # Verify all critical fields
        assert original.overall.courses_enrolled == restored.overall.courses_enrolled
        assert original.overall.level == restored.overall.level
        assert len(original.by_course) == len(restored.by_course)
        assert len(original.recent_activity) == len(restored.recent_activity)

    def test_nested_validation_propagation(self):
        """Test validation errors propagate through nested models."""
        # Invalid nested overall progress
        with pytest.raises(ValidationError):
            UserProgressSummary(
                overall=OverallProgress(
                    courses_enrolled=-1,  # Invalid
                    courses_completed=0,
                    completion_rate=0,
                    total_study_time=0,
                    streak=0,
                    total_points=0,
                    level=1,
                ),
                by_course=[],
                recent_activity=[],
            )

        # Invalid nested course progress
        with pytest.raises(ValidationError):
            UserProgressSummary(
                overall=OverallProgress(
                    courses_enrolled=1,
                    courses_completed=0,
                    completion_rate=0,
                    total_study_time=0,
                    streak=0,
                    total_points=0,
                    level=1,
                ),
                by_course=[
                    CourseProgress(
                        course_id="invalid",  # Invalid pattern
                        course_title="Test",
                        enrollment_date=datetime.now(),
                        completion_percentage=50,
                        time_spent=100,
                    )
                ],
                recent_activity=[],
            )

    def test_completion_rate_calculation_accuracy(self):
        """Test completion rate calculation is accurate."""
        # Test various enrollment/completion combinations
        test_cases = [
            (10, 5, 0.5),
            (10, 3, 0.3),
            (4, 4, 1.0),
            (100, 25, 0.25),
        ]

        for enrolled, completed, expected_rate in test_cases:
            instance = OverallProgress(
                courses_enrolled=enrolled,
                courses_completed=completed,
                completion_rate=expected_rate,
                total_study_time=100,
                streak=0,
                total_points=0,
                level=1,
            )
            assert abs(instance.completion_rate - expected_rate) < 0.01
