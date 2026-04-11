"""
pytest configuration and shared fixtures for repository tests.
This file provides common fixtures, mock helpers, and test utilities
used across all repository test modules.
"""

import hashlib
import uuid
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, Mock, patch

import pytest
from app.repositories import (
    AchievementRepository,
    AIInteractionRepository,
    CourseRepository,
    EnrollmentRepository,
    NotificationRepository,
    OfflineContentRepository,
    ResourceRepository,
    UserRepository,
)
from app.repositories.factories import RepositoryFactory
from bson import ObjectId
from pymongo.errors import DuplicateKeyError as MongoDuplicateKeyError

from tests.factories import (
    AchievementFactory,
    AIInteractionFactory,
    CourseFactory,
    EnrollmentFactory,
    NotificationFactory,
    OfflineContentFactory,
    ReadNotificationFactory,
    UnreadNotificationFactory,
    UserFactory,
    VideoResourceFactory,
)

# ==============================================================================
# Mock Collection & Database Fixtures
# ==============================================================================


def _create_mock_cursor():
    """Create a mock async cursor that supports chaining and awaitable to_list()."""
    cursor = AsyncMock()
    cursor.to_list.return_value = []
    cursor.sort.return_value = cursor
    cursor.skip.return_value = cursor
    cursor.limit.return_value = cursor
    return cursor


@pytest.fixture
def mock_collection():
    """
    Create a mock MongoDB collection with async-compatible methods.
    All DB operations in the new base.py are `await`ed, so we use AsyncMock.
    """
    coll = AsyncMock()
    coll.find_one.return_value = None
    coll.insert_one.return_value = Mock(inserted_id=ObjectId())
    coll.insert_many.return_value = Mock(inserted_ids=[ObjectId(), ObjectId()])
    coll.update_one.return_value = Mock(modified_count=0, upserted_id=None)
    coll.update_many.return_value = Mock(modified_count=0)
    coll.delete_one.return_value = Mock(deleted_count=0)
    coll.delete_many.return_value = Mock(deleted_count=0)
    coll.count_documents.return_value = 0
    coll.distinct.return_value = []
    coll.bulk_write.return_value = Mock(
        inserted_count=0, modified_count=0, deleted_count=0
    )
    coll.create_index.return_value = "test_index"

    # Cursor mocks for find, aggregate, list_indexes
    mock_cursor = _create_mock_cursor()
    coll.find.return_value = mock_cursor
    coll.aggregate.return_value = mock_cursor
    coll.list_indexes.return_value = mock_cursor

    return coll


@pytest.fixture
def mock_db(mock_collection):
    """Create a mock database whose subscript always returns mock_collection."""
    db = AsyncMock()
    db.__getitem__.return_value = mock_collection
    db.get_collection.return_value = mock_collection
    db.users = mock_collection  # Legacy alias for some tests
    db.name = "test_db"
    db.client = AsyncMock()  # Supports `async with db.client.start_session()`
    return db


# ==============================================================================
# Repository & Sample Data Fixtures
# ==============================================================================


@pytest.fixture
def user_repository(mock_db, mock_collection):
    """Create a UserRepository and pin its collection to mock_collection."""
    repo = UserRepository(mock_db, enable_audit=False)
    repo.collection = mock_collection
    return repo


@pytest.fixture
def freeze_time(monkeypatch):
    """Freeze datetime.now() inside the users module to a fixed instant."""
    frozen = datetime(2024, 6, 1, 12, 0, 0)
    with patch("app.repositories.users.datetime") as mock_dt:
        mock_dt.now.return_value = frozen
        mock_dt.min = datetime.min
        yield frozen


@pytest.fixture
def sample_user():
    """Return a sample user document (plain dict from UserFactory)."""
    return UserFactory.build(
        _id=ObjectId("507f1f77bcf86cd799439011"),
        phoneNumber="+1234567890",
        email="test@example.com",
        status="active",
        role="student",
    )


@pytest.fixture
def sample_user_with_devices():
    """Return a sample user dict that already has two active devices."""
    user = UserFactory.build(_id=ObjectId("507f1f77bcf86cd799439011"))
    user["activeDevices"] = [
        {
            "deviceId": "device_001",
            "type": "ios",
            "model": "iPhone 14",
            "lastActive": datetime(2024, 1, 1),
            "isActive": True,
        },
        {
            "deviceId": "device_002",
            "type": "android",
            "model": "Samsung S23",
            "lastActive": datetime(2024, 1, 2),
            "isActive": True,
        },
    ]
    return user


@pytest.fixture
def resource_repository(mock_db):
    """Create a ResourceRepository instance with audit enabled."""
    return ResourceRepository(mock_db, enable_audit=True)


@pytest.fixture
def sample_video():
    """Create a sample video resource document via the factory."""
    doc = VideoResourceFactory.build(
        _id=ObjectId("507f1f77bcf86cd799439011"),
        status="published",
    )
    doc.setdefault("audit", {"createdAt": datetime.now()})
    return doc


@pytest.fixture
def sample_quiz():
    """Create a sample quiz resource document with 5 questions."""
    return build_quiz_doc(num_questions=5)


@pytest.fixture
def offline_repository(mock_db, mock_collection):
    """Create an OfflineContentRepository instance."""
    repo = OfflineContentRepository(mock_db)
    repo.collection = mock_collection
    return repo


@pytest.fixture
def sample_download():
    """Create a sample offline content download."""
    return OfflineContentFactory.build(
        _id=ObjectId("507f1f77bcf86cd799439011"),
        userId=ObjectId("507f1f77bcf86cd799439001"),
        resourceId=ObjectId("507f1f77bcf86cd799439002"),
        deviceInfo={
            "deviceId": "device_001",
            "type": "ios",
            "model": "iPhone 14",
        },
        file={
            "path": "/downloads/video.mp4",
            "size": 150_000_000,
            "checksum": hashlib.md5(b"test").hexdigest(),
        },
        status="completed",
        timestamps={
            "downloaded": datetime.now() - timedelta(days=5),
            "lastAccessed": datetime.now() - timedelta(days=1),
            "expires": datetime.now() + timedelta(days=25),
        },
    )


@pytest.fixture
def sample_expired_download():
    """Create a sample expired download."""
    return OfflineContentFactory.build(
        _id=ObjectId("507f1f77bcf86cd799439014"),
        userId=ObjectId("507f1f77bcf86cd799439001"),
        resourceId=ObjectId("507f1f77bcf86cd799439002"),
        deviceInfo={"deviceId": "device_001", "type": "ios", "model": "iPhone 14"},
        file={"path": "/downloads/old.mp4", "size": 50_000_000, "checksum": "abc123"},
        status="expired",
        timestamps={
            "downloaded": datetime.now() - timedelta(days=35),
            "lastAccessed": datetime.now() - timedelta(days=35),
            "expires": datetime.now() - timedelta(days=5),
        },
    )


@pytest.fixture
def notification_repository(mock_db, mock_collection):
    """Create a NotificationRepository instance."""
    repo = NotificationRepository(mock_db)
    repo.collection = mock_collection
    return repo


@pytest.fixture
def sample_notification():
    """Create a sample notification."""
    return NotificationFactory.build(
        _id=ObjectId("507f1f77bcf86cd799439011"),
        userId=ObjectId("507f1f77bcf86cd799439001"),
        type="course_update",
        title="Course Update",
        body="New content added",
        status={
            "read": False,
            "readAt": None,
            "sent": True,
            "sentAt": datetime.now(UTC) - timedelta(hours=1),
        },
        createdAt=datetime.now(UTC) - timedelta(hours=1),
        expiresAt=datetime.now(UTC) + timedelta(days=30),
    )


@pytest.fixture
def sample_read_notification():
    """Create a sample read notification."""
    return ReadNotificationFactory.build(
        _id=ObjectId("507f1f77bcf86cd799439012"),
        userId=ObjectId("507f1f77bcf86cd799439001"),
    )


@pytest.fixture
def sample_unread_notification():
    """Create a sample unread notification."""
    return UnreadNotificationFactory.build(
        _id=ObjectId("507f1f77bcf86cd799439013"),
        userId=ObjectId("507f1f77bcf86cd799439001"),
    )


@pytest.fixture
def repository_factory(mock_db):
    """Create a RepositoryFactory instance."""
    return RepositoryFactory(mock_db)


@pytest.fixture(autouse=True)
def reset_global_factory():
    """
    Reset the global _default_factory between every test.
    Prevents state leakage between TestGlobalFactoryFunctions tests.
    """
    import app.repositories.factories as fmod

    original = fmod._default_factory
    fmod._default_factory = None
    yield
    fmod._default_factory = original


@pytest.fixture
def enrollment_repository(mock_db, mock_collection):
    """Create an EnrollmentRepository instance."""
    repo = EnrollmentRepository(mock_db, enable_audit=True)
    repo.collection = mock_collection
    return repo


@pytest.fixture
def sample_enrollment():
    """Create a sample enrollment document."""
    return EnrollmentFactory.build(
        _id=ObjectId("507f1f77bcf86cd799439011"),
        userId=ObjectId("507f1f77bcf86cd799439001"),
        courseId=ObjectId("507f1f77bcf86cd799439002"),
        progress={
            "percentage": 45.5,
            "completedResources": [ObjectId(), ObjectId()],
            "lastAccessed": datetime.now(UTC),
            "totalStudyTime": 3600,
            "isCompleted": False,
        },
        purchase={"status": "completed", "type": "one_time"},
    )


@pytest.fixture
def sample_completed_enrollment():
    """Create a sample completed enrollment document."""
    return EnrollmentFactory.build(
        _id=ObjectId("507f1f77bcf86cd799439013"),
        userId=ObjectId("507f1f77bcf86cd799439001"),
        courseId=ObjectId("507f1f77bcf86cd799439002"),
        progress={
            "percentage": 100.0,
            "completedResources": [ObjectId() for _ in range(20)],
            "lastAccessed": datetime.now(UTC),
            "totalStudyTime": 72000,
            "isCompleted": True,
        },
        purchase={"status": "completed", "type": "one_time"},
        certificate={"generated": True, "url": "https://example.com/cert.pdf"},
        timestamps={
            "enrolled": datetime.now(UTC) - timedelta(days=60),
            "completed": datetime.now(UTC) - timedelta(days=5),
            "lastAccessed": datetime.now(UTC) - timedelta(days=5),
        },
    )


@pytest.fixture
def sample_course_with_stats():
    """Create a sample course with statistics."""
    return {
        "_id": ObjectId("507f1f77bcf86cd799439002"),
        "title": "Test Course",
        "stats": {"totalResources": 20, "totalModules": 5},
    }


@pytest.fixture
def course_repository(mock_db):
    """Create a CourseRepository instance."""
    return CourseRepository(mock_db, enable_audit=True)


@pytest.fixture
def sample_course():
    """Create a sample course document."""
    return CourseFactory.build(
        _id=ObjectId("507f1f77bcf86cd799439011"),
        title="Test Course",
        slug="test-course",
        status="published",
    )


@pytest.fixture
def sample_course_with_modules():
    """Create a sample course with modules."""
    course = CourseFactory.build()
    course["audit"] = {
        "createdAt": datetime.now(),
        "updatedAt": datetime.now(),
        "publishedAt": datetime.now(),
        "publishedBy": ObjectId(),
        "createdBy": ObjectId(),
    }
    course["modules"] = [
        {
            "_id": ObjectId(),
            "title": f"Module {i}",
            "number": i,
            "description": f"Description for module {i}",
            "estimatedMinutes": 30,
            "resources": [
                {
                    "_id": ObjectId(),
                    "title": f"Resource {j}",
                    "type": "video",
                    "sortOrder": j,
                    "url": f"https://example.com/video/{j}",
                    "duration": 600,
                }
                for j in range(1, 3)
            ],
        }
        for i in range(1, 4)
    ]
    return course


@pytest.fixture
def sample_document():
    """Create a sample document for testing."""
    return {
        "_id": ObjectId("507f1f77bcf86cd799439011"),
        "name": "Test Document",
        "value": 42,
        "tags": ["test", "sample"],
    }


@pytest.fixture
def sample_documents():
    """Create multiple sample documents for testing."""
    return [
        {
            "_id": ObjectId("507f1f77bcf86cd799439011"),
            "name": "Document 1",
            "value": 10,
        },
        {
            "_id": ObjectId("507f1f77bcf86cd799439012"),
            "name": "Document 2",
            "value": 20,
        },
        {
            "_id": ObjectId("507f1f77bcf86cd799439013"),
            "name": "Document 3",
            "value": 30,
        },
    ]


@pytest.fixture
def mock_duplicate_key_error():
    """Create a mock duplicate key error."""
    return MongoDuplicateKeyError("Duplicate key")


@pytest.fixture
def ai_repository(mock_db, mock_collection):
    """Create an AIInteractionRepository instance."""
    repo = AIInteractionRepository(mock_db)
    repo.collection = mock_collection
    return repo


@pytest.fixture
def sample_interaction():
    """Create a sample AI interaction."""
    return AIInteractionFactory.build(
        _id=ObjectId("507f1f77bcf86cd799439011"),
        timestamp=datetime.now(UTC),
        metadata={
            "userId": ObjectId("507f1f77bcf86cd799439001"),
            "sessionId": str(uuid.uuid4()),
            "model": "gpt-4",
        },
        query="What is Python?",
        response="Python is a high-level programming language...",
        tokens=150,
        responseTimeMs=1200,
        data={"temperature": 0.7},
    )


@pytest.fixture
def sample_feedback_interaction():
    """Create a sample interaction that already has feedback."""
    return AIInteractionFactory.build(
        _id=ObjectId("507f1f77bcf86cd799439013"),
        timestamp=datetime.now(UTC),
        metadata={
            "userId": ObjectId("507f1f77bcf86cd799439001"),
            "sessionId": str(uuid.uuid4()),
            "model": "gpt-4",
        },
        query="What is Python?",
        response="Python is a high-level programming language...",
        tokens=150,
        responseTimeMs=1200,
        feedback={"rating": 5, "text": "Great!", "timestamp": datetime.now(UTC)},
    )


@pytest.fixture
def achievement_repository(mock_db, mock_collection):
    """Create an AchievementRepository instance."""
    repo = AchievementRepository(mock_db)
    repo.collection = mock_collection
    return repo


@pytest.fixture
def sample_achievement():
    """Create a sample achievement document."""
    return AchievementFactory.build(
        _id=ObjectId("507f1f77bcf86cd799439011"),
        userId=ObjectId("507f1f77bcf86cd799439001"),
        achievement={
            "type": "course_completion",
            "name": "Course Conqueror",
            "description": "Completed 5 courses",
            "tier": "bronze",
        },
        progress={"current": 3, "target": 5, "percentComplete": 60.0},
        earnedAt=None,
    )


@pytest.fixture
def sample_earned_achievement():
    """Create a sample earned achievement."""
    return AchievementFactory.build(
        _id=ObjectId("507f1f77bcf86cd799439012"),
        userId=ObjectId("507f1f77bcf86cd799439001"),
        earnedAt=datetime(2024, 3, 15, 10, 30, 0, tzinfo=UTC),
        progress={"current": 100, "target": 100, "percentComplete": 100.0},
    )


# ==============================================================================
# Helper Functions
# ==============================================================================


def build_quiz_doc(num_questions: int = 5) -> dict:
    """
    Build a raw quiz document dict suitable as a `find_one` return value.
    Avoids ``QuizResourceFactory.with_questions()`` which requires a live
    MongoDB collection when called outside of an integration-test context.
    """
    questions = [
        {
            "questionId": ObjectId(),
            "text": f"Question {i + 1}",
            "type": "multiple_choice",
            "points": 10,
            "options": [
                {"text": "Option A", "isCorrect": True},
                {"text": "Option B", "isCorrect": False},
            ],
        }
        for i in range(num_questions)
    ]
    return {
        "_id": ObjectId(),
        "uuid": str(uuid.uuid4()),
        "resourceType": "quiz",
        "baseMetadata": {
            "title": "Sample Quiz",
            "description": "A test quiz",
            "tags": ["python", "quiz"],
        },
        "quizData": {
            "timeLimit": 30,
            "passingScore": 70,
            "maxAttempts": 3,
            "shuffleQuestions": True,
            "showAnswers": False,
            "difficulty": "intermediate",
            "questions": questions,
        },
        "status": "draft",
        "version": "1.0.0",
        "audit": {"createdAt": datetime.now()},
    }
