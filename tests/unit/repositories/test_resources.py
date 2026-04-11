"""
Unit tests for ResourceRepository.
Tests all resource-type specific operations including video, PDF, quiz,
exercise, and interactive resource management.
"""

import uuid
from datetime import datetime
from unittest.mock import AsyncMock, Mock

import pytest
from app.repositories.errors import NotFoundError, ValidationError
from app.repositories.resources import ResourceRepository
from bson import ObjectId


# ==============================================================================
# Fixtures
# ==============================================================================
@pytest.fixture
def mock_collection():
    """Create a mock collection with async-compatible methods."""
    coll = AsyncMock()

    # Properly async methods
    coll.find_one = AsyncMock(return_value=None)
    coll.insert_one = AsyncMock()
    coll.insert_one.return_value = Mock(inserted_id=ObjectId())
    coll.update_one = AsyncMock()
    coll.update_one.return_value = Mock(modified_count=0, upserted_id=None)
    coll.update_many = AsyncMock()
    coll.update_many.return_value = Mock(modified_count=0)
    coll.delete_one = AsyncMock()
    coll.delete_one.return_value = Mock(deleted_count=0)
    coll.count_documents = AsyncMock(return_value=0)
    coll.distinct = AsyncMock(return_value=[])
    coll.bulk_write = AsyncMock()
    coll.bulk_write.return_value = Mock(
        inserted_count=0, modified_count=0, deleted_count=0
    )
    coll.create_index = AsyncMock(return_value="test_index")

    # Cursor mock for find, aggregate, list_indexes
    mock_cursor = Mock()
    mock_cursor.to_list = AsyncMock(return_value=[])
    mock_cursor.sort = Mock(return_value=mock_cursor)
    mock_cursor.skip = Mock(return_value=mock_cursor)
    mock_cursor.limit = Mock(return_value=mock_cursor)

    # find() is synchronous in async driver, aggregate() is asynchronous
    coll.find = Mock(return_value=mock_cursor)
    coll.aggregate = AsyncMock(return_value=mock_cursor)
    coll.list_indexes = Mock(return_value=mock_cursor)

    return coll


@pytest.fixture
def mock_db(mock_collection):
    """Create a mock database that returns the mock collection."""
    db = AsyncMock()
    db.__getitem__.return_value = mock_collection
    return db


@pytest.fixture
def resource_repository(mock_db):
    """Create a ResourceRepository instance for testing."""
    return ResourceRepository(mock_db, enable_audit=True)


@pytest.fixture
def sample_video():
    """Create a sample video resource document."""
    return {
        "_id": ObjectId(),
        "uuid": str(uuid.uuid4()),
        "resourceType": "video",
        "baseMetadata": {
            "title": "Sample Video",
            "description": "A test video",
            "thumbnailUrl": None,
            "tags": ["python"],
        },
        "content": {
            "url": "https://example.com/video.mp4",
            "mimeType": "video/mp4",
            "fileSize": 50_000_000,
            "duration": 300,
            "isDownloadable": False,
        },
        "status": "published",
        "version": "1.0.0",
        "audit": {"createdAt": datetime.now()},
    }


@pytest.fixture
def sample_quiz():
    """Create a sample quiz resource document."""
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
        for i in range(5)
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


def build_exercise_doc(**overrides):
    doc = {
        "_id": ObjectId(),
        "uuid": str(uuid.uuid4()),
        "resourceType": "exercise",
        "baseMetadata": {
            "title": "Sample Exercise",
            "description": "A coding exercise",
            "tags": ["python"],
        },
        "exerciseData": {
            "language": "python",
            "difficulty": "beginner",
            "initialCode": "def solve():\n    pass",
            "solutionCode": "def solve():\n    return 42",
            "testCases": [
                {"input": {}, "expected_output": "42", "description": "basic"}
            ],
        },
        "status": "draft",
        "version": "1.0.0",
        "audit": {"createdAt": datetime.now()},
    }
    doc.update(overrides)
    return doc


def build_audio_doc(**overrides):
    doc = {
        "_id": ObjectId(),
        "uuid": str(uuid.uuid4()),
        "resourceType": "audio",
        "baseMetadata": {
            "title": "Sample Audio",
            "description": "A podcast",
            "thumbnailUrl": None,
            "tags": ["podcast"],
        },
        "content": {
            "url": "https://example.com/audio.mp3",
            "mimeType": "audio/mpeg",
            "fileSize": 10_000_000,
            "duration": 1800,
            "isDownloadable": True,
        },
        "status": "published",
        "version": "1.0.0",
        "audit": {"createdAt": datetime.now()},
    }
    doc.update(overrides)
    return doc


# ==============================================================================
# Test Classes
# ==============================================================================
class TestResourceFindMethods:
    """Tests for specialised find / search methods."""

    @pytest.mark.asyncio
    async def test_find_by_uuid_success(
        self, resource_repository, mock_collection, sample_video
    ):
        mock_collection.find_one.return_value = sample_video
        result = await resource_repository.find_by_uuid(sample_video["uuid"])
        assert result == sample_video
        mock_collection.find_one.assert_called_once_with({"uuid": sample_video["uuid"]})

    @pytest.mark.asyncio
    async def test_find_by_uuid_not_found(self, resource_repository, mock_collection):
        mock_collection.find_one.return_value = None
        result = await resource_repository.find_by_uuid("nonexistent-uuid")
        assert result is None

    @pytest.mark.asyncio
    async def test_find_by_type(
        self, resource_repository, mock_collection, sample_video
    ):
        mock_collection.find.return_value.to_list.return_value = [sample_video]
        results = await resource_repository.find_by_type("video")
        assert len(results) == 1
        called_filter = mock_collection.find.call_args[0][0]
        assert called_filter["resourceType"] == "video"
        assert called_filter["status"] == "published"

    @pytest.mark.asyncio
    async def test_find_by_type_custom_status(
        self, resource_repository, mock_collection, sample_video
    ):
        mock_collection.find.return_value.to_list.return_value = [sample_video]
        await resource_repository.find_by_type("video", status="draft")
        called_filter = mock_collection.find.call_args[0][0]
        assert called_filter["status"] == "draft"

    @pytest.mark.asyncio
    async def test_find_by_type_status_none(
        self, resource_repository, mock_collection, sample_video
    ):
        mock_collection.find.return_value.to_list.return_value = [sample_video]
        await resource_repository.find_by_type("video", status=None)
        called_filter = mock_collection.find.call_args[0][0]
        assert "status" not in called_filter
        assert called_filter["resourceType"] == "video"

    @pytest.mark.asyncio
    async def test_find_by_tags_match_any(
        self, resource_repository, mock_collection, sample_video
    ):
        tags = ["python", "tutorial"]
        mock_collection.find.return_value.to_list.return_value = [sample_video]
        await resource_repository.find_by_tags(tags, match_all=False)
        called_filter = mock_collection.find.call_args[0][0]
        assert called_filter["baseMetadata.tags"]["$in"] == tags

    @pytest.mark.asyncio
    async def test_find_by_tags_match_all(
        self, resource_repository, mock_collection, sample_video
    ):
        tags = ["python", "tutorial"]
        mock_collection.find.return_value.to_list.return_value = [sample_video]
        await resource_repository.find_by_tags(tags, match_all=True)
        called_filter = mock_collection.find.call_args[0][0]
        assert called_filter["baseMetadata.tags"]["$all"] == tags

    @pytest.mark.asyncio
    async def test_find_published(
        self, resource_repository, mock_collection, sample_video
    ):
        mock_collection.find.return_value.to_list.return_value = [sample_video]
        results = await resource_repository.find_published()
        assert len(results) == 1
        assert mock_collection.find.call_args[0][0]["status"] == "published"

    @pytest.mark.asyncio
    async def test_find_pending_review(
        self, resource_repository, mock_collection, sample_video
    ):
        mock_collection.find.return_value.to_list.return_value = [sample_video]
        await resource_repository.find_pending_review()
        assert mock_collection.find.call_args[0][0]["status"] == "pending_review"

    @pytest.mark.asyncio
    async def test_search_resources(
        self, resource_repository, mock_collection, sample_video
    ):
        mock_collection.find.return_value.to_list.return_value = [sample_video]
        results = await resource_repository.search_resources("python")
        assert len(results) == 1
        assert "$or" in mock_collection.find.call_args[0][0]

    @pytest.mark.asyncio
    async def test_search_resources_with_type_filter(
        self, resource_repository, mock_collection, sample_video
    ):
        mock_collection.find.return_value.to_list.return_value = [sample_video]
        await resource_repository.search_resources("python", resource_type="video")
        called_filter = mock_collection.find.call_args[0][0]
        assert called_filter["resourceType"] == "video"

    @pytest.mark.asyncio
    async def test_search_resources_empty_results(
        self, resource_repository, mock_collection
    ):
        mock_collection.find.return_value.to_list.return_value = []
        results = await resource_repository.search_resources("nonexistent_query")
        assert results == []


class TestVideoResourceCreation:
    """Tests for video resource creation."""

    @pytest.mark.asyncio
    async def test_create_video_success(self, resource_repository, mock_collection):
        inserted_id = ObjectId()
        mock_collection.insert_one.return_value = Mock(inserted_id=inserted_id)
        video_id = await resource_repository.create_video(
            title="Introduction to Python",
            url="https://example.com/video.mp4",
            duration_seconds=600,
            description="Learn Python basics",
            thumbnail_url="https://example.com/thumb.jpg",
            tags=["python", "beginner"],
            is_downloadable=True,
            file_size=100_000_000,
        )
        assert video_id == inserted_id
        called_doc = mock_collection.insert_one.call_args[0][0]
        assert called_doc["resourceType"] == "video"
        assert called_doc["baseMetadata"]["title"] == "Introduction to Python"
        assert called_doc["content"]["duration"] == 600
        assert called_doc["content"]["isDownloadable"] is True
        assert called_doc["content"]["fileSize"] == 100_000_000

    @pytest.mark.asyncio
    async def test_create_video_minimal(self, resource_repository, mock_collection):
        inserted_id = ObjectId()
        mock_collection.insert_one.return_value = Mock(inserted_id=inserted_id)
        await resource_repository.create_video(
            title="Quick Tip", url="https://example.com/tip.mp4", duration_seconds=60
        )
        called_doc = mock_collection.insert_one.call_args[0][0]
        assert called_doc["status"] == "draft"
        assert called_doc["content"]["isDownloadable"] is False
        assert called_doc["baseMetadata"]["tags"] == []

    @pytest.mark.asyncio
    async def test_update_video_metadata(self, resource_repository, mock_collection):
        resource_id = ObjectId()
        mock_collection.update_one.return_value = Mock(
            modified_count=1, upserted_id=None
        )
        result = await resource_repository.update_video_metadata(
            resource_id,
            title="Updated Title",
            description="New description",
            tags=["updated", "tags"],
        )
        assert result is True
        called_update = mock_collection.update_one.call_args[0][1]
        assert called_update["$set"]["baseMetadata.title"] == "Updated Title"
        assert "baseMetadata.description" in called_update["$set"]


class TestPDFResourceCreation:
    """Tests for PDF resource creation."""

    @pytest.mark.asyncio
    async def test_create_pdf_success(self, resource_repository, mock_collection):
        inserted_id = ObjectId()
        mock_collection.insert_one.return_value = Mock(inserted_id=inserted_id)
        pdf_id = await resource_repository.create_pdf(
            title="Python Guide",
            url="https://example.com/guide.pdf",
            page_count=150,
            description="Complete Python guide",
            tags=["python", "guide"],
            is_downloadable=True,
            file_size=5_000_000,
        )
        assert pdf_id == inserted_id
        called_doc = mock_collection.insert_one.call_args[0][0]
        assert called_doc["resourceType"] == "pdf"
        assert called_doc["content"]["pageCount"] == 150
        assert called_doc["content"]["mimeType"] == "application/pdf"
        assert called_doc["content"]["isDownloadable"] is True


class TestQuizResourceCreation:
    """Tests for quiz resource creation and question management."""

    @pytest.mark.asyncio
    async def test_create_quiz_success(self, resource_repository, mock_collection):
        inserted_id = ObjectId()
        mock_collection.insert_one.return_value = Mock(inserted_id=inserted_id)
        quiz_id = await resource_repository.create_quiz(
            title="Python Quiz",
            description="Test your Python knowledge",
            time_limit_minutes=30,
            passing_score=70,
            max_attempts=3,
            shuffle_questions=True,
            difficulty="intermediate",
            tags=["python", "quiz"],
        )
        assert quiz_id == inserted_id
        called_doc = mock_collection.insert_one.call_args[0][0]
        assert called_doc["resourceType"] == "quiz"
        assert called_doc["quizData"]["timeLimit"] == 30
        assert called_doc["quizData"]["passingScore"] == 70
        assert called_doc["quizData"]["questions"] == []

    @pytest.mark.asyncio
    async def test_add_question_multiple_choice(
        self, resource_repository, mock_collection, sample_quiz
    ):
        quiz_id = sample_quiz["_id"]
        mock_collection.update_one.return_value = Mock(
            modified_count=1, upserted_id=None
        )
        question_data = {
            "text": "What is Python?",
            "type": "multiple_choice",
            "points": 10,
            "options": [
                {"text": "A snake", "isCorrect": False},
                {"text": "A programming language", "isCorrect": True},
            ],
        }
        result = await resource_repository.add_question(quiz_id, question_data)
        assert result == 2
        assert "$push" in mock_collection.update_one.call_args[0][1]

    @pytest.mark.asyncio
    async def test_add_question_missing_required_field(
        self, resource_repository, sample_quiz
    ):
        quiz_id = sample_quiz["_id"]
        with pytest.raises(ValidationError) as exc_info:
            await resource_repository.add_question(
                quiz_id, {"text": "Incomplete question"}
            )
        assert "Missing required field" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_add_question_no_correct_option(
        self, resource_repository, sample_quiz
    ):
        quiz_id = sample_quiz["_id"]
        question_data = {
            "text": "Bad question",
            "type": "multiple_choice",
            "options": [
                {"text": "A", "isCorrect": False},
                {"text": "B", "isCorrect": False},
            ],
        }
        with pytest.raises(ValidationError) as exc_info:
            await resource_repository.add_question(quiz_id, question_data)
        assert "At least one option must be correct" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_update_question(
        self, resource_repository, mock_collection, sample_quiz
    ):
        quiz_id = sample_quiz["_id"]
        question_id = sample_quiz["quizData"]["questions"][0]["questionId"]
        mock_collection.update_one.return_value = Mock(
            modified_count=1, upserted_id=None
        )

        # FIX: Properly await the collection call and return the unpacked tuple
        # that base.update_one (and thus resources.update_question) expects.
        async def _update_one_with_filters(
            filter, update, upsert=False, array_filters=None
        ):
            kwargs = {"upsert": upsert}
            if array_filters is not None:
                kwargs["array_filters"] = array_filters
            res = await resource_repository.collection.update_one(
                filter, update, **kwargs
            )
            return res.modified_count > 0, res.upserted_id

        resource_repository.update_one = _update_one_with_filters

        result = await resource_repository.update_question(
            quiz_id, question_id, {"text": "Updated", "points": 15}
        )
        assert result is True
        called_update = mock_collection.update_one.call_args[0][1]
        assert "$set" in called_update

    @pytest.mark.asyncio
    async def test_remove_question(
        self, resource_repository, mock_collection, sample_quiz
    ):
        quiz_id = sample_quiz["_id"]
        question_id = sample_quiz["quizData"]["questions"][0]["questionId"]
        mock_collection.update_one.return_value = Mock(
            modified_count=1, upserted_id=None
        )
        result = await resource_repository.remove_question(quiz_id, question_id)
        assert result is True
        assert "$pull" in mock_collection.update_one.call_args[0][1]

    @pytest.mark.asyncio
    async def test_get_quiz_questions(
        self, resource_repository, mock_collection, sample_quiz
    ):
        mock_collection.find_one.return_value = sample_quiz
        questions = await resource_repository.get_quiz_questions(sample_quiz["_id"])
        assert len(questions) == 5

    @pytest.mark.asyncio
    async def test_get_quiz_questions_shuffled(
        self, resource_repository, mock_collection, sample_quiz
    ):
        mock_collection.find_one.return_value = sample_quiz
        questions = await resource_repository.get_quiz_questions(
            sample_quiz["_id"], shuffle=True
        )
        assert len(questions) == 5
        original_ids = {q["questionId"] for q in sample_quiz["quizData"]["questions"]}
        returned_ids = {q["questionId"] for q in questions}
        assert original_ids == returned_ids


class TestExerciseResourceCreation:
    """Tests for exercise resource creation."""

    @pytest.mark.asyncio
    async def test_create_exercise_success(self, resource_repository, mock_collection):
        inserted_id = ObjectId()
        mock_collection.insert_one.return_value = Mock(inserted_id=inserted_id)
        exercise_id = await resource_repository.create_exercise(
            title="FizzBuzz Challenge",
            description="Implement FizzBuzz",
            initial_code="def fizzbuzz(n):\n    pass",
            solution_code="def fizzbuzz(n):\n    return 'FizzBuzz'",
            language="python",
            difficulty="beginner",
            tags=["coding", "challenge"],
        )
        assert exercise_id == inserted_id
        called_doc = mock_collection.insert_one.call_args[0][0]
        assert called_doc["resourceType"] == "exercise"
        assert called_doc["exerciseData"]["language"] == "python"
        assert called_doc["exerciseData"]["initialCode"] is not None

    @pytest.mark.asyncio
    async def test_add_test_case(self, resource_repository, mock_collection):
        exercise_id = ObjectId()
        mock_collection.update_one.return_value = Mock(
            modified_count=1, upserted_id=None
        )
        test_case = {
            "input": {"n": 3},
            "expected_output": "Fizz",
            "description": "Multiple of 3",
        }
        result = await resource_repository.add_test_case(exercise_id, test_case)
        assert result is True
        assert "$push" in mock_collection.update_one.call_args[0][1]
        assert (
            "exerciseData.testCases"
            in mock_collection.update_one.call_args[0][1]["$push"]
        )


class TestInteractiveResourceCreation:
    """Tests for interactive resource creation."""

    @pytest.mark.asyncio
    async def test_create_interactive_success(
        self, resource_repository, mock_collection
    ):
        inserted_id = ObjectId()
        mock_collection.insert_one.return_value = Mock(inserted_id=inserted_id)
        interactive_id = await resource_repository.create_interactive(
            title="Periodic Table Simulator",
            interactive_type="simulation",
            configuration={"elements": 118, "theme": "dark"},
            description="Interactive periodic table",
            tags=["science", "chemistry"],
        )
        assert interactive_id == inserted_id
        called_doc = mock_collection.insert_one.call_args[0][0]
        assert called_doc["resourceType"] == "interactive"
        assert called_doc["interactiveData"]["interactiveType"] == "simulation"
        assert called_doc["interactiveData"]["configuration"]["elements"] == 118


class TestAudioResourceCreation:
    """Tests for audio resource creation."""

    @pytest.mark.asyncio
    async def test_create_audio_success(self, resource_repository, mock_collection):
        inserted_id = ObjectId()
        mock_collection.insert_one.return_value = Mock(inserted_id=inserted_id)
        audio_id = await resource_repository.create_audio(
            title="Python Podcast",
            url="https://example.com/podcast.mp3",
            duration_seconds=1800,
            description="Python tips and tricks",
            tags=["podcast", "python"],
        )
        assert audio_id == inserted_id
        called_doc = mock_collection.insert_one.call_args[0][0]
        assert called_doc["resourceType"] == "audio"
        assert called_doc["content"]["duration"] == 1800
        assert called_doc["content"]["mimeType"] == "audio/mpeg"


class TestDocumentResourceCreation:
    """Tests for document resource creation."""

    @pytest.mark.asyncio
    async def test_create_document_success(self, resource_repository, mock_collection):
        inserted_id = ObjectId()
        mock_collection.insert_one.return_value = Mock(inserted_id=inserted_id)
        doc_id = await resource_repository.create_document(
            title="Course Syllabus",
            url="https://example.com/syllabus.docx",
            document_type="docx",
            page_count=25,
            description="Course overview",
            tags=["syllabus", "course"],
        )
        assert doc_id == inserted_id
        called_doc = mock_collection.insert_one.call_args[0][0]
        assert called_doc["resourceType"] == "document"
        assert called_doc["documentData"]["documentType"] == "docx"
        expected_mime = (
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        )
        assert called_doc["content"]["mimeType"] == expected_mime


class TestResourceLifecycle:
    """Tests for the resource publishing workflow."""

    @pytest.mark.asyncio
    async def test_publish_resource(self, resource_repository, mock_collection):
        mock_collection.update_one.return_value = Mock(
            modified_count=1, upserted_id=None
        )
        result = await resource_repository.publish(ObjectId())
        assert result is True
        assert (
            mock_collection.update_one.call_args[0][1]["$set"]["status"] == "published"
        )

    @pytest.mark.asyncio
    async def test_publish_resource_not_modified(
        self, resource_repository, mock_collection
    ):
        mock_collection.update_one.return_value = Mock(
            modified_count=0, upserted_id=None
        )
        result = await resource_repository.publish(ObjectId())
        assert result is False

    @pytest.mark.asyncio
    async def test_archive_resource(self, resource_repository, mock_collection):
        mock_collection.update_one.return_value = Mock(
            modified_count=1, upserted_id=None
        )
        result = await resource_repository.archive(ObjectId())
        assert result is True
        assert (
            mock_collection.update_one.call_args[0][1]["$set"]["status"] == "archived"
        )

    @pytest.mark.asyncio
    async def test_submit_for_review(self, resource_repository, mock_collection):
        mock_collection.update_one.return_value = Mock(
            modified_count=1, upserted_id=None
        )
        result = await resource_repository.submit_for_review(ObjectId())
        assert result is True
        assert (
            mock_collection.update_one.call_args[0][1]["$set"]["status"]
            == "pending_review"
        )

    @pytest.mark.asyncio
    async def test_reject_resource(self, resource_repository, mock_collection):
        reason = "Poor video quality"
        mock_collection.update_one.return_value = Mock(
            modified_count=1, upserted_id=None
        )
        result = await resource_repository.reject(ObjectId(), reason)
        assert result is True
        called_update = mock_collection.update_one.call_args[0][1]["$set"]
        assert called_update["status"] == "draft"
        assert called_update["review.rejectionReason"] == reason


class TestTagManagement:
    """Tests for tag management operations."""

    @pytest.mark.asyncio
    async def test_add_tag(self, resource_repository, mock_collection):
        mock_collection.update_one.return_value = Mock(
            modified_count=1, upserted_id=None
        )
        result = await resource_repository.add_tag(ObjectId(), "new_tag")
        assert result is True
        assert "$addToSet" in mock_collection.update_one.call_args[0][1]
        assert (
            mock_collection.update_one.call_args[0][1]["$addToSet"]["baseMetadata.tags"]
            == "new_tag"
        )

    @pytest.mark.asyncio
    async def test_remove_tag(self, resource_repository, mock_collection):
        mock_collection.update_one.return_value = Mock(
            modified_count=1, upserted_id=None
        )
        result = await resource_repository.remove_tag(ObjectId(), "old_tag")
        assert result is True
        assert "$pull" in mock_collection.update_one.call_args[0][1]
        assert (
            mock_collection.update_one.call_args[0][1]["$pull"]["baseMetadata.tags"]
            == "old_tag"
        )


class TestResourceStats:
    """Tests for resource statistics methods."""

    @pytest.mark.asyncio
    async def test_get_resource_stats_video(
        self, resource_repository, mock_collection, sample_video
    ):
        mock_collection.find_one.return_value = sample_video
        stats = await resource_repository.get_resource_stats(sample_video["_id"])
        assert stats["resource_id"] == sample_video["_id"]
        assert stats["type"] == "video"
        assert stats["duration"] == 300
        assert stats["status"] == "published"

    @pytest.mark.asyncio
    async def test_get_resource_stats_quiz(
        self, resource_repository, mock_collection, sample_quiz
    ):
        mock_collection.find_one.return_value = sample_quiz
        stats = await resource_repository.get_resource_stats(sample_quiz["_id"])
        assert stats["type"] == "quiz"
        assert stats["question_count"] == 5
        assert stats["passing_score"] == 70

    @pytest.mark.asyncio
    async def test_get_resource_stats_exercise(
        self, resource_repository, mock_collection
    ):
        exercise_doc = build_exercise_doc(status="published")
        mock_collection.find_one.return_value = exercise_doc
        stats = await resource_repository.get_resource_stats(exercise_doc["_id"])
        assert stats["type"] == "exercise"
        assert stats["language"] == "python"
        assert stats["test_case_count"] == 1

    @pytest.mark.asyncio
    async def test_get_resource_stats_audio(self, resource_repository, mock_collection):
        audio_doc = build_audio_doc(status="published")
        mock_collection.find_one.return_value = audio_doc
        stats = await resource_repository.get_resource_stats(audio_doc["_id"])
        assert stats["type"] == "audio"
        assert stats["resource_id"] == audio_doc["_id"]
        assert "tags" in stats
        assert "version" in stats

    @pytest.mark.asyncio
    async def test_get_resource_stats_not_found(
        self, resource_repository, mock_collection
    ):
        mock_collection.find_one.return_value = None
        with pytest.raises(NotFoundError):
            await resource_repository.get_resource_stats(ObjectId())

    @pytest.mark.asyncio
    async def test_get_type_breakdown(self, resource_repository, mock_collection):
        expected_results = [
            {"_id": "video", "count": 10},
            {"_id": "pdf", "count": 5},
            {"_id": "quiz", "count": 8},
        ]
        mock_collection.aggregate.return_value.to_list.return_value = expected_results
        breakdown = await resource_repository.get_type_breakdown()
        assert breakdown == {"video": 10, "pdf": 5, "quiz": 8}

    @pytest.mark.asyncio
    async def test_get_type_breakdown_empty(self, resource_repository, mock_collection):
        mock_collection.aggregate.return_value.to_list.return_value = []
        assert await resource_repository.get_type_breakdown() == {}

    @pytest.mark.asyncio
    async def test_get_popular_tags(self, resource_repository, mock_collection):
        expected_results = [
            {"_id": "python", "count": 25},
            {"_id": "beginner", "count": 18},
        ]
        mock_collection.aggregate.return_value.to_list.return_value = expected_results
        tags = await resource_repository.get_popular_tags(limit=2)
        assert len(tags) == 2
        assert tags[0]["_id"] == "python"
        assert tags[0]["count"] == 25

    @pytest.mark.asyncio
    async def test_get_popular_tags_empty(self, resource_repository, mock_collection):
        mock_collection.aggregate.return_value.to_list.return_value = []
        assert await resource_repository.get_popular_tags(limit=10) == []


class TestDuplicateDetection:
    """Tests for duplicate resource detection."""

    @pytest.mark.asyncio
    async def test_find_duplicates(
        self, resource_repository, mock_collection, sample_video
    ):
        title = "Introduction to Python"
        mock_collection.find.return_value.to_list.return_value = [sample_video]
        duplicates = await resource_repository.find_duplicates(title)
        assert len(duplicates) == 1
        assert "$regex" in mock_collection.find.call_args[0][0]["baseMetadata.title"]

    @pytest.mark.asyncio
    async def test_find_duplicates_with_type_filter(
        self, resource_repository, mock_collection, sample_video
    ):
        mock_collection.find.return_value.to_list.return_value = [sample_video]
        await resource_repository.find_duplicates("Title", resource_type="video")
        assert mock_collection.find.call_args[0][0]["resourceType"] == "video"

    @pytest.mark.asyncio
    async def test_find_duplicates_no_results(
        self, resource_repository, mock_collection
    ):
        mock_collection.find.return_value.to_list.return_value = []
        assert await resource_repository.find_duplicates("Unique Title") == []


class TestBulkOperations:
    """Tests for bulk operations."""

    @pytest.mark.asyncio
    async def test_bulk_update_tags(self, resource_repository, mock_collection):
        resource_ids = [ObjectId(), ObjectId(), ObjectId()]
        mock_collection.update_many.return_value = Mock(modified_count=3)
        result = await resource_repository.bulk_update_tags(
            resource_ids, tags_to_add=["new"], tags_to_remove=["old"]
        )
        assert result == 3
        assert mock_collection.update_many.call_args[0][0]["_id"]["$in"] == resource_ids

    @pytest.mark.asyncio
    async def test_bulk_update_tags_add_only(
        self, resource_repository, mock_collection
    ):
        mock_collection.update_many.return_value = Mock(modified_count=2)
        result = await resource_repository.bulk_update_tags(
            [ObjectId(), ObjectId()], tags_to_add=["featured"]
        )
        assert result == 2

    @pytest.mark.asyncio
    async def test_bulk_update_tags_remove_only(
        self, resource_repository, mock_collection
    ):
        mock_collection.update_many.return_value = Mock(modified_count=2)
        result = await resource_repository.bulk_update_tags(
            [ObjectId()], tags_to_remove=["deprecated"]
        )
        assert result == 2
        called_update = mock_collection.update_many.call_args[0][1]
        assert "$pullAll" in called_update or "$pull" in called_update

    @pytest.mark.asyncio
    async def test_bulk_update_tags_no_ops(self, resource_repository, mock_collection):
        result = await resource_repository.bulk_update_tags(
            [ObjectId()], tags_to_add=None, tags_to_remove=None
        )
        assert result == 0
        mock_collection.update_many.assert_not_called()

    @pytest.mark.asyncio
    async def test_bulk_publish(self, resource_repository, mock_collection):
        resource_ids = [ObjectId(), ObjectId()]
        mock_collection.update_many.return_value = Mock(modified_count=2)
        result = await resource_repository.bulk_publish(resource_ids)
        assert result == 2
        called_filter = mock_collection.update_many.call_args[0][0]
        assert called_filter["_id"]["$in"] == resource_ids
        assert called_filter["status"]["$in"] == ["draft", "pending_review"]


class TestEdgeCases:
    """Tests for edge cases and error conditions."""

    @pytest.mark.asyncio
    async def test_create_quiz_without_questions(
        self, resource_repository, mock_collection
    ):
        inserted_id = ObjectId()
        mock_collection.insert_one.return_value = Mock(inserted_id=inserted_id)
        await resource_repository.create_quiz(title="Empty Quiz")
        called_doc = mock_collection.insert_one.call_args[0][0]
        assert called_doc["quizData"]["questions"] == []

    @pytest.mark.asyncio
    async def test_add_question_to_nonexistent_quiz(
        self, resource_repository, mock_collection
    ):
        quiz_id = ObjectId()
        mock_collection.update_one.return_value = Mock(
            modified_count=0, upserted_id=None
        )
        result = await resource_repository.add_question(
            quiz_id, {"text": "Question", "type": "essay"}
        )
        assert result == 0
        assert mock_collection.update_one.call_args[0][0]["_id"] == quiz_id

    @pytest.mark.asyncio
    async def test_get_quiz_questions_nonexistent(
        self, resource_repository, mock_collection
    ):
        mock_collection.find_one.return_value = None
        with pytest.raises(NotFoundError):
            await resource_repository.get_quiz_questions(ObjectId())

    @pytest.mark.asyncio
    async def test_publish_already_archived_not_modified(
        self, resource_repository, mock_collection
    ):
        mock_collection.update_one.return_value = Mock(
            modified_count=0, upserted_id=None
        )
        assert await resource_repository.publish(ObjectId()) is False


class TestFindById:
    """Tests for the core find_by_id method."""

    @pytest.mark.asyncio
    async def test_find_by_id_success(
        self, resource_repository, mock_collection, sample_video
    ):
        mock_collection.find_one.return_value = sample_video
        result = await resource_repository.find_by_id(sample_video["_id"])
        assert result == sample_video
        assert mock_collection.find_one.call_args[0][0]["_id"] == sample_video["_id"]

    @pytest.mark.asyncio
    async def test_find_by_id_not_found(self, resource_repository, mock_collection):
        mock_collection.find_one.return_value = None
        assert await resource_repository.find_by_id(ObjectId()) is None

    @pytest.mark.asyncio
    async def test_find_by_id_string_id_coerced(
        self, resource_repository, mock_collection, sample_video
    ):
        mock_collection.find_one.return_value = sample_video
        result = await resource_repository.find_by_id(str(sample_video["_id"]))
        assert result == sample_video
        assert isinstance(mock_collection.find_one.call_args[0][0]["_id"], ObjectId)


class TestFindManyPagination:
    """Tests for skip and limit parameters passed through find_many."""

    @pytest.mark.asyncio
    async def test_find_by_type_with_limit(
        self, resource_repository, mock_collection, sample_video
    ):
        mock_collection.find.return_value.to_list.return_value = [sample_video]
        await resource_repository.find_by_type("video", limit=10)
        mock_collection.find.return_value.limit.assert_called_once_with(10)

    @pytest.mark.asyncio
    async def test_find_by_type_with_skip(
        self, resource_repository, mock_collection, sample_video
    ):
        mock_collection.find.return_value.to_list.return_value = [sample_video]
        await resource_repository.find_by_type("video", skip=20)
        mock_collection.find.return_value.skip.assert_called_once_with(20)

    @pytest.mark.asyncio
    async def test_find_published_with_limit(
        self, resource_repository, mock_collection, sample_video
    ):
        mock_collection.find.return_value.to_list.return_value = [sample_video]
        await resource_repository.find_published(limit=5)
        mock_collection.find.return_value.limit.assert_called_once_with(5)


class TestUpdateVideoMetadataEmptyUpdate:
    """Tests for update_video_metadata edge cases."""

    @pytest.mark.asyncio
    async def test_update_video_metadata_no_fields(
        self, resource_repository, mock_collection
    ):
        mock_collection.update_one.return_value = Mock(
            modified_count=0, upserted_id=None
        )
        result = await resource_repository.update_video_metadata(ObjectId())
        assert result is False

    @pytest.mark.asyncio
    async def test_update_video_metadata_partial_fields(
        self, resource_repository, mock_collection
    ):
        mock_collection.update_one.return_value = Mock(
            modified_count=1, upserted_id=None
        )
        await resource_repository.update_video_metadata(
            ObjectId(), description="New description"
        )
        called_update = mock_collection.update_one.call_args[0][1]
        assert "baseMetadata.description" in called_update["$set"]
        assert "baseMetadata.title" not in called_update["$set"]


class TestCreateResourceDefaults:
    """Every create_* method must initialise status='draft', version='1.0.0', and an audit.createdAt timestamp."""

    def _assert_common_defaults(self, doc: dict) -> None:
        assert doc["status"] == "draft"
        assert doc["version"] == "1.0.0"
        assert "audit" in doc
        assert "createdAt" in doc["audit"]
        assert isinstance(doc["audit"]["createdAt"], datetime)

    @pytest.mark.asyncio
    async def test_create_pdf_has_defaults(self, resource_repository, mock_collection):
        mock_collection.insert_one.return_value = Mock(inserted_id=ObjectId())
        await resource_repository.create_pdf(
            title="T", url="https://x.com/f.pdf", page_count=1
        )
        self._assert_common_defaults(mock_collection.insert_one.call_args[0][0])

    @pytest.mark.asyncio
    async def test_create_quiz_has_defaults(self, resource_repository, mock_collection):
        mock_collection.insert_one.return_value = Mock(inserted_id=ObjectId())
        await resource_repository.create_quiz(title="Q")
        self._assert_common_defaults(mock_collection.insert_one.call_args[0][0])

    @pytest.mark.asyncio
    async def test_create_exercise_has_defaults(
        self, resource_repository, mock_collection
    ):
        mock_collection.insert_one.return_value = Mock(inserted_id=ObjectId())
        await resource_repository.create_exercise(
            title="E", description="D", language="python"
        )
        self._assert_common_defaults(mock_collection.insert_one.call_args[0][0])

    @pytest.mark.asyncio
    async def test_create_interactive_has_defaults(
        self, resource_repository, mock_collection
    ):
        mock_collection.insert_one.return_value = Mock(inserted_id=ObjectId())
        await resource_repository.create_interactive(
            title="I", interactive_type="simulation", configuration={}
        )
        self._assert_common_defaults(mock_collection.insert_one.call_args[0][0])

    @pytest.mark.asyncio
    async def test_create_audio_has_defaults(
        self, resource_repository, mock_collection
    ):
        mock_collection.insert_one.return_value = Mock(inserted_id=ObjectId())
        await resource_repository.create_audio(
            title="A", url="https://x.com/a.mp3", duration_seconds=60
        )
        self._assert_common_defaults(mock_collection.insert_one.call_args[0][0])

    @pytest.mark.asyncio
    async def test_create_document_has_defaults(
        self, resource_repository, mock_collection
    ):
        mock_collection.insert_one.return_value = Mock(inserted_id=ObjectId())
        await resource_repository.create_document(
            title="D", url="https://x.com/d.docx", document_type="docx"
        )
        self._assert_common_defaults(mock_collection.insert_one.call_args[0][0])


class TestLifecycleGuards:
    """Tests that lifecycle methods only match documents in the correct status."""

    @pytest.mark.asyncio
    async def test_archive_only_targets_published_resources(
        self, resource_repository, mock_collection
    ):
        mock_collection.update_one.return_value = Mock(
            modified_count=0, upserted_id=None
        )
        await resource_repository.archive(ObjectId())
        assert mock_collection.update_one.call_args[0][0]["status"] == "published"

    @pytest.mark.asyncio
    async def test_archive_already_archived_returns_false(
        self, resource_repository, mock_collection
    ):
        mock_collection.update_one.return_value = Mock(
            modified_count=0, upserted_id=None
        )
        assert await resource_repository.archive(ObjectId()) is False

    @pytest.mark.asyncio
    async def test_submit_for_review_only_targets_draft_resources(
        self, resource_repository, mock_collection
    ):
        mock_collection.update_one.return_value = Mock(
            modified_count=0, upserted_id=None
        )
        await resource_repository.submit_for_review(ObjectId())
        assert mock_collection.update_one.call_args[0][0]["status"] == "draft"

    @pytest.mark.asyncio
    async def test_submit_for_review_already_pending_returns_false(
        self, resource_repository, mock_collection
    ):
        mock_collection.update_one.return_value = Mock(
            modified_count=0, upserted_id=None
        )
        assert await resource_repository.submit_for_review(ObjectId()) is False

    @pytest.mark.asyncio
    async def test_publish_only_targets_draft_or_pending_review(
        self, resource_repository, mock_collection
    ):
        mock_collection.update_one.return_value = Mock(
            modified_count=1, upserted_id=None
        )
        await resource_repository.publish(ObjectId())
        called_filter = mock_collection.update_one.call_args[0][0]
        assert set(called_filter["status"]["$in"]) == {"draft", "pending_review"}

    @pytest.mark.asyncio
    async def test_reject_only_targets_pending_review(
        self, resource_repository, mock_collection
    ):
        mock_collection.update_one.return_value = Mock(
            modified_count=0, upserted_id=None
        )
        await resource_repository.reject(ObjectId(), "Not suitable")
        assert mock_collection.update_one.call_args[0][0]["status"] == "pending_review"

    @pytest.mark.asyncio
    async def test_reject_draft_resource_returns_false(
        self, resource_repository, mock_collection
    ):
        mock_collection.update_one.return_value = Mock(
            modified_count=0, upserted_id=None
        )
        assert await resource_repository.reject(ObjectId(), "Not suitable") is False
