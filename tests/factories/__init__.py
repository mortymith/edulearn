"""
Test data factories for EduLearn MongoDB collections.

This module exports all factory classes for easy import in tests.
"""

from tests.factories.achievement_factory import (
    AchievementFactory,
    CourseCompletionAchievementFactory,
    EarlyBirdAchievementFactory,
    NightOwlAchievementFactory,
    PerfectScoreAchievementFactory,
    QuizMasterAchievementFactory,
    StreakAchieverAchievementFactory,
)
from tests.factories.ai_factory import AIInteractionFactory
from tests.factories.base import BaseFactory
from tests.factories.course_factory import CourseFactory
from tests.factories.enrollment_factory import EnrollmentFactory
from tests.factories.mixins import (
    AuditMixin,
    DeviceAwareMixin,
    SoftDeleteMixin,
    TimestampMixin,
)
from tests.factories.notification_factory import (
    AchievementNotificationFactory,
    CourseUpdateNotificationFactory,
    NotificationFactory,
    PurchaseNotificationFactory,
    ReadNotificationFactory,
    ReminderNotificationFactory,
    SystemAlertNotificationFactory,
    UnreadNotificationFactory,
)
from tests.factories.offline_factory import OfflineContentFactory
from tests.factories.progress_factory import ProgressBucketFactory
from tests.factories.recommendation_factory import RecommendationFactory
from tests.factories.resource_factory import (
    AudioResourceFactory,
    DocumentResourceFactory,
    ExerciseResourceFactory,
    InteractiveResourceFactory,
    PDFResourceFactory,
    QuizResourceFactory,
    ResourceFactory,
    VideoResourceFactory,
)

# Import all factories
from tests.factories.user_factory import UserFactory

__all__ = [
    # Base
    "BaseFactory",
    "TimestampMixin",
    "AuditMixin",
    "SoftDeleteMixin",
    "DeviceAwareMixin",
    # User factories
    "UserFactory",
    # Course factories
    "CourseFactory",
    # Resource factories
    "ResourceFactory",
    "VideoResourceFactory",
    "PDFResourceFactory",
    "QuizResourceFactory",
    "ExerciseResourceFactory",
    "InteractiveResourceFactory",
    "AudioResourceFactory",
    "DocumentResourceFactory",
    # Enrollment factories
    "EnrollmentFactory",
    # Progress factories
    "ProgressBucketFactory",
    # AI factories
    "AIInteractionFactory",
    # Achievement factories
    "AchievementFactory",
    "CourseCompletionAchievementFactory",
    "QuizMasterAchievementFactory",
    "StreakAchieverAchievementFactory",
    "PerfectScoreAchievementFactory",
    "EarlyBirdAchievementFactory",
    "NightOwlAchievementFactory",
    # Recommendation factories
    "RecommendationFactory",
    # Notification factories
    "NotificationFactory",
    "CourseUpdateNotificationFactory",
    "AchievementNotificationFactory",
    "PurchaseNotificationFactory",
    "ReminderNotificationFactory",
    "SystemAlertNotificationFactory",
    "UnreadNotificationFactory",
    "ReadNotificationFactory",
    # Offline content factories
    "OfflineContentFactory",
]
