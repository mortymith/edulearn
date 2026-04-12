"""
MongoDB database client, connection management, and base models.
Synchronous MongoDB using PyMongo with connection pooling and retry logic.
"""

import logging
import time
from collections.abc import Generator
from contextlib import contextmanager
from typing import Any

from pymongo import MongoClient
from pymongo.collection import Collection
from pymongo.database import Database
from pymongo.errors import (
    ConnectionFailure,
    OperationFailure,
    PyMongoError,
    ServerSelectionTimeoutError,
)

from .settings import settings

logger = logging.getLogger(__name__)

# MongoDB client singleton
_client: MongoClient | None = None
_database: Database | None = None


def create_mongo_client() -> MongoClient:
    """
    Create synchronous MongoDB client with connection pooling and retry logic.

    Returns:
        MongoClient: Configured MongoDB client

    Raises:
        ConnectionFailure: If connection to MongoDB fails
    """
    try:
        client = MongoClient(
            str(settings.MONGODB_URL), **settings.mongodb_connection_kwargs
        )
        # Verify connection
        client.admin.command("ping")
        logger.info("MongoDB client created successfully")
        return client
    except (ConnectionFailure, ServerSelectionTimeoutError) as e:
        logger.error(f"Failed to create MongoDB client: {e}")
        raise ConnectionFailure(f"Cannot connect to MongoDB: {e}")


def get_client() -> MongoClient:
    """
    Get MongoDB client instance (singleton pattern).

    Returns:
        MongoClient: MongoDB client instance

    Raises:
        ConnectionFailure: If client cannot be initialized
    """
    global _client
    if _client is None:
        _client = create_mongo_client()
    return _client


def get_database() -> Database:
    """
    Get MongoDB database instance.

    Returns:
        Database: MongoDB database instance

    Raises:
        ConnectionFailure: If database cannot be accessed
    """
    global _database
    if _database is None:
        client = get_client()
        _database = client[settings.MONGODB_DATABASE]
        # Verify database access
        _database.command("ping")
        logger.info(f"Connected to database: {settings.MONGODB_DATABASE}")
    return _database


def get_collection(collection_name: str) -> Collection:
    """
    Get MongoDB collection by name.

    Args:
        collection_name: Name of the collection

    Returns:
        Collection: MongoDB collection instance

    Raises:
        ValueError: If collection name is empty
    """
    if not collection_name:
        raise ValueError("Collection name cannot be empty")
    return get_database()[collection_name]


def close_mongo_client() -> None:
    """Close MongoDB client connection gracefully."""
    global _client, _database
    if _client:
        try:
            _client.close()
            logger.info("MongoDB client closed successfully")
        except Exception as e:
            logger.error(f"Error closing MongoDB client: {e}")
        finally:
            _client = None
            _database = None


@contextmanager
def get_db() -> Generator[Database, None, None]:
    """
    Context manager to get MongoDB database instance.
    Ensures proper cleanup of connections.

    Yields:
        Database: MongoDB database instance

    Example:
        with get_db() as db:
            collection = db["users"]
            result = collection.find_one({"_id": user_id})
    """
    db = get_database()
    try:
        yield db
    except PyMongoError as e:
        logger.error(f"Database operation error: {e}")
        raise
    except Exception as e:
        logger.error(f"Unexpected error in database operation: {e}")
        raise


@contextmanager
def get_collection_context(collection_name: str) -> Generator[Collection, None, None]:
    """
    Context manager to get a specific MongoDB collection.

    Args:
        collection_name: Name of the collection

    Yields:
        Collection: MongoDB collection instance

    Example:
        with get_collection_context("users") as collection:
            result = collection.insert_one(user_data)
    """
    collection = get_collection(collection_name)
    try:
        yield collection
    except PyMongoError as e:
        logger.error(f"Collection operation error on '{collection_name}': {e}")
        raise


@contextmanager
def transaction(session_options: dict[str, Any] | None = None) -> Generator:
    """
    Context manager for MongoDB transactions.
    Requires replica set configuration.

    Args:
        session_options: Optional session configuration parameters

    Yields:
        ClientSession: MongoDB client session for transaction

    Raises:
        RuntimeError: If MongoDB is not configured with replica set

    Example:
        with transaction() as session:
            collection1.insert_one(doc1, session=session)
            collection2.insert_one(doc2, session=session)
    """
    client = get_client()
    session = client.start_session(**session_options or {})

    try:
        session.start_transaction()
        yield session
        session.commit_transaction()
        logger.debug("Transaction committed successfully")
    except Exception as e:
        session.abort_transaction()
        logger.error(f"Transaction aborted due to error: {e}")
        raise
    finally:
        session.end_session()


def retry_operation(max_retries: int = 3, delay_ms: int = 100):
    """
    Decorator for retrying database operations on transient failures.

    Args:
        max_retries: Maximum number of retry attempts
        delay_ms: Delay between retries in milliseconds
    """

    def decorator(func):
        def wrapper(*args, **kwargs):
            last_exception = None
            for attempt in range(max_retries):
                try:
                    return func(*args, **kwargs)
                except (ConnectionFailure, ServerSelectionTimeoutError) as e:
                    last_exception = e
                    if attempt < max_retries - 1:
                        wait_time = (
                            delay_ms / 1000 * (2**attempt)
                        )  # Exponential backoff
                        logger.warning(
                            f"Operation failed (attempt {attempt + 1}/{max_retries}): {e}. "
                            f"Retrying in {wait_time}s"
                        )
                        time.sleep(wait_time)
                    else:
                        logger.error(
                            f"Operation failed after {max_retries} attempts: {e}"
                        )
            raise last_exception

        return wrapper

    return decorator


def check_database_health() -> dict[str, Any]:
    """
    Comprehensive health check for MongoDB.

    Returns:
        Dict with health status, latency, and server info
    """
    start_time = time.time()

    try:
        client = get_client()
        db = get_database()

        # Check server status
        server_info = client.server_info()

        # Ping database
        db.command("ping")
        latency_ms = int((time.time() - start_time) * 1000)

        # Check replica set status (if applicable)
        replica_set_status = None
        try:
            replica_set_status = client.admin.command("replSetGetStatus")
        except OperationFailure:
            replica_set_status = "Not a replica set member"

        return {
            "status": "up",
            "latency_ms": latency_ms,
            "server_version": server_info.get("version"),
            "server_id": server_info.get("processId"),
            "replica_set": replica_set_status,
            "error": None,
        }
    except Exception as e:
        logger.error(f"MongoDB health check failed: {e}")
        return {
            "status": "down",
            "latency_ms": None,
            "server_version": None,
            "server_id": None,
            "replica_set": None,
            "error": str(e),
        }


def get_database_stats() -> dict[str, Any]:
    """
    Get database statistics.

    Returns:
        Dictionary with database statistics
    """
    db = get_database()

    try:
        stats = db.command("dbStats")
        logger.debug("Retrieved database statistics")
        return stats
    except PyMongoError as e:
        logger.error(f"Failed to get database statistics: {e}")
        raise


def get_collection_stats(collection_name: str) -> dict[str, Any]:
    """
    Get collection statistics.

    Args:
        collection_name: Name of the collection

    Returns:
        Dictionary with collection statistics
    """
    db = get_database()
    collection = get_collection(collection_name)

    try:
        stats = db.command("collStats", collection_name)
        logger.debug(f"Retrieved statistics for '{collection_name}'")
        return stats
    except PyMongoError as e:
        logger.error(
            f"Failed to get collection statistics for '{collection_name}': {e}"
        )
        raise


def init_db() -> None:
    """
    Initialize database connection and verify connectivity.
    Called during application startup.
    """
    try:
        global _client, _database
        if _client is None:
            _client = create_mongo_client()
            logger.info(f"MongoDB connected: {settings.MONGODB_URL}")

        if _database is None:
            _database = _client[settings.MONGODB_DATABASE]
            # Verify connection
            _database.command("ping")
            logger.info(f"Database '{settings.MONGODB_DATABASE}' initialized")
    except Exception as e:
        logger.error(f"Failed to initialize database: {e}")
        raise RuntimeError(f"Database initialization failed: {e}")


def close_db() -> None:
    """
    Close database connections gracefully.
    Called during application shutdown.
    """
    close_mongo_client()
