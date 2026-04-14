from datetime import datetime, timezone
from typing import List, Optional

from bson import ObjectId
from bson.errors import InvalidId
from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field

from db import get_db

router = APIRouter(prefix="/teams", tags=["Teams"])


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _oid(v: str) -> ObjectId:
    try:
        return ObjectId(v)
    except (InvalidId, Exception):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Invalid id: {v}")


def _serialize(doc: dict) -> dict:
    doc["id"] = str(doc.pop("_id"))
    return doc


# ---------------------------------------------------------------------------
# Schemas
# ---------------------------------------------------------------------------


class TeamCreate(BaseModel):
    name: str = Field(..., examples=["Research Team"])
    description: str = Field(..., examples=["Researches topics and writes detailed reports."])
    instructions: Optional[List[str]] = Field(
        default=None,
        examples=[["Delegate tasks to the right specialist.", "Synthesise all outputs into one final report."]],
    )
    model: str = Field(
        default="gpt-4o-mini",
        description="Coordinator model used by the team orchestrator.",
        examples=["gpt-4o-mini", "gpt-4o"],
    )


class TeamUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    instructions: Optional[List[str]] = None
    model: Optional[str] = None


class TeamResponse(TeamCreate):
    id: str
    agent_ids: List[str]
    created_at: datetime


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------


@router.post("", response_model=TeamResponse, status_code=status.HTTP_201_CREATED)
async def create_team(payload: TeamCreate):
    """Create a new team configuration stored in the teams collection."""
    col = get_db()["teams"]
    doc = {**payload.model_dump(), "agent_ids": [], "created_at": datetime.now(timezone.utc)}
    result = await col.insert_one(doc)
    created = await col.find_one({"_id": result.inserted_id})
    return _serialize(created)


@router.get("", response_model=List[TeamResponse])
async def list_teams():
    """Return all saved team configurations."""
    col = get_db()["teams"]
    return [_serialize(doc) async for doc in col.find()]


@router.get("/{team_id}", response_model=TeamResponse)
async def get_team(team_id: str):
    """Return a single team by its MongoDB id."""
    col = get_db()["teams"]
    doc = await col.find_one({"_id": _oid(team_id)})
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Team not found")
    return _serialize(doc)


@router.patch("/{team_id}", response_model=TeamResponse)
async def update_team(team_id: str, payload: TeamUpdate):
    """Partially update a team's config (name, description, instructions, model)."""
    col = get_db()["teams"]
    updates = {k: v for k, v in payload.model_dump().items() if v is not None}
    if not updates:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No fields to update")
    result = await col.update_one({"_id": _oid(team_id)}, {"$set": updates})
    if result.matched_count == 0:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Team not found")
    updated = await col.find_one({"_id": _oid(team_id)})
    return _serialize(updated)


@router.post("/{team_id}/agents/{agent_id}", response_model=TeamResponse)
async def add_agent_to_team(team_id: str, agent_id: str):
    """Add an existing agent to a team. Duplicate additions are ignored."""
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


@router.delete("/{team_id}/agents/{agent_id}", response_model=TeamResponse)
async def remove_agent_from_team(team_id: str, agent_id: str):
    """Remove an agent from a team."""
    db = get_db()
    result = await db["teams"].update_one(
        {"_id": _oid(team_id)},
        {"$pull": {"agent_ids": agent_id}},
    )
    if result.matched_count == 0:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Team not found")

    updated = await db["teams"].find_one({"_id": _oid(team_id)})
    return _serialize(updated)


@router.delete("/{team_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_team(team_id: str):
    """Delete a team by its MongoDB id."""
    col = get_db()["teams"]
    result = await col.delete_one({"_id": _oid(team_id)})
    if result.deleted_count == 0:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Team not found")
