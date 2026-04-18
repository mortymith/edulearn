"""
Service layer dependency factories.
"""
from fastapi import Depends
from pymongo.asynchronous.database import AsyncDatabase
from app.repositories.users import UserRepository
from app.repositories.resources import ResourceRepository
from app.repositories.ai_interactions import AIInteractionRepository
from app.repositories.resources import ResourceRepository
from app.repositories.enrollments import EnrollmentRepository
from app.repositories.courses import CourseRepository
from app.repositories.enrollments import EnrollmentRepository
from app.services.auth_service import AuthService
from app.services.resource_service import ResourceService
from app.services.user_service import UserService
from app.services.ai_service import AIService
from app.services.course_service import CourseService
from app.services.admin_service import AdminService
from app.services.health_service import HealthService


from app.dependencies.database import get_db

async def get_resource_repo(
    db: AsyncDatabase = Depends(get_db)
) -> ResourceRepository:
    """
    Dependency injection for ResourceRepository.
    Used for direct admin operations on resources.
    """
    return ResourceRepository(db)

async def get_auth_service(db: AsyncDatabase = Depends(get_db)) -> AuthService:
    """Injects AuthService with UserRepository and AsyncDatabase."""
    return AuthService(UserRepository(db))

async def get_user_service(db: AsyncDatabase = Depends(get_db)) -> AuthService:
    """Injects AuthService with UserRepository and AsyncDatabase."""
    return UserService(UserRepository(db))


async def get_health_service(
    db: AsyncDatabase =  Depends(get_db)
) -> HealthService:
    """Dependency injection for HealthService (Health tag)."""
    return HealthService(db)

async def get_resource_service(
    db: AsyncDatabase = Depends(get_db)
) -> ResourceService:
    """
    Dependency injection for ResourceService (Resources tag).
    Composes ResourceRepository, EnrollmentRepository, and UserRepository.
    """
    
    return ResourceService(
        resource_repo=ResourceRepository(db),
        enrollment_repo=EnrollmentRepository(db),
        user_repo=UserRepository(db)
    )

# Router-level factory
async def get_ai_service(db: AsyncDatabase = Depends(get_db)) -> AIService:
    return AIService(
        ai_repo=AIInteractionRepository(db),
        resource_repo=ResourceRepository(db)
    )

async def get_course_service(
    db: AsyncDatabase=Depends(get_db)
) -> CourseService:
    """
    Dependency injection for CourseService (Courses tag).
    Composes CourseRepository and EnrollmentRepository for context enrichment.
    """

    return CourseService(
        course_repo=CourseRepository(db),
        enrollment_repo=EnrollmentRepository(db),
    )


async def get_admin_service(
    db: AsyncDatabase = Depends(get_db)
) -> AdminService:
    """
    Dependency injection for AdminService (Admin tag).
    Composes required analytics/repositories from AsyncDatabase.
    """
    # Adjust import/path if your pre-generated AdminService has different repo dependencies
    return AdminService(db)