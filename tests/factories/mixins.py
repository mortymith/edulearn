"""
Reusable mixins for test data factories.

These mixins provide common functionality across different factory classes
like timestamp handling, audit fields, and device management.
"""

import uuid
from datetime import UTC, datetime
from typing import Any

import factory
from bson import ObjectId
from factory import Faker


class TimestampMixin:
    """
    Mixin for adding timestamp fields to factories.

    Provides created_at, updated_at, and deleted_at timestamps
    with realistic time ranges.
    """

    timestamps = factory.SubFactory(
        "tests.factories.base.BaseFactory",
        created=Faker("date_time_between", start_date="-60d", end_date="-30d"),
        updated=Faker("date_time_between", start_date="-30d", end_date="now"),
        deleted=None,
    )

    @classmethod
    def with_deleted(cls, **kwargs):
        """Create a factory with deleted timestamp set."""
        kwargs["timestamps"] = {
            "created": Faker("date_time_between", start_date="-90d", end_date="-60d"),
            "updated": Faker("date_time_between", start_date="-60d", end_date="-30d"),
            "deleted": Faker("date_time_between", start_date="-30d", end_date="-1d"),
        }
        return cls(**kwargs)


class AuditMixin:
    """
    Mixin for adding audit fields to factories.

    Provides audit trail with createdBy, createdAt, updatedAt,
    publishedAt, and lastReviewedAt.
    """

    audit = factory.SubFactory(
        "tests.factories.base.BaseFactory",
        createdBy=factory.LazyFunction(lambda: ObjectId()),
        createdAt=Faker("date_time_between", start_date="-60d", end_date="-30d"),
        updatedAt=Faker("date_time_between", start_date="-30d", end_date="now"),
        publishedAt=None,
        lastReviewedAt=None,
    )

    @classmethod
    def published(cls, **kwargs):
        """Create a factory with published audit fields."""
        audit = kwargs.get("audit", {})
        now = datetime.now(UTC)
        audit.update(
            {
                "publishedAt": Faker(
                    "date_time_between", start_date="-30d", end_date="-1d"
                ),
                "lastReviewedAt": Faker(
                    "date_time_between", start_date="-7d", end_date=f"{now}"
                ),
            }
        )
        kwargs["audit"] = audit
        return cls(**kwargs)


class SoftDeleteMixin:
    """
    Mixin for soft-deletable entities.

    Adds soft delete capability with status and deletion tracking.
    """

    status = "active"
    timestamps = factory.SubFactory("tests.factories.base.BaseFactory", deleted=None)

    def soft_delete(self):
        """Mark as soft-deleted."""
        self.status = "inactive"
        if self.timestamps:
            self.timestamps["deleted"] = datetime.now(UTC)
        return self

    @classmethod
    def deleted(cls, **kwargs):
        """Create a factory with soft-deleted entity."""
        kwargs["status"] = "inactive"
        kwargs["timestamps"] = {
            "created": Faker("date_time_between", start_date="-90d", end_date="-60d"),
            "updated": Faker("date_time_between", start_date="-60d", end_date="-30d"),
            "deleted": Faker("date_time_between", start_date="-30d", end_date="-1d"),
        }
        return cls(**kwargs)


class DeviceAwareMixin:
    @staticmethod
    def generate_device_info(device_id: str | None = None):
        fake = Faker._get_faker()
        device_types = ["ios", "android", "web", "desktop"]
        models = {
            "ios": ["iPhone 13", "iPhone 14", "iPad Pro"],
            "android": ["Samsung S23", "Google Pixel 7", "OnePlus 11"],
            "web": ["Chrome", "Firefox", "Safari"],
            "desktop": ["MacBook Pro", "Windows PC", "Linux Workstation"],
        }
        device_type = fake.random_element(elements=device_types)

        return {
            "deviceId": device_id or str(uuid.uuid4()),
            "type": device_type,
            "model": fake.random_element(elements=models.get(device_type, ["Unknown"])),
            "osVersion": fake.random_element(elements=["15.0", "16.1", "14.5"]),
            "appVersion": fake.random_element(elements=["2.1.0", "2.2.1"]),
            "lastActive": fake.date_time_between(start_date="-7d", end_date="now"),
            "isActive": True,
        }


class PricingMixin:
    """
    Mixin for entities with pricing information.

    Provides methods for generating pricing data with
    various pricing models (free, discounted, etc.).
    """

    @staticmethod
    def generate_pricing(
        is_free: bool = False, currency: str = "USD", has_discount: bool = False
    ) -> dict[str, Any]:
        """Generate pricing information."""
        from decimal import Decimal

        if is_free:
            return {
                "basePrice": Decimal("0.00"),
                "discountedPrice": None,
                "currency": currency,
                "isFree": True,
            }

        base_price = Decimal(
            str(Faker("pydecimal", left_digits=3, right_digits=2, positive=True))
        )

        pricing = {"basePrice": base_price, "currency": currency, "isFree": False}

        if has_discount:
            discount_percent = Faker("random_int", min=10, max=50)
            discounted = base_price * (
                Decimal("1.0") - Decimal(discount_percent) / Decimal("100.0")
            )
            pricing["discountedPrice"] = round(discounted, 2)
        else:
            pricing["discountedPrice"] = None

        return pricing

    @classmethod
    def free(cls, **kwargs):
        """Create a factory with free pricing."""
        kwargs["pricing"] = cls.generate_pricing(is_free=True)
        return cls(**kwargs)

    @classmethod
    def discounted(cls, **kwargs):
        """Create a factory with discounted pricing."""
        kwargs["pricing"] = cls.generate_pricing(has_discount=True)
        return cls(**kwargs)


class ProgressMixin:
    """
    Mixin for entities tracking progress.

    Provides methods for generating progress data with
    various completion states.
    """

    @staticmethod
    def generate_progress(
        total_resources: int = 10, completion_percentage: float = 0
    ) -> dict[str, Any]:
        """Generate progress information."""
        if completion_percentage is not None:
            completed = int((completion_percentage / 100) * total_resources)
        else:
            completed = Faker("random_int", min=0, max=total_resources)
            completion_percentage = (
                (completed / total_resources) * 100 if total_resources > 0 else 0
            )

        return {
            "percentage": float(completion_percentage),
            "completedResources": [ObjectId() for _ in range(completed)],
            "lastAccessed": Faker(
                "date_time_between", start_date="-7d", end_date="now"
            ),
            "totalStudyTime": Faker(
                "random_int", min=0, max=36000
            ),  # 0-10 hours in seconds
            "isCompleted": completion_percentage >= 99.9,
            "completedAt": (
                datetime.now(UTC) if completion_percentage >= 99.9 else None
            ),
        }

    @classmethod
    def completed(cls, total_resources: int = 10, **kwargs):
        """Create a factory with 100% progress."""
        kwargs["progress"] = cls.generate_progress(total_resources, 100.0)
        return cls(**kwargs)

    @classmethod
    def in_progress(cls, total_resources: int = 10, percentage: float = 50.0, **kwargs):
        """Create a factory with specified progress."""
        kwargs["progress"] = cls.generate_progress(total_resources, percentage)
        return cls(**kwargs)


class QuizMixin:
    """
    Mixin for quiz-related entities.

    Provides methods for generating quiz questions,
    options, and quiz configurations.
    """

    @staticmethod
    def generate_question(
        q_type: str = "multiple_choice", with_media: bool = False
    ) -> dict[str, Any]:
        """Generate a quiz question."""
        question_id = ObjectId()

        question = {
            "questionId": question_id,
            "text": Faker("sentence"),
            "type": q_type,
            "points": Faker("random_int", min=5, max=20),
            "explanation": Faker("paragraph"),
            "hint": Faker("sentence") if Faker("boolean") else None,
        }

        if with_media:
            question["mediaUrl"] = Faker("image_url")

        # Generate options based on question type
        if q_type == "multiple_choice":
            options = []
            correct_index = Faker("random_int", min=0, max=3)
            for i in range(4):
                options.append(
                    {
                        "text": Faker("sentence"),
                        "isCorrect": i == correct_index,
                        "explanation": (
                            Faker("sentence") if i == correct_index else None
                        ),
                    }
                )
            question["options"] = options

        elif q_type == "true_false":
            question["options"] = [
                {"text": "True", "isCorrect": Faker("boolean")},
                {"text": "False", "isCorrect": not question["options"][0]["isCorrect"]},
            ]

        return question

    @staticmethod
    def generate_quiz_data(
        num_questions: int = 5, difficulty: str = "intermediate"
    ) -> dict[str, Any]:
        """Generate quiz configuration with questions."""
        questions = [
            QuizMixin.generate_question(
                q_type=Faker(
                    "random_element", elements=["multiple_choice", "true_false"]
                )
            )
            for _ in range(num_questions)
        ]

        return {
            "timeLimit": Faker("random_int", min=10, max=60),
            "passingScore": Faker("random_int", min=60, max=80),
            "maxAttempts": Faker("random_int", min=1, max=3),
            "shuffleQuestions": Faker("boolean"),
            "showAnswers": Faker("boolean"),
            "difficulty": difficulty,
            "questions": questions,
        }


class TagMixin:
    """
    Mixin for taggable entities.

    Provides methods for generating and managing tags.
    """

    COMMON_TAGS = [
        "python",
        "javascript",
        "java",
        "c++",
        "data-science",
        "web-development",
        "machine-learning",
        "beginner",
        "advanced",
        "tutorial",
        "exercise",
        "quiz",
        "project",
        "theory",
        "programming",
        "database",
        "api",
        "frontend",
        "backend",
    ]

    @staticmethod
    def generate_tags(min_tags: int = 1, max_tags: int = 5) -> list[str]:
        """Generate a list of random tags."""
        num_tags = Faker("random_int", min=min_tags, max=max_tags)
        return Faker(
            "random_elements",
            elements=TagMixin.COMMON_TAGS,
            length=num_tags,
            unique=True,
        )
