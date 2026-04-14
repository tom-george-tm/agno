"""
Agent service — all database operations for the agents collection.
"""

from datetime import datetime, timezone

from bson import ObjectId
from bson.errors import InvalidId
from fastapi import HTTPException, status

from db import get_db

from ..schema.agent import AgentCreate, AgentUpdate


def _oid(v: str) -> ObjectId:
    try:
        return ObjectId(v)
    except (InvalidId, Exception):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Invalid id: {v}")


def _serialize(doc: dict) -> dict:
    doc["id"] = str(doc.pop("_id"))
    return doc


async def create_agent(payload: AgentCreate) -> dict:
    col = get_db()["agents"]
    doc = {**payload.model_dump(), "created_at": datetime.now(timezone.utc)}
    result = await col.insert_one(doc)
    created = await col.find_one({"_id": result.inserted_id})
    return _serialize(created)


async def list_agents() -> list:
    col = get_db()["agents"]
    return [_serialize(doc) async for doc in col.find()]


async def get_agent(agent_id: str) -> dict:
    col = get_db()["agents"]
    doc = await col.find_one({"_id": _oid(agent_id)})
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Agent not found")
    return _serialize(doc)


async def update_agent(agent_id: str, payload: AgentUpdate) -> dict:
    col = get_db()["agents"]
    updates = {k: v for k, v in payload.model_dump().items() if v is not None}
    if not updates:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No fields to update")
    result = await col.update_one({"_id": _oid(agent_id)}, {"$set": updates})
    if result.matched_count == 0:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Agent not found")
    updated = await col.find_one({"_id": _oid(agent_id)})
    return _serialize(updated)


async def delete_agent(agent_id: str) -> None:
    col = get_db()["agents"]
    result = await col.delete_one({"_id": _oid(agent_id)})
    if result.deleted_count == 0:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Agent not found")
