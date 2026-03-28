"""
Unit tests for RepositoryFactory.

Tests the factory pattern implementation for creating and managing
repository instances, including caching, initialization, and error handling.

Test classes
────────────
TestRepositoryFactoryInitialization - factory.__init__, registry structure
TestRepositoryRetrieval             - get(), caching, unknown name, kwargs
TestRepositoryProperties            - all ten convenience @property accessors
TestRepositoryCacheManagement       - clear_cache(), get_all()
TestGlobalFactoryFunctions          - get_repository_factory(),
                                      init_repository_factory()
TestRepositoryInstantiation         - factory creates correct repo types
TestFactoryEdgeCases                - None name, empty string, None db,
                                      multiple factories
TestFactoryConcurrency              - async concurrent access via asyncio.gather
"""

import asyncio
from unittest.mock import MagicMock, Mock, patch

import pytest
from app.repositories.achievements import AchievementRepository
from app.repositories.ai_interactions import AIInteractionRepository
from app.repositories.courses import CourseRepository
from app.repositories.enrollments import EnrollmentRepository
from app.repositories.factories import (
    RepositoryFactory,
    get_repository_factory,
    init_repository_factory,
)
from app.repositories.notifications import NotificationRepository
from app.repositories.offline_content import OfflineContentRepository
from app.repositories.progress import ProgressBucketRepository
from app.repositories.recommendations import RecommendationRepository
from app.repositories.resources import ResourceRepository
from app.repositories.users import UserRepository
from pymongo import database

# ──────────────────────────────────────────────────────────────────────────────
# TestRepositoryFactoryInitialization
# ──────────────────────────────────────────────────────────────────────────────


class TestRepositoryFactoryInitialization:
    """Tests for factory initialization."""

    def test_init_with_valid_db(self, mock_db):
        """Test factory initialization with valid database."""
        factory = RepositoryFactory(mock_db)

        assert factory.db == mock_db
        assert factory._instances == {}
        assert len(factory._repositories) > 0

    def test_init_creates_empty_cache(self, repository_factory):
        """Test that factory starts with empty cache."""
        assert repository_factory._instances == {}

    def test_factory_registry_contains_all_repositories(self, repository_factory):
        """Test that registry contains all repository types."""
        expected_repos = [
            "users",
            "courses",
            "resources",
            "enrollments",
            "progress_buckets",
            "ai_interactions",
            "achievements",
            "recommendations",
            "notifications",
            "offline_content",
        ]

        for repo_name in expected_repos:
            assert repo_name in repository_factory._repositories

    def test_factory_registry_contains_exactly_ten_repositories(
        self, repository_factory
    ):
        """Test that registry has exactly ten repository types registered."""
        assert len(repository_factory._repositories) == 10

    def test_factory_registry_maps_to_correct_classes(self, repository_factory):
        """Test that registry maps names to correct repository classes."""
        assert repository_factory._repositories["users"] == UserRepository
        assert repository_factory._repositories["courses"] == CourseRepository
        assert repository_factory._repositories["resources"] == ResourceRepository
        assert repository_factory._repositories["enrollments"] == EnrollmentRepository
        assert (
            repository_factory._repositories["progress_buckets"]
            == ProgressBucketRepository
        )
        assert (
            repository_factory._repositories["ai_interactions"]
            == AIInteractionRepository
        )
        assert repository_factory._repositories["achievements"] == AchievementRepository
        assert (
            repository_factory._repositories["recommendations"]
            == RecommendationRepository
        )
        assert (
            repository_factory._repositories["notifications"] == NotificationRepository
        )
        assert (
            repository_factory._repositories["offline_content"]
            == OfflineContentRepository
        )

    def test_factory_db_attribute_set_correctly(self, mock_db):
        """Test that factory stores the db reference exactly."""
        factory = RepositoryFactory(mock_db)
        assert factory.db is mock_db

    def test_factory_instances_dict_is_independent_per_factory(self, mock_db):
        """Test that two factories each have their own independent instance cache."""
        f1 = RepositoryFactory(mock_db)
        f2 = RepositoryFactory(mock_db)
        assert f1._instances is not f2._instances


# ──────────────────────────────────────────────────────────────────────────────
# TestRepositoryRetrieval
# ──────────────────────────────────────────────────────────────────────────────


class TestRepositoryRetrieval:
    """Tests for getting repository instances."""

    def test_get_existing_repository(self, repository_factory):
        """Test getting a repository by name."""
        mock_user_repo = Mock(return_value=Mock())
        with patch.dict(repository_factory._repositories, {"users": mock_user_repo}):
            mock_instance = mock_user_repo.return_value

            repo = repository_factory.get("users")

            assert repo is mock_instance
            mock_user_repo.assert_called_once_with(repository_factory.db)

    def test_get_repository_caches_instance(self, repository_factory):
        """Test that repository instances are cached after first creation."""
        mock_user_repo = Mock(return_value=Mock())
        with patch.dict(repository_factory._repositories, {"users": mock_user_repo}):
            repo1 = repository_factory.get("users")
            repo2 = repository_factory.get("users")

            assert repo1 is repo2
            assert mock_user_repo.call_count == 1

    def test_get_different_repositories(self, repository_factory):
        """Test getting different repository types returns distinct instances."""
        mock_user = Mock()
        mock_course = Mock()
        mock_user_repo = Mock(return_value=mock_user)
        MockCourseRepo = Mock(return_value=mock_course)
        with patch.dict(
            repository_factory._repositories,
            {"users": mock_user_repo, "courses": MockCourseRepo},
        ):
            user_repo = repository_factory.get("users")
            course_repo = repository_factory.get("courses")

            assert user_repo is mock_user
            assert course_repo is mock_course
            assert user_repo is not course_repo

    def test_get_with_additional_kwargs(self, repository_factory):
        """Test getting repository with additional constructor arguments."""
        mock_user_repo = Mock(return_value=Mock())
        with patch.dict(repository_factory._repositories, {"users": mock_user_repo}):
            repository_factory.get("users", enable_audit=False, custom_arg=True)

            mock_user_repo.assert_called_once_with(
                repository_factory.db,
                enable_audit=False,
                custom_arg=True,
            )

    def test_get_unknown_repository_raises_error(self, repository_factory):
        """Test getting unknown repository raises ValueError."""
        with pytest.raises(ValueError) as exc_info:
            repository_factory.get("unknown_repository")

        assert "Unknown repository: unknown_repository" in str(exc_info.value)

    def test_get_repository_uses_factory_db_connection(self, mock_db):
        """Test that repositories are initialised with the factory's database."""
        factory = RepositoryFactory(mock_db)
        mock_user_repo = Mock(return_value=Mock())
        with patch.dict(factory._repositories, {"users": mock_user_repo}):
            factory.get("users")

            mock_user_repo.assert_called_once_with(mock_db)

    def test_get_stores_instance_in_cache(self, repository_factory):
        """Test that get() adds the created instance to _instances."""
        with patch.dict(
            repository_factory._repositories, {"users": Mock(return_value=Mock())}
        ):
            repository_factory.get("users")

            assert "users" in repository_factory._instances

    def test_get_all_ten_repository_names(self, repository_factory):
        """Test that all ten registered names can be retrieved via get()."""
        for name in repository_factory._repositories:
            instance = repository_factory.get(name)
            assert instance is not None


# ──────────────────────────────────────────────────────────────────────────────
# TestRepositoryProperties
# ──────────────────────────────────────────────────────────────────────────────


class TestRepositoryProperties:
    """Tests for convenience property accessors."""

    def test_users_property(self, repository_factory):
        """Test users property delegates to get('users')."""
        with patch.object(repository_factory, "get") as mock_get:
            mock_get.return_value = Mock()
            result = repository_factory.users
            mock_get.assert_called_once_with("users")
            assert result == mock_get.return_value

    def test_courses_property(self, repository_factory):
        """Test courses property delegates to get('courses')."""
        with patch.object(repository_factory, "get") as mock_get:
            mock_get.return_value = Mock()
            result = repository_factory.courses
            mock_get.assert_called_once_with("courses")
            assert result == mock_get.return_value

    def test_resources_property(self, repository_factory):
        """Test resources property delegates to get('resources')."""
        with patch.object(repository_factory, "get") as mock_get:
            mock_get.return_value = Mock()
            result = repository_factory.resources
            mock_get.assert_called_once_with("resources")
            assert result == mock_get.return_value

    def test_enrollments_property(self, repository_factory):
        """Test enrollments property delegates to get('enrollments')."""
        with patch.object(repository_factory, "get") as mock_get:
            mock_get.return_value = Mock()
            result = repository_factory.enrollments
            mock_get.assert_called_once_with("enrollments")
            assert result == mock_get.return_value

    def test_progress_property(self, repository_factory):
        """Test progress property delegates to get('progress_buckets')."""
        with patch.object(repository_factory, "get") as mock_get:
            mock_get.return_value = Mock()
            result = repository_factory.progress
            mock_get.assert_called_once_with("progress_buckets")
            assert result == mock_get.return_value

    def test_ai_property(self, repository_factory):
        """Test ai property delegates to get('ai_interactions')."""
        with patch.object(repository_factory, "get") as mock_get:
            mock_get.return_value = Mock()
            result = repository_factory.ai
            mock_get.assert_called_once_with("ai_interactions")
            assert result == mock_get.return_value

    def test_achievements_property(self, repository_factory):
        """Test achievements property delegates to get('achievements')."""
        with patch.object(repository_factory, "get") as mock_get:
            mock_get.return_value = Mock()
            result = repository_factory.achievements
            mock_get.assert_called_once_with("achievements")
            assert result == mock_get.return_value

    def test_recommendations_property(self, repository_factory):
        """Test recommendations property delegates to get('recommendations')."""
        with patch.object(repository_factory, "get") as mock_get:
            mock_get.return_value = Mock()
            result = repository_factory.recommendations
            mock_get.assert_called_once_with("recommendations")
            assert result == mock_get.return_value

    def test_notifications_property(self, repository_factory):
        """Test notifications property delegates to get('notifications')."""
        with patch.object(repository_factory, "get") as mock_get:
            mock_get.return_value = Mock()
            result = repository_factory.notifications
            mock_get.assert_called_once_with("notifications")
            assert result == mock_get.return_value

    def test_offline_property(self, repository_factory):
        """Test offline property delegates to get('offline_content')."""
        with patch.object(repository_factory, "get") as mock_get:
            mock_get.return_value = Mock()
            result = repository_factory.offline
            mock_get.assert_called_once_with("offline_content")
            assert result == mock_get.return_value

    @pytest.mark.parametrize(
        "prop_name,expected_key",
        [
            ("users", "users"),
            ("courses", "courses"),
            ("resources", "resources"),
            ("enrollments", "enrollments"),
            ("progress", "progress_buckets"),
            ("ai", "ai_interactions"),
            ("achievements", "achievements"),
            ("recommendations", "recommendations"),
            ("notifications", "notifications"),
            ("offline", "offline_content"),
        ],
    )
    def test_all_properties_delegate_to_correct_key(
        self, repository_factory, prop_name, expected_key
    ):
        """Test that every property delegates to the correct registry key."""
        with patch.object(repository_factory, "get") as mock_get:
            mock_get.return_value = Mock()
            getattr(repository_factory, prop_name)
            mock_get.assert_called_once_with(expected_key)


# ──────────────────────────────────────────────────────────────────────────────
# TestRepositoryCacheManagement
# ──────────────────────────────────────────────────────────────────────────────


class TestRepositoryCacheManagement:
    """Tests for cache management functionality."""

    def test_clear_cache(self, repository_factory):
        """Test clearing the repository cache removes all cached instances."""
        with patch.dict(
            repository_factory._repositories,
            {"users": Mock(return_value=Mock()), "courses": Mock(return_value=Mock())},
        ):
            repository_factory.get("users")
            repository_factory.get("courses")

            assert len(repository_factory._instances) == 2

            repository_factory.clear_cache()

            assert repository_factory._instances == {}

    def test_clear_cache_allows_fresh_creation(self, repository_factory):
        """Test that after clear_cache, the next get() creates a new instance."""
        mock_user_repo = Mock(side_effect=[Mock(name="first"), Mock(name="second")])
        with patch.dict(repository_factory._repositories, {"users": mock_user_repo}):
            repo1 = repository_factory.get("users")
            repository_factory.clear_cache()
            repo2 = repository_factory.get("users")

            assert mock_user_repo.call_count == 2
            assert repo1 is not repo2

    def test_get_all_repositories(self, repository_factory):
        """Test getting all repository instances at once."""
        all_repos = repository_factory.get_all()

        assert len(all_repos) >= 3
        assert "users" in all_repos
        assert "courses" in all_repos
        assert "resources" in all_repos

    def test_get_all_returns_all_ten_repositories(self, repository_factory):
        """Test that get_all() returns all ten registered repositories."""
        all_repos = repository_factory.get_all()

        assert len(all_repos) == len(repository_factory._repositories)

    def test_get_all_returns_cached_instances(self, repository_factory):
        """Test that get_all() returns previously cached instances."""
        repo1 = repository_factory.get("users")
        all_repos = repository_factory.get_all()

        assert all_repos["users"] is repo1

    def test_get_all_returns_copy_not_reference(self, repository_factory):
        """Test that get_all() returns a copy of the cache, not the cache itself."""
        all_repos = repository_factory.get_all()

        all_repos["fake"] = Mock()

        assert "fake" not in repository_factory._instances


# ──────────────────────────────────────────────────────────────────────────────
# TestGlobalFactoryFunctions
# ──────────────────────────────────────────────────────────────────────────────


class TestGlobalFactoryFunctions:
    """Tests for global factory functions."""

    def test_init_repository_factory(self, mock_db):
        """Test initializing global factory sets _default_factory."""
        import app.repositories.factories as fmod

        factory = init_repository_factory(mock_db)

        assert factory is not None
        assert factory.db == mock_db
        assert fmod._default_factory is factory

    def test_get_repository_factory_without_init(self):
        """Test getting factory before initialization raises ValueError."""
        with pytest.raises(ValueError) as exc_info:
            get_repository_factory()

        assert "Database connection required" in str(exc_info.value)

    def test_get_repository_factory_with_db(self, mock_db):
        """Test getting factory with explicit database creates and returns one."""
        factory = get_repository_factory(mock_db)

        assert factory is not None
        assert factory.db == mock_db

    def test_get_repository_factory_after_init(self, mock_db):
        """Test that get_repository_factory() returns the same instance after init."""
        init_factory = init_repository_factory(mock_db)
        get_factory = get_repository_factory()

        assert get_factory is init_factory

    def test_init_repository_factory_returns_factory_instance(self, mock_db):
        """Test that init_repository_factory returns a RepositoryFactory."""
        factory = init_repository_factory(mock_db)

        assert isinstance(factory, RepositoryFactory)

    def test_init_repository_factory_overwrites_existing(self, mock_db):
        """Test that calling init_repository_factory twice replaces the factory."""
        import app.repositories.factories as fmod

        db2 = MagicMock(spec=database.Database)
        db2.name = "second_db"

        factory1 = init_repository_factory(mock_db)
        factory2 = init_repository_factory(db2)

        assert fmod._default_factory is factory2
        assert factory2 is not factory1

    def test_get_repository_factory_without_db_after_init_returns_cached(self, mock_db):
        """Test that get_repository_factory() with no args returns cached factory."""
        init_repository_factory(mock_db)

        factory_a = get_repository_factory()
        factory_b = get_repository_factory()

        assert factory_a is factory_b


# ──────────────────────────────────────────────────────────────────────────────
# TestRepositoryInstantiation
# ──────────────────────────────────────────────────────────────────────────────


class TestRepositoryInstantiation:
    """Tests for actual repository instantiation."""

    @pytest.mark.parametrize(
        "repo_name,repo_class",
        [
            ("users", UserRepository),
            ("courses", CourseRepository),
            ("resources", ResourceRepository),
            ("enrollments", EnrollmentRepository),
            ("progress_buckets", ProgressBucketRepository),
            ("ai_interactions", AIInteractionRepository),
            ("achievements", AchievementRepository),
            ("recommendations", RecommendationRepository),
            ("notifications", NotificationRepository),
            ("offline_content", OfflineContentRepository),
        ],
    )
    def test_creates_correct_repository_type(self, mock_db, repo_name, repo_class):
        """Test that the factory creates a repository of the correct type."""
        factory = RepositoryFactory(mock_db)
        mock_instance = Mock(spec=repo_class)
        mock_repo = Mock(return_value=mock_instance)
        with patch.dict(factory._repositories, {repo_name: mock_repo}):
            repo = factory.get(repo_name)

            assert repo is mock_instance
            mock_repo.assert_called_once_with(mock_db)

    def test_creates_user_repository(self, mock_db):
        """Test creating actual UserRepository."""
        factory = RepositoryFactory(mock_db)

        mock_user_instance = Mock()
        mock_user_class = Mock(return_value=mock_user_instance)
        with patch.dict(factory._repositories, {"users": mock_user_class}):
            repo = factory.get("users")

            assert repo is mock_user_instance
            mock_user_class.assert_called_once_with(mock_db)

    def test_creates_course_repository(self, mock_db):
        """Test creating actual CourseRepository."""
        factory = RepositoryFactory(mock_db)

        mock_course_repo = Mock()
        with patch.dict(
            factory._repositories, {"courses": Mock(return_value=mock_course_repo)}
        ):
            repo = factory.get("courses")

            assert repo is mock_course_repo

    def test_creates_resource_repository(self, mock_db):
        """Test creating actual ResourceRepository."""
        factory = RepositoryFactory(mock_db)

        mock_resource_repo = Mock()
        with patch.dict(
            factory._repositories, {"resources": Mock(return_value=mock_resource_repo)}
        ):
            repo = factory.get("resources")

            assert repo is mock_resource_repo

    def test_creates_enrollment_repository(self, mock_db):
        """Test creating actual EnrollmentRepository."""
        factory = RepositoryFactory(mock_db)

        mock_enrollment_repo = Mock()
        with patch.dict(
            factory._repositories,
            {"enrollments": Mock(return_value=mock_enrollment_repo)},
        ):
            repo = factory.get("enrollments")

            assert repo is mock_enrollment_repo

    def test_creates_progress_repository(self, mock_db):
        """Test creating actual ProgressBucketRepository."""
        factory = RepositoryFactory(mock_db)

        mock_progress_repo = Mock()
        with patch.dict(
            factory._repositories,
            {"progress_buckets": Mock(return_value=mock_progress_repo)},
        ):
            repo = factory.get("progress_buckets")

            assert repo is mock_progress_repo

    def test_creates_ai_repository(self, mock_db):
        """Test creating actual AIInteractionRepository."""
        factory = RepositoryFactory(mock_db)

        mock_ai_repo = Mock()
        with patch.dict(
            factory._repositories, {"ai_interactions": Mock(return_value=mock_ai_repo)}
        ):
            repo = factory.get("ai_interactions")

            assert repo is mock_ai_repo

    def test_creates_achievements_repository(self, mock_db):
        """Test creating actual AchievementRepository."""
        factory = RepositoryFactory(mock_db)

        mock_repo = Mock()
        with patch.dict(
            factory._repositories, {"achievements": Mock(return_value=mock_repo)}
        ):
            repo = factory.get("achievements")

            assert repo is mock_repo

    def test_creates_recommendations_repository(self, mock_db):
        """Test creating actual RecommendationRepository."""
        factory = RepositoryFactory(mock_db)

        mock_repo = Mock()
        with patch.dict(
            factory._repositories, {"recommendations": Mock(return_value=mock_repo)}
        ):
            repo = factory.get("recommendations")

            assert repo is mock_repo

    def test_creates_notifications_repository(self, mock_db):
        """Test creating actual NotificationRepository."""
        factory = RepositoryFactory(mock_db)

        mock_repo = Mock()
        with patch.dict(
            factory._repositories, {"notifications": Mock(return_value=mock_repo)}
        ):
            repo = factory.get("notifications")

            assert repo is mock_repo

    def test_creates_offline_content_repository(self, mock_db):
        """Test creating actual OfflineContentRepository."""
        factory = RepositoryFactory(mock_db)

        mock_repo = Mock()
        with patch.dict(
            factory._repositories, {"offline_content": Mock(return_value=mock_repo)}
        ):
            repo = factory.get("offline_content")

            assert repo is mock_repo


# ──────────────────────────────────────────────────────────────────────────────
# TestFactoryEdgeCases
# ──────────────────────────────────────────────────────────────────────────────


class TestFactoryEdgeCases:
    """Tests for edge cases and error conditions."""

    def test_get_with_none_name(self, repository_factory):
        """Test getting repository with None name raises ValueError."""
        with pytest.raises((ValueError, KeyError, TypeError)):
            repository_factory.get(None)

    def test_get_with_empty_string(self, repository_factory):
        """Test getting repository with empty string raises ValueError."""
        with pytest.raises(ValueError):
            repository_factory.get("")

    def test_get_with_whitespace_name(self, repository_factory):
        """Test getting repository with whitespace-only name raises ValueError."""
        with pytest.raises(ValueError):
            repository_factory.get("   ")

    def test_factory_with_none_db_raises(self):
        """Test creating factory with None database raises an error."""
        with pytest.raises((AttributeError, TypeError)):
            RepositoryFactory(None)

    def test_multiple_factories_different_db(self, mock_db):
        """Test creating multiple factories with different databases."""
        db2 = MagicMock(spec=database.Database)
        db2.name = "another_db"

        factory1 = RepositoryFactory(mock_db)
        factory2 = RepositoryFactory(db2)

        assert factory1.db is mock_db
        assert factory2.db is db2
        assert factory1 is not factory2

    def test_multiple_factories_caches_are_independent(self, mock_db):
        """Test that two factories do not share the same instance cache."""
        db2 = MagicMock(spec=database.Database)
        db2.name = "another_db"

        factory1 = RepositoryFactory(mock_db)
        factory2 = RepositoryFactory(db2)

        factory1.get("users")

        assert "users" in factory1._instances
        assert "users" not in factory2._instances

    def test_get_all_with_empty_cache_creates_all(self, repository_factory):
        """Test get_all() with an empty cache creates all repositories."""
        all_repos = repository_factory.get_all()

        assert len(all_repos) == len(repository_factory._repositories)

    def test_clear_cache_does_not_affect_registry(self, repository_factory):
        """Test that clear_cache() does not remove entries from the class registry."""
        original_registry = dict(repository_factory._repositories)

        repository_factory.get("users")
        repository_factory.clear_cache()

        assert repository_factory._repositories == original_registry

    def test_get_after_clear_cache_creates_new_instance(self, repository_factory):
        """Test that getting a repo after cache clear produces a brand-new instance."""
        mock_user_repo = Mock(side_effect=[Mock(name="first"), Mock(name="second")])
        with patch.dict(repository_factory._repositories, {"users": mock_user_repo}):
            first = repository_factory.get("users")
            repository_factory.clear_cache()
            second = repository_factory.get("users")

            assert first is not second
            assert mock_user_repo.call_count == 2


# ──────────────────────────────────────────────────────────────────────────────
# TestFactoryConcurrency
# ──────────────────────────────────────────────────────────────────────────────


class TestFactoryConcurrency:
    """Tests for concurrency scenarios."""

    @pytest.mark.asyncio
    async def test_concurrent_repository_access(self, repository_factory):
        """Test concurrent access to the same repository returns the same instance."""
        mock_user_repo = Mock(return_value=Mock())
        with patch.dict(repository_factory._repositories, {"users": mock_user_repo}):

            async def get_repo():
                return repository_factory.get("users")

            repos = await asyncio.gather(get_repo(), get_repo(), get_repo(), get_repo())

            assert all(repo is repos[0] for repo in repos)
            assert mock_user_repo.call_count == 1

    @pytest.mark.asyncio
    async def test_concurrent_different_repositories(self, repository_factory):
        """Test concurrent access to different repositories."""
        mock_user = Mock()
        mock_course = Mock()
        with patch.dict(
            repository_factory._repositories,
            {
                "users": Mock(return_value=mock_user),
                "courses": Mock(return_value=mock_course),
            },
        ):

            async def get_user():
                return repository_factory.get("users")

            async def get_course():
                return repository_factory.get("courses")

            user_repos, course_repos = await asyncio.gather(
                asyncio.gather(get_user(), get_user()),
                asyncio.gather(get_course(), get_course()),
            )

            assert user_repos[0] is user_repos[1]
            assert course_repos[0] is course_repos[1]
            assert user_repos[0] is not course_repos[0]

    @pytest.mark.asyncio
    async def test_concurrent_access_does_not_create_duplicate_instances(
        self, repository_factory
    ):
        """Test that concurrent calls never create more than one instance per repo."""
        MockAchRepo = Mock(return_value=Mock())
        with patch.dict(
            repository_factory._repositories, {"achievements": MockAchRepo}
        ):

            async def get_ach():
                return repository_factory.get("achievements")

            results = await asyncio.gather(*[get_ach() for _ in range(10)])

            assert MockAchRepo.call_count == 1
            assert all(r is results[0] for r in results)
