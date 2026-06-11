"""Async MongoDB connection management.

Wraps an :class:`AsyncMongoClient` and supports hot reconnection so that the
credential-rotation CronJob can trigger a fresh connection (with the rotated
password) without restarting the pod, aiming for zero downtime.
"""

import logging

from pymongo import AsyncMongoClient

from .config import get_settings

logger = logging.getLogger("newsproxy.db")

HISTORY_COLLECTION = "history"


class MongoManager:
    """Holds the active client and exposes connect/reconnect/ping helpers."""

    def __init__(self) -> None:
        self._client: AsyncMongoClient | None = None
        self._db_name: str | None = None

    async def connect(self) -> None:
        settings = get_settings()
        self._client = AsyncMongoClient(
            settings.mongo_uri,
            serverSelectionTimeoutMS=5000,
        )
        self._db_name = settings.mongo_db
        logger.info("Connected to MongoDB at %s", settings.mongo_host)

    async def reconnect(self) -> None:
        """Open a new connection from fresh settings, then close the old one."""
        old_client = self._client
        await self.connect()
        if old_client is not None:
            await old_client.close()
        logger.info("Reconnected to MongoDB with refreshed credentials")

    async def close(self) -> None:
        if self._client is not None:
            await self._client.close()
            self._client = None

    @property
    def database(self):
        if self._client is None or self._db_name is None:
            raise RuntimeError("MongoDB client is not connected")
        return self._client[self._db_name]

    @property
    def history(self):
        return self.database[HISTORY_COLLECTION]

    async def ping(self) -> None:
        if self._client is None:
            raise RuntimeError("MongoDB client is not connected")
        await self._client.admin.command("ping")


mongo = MongoManager()
