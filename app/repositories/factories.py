"""
Repository factory for centralized repository creation and management.
"""

import logging
from typing import Any, ClassVar

from pymongo import database

from .achievements import AchievementRepository
from .ai_interactions import AIInteractionRepository
from .courses import CourseRepository
from .enrollments import EnrollmentRepository
from .notifications import NotificationRepository
from .offline_content import OfflineContentRepository
from .progress import ProgressBucketRepository
from .recommendations import RecommendationRepository
from .resources import ResourceRepository
from .users import UserRepository

logger = logging.getLogger(__name__)


class RepositoryFactory:
    """
    Factory for creating and caching repository instances.

    This ensures each repository is created once per database connection
    and provides easy access to all repositories.
    """

    # Registry of repository classes
    _repositories: ClassVar[dict[str, type]] = {
        "users": UserRepository,
        "courses": CourseRepository,
        "resources": ResourceRepository,
        "enrollments": EnrollmentRepository,
        "progress_buckets": ProgressBucketRepository,
        "ai_interactions": AIInteractionRepository,
        "achievements": AchievementRepository,
        "recommendations": RecommendationRepository,
        "notifications": NotificationRepository,
        "offline_content": OfflineContentRepository,
    }

    def __init__(self, db: database.Database):
        """
        Initialize factory with database connection.

        Args:
            db: MongoDB database instance
        """
        self.db = db
        self._instances: dict[str, Any] = {}
        logger.info(f"Initialized repository factory for database: {db.name}")

    def get(self, name: str, **kwargs) -> Any:
        """
        Get a repository instance by name.

        Args:
            name: Repository name (e.g., 'users', 'courses')
            **kwargs: Additional arguments to pass to repository constructor

        Returns:
            Repository instance

        Raises:
            ValueError: If repository name is unknown
        """
        if name not in self._instances:
            if name not in self._repositories:
                raise ValueError(f"Unknown repository: {name}")

            repo_class = self._repositories[name]
            self._instances[name] = repo_class(self.db, **kwargs)
            logger.debug(f"Created {name} repository")

        return self._instances[name]

    # Convenience properties for common repositories
    @property
    def users(self) -> UserRepository:
        """Get users repository."""
        return self.get("users")

    @property
    def courses(self) -> CourseRepository:
        """Get courses repository."""
        return self.get("courses")

    @property
    def resources(self) -> "ResourceRepository":
        """Get resources repository."""
        return self.get("resources")

    @property
    def enrollments(self) -> EnrollmentRepository:
        """Get enrollments repository."""
        return self.get("enrollments")

    @property
    def progress(self) -> ProgressBucketRepository:
        """Get progress buckets repository."""
        return self.get("progress_buckets")

    @property
    def ai(self) -> AIInteractionRepository:
        """Get AI interactions repository."""
        return self.get("ai_interactions")

    @property
    def achievements(self) -> AchievementRepository:
        """Get achievements repository."""
        return self.get("achievements")

    @property
    def recommendations(self) -> RecommendationRepository:
        """Get recommendations repository."""
        return self.get("recommendations")

    @property
    def notifications(self) -> NotificationRepository:
        """Get notifications repository."""
        return self.get("notifications")

    @property
    def offline(self) -> OfflineContentRepository:
        """Get offline content repository."""
        return self.get("offline_content")

    def clear_cache(self):
        """Clear all cached repository instances."""
        self._instances.clear()
        logger.debug("Cleared repository cache")

    def get_all(self) -> dict[str, Any]:
        """Get all repository instances."""
        for name in self._repositories:
            self.get(name)  # This will create if not exists
        return self._instances.copy()


# Global factory instance (optional)
_default_factory: RepositoryFactory | None = None


def get_repository_factory(db: database.Database | None = None) -> RepositoryFactory:
    """
    Get or create the default repository factory.

    Args:
        db: MongoDB database instance (required if factory not initialized)

    Returns:
        RepositoryFactory instance
    """
    global _default_factory

    if _default_factory is None:
        if db is None:
            raise ValueError("Database connection required to initialize factory")
        _default_factory = RepositoryFactory(db)

    return _default_factory


def init_repository_factory(db: database.Database) -> RepositoryFactory:
    """
    Initialize the default repository factory.

    Args:
        db: MongoDB database instance

    Returns:
        RepositoryFactory instance
    """
    global _default_factory
    _default_factory = RepositoryFactory(db)
    return _default_factory
