from datetime import datetime, timezone
from typing import List, Optional

from bson import ObjectId
from bson.errors import InvalidId
from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field

from db import get_db

router = APIRouter(prefix="/agents", tags=["Agents"])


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


class AgentCreate(BaseModel):
    name: str = Field(..., examples=["Customer Support Agent"])
    role: Optional[str] = Field(None, examples=["Expert Nutritionist"])
    description: str = Field(..., examples=["Handles customer queries politely and professionally."])
    instructions: List[str] = Field(
        ...,
        examples=[["Always greet the user by name.", "Keep answers concise and friendly."]],
    )
    model: str = Field(default="gpt-4o-mini", examples=["gpt-4o-mini", "gpt-4o"])


class AgentUpdate(BaseModel):
    name: Optional[str] = None
    role: Optional[str] = None
    description: Optional[str] = None
    instructions: Optional[List[str]] = None
    model: Optional[str] = None


class AgentResponse(AgentCreate):
    id: str
    created_at: datetime


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------


@router.post("", response_model=AgentResponse, status_code=status.HTTP_201_CREATED)
async def create_agent(payload: AgentCreate):
    """Create a new agent configuration stored in the agents collection."""
    col = get_db()["agents"]
    doc = {**payload.model_dump(), "created_at": datetime.now(timezone.utc)}
    result = await col.insert_one(doc)
    created = await col.find_one({"_id": result.inserted_id})
    return _serialize(created)


@router.get("", response_model=List[AgentResponse])
async def list_agents():
    """Return all saved agent configurations."""
    col = get_db()["agents"]
    return [_serialize(doc) async for doc in col.find()]


@router.get("/{agent_id}", response_model=AgentResponse)
async def get_agent(agent_id: str):
    """Return a single agent by its MongoDB id."""
    col = get_db()["agents"]
    doc = await col.find_one({"_id": _oid(agent_id)})
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Agent not found")
    return _serialize(doc)


@router.patch("/{agent_id}", response_model=AgentResponse)
async def update_agent(agent_id: str, payload: AgentUpdate):
    """Partially update an agent configuration."""
    col = get_db()["agents"]
    updates = {k: v for k, v in payload.model_dump().items() if v is not None}
    if not updates:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No fields to update")
    result = await col.update_one({"_id": _oid(agent_id)}, {"$set": updates})
    if result.matched_count == 0:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Agent not found")
    updated = await col.find_one({"_id": _oid(agent_id)})
    return _serialize(updated)


@router.delete("/{agent_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_agent(agent_id: str):
    """Delete an agent by its MongoDB id."""
    col = get_db()["agents"]
    result = await col.delete_one({"_id": _oid(agent_id)})
    if result.deleted_count == 0:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Agent not found")
