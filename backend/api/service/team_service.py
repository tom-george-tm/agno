"""
Team service — all database operations for the teams collection.
"""

from datetime import datetime, timezone

from bson import ObjectId
from bson.errors import InvalidId
from fastapi import HTTPException, status

from db import get_db

from ..schema.team import TeamCreate, TeamUpdate


def _oid(v: str) -> ObjectId:
    try:
        return ObjectId(v)
    except (InvalidId, Exception):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Invalid id: {v}")


def _serialize(doc: dict) -> dict:
    doc["id"] = str(doc.pop("_id"))
    return doc


async def create_team(payload: TeamCreate) -> dict:
    col = get_db()["teams"]
    doc = {**payload.model_dump(), "agent_ids": [], "created_at": datetime.now(timezone.utc)}
    result = await col.insert_one(doc)
    created = await col.find_one({"_id": result.inserted_id})
    return _serialize(created)


async def list_teams() -> list:
    col = get_db()["teams"]
    return [_serialize(doc) async for doc in col.find()]


async def get_team(team_id: str) -> dict:
    col = get_db()["teams"]
    doc = await col.find_one({"_id": _oid(team_id)})
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Team not found")
    return _serialize(doc)


async def update_team(team_id: str, payload: TeamUpdate) -> dict:
    col = get_db()["teams"]
    updates = {k: v for k, v in payload.model_dump().items() if v is not None}
    if not updates:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No fields to update")
    result = await col.update_one({"_id": _oid(team_id)}, {"$set": updates})
    if result.matched_count == 0:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Team not found")
    updated = await col.find_one({"_id": _oid(team_id)})
    return _serialize(updated)


async def add_agent_to_team(team_id: str, agent_id: str) -> dict:
    db = get_db()
    agent = await db["agents"].find_one({"_id": _oid(agent_id)})
    if not agent:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Agent not found")

    result = await db["teams"].update_one(
        {"_id": _oid(team_id)},
        {"$addToSet": {"agent_ids": agent_id}},
    )
    if result.matched_count == 0:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Team not found")

    updated = await db["teams"].find_one({"_id": _oid(team_id)})
    return _serialize(updated)


async def remove_agent_from_team(team_id: str, agent_id: str) -> dict:
    db = get_db()
    result = await db["teams"].update_one(
        {"_id": _oid(team_id)},
        {"$pull": {"agent_ids": agent_id}},
    )
    if result.matched_count == 0:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Team not found")

    updated = await db["teams"].find_one({"_id": _oid(team_id)})
    return _serialize(updated)


async def delete_team(team_id: str) -> None:
    col = get_db()["teams"]
    result = await col.delete_one({"_id": _oid(team_id)})
    if result.deleted_count == 0:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Team not found")
