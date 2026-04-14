import os
from urllib.parse import urlparse

from dotenv import load_dotenv
from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase

load_dotenv()

MONGODB_URL: str = os.getenv(
    "MONGODB_URL",
    "mongodb+srv://tomgeorgethoughtminds_db_user:SjKZuZDPEYpmTkHM@cluster0.tg13fml.mongodb.net/prometheus?appName=Cluster0tomgeorge@DESKTOP-P8T",
)

# Database name parsed from the URL path (e.g. ".../prometheus?..." → "prometheus")
DB_NAME: str = urlparse(MONGODB_URL).path.lstrip("/").split("?")[0] or "agno"

_client: AsyncIOMotorClient | None = None


def get_db() -> AsyncIOMotorDatabase:
    return _client.get_default_database()


async def connect_db() -> None:
    global _client
    _client = AsyncIOMotorClient(MONGODB_URL)
    db = get_db()
    await db["agents"].create_index("name")
    await db["teams"].create_index("name")
    await db["sessions"].create_index("session_id", unique=True)
    await db["sessions"].create_index("team_id")
    await db["memory"].create_index("session_id")
    await db["memory"].create_index("team_id")
    await db["tools"].create_index("name")
    await db["tools"].create_index("tool_type")
    await db["workflows"].create_index("name")


async def disconnect_db() -> None:
    global _client
    if _client:
        _client.close()
        _client = None
