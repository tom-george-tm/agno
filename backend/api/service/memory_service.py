"""
Memory service — lightweight MongoDB-only turn persistence.

Cognee, Redis, and Neo4j integration is temporarily commented out.
Only MongoDB is used for durable turn storage.
"""

from datetime import datetime, timezone

from db import get_db


# ---------------------------------------------------------------------------
# Setup / Teardown  (called from server.py lifespan)
# ---------------------------------------------------------------------------


async def setup_memory() -> None:
    """No-op — Cognee/Redis disabled."""
    pass


async def teardown_memory() -> None:
    """No-op — Cognee/Redis disabled."""
    pass


# ---------------------------------------------------------------------------
# Save turn — MongoDB only
# ---------------------------------------------------------------------------


async def save_turn(
    session_id: str,
    team_id: str,
    question: str,
    answer: str,
    member_responses: list | None = None,
) -> None:
    """Persist one Q&A turn to the MongoDB memory collection."""
    await _save_turn_to_mongo(session_id, team_id, question, answer, member_responses)


# ---------------------------------------------------------------------------
# MongoDB helpers
# ---------------------------------------------------------------------------


async def _save_turn_to_mongo(
    session_id: str,
    team_id: str,
    question: str,
    answer: str,
    member_responses: list | None = None,
) -> None:
    db = get_db()
    await db["memory"].insert_one(
        {
            "session_id": session_id,
            "team_id": team_id,
            "question": question,
            "answer": answer,
            "member_responses": member_responses or [],
            "created_at": datetime.now(timezone.utc),
        }
    )


async def get_mongo_history(session_id: str, last_n: int = 50) -> list[dict]:
    """Return the last N turns from the MongoDB memory collection (oldest-first)."""
    db = get_db()
    cursor = (
        db["memory"]
        .find({"session_id": session_id}, {"_id": 0})
        .sort("created_at", -1)
        .limit(last_n)
    )
    docs = await cursor.to_list(length=last_n)
    return list(reversed(docs))


async def persist_session_to_graph(session_id: str) -> dict:
    """No-op — Cognee/Neo4j disabled."""
    return {"session_id": session_id, "turns_ingested": 0, "status": "disabled"}


# ---------------------------------------------------------------------------
# COMMENTED OUT: Cognee + Redis + Neo4j integration
# ---------------------------------------------------------------------------

# import os
# from dotenv import load_dotenv
# load_dotenv()
#
# # Must be set BEFORE any Cognee import.
# os.environ.setdefault("ENABLE_BACKEND_ACCESS_CONTROL", "false")
#
# import cognee  # noqa: E402
# from cognee.api.v1.search import SearchType  # noqa: E402
#
# try:
#     from cognee_community_vector_adapter_redis.redis_adapter import RedisAdapter
#     from cognee.infrastructure.databases.vector.supported_databases import supported_databases
#     supported_databases["redis"] = RedisAdapter
#     import cognee.infrastructure.databases.vector.create_vector_engine as _cve_module
#     _cve_module.supported_databases["redis"] = RedisAdapter
#     if hasattr(_cve_module._create_vector_engine, "cache_clear"):
#         _cve_module._create_vector_engine.cache_clear()
#     print("✅ Redis vector adapter registered with Cognee.")
# except ImportError as exc:
#     print(f"⚠️  cognee-community-vector-adapter-redis not installed: {exc}")
#
# async def setup_memory() -> None:
#     cognee.config.set_llm_config({
#         "llm_provider": os.getenv("LLM_PROVIDER", "openai"),
#         "llm_model": os.getenv("LLM_MODEL", "gpt-4o-mini"),
#         "llm_api_key": os.getenv("OPENAI_API_KEY", ""),
#     })
#     cognee.config.set_graph_db_config({
#         "graph_database_provider": os.getenv("GRAPH_DATABASE_PROVIDER", "neo4j"),
#         "graph_database_url": os.getenv("GRAPH_DATABASE_URL", "bolt://localhost:7688"),
#         "graph_database_name": os.getenv("GRAPH_DATABASE_NAME", "neo4j"),
#         "graph_database_username": os.getenv("GRAPH_DATABASE_USERNAME", "neo4j"),
#         "graph_database_password": os.getenv("GRAPH_DATABASE_PASSWORD", "pleaseletmein"),
#     })
#     cognee.config.set_vector_db_config({
#         "vector_db_provider": "redis",
#         "vector_db_url": os.getenv("REDIS_URL", "redis://localhost:6380"),
#     })
#     try:
#         await cognee.prune.prune_system(metadata=True)
#     except Exception as exc:
#         print(f"[memory] Cognee prune_system warning: {exc}")
#
# def _dataset(session_id: str) -> str:
#     return f"session_{session_id}"
#
# async def add_conversation_message(session_id: str, role: str, content: str) -> None:
#     role_label = "User" if role == "user_message" else "Assistant"
#     await cognee.add(f"{role_label}: {content}", dataset_name=_dataset(session_id))
#
# async def search_conversation_memory(session_id, query, search_type="CHUNKS", top_k=5):
#     results = await cognee.search(query_text=query, query_type=SearchType[search_type],
#                                   datasets=[_dataset(session_id)], top_k=top_k)
#     return _format_cognee_results(results) if results else []
#
# async def get_context_for_query(session_id: str, query: str) -> list[str]:
#     chunks = await search_conversation_memory(session_id, query)
#     if chunks:
#         return chunks
#     mongo_turns = await get_mongo_history(session_id, last_n=10)
#     return [f"User: {t['question']}\nAssistant: {t['answer']}" for t in mongo_turns]
#
# async def persist_session_to_graph(session_id: str) -> dict:
#     turns = await get_mongo_history(session_id, last_n=500)
#     for turn in turns:
#         await add_conversation_message(session_id, "user_message", turn["question"])
#         await add_conversation_message(session_id, "agent_message", turn["answer"])
#     await cognee.cognify(datasets=[_dataset(session_id)])
#     return {"session_id": session_id, "turns_ingested": len(turns), "status": "ok"}
