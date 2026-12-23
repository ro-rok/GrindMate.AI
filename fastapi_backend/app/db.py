from motor.motor_asyncio import AsyncIOMotorClient

from .config import get_settings

_client: AsyncIOMotorClient | None = None


def get_client() -> AsyncIOMotorClient:
    global _client
    if _client is None:
        # tz_aware: dates come back marked as UTC, so clients never read them as local time.
        _client = AsyncIOMotorClient(get_settings().mongodb_uri, tz_aware=True)
    return _client


def get_database():
    return get_client()[get_settings().mongodb_db]
