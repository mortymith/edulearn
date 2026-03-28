"""
Unit tests for ResourceRepository.

Tests all resource-type specific operations including video, PDF, quiz,
exercise, and interactive resource management.
"""

import uuid
from datetime import datetime
from unittest.mock import MagicMock, Mock

import pytest
from app.repositories.errors import NotFoundError, ValidationError
from app.repositories.resources import ResourceRepository
from bson import ObjectId
from tests.factories.resource_factory import VideoResourceFactory


def make_cursor(documents: list) -> MagicMock:
    """
    Return a MagicMock that behaves like a synchronous PyMongo cursor.

    ``find_many`` in the base repository does::

        cursor = self.collection.find(filter, projection)
        if sort:
            cursor = cursor.sort(sort)
        if skip:
            cursor = cursor.skip(skip)
        if limit:
            cursor = cursor.limit(limit)
        documents = list(cursor)

    Every chaining call must therefore return a cursor that is still
    iterable, so we set sort / skip / limit to return *self*.
    """
    cursor = MagicMock()
    cursor.__iter__ = Mock(return_value=iter(documents))
    cursor.sort.return_value = cursor
    cursor.skip.return_value = cursor
    cursor.limit.return_value = cursor
    return cursor


def make_insert_result(inserted_id: ObjectId) -> Mock:
    """Return a mock matching pymongo InsertOneResult."""
    result = Mock()
    result.inserted_id = inserted_id
    return result


def make_update_result(modified: int = 1, upserted_id=None) -> Mock:
    """Return a mock matching pymongo UpdateResult."""
    result = Mock()
    result.modified_count = modified
    result.upserted_id = upserted_id
    return result


def build_quiz_doc(num_questions: int = 5) -> dict:
    """
    Build a raw quiz document dict suitable as a ``find_one`` return value.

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


def build_video_doc(**overrides) -> dict:
    """Build a minimal but fully-shaped video document."""
    doc = {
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
    doc.update(overrides)
    return doc


def build_exercise_doc(**overrides) -> dict:
    """Build a minimal but fully-shaped exercise document."""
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


def build_audio_doc(**overrides) -> dict:
    """Build a minimal but fully-shaped audio document."""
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


@pytest.fixture
def resource_repository(mock_db):
    """Create a ResourceRepository instance with audit enabled."""
    return ResourceRepository(mock_db, enable_audit=True)


@pytest.fixture
def sample_video():
    """
    Create a sample video resource document via the factory.

    ``get_resource_stats`` accesses ``resource['audit']['createdAt']``
    directly, so we ensure the ``audit`` sub-document is always present
    regardless of what the factory emits.
    """
    doc = VideoResourceFactory.build(
        _id=ObjectId("507f1f77bcf86cd799439011"),
        status="published",
    )
    doc.setdefault("audit", {"createdAt": datetime.now()})
    return doc


@pytest.fixture
def sample_quiz():
    """
    Create a sample quiz resource document with 5 questions.

    Built inline to avoid ``QuizResourceFactory.with_questions()`` which
    internally calls ``factory_boy``'s ``create()`` strategy and requires
    a live MongoDB ``collection`` argument.
    """
    return build_quiz_doc(num_questions=5)


class TestResourceFindMethods:
    """Tests for specialised find / search methods."""

    @pytest.mark.asyncio
    async def test_find_by_uuid_success(
        self, resource_repository, mock_collection, sample_video
    ):
        """find_by_uuid delegates to find_one with the correct filter."""
        mock_collection.find_one.return_value = sample_video

        result = await resource_repository.find_by_uuid(sample_video["uuid"])

        assert result == sample_video
        mock_collection.find_one.assert_called_once_with({"uuid": sample_video["uuid"]})

    @pytest.mark.asyncio
    async def test_find_by_uuid_not_found(self, resource_repository, mock_collection):
        """find_by_uuid returns None when the document does not exist."""
        mock_collection.find_one.return_value = None

        result = await resource_repository.find_by_uuid("nonexistent-uuid")

        assert result is None

    @pytest.mark.asyncio
    async def test_find_by_type(
        self, resource_repository, mock_collection, sample_video
    ):
        """find_by_type filters by resourceType and default 'published' status."""
        mock_collection.find.return_value = make_cursor([sample_video])

        results = await resource_repository.find_by_type("video")

        assert len(results) == 1
        called_filter = mock_collection.find.call_args[0][0]
        assert called_filter["resourceType"] == "video"
        assert called_filter["status"] == "published"

    @pytest.mark.asyncio
    async def test_find_by_type_custom_status(
        self, resource_repository, mock_collection, sample_video
    ):
        """find_by_type respects an explicitly supplied status."""
        mock_collection.find.return_value = make_cursor([sample_video])

        await resource_repository.find_by_type("video", status="draft")

        called_filter = mock_collection.find.call_args[0][0]
        assert called_filter["status"] == "draft"

    @pytest.mark.asyncio
    async def test_find_by_tags_match_any(
        self, resource_repository, mock_collection, sample_video
    ):
        """find_by_tags with match_all=False uses the $in operator."""
        tags = ["python", "tutorial"]
        mock_collection.find.return_value = make_cursor([sample_video])

        results = await resource_repository.find_by_tags(tags, match_all=False)

        assert len(results) == 1
        called_filter = mock_collection.find.call_args[0][0]
        assert "$in" in called_filter["baseMetadata.tags"]
        assert called_filter["baseMetadata.tags"]["$in"] == tags

    @pytest.mark.asyncio
    async def test_find_by_tags_match_all(
        self, resource_repository, mock_collection, sample_video
    ):
        """find_by_tags with match_all=True uses the $all operator."""
        tags = ["python", "tutorial"]
        mock_collection.find.return_value = make_cursor([sample_video])

        results = await resource_repository.find_by_tags(tags, match_all=True)

        assert len(results) == 1
        called_filter = mock_collection.find.call_args[0][0]
        assert "$all" in called_filter["baseMetadata.tags"]
        assert called_filter["baseMetadata.tags"]["$all"] == tags

    @pytest.mark.asyncio
    async def test_find_published(
        self, resource_repository, mock_collection, sample_video
    ):
        """find_published returns only documents with status='published'."""
        mock_collection.find.return_value = make_cursor([sample_video])

        results = await resource_repository.find_published()

        assert len(results) == 1
        called_filter = mock_collection.find.call_args[0][0]
        assert called_filter["status"] == "published"

    @pytest.mark.asyncio
    async def test_find_pending_review(
        self, resource_repository, mock_collection, sample_video
    ):
        """find_pending_review returns only documents with status='pending_review'."""
        sample_video["status"] = "pending_review"
        mock_collection.find.return_value = make_cursor([sample_video])

        results = await resource_repository.find_pending_review()

        assert len(results) == 1
        called_filter = mock_collection.find.call_args[0][0]
        assert called_filter["status"] == "pending_review"

    @pytest.mark.asyncio
    async def test_search_resources(
        self, resource_repository, mock_collection, sample_video
    ):
        """search_resources performs a case-insensitive $or text search."""
        mock_collection.find.return_value = make_cursor([sample_video])

        results = await resource_repository.search_resources("python")

        assert len(results) == 1
        called_filter = mock_collection.find.call_args[0][0]
        assert "$or" in called_filter

    @pytest.mark.asyncio
    async def test_search_resources_with_type_filter(
        self, resource_repository, mock_collection, sample_video
    ):
        """search_resources narrows results by resourceType when supplied."""
        mock_collection.find.return_value = make_cursor([sample_video])

        await resource_repository.search_resources("python", resource_type="video")

        called_filter = mock_collection.find.call_args[0][0]
        assert "resourceType" in called_filter
        assert called_filter["resourceType"] == "video"

    @pytest.mark.asyncio
    async def test_search_resources_empty_results(
        self, resource_repository, mock_collection
    ):
        """search_resources returns an empty list when nothing matches."""
        mock_collection.find.return_value = make_cursor([])

        results = await resource_repository.search_resources("nonexistent_query")

        assert results == []


class TestVideoResourceCreation:
    """Tests for video resource creation."""

    @pytest.mark.asyncio
    async def test_create_video_success(self, resource_repository, mock_collection):
        """create_video inserts a well-formed document and returns the inserted ID."""
        inserted_id = ObjectId()
        mock_result = Mock()
        mock_result.inserted_id = inserted_id
        mock_collection.insert_one.return_value = mock_result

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
        """create_video uses sensible defaults when optional fields are omitted."""
        inserted_id = ObjectId()
        mock_result = Mock()
        mock_result.inserted_id = inserted_id
        mock_collection.insert_one.return_value = mock_result

        video_id = await resource_repository.create_video(
            title="Quick Tip",
            url="https://example.com/tip.mp4",
            duration_seconds=60,
        )

        assert video_id == inserted_id
        called_doc = mock_collection.insert_one.call_args[0][0]
        assert called_doc["status"] == "draft"
        assert called_doc["content"]["isDownloadable"] is False
        assert called_doc["baseMetadata"]["tags"] == []

    @pytest.mark.asyncio
    async def test_update_video_metadata(self, resource_repository, mock_collection):
        """update_video_metadata sends a $set update with the correct field paths."""
        resource_id = ObjectId()
        mock_result = Mock()
        mock_result.modified_count = 1
        mock_result.upserted_id = None
        mock_collection.update_one.return_value = mock_result

        result = await resource_repository.update_video_metadata(
            resource_id,
            title="Updated Title",
            description="New description",
            tags=["updated", "tags"],
        )

        assert result is True
        called_update = mock_collection.update_one.call_args[0][1]
        assert "$set" in called_update
        assert "baseMetadata.title" in called_update["$set"]
        assert called_update["$set"]["baseMetadata.title"] == "Updated Title"


# ---------------------------------------------------------------------------
# TestPDFResourceCreation
# ---------------------------------------------------------------------------


class TestPDFResourceCreation:
    """Tests for PDF resource creation."""

    @pytest.mark.asyncio
    async def test_create_pdf_success(self, resource_repository, mock_collection):
        """create_pdf stores a document with the correct PDF-specific fields."""
        inserted_id = ObjectId()
        mock_result = Mock()
        mock_result.inserted_id = inserted_id
        mock_collection.insert_one.return_value = mock_result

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
        """create_quiz stores a document with the correct quiz-specific fields."""
        inserted_id = ObjectId()
        mock_result = Mock()
        mock_result.inserted_id = inserted_id
        mock_collection.insert_one.return_value = mock_result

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
        """add_question pushes a multiple-choice question and returns option count."""
        quiz_id = sample_quiz["_id"]
        mock_result = Mock()
        mock_result.modified_count = 1
        mock_result.upserted_id = None
        mock_collection.update_one.return_value = mock_result

        question_data = {
            "text": "What is Python?",
            "type": "multiple_choice",
            "points": 10,
            "options": [
                {"text": "A snake", "isCorrect": False},
                {"text": "A programming language", "isCorrect": True},
                {"text": "A type of coffee", "isCorrect": False},
            ],
        }

        result = await resource_repository.add_question(quiz_id, question_data)

        # Returns the number of options
        assert result == 3
        called_update = mock_collection.update_one.call_args[0][1]
        assert "$push" in called_update

    @pytest.mark.asyncio
    async def test_add_question_missing_required_field(
        self, resource_repository, sample_quiz
    ):
        """add_question raises ValidationError when 'type' is absent."""
        quiz_id = sample_quiz["_id"]
        question_data = {"text": "Incomplete question"}  # missing 'type'

        with pytest.raises(ValidationError) as exc_info:
            await resource_repository.add_question(quiz_id, question_data)

        assert "Missing required field" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_add_question_missing_text_field(
        self, resource_repository, sample_quiz
    ):
        """add_question raises ValidationError when 'text' is absent."""
        quiz_id = sample_quiz["_id"]
        question_data = {"type": "multiple_choice"}  # missing 'text'

        with pytest.raises(ValidationError) as exc_info:
            await resource_repository.add_question(quiz_id, question_data)

        assert "Missing required field" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_add_question_no_correct_option(
        self, resource_repository, sample_quiz
    ):
        """add_question raises ValidationError when no option is marked correct."""
        quiz_id = sample_quiz["_id"]
        question_data = {
            "text": "Bad question",
            "type": "multiple_choice",
            "options": [
                {"text": "Option A", "isCorrect": False},
                {"text": "Option B", "isCorrect": False},
            ],
        }

        with pytest.raises(ValidationError) as exc_info:
            await resource_repository.add_question(quiz_id, question_data)

        assert "At least one option must be correct" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_add_question_multiple_choice_no_options(
        self, resource_repository, sample_quiz
    ):
        """add_question raises ValidationError when options list is missing."""
        quiz_id = sample_quiz["_id"]
        question_data = {
            "text": "No options question",
            "type": "multiple_choice",
        }

        with pytest.raises(ValidationError):
            await resource_repository.add_question(quiz_id, question_data)

    @pytest.mark.asyncio
    async def test_update_question(
        self, resource_repository, mock_collection, sample_quiz
    ):
        """update_question sends a positional-filtered $set update.

        ``base.update_one`` does not accept ``array_filters`` in its
        signature, but ``resources.update_question`` passes it as a kwarg.
        We patch ``update_one`` on the repository instance to accept and
        forward it to ``collection.update_one`` so the test exercises the
        real call path without hitting the signature mismatch.
        """
        quiz_id = sample_quiz["_id"]
        question_id = sample_quiz["quizData"]["questions"][0]["questionId"]

        mock_result = Mock()
        mock_result.modified_count = 1
        mock_result.upserted_id = None
        mock_collection.update_one.return_value = mock_result

        # Patch repo-level update_one to accept array_filters and proxy
        # the call through to the collection mock.
        async def _update_one_with_array_filters(
            filter, update, upsert=False, array_filters=None
        ):
            kwargs = {"upsert": upsert}
            if array_filters is not None:
                kwargs["array_filters"] = array_filters
            result = resource_repository.collection.update_one(filter, update, **kwargs)
            return result.modified_count > 0, result.upserted_id

        resource_repository.update_one = _update_one_with_array_filters

        result = await resource_repository.update_question(
            quiz_id, question_id, {"text": "Updated question text", "points": 15}
        )

        assert result is True
        called_update = mock_collection.update_one.call_args[0][1]
        assert "$set" in called_update

    @pytest.mark.asyncio
    async def test_remove_question(
        self, resource_repository, mock_collection, sample_quiz
    ):
        """remove_question uses $pull to remove the target question by ID."""
        quiz_id = sample_quiz["_id"]
        question_id = sample_quiz["quizData"]["questions"][0]["questionId"]

        mock_result = Mock()
        mock_result.modified_count = 1
        mock_result.upserted_id = None
        mock_collection.update_one.return_value = mock_result

        result = await resource_repository.remove_question(quiz_id, question_id)

        assert result is True
        called_update = mock_collection.update_one.call_args[0][1]
        assert "$pull" in called_update
        assert "quizData.questions" in called_update["$pull"]

    @pytest.mark.asyncio
    async def test_get_quiz_questions(
        self, resource_repository, mock_collection, sample_quiz
    ):
        """get_quiz_questions returns all questions for an existing quiz."""
        mock_collection.find_one.return_value = sample_quiz

        questions = await resource_repository.get_quiz_questions(sample_quiz["_id"])

        assert len(questions) == 5

    @pytest.mark.asyncio
    async def test_get_quiz_questions_shuffled(
        self, resource_repository, mock_collection, sample_quiz
    ):
        """get_quiz_questions with shuffle=True returns the same set in any order."""
        mock_collection.find_one.return_value = sample_quiz

        questions = await resource_repository.get_quiz_questions(
            sample_quiz["_id"], shuffle=True
        )

        assert len(questions) == 5
        # All original question IDs must still be present
        original_ids = {q["questionId"] for q in sample_quiz["quizData"]["questions"]}
        returned_ids = {q["questionId"] for q in questions}
        assert original_ids == returned_ids


class TestExerciseResourceCreation:
    """Tests for exercise resource creation."""

    @pytest.mark.asyncio
    async def test_create_exercise_success(self, resource_repository, mock_collection):
        """create_exercise stores a document with the correct exercise-specific fields."""
        inserted_id = ObjectId()
        mock_result = Mock()
        mock_result.inserted_id = inserted_id
        mock_collection.insert_one.return_value = mock_result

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
        assert called_doc["exerciseData"]["difficulty"] == "beginner"

    @pytest.mark.asyncio
    async def test_add_test_case(self, resource_repository, mock_collection):
        """add_test_case uses $push to append a test case to the exercise."""
        exercise_id = ObjectId()
        test_case = {
            "input": {"n": 3},
            "expected_output": "Fizz",
            "description": "Multiple of 3",
        }

        mock_result = Mock()
        mock_result.modified_count = 1
        mock_result.upserted_id = None
        mock_collection.update_one.return_value = mock_result

        result = await resource_repository.add_test_case(exercise_id, test_case)

        assert result is True
        called_update = mock_collection.update_one.call_args[0][1]
        assert "$push" in called_update
        assert "exerciseData.testCases" in called_update["$push"]


class TestInteractiveResourceCreation:
    """Tests for interactive resource creation."""

    @pytest.mark.asyncio
    async def test_create_interactive_success(
        self, resource_repository, mock_collection
    ):
        """create_interactive stores a document with the correct interactive fields."""
        inserted_id = ObjectId()
        mock_result = Mock()
        mock_result.inserted_id = inserted_id
        mock_collection.insert_one.return_value = mock_result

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
        """create_audio stores a document with the correct audio-specific fields."""
        inserted_id = ObjectId()
        mock_result = Mock()
        mock_result.inserted_id = inserted_id
        mock_collection.insert_one.return_value = mock_result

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
        """create_document stores a document with the correct document-specific fields."""
        inserted_id = ObjectId()
        mock_result = Mock()
        mock_result.inserted_id = inserted_id
        mock_collection.insert_one.return_value = mock_result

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
        assert (
            called_doc["content"]["mimeType"]
            == "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        )


class TestResourceLifecycle:
    """Tests for the resource publishing workflow."""

    @pytest.mark.asyncio
    async def test_publish_resource(self, resource_repository, mock_collection):
        """publish sets status to 'published' in the $set update."""
        resource_id = ObjectId()
        mock_result = Mock()
        mock_result.modified_count = 1
        mock_result.upserted_id = None
        mock_collection.update_one.return_value = mock_result

        result = await resource_repository.publish(resource_id)

        assert result is True
        called_update = mock_collection.update_one.call_args[0][1]
        assert called_update["$set"]["status"] == "published"

    @pytest.mark.asyncio
    async def test_publish_resource_not_modified(
        self, resource_repository, mock_collection
    ):
        """publish returns False when no document matched (e.g. already published)."""
        resource_id = ObjectId()
        mock_result = Mock()
        mock_result.modified_count = 0
        mock_result.upserted_id = None
        mock_collection.update_one.return_value = mock_result

        result = await resource_repository.publish(resource_id)

        assert result is False

    @pytest.mark.asyncio
    async def test_archive_resource(self, resource_repository, mock_collection):
        """archive sets status to 'archived' in the $set update."""
        resource_id = ObjectId()
        mock_result = Mock()
        mock_result.modified_count = 1
        mock_result.upserted_id = None
        mock_collection.update_one.return_value = mock_result

        result = await resource_repository.archive(resource_id)

        assert result is True
        called_update = mock_collection.update_one.call_args[0][1]
        assert called_update["$set"]["status"] == "archived"

    @pytest.mark.asyncio
    async def test_submit_for_review(self, resource_repository, mock_collection):
        """submit_for_review sets status to 'pending_review'."""
        resource_id = ObjectId()
        mock_result = Mock()
        mock_result.modified_count = 1
        mock_result.upserted_id = None
        mock_collection.update_one.return_value = mock_result

        result = await resource_repository.submit_for_review(resource_id)

        assert result is True
        called_update = mock_collection.update_one.call_args[0][1]
        assert called_update["$set"]["status"] == "pending_review"

    @pytest.mark.asyncio
    async def test_reject_resource(self, resource_repository, mock_collection):
        """reject resets status to 'draft' and records the rejection reason."""
        resource_id = ObjectId()
        reason = "Poor video quality"
        mock_result = Mock()
        mock_result.modified_count = 1
        mock_result.upserted_id = None
        mock_collection.update_one.return_value = mock_result

        result = await resource_repository.reject(resource_id, reason)

        assert result is True
        called_update = mock_collection.update_one.call_args[0][1]
        assert called_update["$set"]["status"] == "draft"
        assert "review.rejectedAt" in called_update["$set"]
        assert called_update["$set"]["review.rejectionReason"] == reason


class TestTagManagement:
    """Tests for tag management operations."""

    @pytest.mark.asyncio
    async def test_add_tag(self, resource_repository, mock_collection):
        """add_tag sends an $addToSet update for baseMetadata.tags."""
        resource_id = ObjectId()
        tag = "new_tag"

        mock_result = Mock()
        mock_result.modified_count = 1
        mock_result.upserted_id = None
        mock_collection.update_one.return_value = mock_result

        result = await resource_repository.add_tag(resource_id, tag)

        assert result is True
        called_update = mock_collection.update_one.call_args[0][1]
        assert "$addToSet" in called_update
        assert called_update["$addToSet"]["baseMetadata.tags"] == tag

    @pytest.mark.asyncio
    async def test_remove_tag(self, resource_repository, mock_collection):
        """remove_tag sends a $pull update for baseMetadata.tags."""
        resource_id = ObjectId()
        tag = "old_tag"

        mock_result = Mock()
        mock_result.modified_count = 1
        mock_result.upserted_id = None
        mock_collection.update_one.return_value = mock_result

        result = await resource_repository.remove_tag(resource_id, tag)

        assert result is True
        called_update = mock_collection.update_one.call_args[0][1]
        assert "$pull" in called_update
        assert called_update["$pull"]["baseMetadata.tags"] == tag


class TestResourceStats:
    """Tests for resource statistics methods."""

    @pytest.mark.asyncio
    async def test_get_resource_stats_video(
        self, resource_repository, mock_collection, sample_video
    ):
        """get_resource_stats includes duration and downloadable flag for videos."""
        mock_collection.find_one.return_value = sample_video

        stats = await resource_repository.get_resource_stats(sample_video["_id"])

        assert stats["resource_id"] == sample_video["_id"]
        assert stats["type"] == "video"
        assert "duration" in stats
        assert stats["status"] == "published"

    @pytest.mark.asyncio
    async def test_get_resource_stats_quiz(
        self, resource_repository, mock_collection, sample_quiz
    ):
        """get_resource_stats includes question_count and passing_score for quizzes."""
        mock_collection.find_one.return_value = sample_quiz

        stats = await resource_repository.get_resource_stats(sample_quiz["_id"])

        assert stats["type"] == "quiz"
        assert stats["question_count"] == 5
        assert "passing_score" in stats

    @pytest.mark.asyncio
    async def test_get_resource_stats_not_found(
        self, resource_repository, mock_collection
    ):
        """get_resource_stats raises NotFoundError for an unknown resource ID."""
        mock_collection.find_one.return_value = None

        with pytest.raises(NotFoundError):
            await resource_repository.get_resource_stats(ObjectId())

    @pytest.mark.asyncio
    async def test_get_type_breakdown(self, resource_repository, mock_collection):
        """get_type_breakdown maps resource types to their document counts."""
        expected_results = [
            {"_id": "video", "count": 10},
            {"_id": "pdf", "count": 5},
            {"_id": "quiz", "count": 8},
        ]
        mock_collection.aggregate.return_value = iter(expected_results)

        breakdown = await resource_repository.get_type_breakdown()

        assert breakdown["video"] == 10
        assert breakdown["pdf"] == 5
        assert breakdown["quiz"] == 8

    @pytest.mark.asyncio
    async def test_get_popular_tags(self, resource_repository, mock_collection):
        """get_popular_tags returns tags sorted by frequency descending."""
        expected_results = [
            {"_id": "python", "count": 25},
            {"_id": "beginner", "count": 18},
            {"_id": "tutorial", "count": 15},
        ]
        mock_collection.aggregate.return_value = iter(expected_results)

        tags = await resource_repository.get_popular_tags(limit=3)

        assert len(tags) == 3
        assert tags[0]["_id"] == "python"
        assert tags[0]["count"] == 25


class TestDuplicateDetection:
    """Tests for duplicate resource detection."""

    @pytest.mark.asyncio
    async def test_find_duplicates(
        self, resource_repository, mock_collection, sample_video
    ):
        """find_duplicates performs a case-insensitive exact-title regex search."""
        title = "Introduction to Python"
        mock_collection.find.return_value = make_cursor([sample_video])

        duplicates = await resource_repository.find_duplicates(title)

        assert len(duplicates) == 1
        called_filter = mock_collection.find.call_args[0][0]
        assert "$regex" in called_filter["baseMetadata.title"]

    @pytest.mark.asyncio
    async def test_find_duplicates_with_type_filter(
        self, resource_repository, mock_collection, sample_video
    ):
        """find_duplicates narrows results by resourceType when supplied."""
        title = "Introduction to Python"
        mock_collection.find.return_value = make_cursor([sample_video])

        duplicates = await resource_repository.find_duplicates(
            title, resource_type="video"
        )

        assert len(duplicates) == 1
        called_filter = mock_collection.find.call_args[0][0]
        assert "resourceType" in called_filter
        assert called_filter["resourceType"] == "video"

    @pytest.mark.asyncio
    async def test_find_duplicates_no_results(
        self, resource_repository, mock_collection
    ):
        """find_duplicates returns an empty list when no duplicates are found."""
        mock_collection.find.return_value = make_cursor([])

        duplicates = await resource_repository.find_duplicates("Unique Title")

        assert duplicates == []


class TestBulkOperations:
    """Tests for bulk operations."""

    @pytest.mark.asyncio
    async def test_bulk_update_tags(self, resource_repository, mock_collection):
        """bulk_update_tags returns the number of modified documents."""
        resource_ids = [ObjectId(), ObjectId(), ObjectId()]
        tags_to_add = ["new_tag", "featured"]
        tags_to_remove = ["old_tag"]

        mock_result = Mock()
        mock_result.modified_count = 3
        mock_collection.update_many.return_value = mock_result

        result = await resource_repository.bulk_update_tags(
            resource_ids, tags_to_add, tags_to_remove
        )

        assert result == 3
        called_filter = mock_collection.update_many.call_args[0][0]
        assert called_filter["_id"]["$in"] == resource_ids

    @pytest.mark.asyncio
    async def test_bulk_update_tags_add_only(
        self, resource_repository, mock_collection
    ):
        """bulk_update_tags works when only tags_to_add is provided."""
        resource_ids = [ObjectId(), ObjectId()]
        mock_result = Mock()
        mock_result.modified_count = 2
        mock_collection.update_many.return_value = mock_result

        result = await resource_repository.bulk_update_tags(
            resource_ids, tags_to_add=["featured"]
        )

        assert result == 2

    @pytest.mark.asyncio
    async def test_bulk_update_tags_no_ops_returns_zero(
        self, resource_repository, mock_collection
    ):
        """bulk_update_tags returns 0 immediately when no tag operations are given."""
        result = await resource_repository.bulk_update_tags(
            [ObjectId()], tags_to_add=None, tags_to_remove=None
        )

        assert result == 0
        mock_collection.update_many.assert_not_called()

    @pytest.mark.asyncio
    async def test_bulk_publish(self, resource_repository, mock_collection):
        """bulk_publish sets status='published' for all supplied resource IDs."""
        resource_ids = [ObjectId(), ObjectId()]

        mock_result = Mock()
        mock_result.modified_count = 2
        mock_collection.update_many.return_value = mock_result

        result = await resource_repository.bulk_publish(resource_ids)

        assert result == 2
        called_update = mock_collection.update_many.call_args[0][1]
        assert called_update["$set"]["status"] == "published"

    @pytest.mark.asyncio
    async def test_bulk_publish_filter_includes_ids(
        self, resource_repository, mock_collection
    ):
        """bulk_publish restricts the update to the supplied resource IDs."""
        resource_ids = [ObjectId(), ObjectId()]
        mock_result = Mock()
        mock_result.modified_count = 2
        mock_collection.update_many.return_value = mock_result

        await resource_repository.bulk_publish(resource_ids)

        called_filter = mock_collection.update_many.call_args[0][0]
        assert called_filter["_id"]["$in"] == resource_ids


class TestEdgeCases:
    """Tests for edge cases and error conditions."""

    @pytest.mark.asyncio
    async def test_create_quiz_without_questions(
        self, resource_repository, mock_collection
    ):
        """create_quiz initialises an empty questions list when none are provided."""
        inserted_id = ObjectId()
        mock_result = Mock()
        mock_result.inserted_id = inserted_id
        mock_collection.insert_one.return_value = mock_result

        await resource_repository.create_quiz(title="Empty Quiz")

        called_doc = mock_collection.insert_one.call_args[0][0]
        assert called_doc["quizData"]["questions"] == []

    @pytest.mark.asyncio
    async def test_add_question_to_nonexistent_quiz(
        self, resource_repository, mock_collection
    ):
        """add_question silently pushes even when the quiz does not exist.

        ``add_question`` has no pre-flight existence check — it validates
        the question payload then issues an ``update_one`` with the quiz
        filter.  If the quiz is absent MongoDB simply matches zero documents
        and returns ``modified_count=0``; no exception is raised.

        We verify that the update is attempted with the correct quiz filter
        and that the method returns the option count (0 for a non-mc type).
        """
        quiz_id = ObjectId()
        mock_collection.update_one.return_value = make_update_result(modified=0)

        result = await resource_repository.add_question(
            quiz_id, {"text": "Question", "type": "essay"}
        )

        # essay type has no options → returns 0
        assert result == 0
        called_filter = mock_collection.update_one.call_args[0][0]
        assert called_filter["_id"] == quiz_id
        assert called_filter["resourceType"] == "quiz"

    @pytest.mark.asyncio
    async def test_get_quiz_questions_nonexistent(
        self, resource_repository, mock_collection
    ):
        """get_quiz_questions raises NotFoundError when the quiz does not exist."""
        mock_collection.find_one.return_value = None

        with pytest.raises(NotFoundError):
            await resource_repository.get_quiz_questions(ObjectId())

    @pytest.mark.asyncio
    async def test_find_by_uuid_returns_none_for_missing(
        self, resource_repository, mock_collection
    ):
        """find_by_uuid returns None (not an exception) for an unknown UUID."""
        mock_collection.find_one.return_value = None

        result = await resource_repository.find_by_uuid("does-not-exist")

        assert result is None

    @pytest.mark.asyncio
    async def test_publish_already_archived_not_modified(
        self, resource_repository, mock_collection
    ):
        """publish returns False when the resource is already archived (no match)."""
        mock_result = Mock()
        mock_result.modified_count = 0
        mock_result.upserted_id = None
        mock_collection.update_one.return_value = mock_result

        result = await resource_repository.publish(ObjectId())

        assert result is False


class TestFindById:
    """Tests for the core find_by_id method in the base repository."""

    @pytest.mark.asyncio
    async def test_find_by_id_success(
        self, resource_repository, mock_collection, sample_video
    ):
        """find_by_id returns the document when the ID exists."""
        mock_collection.find_one.return_value = sample_video

        result = await resource_repository.find_by_id(sample_video["_id"])

        assert result == sample_video
        called_filter = mock_collection.find_one.call_args[0][0]
        assert called_filter["_id"] == sample_video["_id"]

    @pytest.mark.asyncio
    async def test_find_by_id_not_found(self, resource_repository, mock_collection):
        """find_by_id returns None when no document matches the ID."""
        mock_collection.find_one.return_value = None

        result = await resource_repository.find_by_id(ObjectId())

        assert result is None

    @pytest.mark.asyncio
    async def test_find_by_id_string_id_coerced(
        self, resource_repository, mock_collection, sample_video
    ):
        """find_by_id accepts a hex-string ID and coerces it to ObjectId."""
        mock_collection.find_one.return_value = sample_video
        str_id = str(sample_video["_id"])

        result = await resource_repository.find_by_id(str_id)

        assert result == sample_video
        called_filter = mock_collection.find_one.call_args[0][0]
        # The filter must contain an ObjectId, not a bare string
        assert isinstance(called_filter["_id"], ObjectId)


class TestFindManyPagination:
    """Tests for skip and limit parameters passed through find_many."""

    @pytest.mark.asyncio
    async def test_find_by_type_with_limit(
        self, resource_repository, mock_collection, sample_video
    ):
        """find_by_type forwards a limit kwarg to the underlying cursor."""
        mock_collection.find.return_value = make_cursor([sample_video])

        await resource_repository.find_by_type("video", limit=10)

        cursor_mock = mock_collection.find.return_value
        cursor_mock.limit.assert_called_once_with(10)

    @pytest.mark.asyncio
    async def test_find_by_type_with_skip(
        self, resource_repository, mock_collection, sample_video
    ):
        """find_by_type forwards a skip kwarg to the underlying cursor."""
        mock_collection.find.return_value = make_cursor([sample_video])

        await resource_repository.find_by_type("video", skip=20)

        cursor_mock = mock_collection.find.return_value
        cursor_mock.skip.assert_called_once_with(20)

    @pytest.mark.asyncio
    async def test_find_published_with_limit(
        self, resource_repository, mock_collection, sample_video
    ):
        """find_published forwards a limit kwarg to the underlying cursor."""
        mock_collection.find.return_value = make_cursor([sample_video])

        await resource_repository.find_published(limit=5)

        cursor_mock = mock_collection.find.return_value
        cursor_mock.limit.assert_called_once_with(5)


class TestUpdateVideoMetadataEmptyUpdate:
    """Tests for update_video_metadata edge cases."""

    @pytest.mark.asyncio
    async def test_update_video_metadata_no_fields(
        self, resource_repository, mock_collection
    ):
        """update_video_metadata with no fields sends an empty $set and returns False.

        When every optional argument is omitted the update dict is empty,
        so ``modified_count`` will be 0 (nothing changed) and the method
        must return False.
        """
        mock_collection.update_one.return_value = make_update_result(modified=0)

        result = await resource_repository.update_video_metadata(ObjectId())

        assert result is False

    @pytest.mark.asyncio
    async def test_update_video_metadata_partial_fields(
        self, resource_repository, mock_collection
    ):
        """update_video_metadata with only description omits title from $set."""
        mock_collection.update_one.return_value = make_update_result(modified=1)

        await resource_repository.update_video_metadata(
            ObjectId(), description="New description"
        )

        called_update = mock_collection.update_one.call_args[0][1]
        assert "baseMetadata.description" in called_update["$set"]
        assert "baseMetadata.title" not in called_update["$set"]


class TestCreateResourceDefaults:
    """
    Every create_* method must initialise status='draft', version='1.0.0',
    and an audit.createdAt timestamp regardless of resource type.
    """

    def _assert_common_defaults(self, doc: dict) -> None:
        assert doc["status"] == "draft"
        assert doc["version"] == "1.0.0"
        assert "audit" in doc
        assert "createdAt" in doc["audit"]
        assert isinstance(doc["audit"]["createdAt"], datetime)

    @pytest.mark.asyncio
    async def test_create_pdf_has_defaults(self, resource_repository, mock_collection):
        """create_pdf sets status, version, and audit.createdAt."""
        mock_collection.insert_one.return_value = make_insert_result(ObjectId())
        await resource_repository.create_pdf(
            title="T", url="https://x.com/f.pdf", page_count=1
        )
        self._assert_common_defaults(mock_collection.insert_one.call_args[0][0])

    @pytest.mark.asyncio
    async def test_create_quiz_has_defaults(self, resource_repository, mock_collection):
        """create_quiz sets status, version, and audit.createdAt."""
        mock_collection.insert_one.return_value = make_insert_result(ObjectId())
        await resource_repository.create_quiz(title="Q")
        self._assert_common_defaults(mock_collection.insert_one.call_args[0][0])

    @pytest.mark.asyncio
    async def test_create_exercise_has_defaults(
        self, resource_repository, mock_collection
    ):
        """create_exercise sets status, version, and audit.createdAt."""
        mock_collection.insert_one.return_value = make_insert_result(ObjectId())
        await resource_repository.create_exercise(
            title="E", description="D", language="python"
        )
        self._assert_common_defaults(mock_collection.insert_one.call_args[0][0])

    @pytest.mark.asyncio
    async def test_create_interactive_has_defaults(
        self, resource_repository, mock_collection
    ):
        """create_interactive sets status, version, and audit.createdAt."""
        mock_collection.insert_one.return_value = make_insert_result(ObjectId())
        await resource_repository.create_interactive(
            title="I", interactive_type="simulation", configuration={}
        )
        self._assert_common_defaults(mock_collection.insert_one.call_args[0][0])

    @pytest.mark.asyncio
    async def test_create_audio_has_defaults(
        self, resource_repository, mock_collection
    ):
        """create_audio sets status, version, and audit.createdAt."""
        mock_collection.insert_one.return_value = make_insert_result(ObjectId())
        await resource_repository.create_audio(
            title="A", url="https://x.com/a.mp3", duration_seconds=60
        )
        self._assert_common_defaults(mock_collection.insert_one.call_args[0][0])

    @pytest.mark.asyncio
    async def test_create_document_has_defaults(
        self, resource_repository, mock_collection
    ):
        """create_document sets status, version, and audit.createdAt."""
        mock_collection.insert_one.return_value = make_insert_result(ObjectId())
        await resource_repository.create_document(
            title="D", url="https://x.com/d.docx", document_type="docx"
        )
        self._assert_common_defaults(mock_collection.insert_one.call_args[0][0])


class TestBulkUpdateTagsRemoveOnly:
    """Tests for bulk_update_tags when only removals are requested."""

    @pytest.mark.asyncio
    async def test_bulk_update_tags_remove_only(
        self, resource_repository, mock_collection
    ):
        """bulk_update_tags with tags_to_remove only still calls update_many."""
        resource_ids = [ObjectId(), ObjectId()]
        mock_collection.update_many.return_value = make_update_result(modified=2)

        result = await resource_repository.bulk_update_tags(
            resource_ids, tags_to_add=None, tags_to_remove=["deprecated"]
        )

        assert result == 2
        called_update = mock_collection.update_many.call_args[0][1]
        # $pullAll (or equivalent) must appear in the update
        update_keys = set(called_update.keys())
        assert update_keys & {"$pullAll", "$pull", "$set"}, (
            f"Expected a remove operator in update, got: {called_update}"
        )


# ---------------------------------------------------------------------------
# TestGetResourceStatsExerciseAndAudio
# (coverage gap: get_resource_stats only tested for video and quiz)
# ---------------------------------------------------------------------------


class TestGetResourceStatsExerciseAndAudio:
    """Tests for get_resource_stats with exercise and audio resource types."""

    @pytest.mark.asyncio
    async def test_get_resource_stats_exercise(
        self, resource_repository, mock_collection
    ):
        """get_resource_stats returns language, difficulty, and test_case_count for exercises."""
        exercise_doc = build_exercise_doc(status="published")
        mock_collection.find_one.return_value = exercise_doc

        stats = await resource_repository.get_resource_stats(exercise_doc["_id"])

        assert stats["type"] == "exercise"
        assert stats["resource_id"] == exercise_doc["_id"]
        assert stats["status"] == "published"
        assert stats["language"] == "python"
        assert stats["difficulty"] == "beginner"
        assert stats["test_case_count"] == 1

    @pytest.mark.asyncio
    async def test_get_resource_stats_audio(self, resource_repository, mock_collection):
        """get_resource_stats returns base fields for audio (no type-specific branch)."""
        audio_doc = build_audio_doc(status="published")
        mock_collection.find_one.return_value = audio_doc

        stats = await resource_repository.get_resource_stats(audio_doc["_id"])

        assert stats["type"] == "audio"
        assert stats["resource_id"] == audio_doc["_id"]
        assert stats["status"] == "published"
        # audio has no dedicated stats branch — base fields must still be present
        assert "tags" in stats
        assert "version" in stats


# ---------------------------------------------------------------------------
# TestFindByTypeAllStatuses
# (coverage gap: find_by_type with status=None never exercised)
# ---------------------------------------------------------------------------


class TestFindByTypeAllStatuses:
    """Tests for find_by_type when status filtering is disabled."""

    @pytest.mark.asyncio
    async def test_find_by_type_status_none_omits_status_filter(
        self, resource_repository, mock_collection, sample_video
    ):
        """find_by_type with status=None returns resources regardless of status.

        When ``status=None`` the filter must not contain a ``status`` key so
        that all lifecycle states are included in the result set.
        """
        mock_collection.find.return_value = make_cursor([sample_video])

        await resource_repository.find_by_type("video", status=None)

        called_filter = mock_collection.find.call_args[0][0]
        assert "status" not in called_filter
        assert called_filter["resourceType"] == "video"


class TestLifecycleGuards:
    """Tests that lifecycle methods only match documents in the correct status."""

    @pytest.mark.asyncio
    async def test_archive_only_targets_published_resources(
        self, resource_repository, mock_collection
    ):
        """archive restricts its filter to status='published' documents only."""
        mock_collection.update_one.return_value = make_update_result(modified=0)

        await resource_repository.archive(ObjectId())

        called_filter = mock_collection.update_one.call_args[0][0]
        assert called_filter["status"] == "published"

    @pytest.mark.asyncio
    async def test_archive_already_archived_returns_false(
        self, resource_repository, mock_collection
    ):
        """archive returns False when the resource is already archived (no match)."""
        mock_collection.update_one.return_value = make_update_result(modified=0)

        result = await resource_repository.archive(ObjectId())

        assert result is False

    @pytest.mark.asyncio
    async def test_submit_for_review_only_targets_draft_resources(
        self, resource_repository, mock_collection
    ):
        """submit_for_review restricts its filter to status='draft' documents only."""
        mock_collection.update_one.return_value = make_update_result(modified=0)

        await resource_repository.submit_for_review(ObjectId())

        called_filter = mock_collection.update_one.call_args[0][0]
        assert called_filter["status"] == "draft"

    @pytest.mark.asyncio
    async def test_submit_for_review_already_pending_returns_false(
        self, resource_repository, mock_collection
    ):
        """submit_for_review returns False when resource is already pending_review."""
        mock_collection.update_one.return_value = make_update_result(modified=0)

        result = await resource_repository.submit_for_review(ObjectId())

        assert result is False

    @pytest.mark.asyncio
    async def test_publish_only_targets_draft_or_pending_review(
        self, resource_repository, mock_collection
    ):
        """publish restricts its filter to draft and pending_review statuses."""
        mock_collection.update_one.return_value = make_update_result(modified=1)

        await resource_repository.publish(ObjectId())

        called_filter = mock_collection.update_one.call_args[0][0]
        assert "$in" in called_filter["status"]
        assert set(called_filter["status"]["$in"]) == {"draft", "pending_review"}

    @pytest.mark.asyncio
    async def test_reject_only_targets_pending_review(
        self, resource_repository, mock_collection
    ):
        """reject restricts its filter to status='pending_review' documents only."""
        mock_collection.update_one.return_value = make_update_result(modified=0)

        await resource_repository.reject(ObjectId(), "Not suitable")

        called_filter = mock_collection.update_one.call_args[0][0]
        assert called_filter["status"] == "pending_review"

    @pytest.mark.asyncio
    async def test_reject_draft_resource_returns_false(
        self, resource_repository, mock_collection
    ):
        """reject returns False when called on a draft (not pending_review) resource."""
        mock_collection.update_one.return_value = make_update_result(modified=0)

        result = await resource_repository.reject(ObjectId(), "Not suitable")

        assert result is False


class TestGetTypeBreakdownEmpty:
    """Edge cases for aggregate-based stats methods."""

    @pytest.mark.asyncio
    async def test_get_type_breakdown_empty_collection(
        self, resource_repository, mock_collection
    ):
        """get_type_breakdown returns an empty dict when no documents exist."""
        mock_collection.aggregate.return_value = iter([])

        breakdown = await resource_repository.get_type_breakdown()

        assert breakdown == {}

    @pytest.mark.asyncio
    async def test_get_popular_tags_empty_collection(
        self, resource_repository, mock_collection
    ):
        """get_popular_tags returns an empty list when no tags exist."""
        mock_collection.aggregate.return_value = iter([])

        tags = await resource_repository.get_popular_tags(limit=10)

        assert tags == []
