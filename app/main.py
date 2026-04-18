"""
FastAPI Application Factory & Lifespan Management.
"""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pymongo import AsyncMongoClient

from app.core.exceptions import register_exception_handlers
from app.core.settings import settings
from app.routes import TAG_METADATA, register_routes

logging.basicConfig(level=settings.LOG_LEVEL.value)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Initializing EduLearn API...")
    # Initialize Async PyMongo Client (v4.9+ native async)
    app.state.client = AsyncMongoClient(
        str(settings.MONGODB_URL), **settings.mongodb_connection_kwargs
    )
    # Verify connectivity
    await app.state.client.admin.command("ping")
    app.state.db = app.state.client[settings.MONGODB_DATABASE]
    logger.info("Successfully connected to MongoDB")
    yield
    logger.info("Shutting down EduLearn API...")
    await app.state.client.close()
    logger.info("MongoDB connection closed")


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.APP_NAME,
        version=settings.APP_VERSION,
        description=settings.APP_DESCRIPTION,
        lifespan=lifespan,
        openapi_tags=TAG_METADATA,
    )

    # CORS Middleware
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.ALLOWED_ORIGINS,
        allow_credentials=settings.ALLOW_CREDENTIALS,
        allow_methods=settings.ALLOWED_METHODS,
        allow_headers=settings.ALLOWED_HEADERS,
    )

    # Register Global Exception Handlers
    register_exception_handlers(app)

    # Register Routes
    register_routes(app)

    return app


# Create app instance for uvicorn
app = create_app()
