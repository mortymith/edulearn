"""
Resource factory for generating all types of learning resources.

Supports video, PDF, quiz, exercise, interactive, audio, and document resources
with type-specific fields and validation.
"""

from typing import Any

import factory
from factory import Faker

from tests.factories.base import BaseFactory, object_id_generator, uuid_generator
from tests.factories.mixins import AuditMixin, QuizMixin, TagMixin


class ResourceFactory(BaseFactory, AuditMixin, TagMixin, QuizMixin):
    """
    Base factory for all resource types.

    This factory should be extended by type-specific factories.
    """

    class Meta:
        model = dict
        abstract = True

    # Core fields
    _id = factory.LazyFunction(object_id_generator)
    uuid = factory.LazyFunction(uuid_generator)
    resourceType = None  # Must be set by subclasses

    baseMetadata = factory.SubFactory(
        "tests.factories.base.BaseFactory",
        title=Faker("sentence", nb_words=5),
        description=Faker("paragraph"),
        thumbnailUrl=Faker("image_url") if Faker("boolean") else None,
        tags=TagMixin.generate_tags(),
    )

    status = Faker(
        "random_element", elements=["draft", "pending_review", "published", "archived"]
    )
    version = Faker("random_element", elements=["1.0.0", "1.1.0", "2.0.0"])

    # Type-specific fields (to be overridden)
    content = {}
    quizData = None
    exerciseData = None
    interactiveData = None
    documentData = None


class VideoResourceFactory(ResourceFactory):
    """
    Factory for video resources.
    """

    resourceType = "video"

    content = factory.SubFactory(
        "tests.factories.base.BaseFactory",
        url=Faker("url"),
        mimeType="video/mp4",
        fileSize=Faker("random_int", min=10_000_000, max=500_000_000),  # 10MB-500MB
        duration=Faker("random_int", min=60, max=7200),  # 1min-2hours
        isDownloadable=Faker("boolean"),
    )

    @classmethod
    def short(cls, **kwargs):
        """Create a short video (under 5 minutes)."""
        kwargs["content"] = {"duration": Faker("random_int", min=30, max=300)}
        return cls(**kwargs)

    @classmethod
    def long(cls, **kwargs):
        """Create a long video (over 1 hour)."""
        kwargs["content"] = {"duration": Faker("random_int", min=3600, max=7200)}
        return cls(**kwargs)

    @classmethod
    def downloadable(cls, **kwargs):
        """Create a downloadable video."""
        kwargs["content"] = {
            "isDownloadable": True,
            "fileSize": Faker("random_int", min=50_000_000, max=500_000_000),
        }
        return cls(**kwargs)


class PDFResourceFactory(ResourceFactory):
    """
    Factory for PDF resources.
    """

    resourceType = "pdf"

    content = factory.SubFactory(
        "tests.factories.base.BaseFactory",
        url=Faker("url"),
        mimeType="application/pdf",
        fileSize=Faker("random_int", min=100_000, max=10_000_000),  # 100KB-10MB
        pageCount=Faker("random_int", min=5, max=200),
        isDownloadable=True,
    )

    @classmethod
    def short(cls, **kwargs):
        """Create a short PDF (under 20 pages)."""
        kwargs["content"] = {"pageCount": Faker("random_int", min=5, max=20)}
        return cls(**kwargs)

    @classmethod
    def long(cls, **kwargs):
        """Create a long PDF (over 100 pages)."""
        kwargs["content"] = {"pageCount": Faker("random_int", min=100, max=200)}
        return cls(**kwargs)


class QuizResourceFactory(ResourceFactory, QuizMixin):
    """
    Factory for quiz resources.
    """

    resourceType = "quiz"

    quizData = factory.LazyFunction(
        lambda: QuizMixin.generate_quiz_data(
            num_questions=Faker("random_int", min=3, max=15)
        )
    )

    @classmethod
    def with_questions(cls, num_questions: int = 10, **kwargs):
        """Create a quiz with specific number of questions."""
        kwargs["quizData"] = QuizMixin.generate_quiz_data(num_questions=num_questions)
        return cls(**kwargs)

    @classmethod
    def beginner(cls, **kwargs):
        """Create a beginner-level quiz."""
        if "quizData" not in kwargs:
            kwargs["quizData"] = {}
        kwargs["quizData"]["difficulty"] = "beginner"
        return cls(**kwargs)

    @classmethod
    def advanced(cls, **kwargs):
        """Create an advanced quiz."""
        if "quizData" not in kwargs:
            kwargs["quizData"] = {}
        kwargs["quizData"]["difficulty"] = "advanced"
        return cls(**kwargs)

    @classmethod
    def timed(cls, minutes: int = 30, **kwargs):
        """Create a timed quiz."""
        if "quizData" not in kwargs:
            kwargs["quizData"] = {}
        kwargs["quizData"]["timeLimit"] = minutes
        return cls(**kwargs)


class ExerciseResourceFactory(ResourceFactory):
    """
    Factory for coding exercise resources.
    """

    resourceType = "exercise"

    exerciseData = factory.SubFactory(
        "tests.factories.base.BaseFactory",
        language=Faker(
            "random_element", elements=["python", "javascript", "java", "c++", "ruby"]
        ),
        difficulty=Faker(
            "random_element", elements=["beginner", "intermediate", "advanced"]
        ),
        initialCode=Faker("paragraph"),
        solutionCode=Faker("paragraph"),
        testCases=[],
    )

    @factory.post_generation
    def testCases(self, create, extracted, **kwargs):
        """Generate test cases for the exercise."""
        if extracted is not None:
            self.exerciseData["testCases"] = extracted
        elif "num_test_cases" in kwargs:
            num = kwargs["num_test_cases"]
            self.exerciseData["testCases"] = [
                self.generate_test_case() for _ in range(num)
            ]
        else:
            # Default: 3-8 test cases
            num = Faker("random_int", min=3, max=8)
            self.exerciseData["testCases"] = [
                self.generate_test_case() for _ in range(num)
            ]
        return self.exerciseData["testCases"]

    def generate_test_case(self) -> dict[str, Any]:
        """Generate a single test case."""
        return {
            "input": {"n": Faker("random_int", min=1, max=100)},
            "expected_output": Faker("word"),
            "description": Faker("sentence"),
        }

    @classmethod
    def python(cls, **kwargs):
        """Create a Python exercise."""
        kwargs["exerciseData"] = {"language": "python"}
        return cls(**kwargs)

    @classmethod
    def javascript(cls, **kwargs):
        """Create a JavaScript exercise."""
        kwargs["exerciseData"] = {"language": "javascript"}
        return cls(**kwargs)

    @classmethod
    def with_test_cases(cls, num: int = 5, **kwargs):
        """Create an exercise with specific number of test cases."""
        return cls(testCases__num_test_cases=num, **kwargs)


class InteractiveResourceFactory(ResourceFactory):
    """
    Factory for interactive resources (simulations, 3D models, etc.).
    """

    resourceType = "interactive"

    interactiveData = factory.SubFactory(
        "tests.factories.base.BaseFactory",
        interactiveType=Faker(
            "random_element",
            elements=["simulation", "3d_model", "timeline", "calculator", "game"],
        ),
        configuration={
            "width": 800,
            "height": 600,
            "version": "1.0.0",
            "parameters": Faker("random_elements", elements=["x", "y", "z"], length=3),
        },
    )

    @classmethod
    def simulation(cls, **kwargs):
        """Create a simulation."""
        kwargs["interactiveData"] = {"interactiveType": "simulation"}
        return cls(**kwargs)

    @classmethod
    def three_d_model(cls, **kwargs):
        """Create a 3D model."""
        kwargs["interactiveData"] = {"interactiveType": "3d_model"}
        return cls(**kwargs)


class AudioResourceFactory(ResourceFactory):
    """
    Factory for audio resources.
    """

    resourceType = "audio"

    content = factory.SubFactory(
        "tests.factories.base.BaseFactory",
        url=Faker("url"),
        mimeType=Faker(
            "random_element", elements=["audio/mpeg", "audio/wav", "audio/ogg"]
        ),
        fileSize=Faker("random_int", min=1_000_000, max=20_000_000),  # 1MB-20MB
        duration=Faker("random_int", min=60, max=3600),  # 1min-1hour
        isDownloadable=Faker("boolean"),
    )

    @classmethod
    def podcast(cls, **kwargs):
        """Create a podcast-style audio."""
        kwargs["content"] = {
            "duration": Faker("random_int", min=1200, max=3600)  # 20-60 min
        }
        return cls(**kwargs)


class DocumentResourceFactory(ResourceFactory):
    """
    Factory for document resources (Word, PowerPoint, Excel, etc.).
    """

    resourceType = "document"

    content = factory.SubFactory(
        "tests.factories.base.BaseFactory",
        url=Faker("url"),
        mimeType=factory.LazyAttribute(
            lambda o: {
                "doc": "application/msword",
                "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                "ppt": "application/vnd.ms-powerpoint",
                "pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
                "xls": "application/vnd.ms-excel",
                "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            }.get(
                o.documentData.get("documentType", "docx"), "application/octet-stream"
            )
        ),
        fileSize=Faker("random_int", min=500_000, max=15_000_000),  # 500KB-15MB
        pageCount=Faker("random_int", min=10, max=100),
        isDownloadable=True,
    )

    documentData = factory.SubFactory(
        "tests.factories.base.BaseFactory",
        documentType=Faker(
            "random_element", elements=["doc", "docx", "ppt", "pptx", "xls", "xlsx"]
        ),
    )

    @classmethod
    def word(cls, **kwargs):
        """Create a Word document."""
        kwargs["documentData"] = {"documentType": "docx"}
        return cls(**kwargs)

    @classmethod
    def powerpoint(cls, **kwargs):
        """Create a PowerPoint presentation."""
        kwargs["documentData"] = {"documentType": "pptx"}
        return cls(**kwargs)

    @classmethod
    def excel(cls, **kwargs):
        """Create an Excel spreadsheet."""
        kwargs["documentData"] = {"documentType": "xlsx"}
        return cls(**kwargs)


# Convenience function to get the right factory for a resource type
def get_resource_factory(resource_type: str):
    """Get the appropriate factory class for a resource type."""
    factories = {
        "video": VideoResourceFactory,
        "pdf": PDFResourceFactory,
        "quiz": QuizResourceFactory,
        "exercise": ExerciseResourceFactory,
        "interactive": InteractiveResourceFactory,
        "audio": AudioResourceFactory,
        "document": DocumentResourceFactory,
    }
    return factories.get(resource_type, ResourceFactory)


__all__ = [
    "AudioResourceFactory",
    "DocumentResourceFactory",
    "ExerciseResourceFactory",
    "InteractiveResourceFactory",
    "PDFResourceFactory",
    "QuizResourceFactory",
    "ResourceFactory",
    "VideoResourceFactory",
    "get_resource_factory",
]
