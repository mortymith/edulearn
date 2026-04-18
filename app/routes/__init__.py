# app/routes/v1/__init__.py
"""Version 1 Router Exports and registry"""

from fastapi import APIRouter, FastAPI

from .admin import router as admin

# from .progress import router as progress
# from .recommendations import router as recommendations
# from .purchases import router as purchases
from .ai_assistance import router as ai_assistance
from .auth import router as auth
from .courses import router as courses
from .health import router as health
from .resources import router as resources

# from .webhooks import router as webhooks
from .users import router as users

TAG_METADATA = [
    {
        "name": "Authentication",
        "description": "User authentication and account management endpoints",
        "externalDocs": {"url": "https://docs.edulearn.com/auth"},
    },
    {"name": "Users", "description": "User profile and account management"},
    {"name": "Resources", "description": "Educational resource management and access"},
    {
        "name": "AI Assistance",
        "description": "AI-powered query assistance for learning materials",
    },
    {"name": "Courses", "description": "Course management and enrollment"},
    {"name": "Purchases", "description": "In-app purchase and transaction management"},
    {"name": "Progress", "description": "User learning progress tracking"},
    {"name": "Recommendations", "description": "Course and resource recommendations"},
    {
        "name": "Admin",
        "description": "Administrative functions and analytics",
        "x-roles": ["admin", "content_manager"],
    },
    {"name": "Health", "description": "API health and monitoring endpoints"},
    {
        "name": "Webhooks",
        "description": "Webhook endpoints for event notifications",
        "externalDocs": {"url": "https://docs.edulearn.com/webhooks"},
    },
]

api_v1 = APIRouter(prefix="/v1")


def register_routes(app: FastAPI) -> None:
    """Register all versioned routers with the FastAPI application."""
    api_v1.include_router(auth)
    api_v1.include_router(health)
    # api_v1.include_router(webhooks)
    api_v1.include_router(users)
    api_v1.include_router(resources)
    api_v1.include_router(courses)
    # api_v1.include_router(progress)
    # api_v1.include_router(recommendations)
    # api_v1.include_router(purchases)
    api_v1.include_router(ai_assistance)
    api_v1.include_router(admin)
    app.include_router(api_v1)


__all__ = [
    "TAG_METADATA",
    "auth",
    # "health", "webhooks", "users", "resources",
    # "courses", "progress", "recommendations", "purchases",
    # "ai_assistance", "admin"
]
