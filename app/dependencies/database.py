"""
Database dependency using native Async PyMongo (v4.9+).
Connection lifecycle is managed by the FastAPI lifespan in main.py.
"""
from pymongo.asynchronous.database import AsyncDatabase
from fastapi import Request
from app.core.settings import settings

async def get_db(request: Request) -> AsyncDatabase:
    """
    Retrieve AsyncDatabase instance from FastAPI app state.
    Ensures zero-connection-leak architecture and request-scoped DI.
    """
    db = getattr(request.app.state, "db", None)
    if db is None:
        raise RuntimeError("MongoDB connection not established. Ensure lifespan is configured.")
    return db