"""MongoDB connection helper using pymongo."""

from __future__ import annotations

import os
from pymongo import ASCENDING, MongoClient
from pymongo.collection import Collection
from pymongo.database import Database
from pymongo.errors import PyMongoError
from dotenv import load_dotenv

load_dotenv()

_client: MongoClient | None = None


def get_client() -> MongoClient:
    """Return a cached MongoClient configured from the `mongodb_url` env var."""
    global _client
    if _client is not None:
        return _client

    uri = os.getenv("mongodb_url")
    if not uri:
        raise RuntimeError("Environment variable 'mongodb_url' is not set.")

    _client = MongoClient(uri, serverSelectionTimeoutMS=5000)
    return _client


def get_database(db_name: str = "secureops") -> Database:
    """Return the target MongoDB database."""
    return get_client()[db_name]


def ping_database() -> bool:
    """Ping MongoDB and return True if reachable, False otherwise."""
    try:
        get_client().admin.command("ping")
        return True
    except (PyMongoError, RuntimeError):
        return False


def get_users_collection() -> Collection:
    """Return the `users` collection."""
    return get_database()["users"]


def get_chats_collection() -> Collection:
    """Return the `chats` collection."""
    return get_database()["chats"]


def ensure_indexes() -> None:
    """Create required MongoDB indexes if they do not already exist."""
    get_users_collection().create_index([("email", ASCENDING)], unique=True)
    get_chats_collection().create_index(
        [("user_id", ASCENDING), ("thread_id", ASCENDING), ("created_at", ASCENDING)]
    )
