"""
Course factory for generating test course documents.

Matches the courses collection schema with modules, pricing,
classification, and audit fields.
"""

from datetime import UTC, datetime
from random import randint
from typing import Any

import factory
from factory import Faker, LazyAttribute

from tests.factories.base import BaseFactory, object_id_generator, uuid_generator
from tests.factories.mixins import AuditMixin, PricingMixin, TagMixin


class ModuleFactory(BaseFactory):
    """
    Factory for course modules.
    """

    class Meta:
        model = dict

    title = Faker("sentence", nb_words=4)
    description = Faker("paragraph")
    number = factory.Sequence(lambda n: n + 1)
    estimatedMinutes = Faker("random_int", min=10, max=120)
    isFreePreview = Faker("boolean")
    resources = []

    @factory.post_generation
    def resourcesGen(self, create, extracted, **kwargs):
        """Generate resources for the module."""
        if extracted is not None:
            self["resources"] = extracted
        elif "num_resources" in kwargs:
            num = kwargs["num_resources"]
            self["resources"] = [self.generate_resource() for _ in range(num)]
        else:
            # Default: 0-5 resources
            num = randint(0, 5)
            self["resources"] = [ModuleFactory.generate_resource() for _ in range(num)]
        return self["resources"]

    @classmethod
    def generate_resource(self) -> dict[str, Any]:
        """Generate a single resource reference."""
        resource_types = [
            "video",
            "pdf",
            "quiz",
            "exercise",
            "interactive",
            "audio",
            "document",
        ]

        return {
            "resourceId": object_id_generator(),
            "title": Faker("sentence", nb_words=3).evaluate_pre(
                None, None, {"locale": None}
            ),
            "type": resource_types[randint(0, len(resource_types) - 1)],
            "isFreePreview": bool(randint(0, 1)),
            "sortOrder": randint(0, 10),
        }


class CourseFactory(BaseFactory, AuditMixin, PricingMixin, TagMixin):
    """
    Factory for creating course documents.

    Example:
        course = CourseFactory.build()
        course = CourseFactory.published()
        course = CourseFactory.with_modules(num_modules=5)
    """

    class Meta:
        model = dict

    # Core fields
    _id = factory.LazyFunction(object_id_generator)
    uuid = factory.LazyFunction(uuid_generator)
    title = Faker("sentence", nb_words=6)
    subtitle = Faker("sentence", nb_words=8)

    slug = LazyAttribute(lambda o: o.title.lower().replace(" ", "-")[:50])

    description = factory.SubFactory(
        "tests.factories.base.BaseFactory",
        short=Faker("paragraph", nb_sentences=3),
        long=Faker("paragraph", nb_sentences=10),
        objectives=Faker("paragraph", nb_sentences=5),
        prerequisites=Faker("paragraph", nb_sentences=3),
    )

    # Media
    media = factory.SubFactory(
        "tests.factories.base.BaseFactory",
        coverImage=Faker("image_url"),
        previewVideo=Faker("url") if Faker("boolean") else None,
    )

    # Classification
    classification = factory.SubFactory(
        "tests.factories.base.BaseFactory",
        educationLevel=Faker(
            "random_element",
            elements=["high_school", "college", "graduate", "professional"],
        ),
        examType=Faker(
            "random_element",
            elements=["TOEFL", "IGCSE", "SAT", "ACT", "GRE", "GMAT", "IELTS", "CUSTOM"],
        ),
        difficulty=Faker(
            "random_element",
            elements=["beginner", "intermediate", "advanced", "expert"],
        ),
        categories=[object_id_generator() for _ in range(randint(0, 3))],
    )

    # Pricing (from PricingMixin)
    pricing = factory.LazyFunction(
        lambda: PricingMixin.generate_pricing(is_free=Faker("boolean"))
    )

    # Statistics
    stats = factory.SubFactory(
        "tests.factories.base.BaseFactory",
        estimatedHours=randint(10, 100),
        totalModules=0,
        totalResources=0,
        totalQuizzes=0,
        averageRating=Faker("pyfloat", min_value=0, max_value=5, right_digits=1),
        totalRatings=Faker("random_int", min=0, max=1000),
        totalEnrollments=Faker("random_int", min=0, max=5000),
        completionRate=Faker("pyfloat", min_value=0, max_value=100, right_digits=1),
    )

    # Modules
    modules = []

    # Status
    status = Faker(
        "random_element",
        elements=["draft", "pending_review", "published", "archived", "deprecated"],
    )

    # Version
    version = Faker("random_element", elements=["1.0.0", "1.1.0", "2.0.0"])

    @factory.post_generation
    def modulesGen(self, extracted, create, **kwargs):
        """Generate modules for the course."""
        if extracted is not None:
            self["modules"] = extracted
        elif "num_modules" in kwargs:
            num = kwargs["num_modules"]
            self["modules"] = [
                ModuleFactory(
                    number=i + 1,
                    resources__num_resources=kwargs.get("resources_per_module", 3),
                ).build()
                for i in range(num)
            ]
        else:
            # Default: 0-8 modules
            num = randint(0, 8)
            self["modules"] = [
                ModuleFactory(
                    number=i + 1, resources__num_resources=randint(0, 5)
                ).build()
                for i in range(num)
            ]

        # Update stats based on modules
        if self["modules"]:
            self["stats"]["totalModules"] = len(self["modules"])
            self["stats"]["totalResources"] = sum(
                len(m.get("resources", [])) for m in self["modules"]
            )
            self["stats"]["totalQuizzes"] = sum(
                sum(1 for r in m.get("resources", []) if r.get("type") == "quiz")
                for m in self["modules"]
            )

        return self["modules"]

    @classmethod
    def published(cls, **kwargs):
        """Create a published course."""
        kwargs["status"] = "published"
        return cls(**kwargs).audit__publishedAt(datetime.now(UTC))

    @classmethod
    def draft(cls, **kwargs):
        """Create a draft course."""
        kwargs["status"] = "draft"
        return cls(**kwargs)

    @classmethod
    def pending_review(cls, **kwargs):
        """Create a course pending review."""
        kwargs["status"] = "pending_review"
        return cls(**kwargs)

    @classmethod
    def archived(cls, **kwargs):
        """Create an archived course."""
        kwargs["status"] = "archived"
        return cls(**kwargs)

    @classmethod
    def with_modules(
        cls, num_modules: int = 5, resources_per_module: int = 3, **kwargs
    ):
        """Create a course with specific number of modules."""
        return cls(
            modules__num_modules=num_modules,
            modules__resources_per_module=resources_per_module,
            **kwargs,
        )

    @classmethod
    def free(cls, **kwargs):
        """Create a free course."""
        kwargs["pricing"] = PricingMixin.generate_pricing(is_free=True)
        return cls(**kwargs)

    @classmethod
    def discounted(cls, **kwargs):
        """Create a discounted course."""
        kwargs["pricing"] = PricingMixin.generate_pricing(has_discount=True)
        return cls(**kwargs)

    @classmethod
    def beginner(cls, **kwargs):
        """Create a beginner-level course."""
        kwargs["classification"] = {
            "educationLevel": Faker(
                "random_element", elements=["high_school", "college"]
            ),
            "difficulty": "beginner",
        }
        return cls(**kwargs)

    @classmethod
    def advanced(cls, **kwargs):
        """Create an advanced course."""
        kwargs["classification"] = {
            "educationLevel": Faker(
                "random_element", elements=["graduate", "professional"]
            ),
            "difficulty": "advanced",
        }
        return cls(**kwargs)

    @classmethod
    def popular(cls, **kwargs):
        """Create a popular course (high ratings/enrollments)."""
        kwargs["stats"] = {
            "averageRating": Faker(
                "pyfloat", min_value=4.5, max_value=5.0, right_digits=1
            ),
            "totalRatings": Faker("random_int", min=500, max=5000),
            "totalEnrollments": Faker("random_int", min=1000, max=10000),
        }
        return cls(**kwargs)


class FreeCourseFactory(CourseFactory):
    """Factory for free courses."""

    pricing__isFree = True
    pricing__basePrice = 0.0
    pricing__discountedPrice = None


class PopularCourseFactory(CourseFactory):
    """Factory for popular courses."""

    stats__averageRating = Faker(
        "pyfloat", min_value=4.5, max_value=5.0, right_digits=1
    )
    stats__totalRatings = Faker("random_int", min=500, max=5000)
    stats__totalEnrollments = Faker("random_int", min=1000, max=10000)


__all__ = [
    "CourseFactory",
    "FreeCourseFactory",
    "ModuleFactory",
    "PopularCourseFactory",
]
