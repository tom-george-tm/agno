import os
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import List, Optional

from bson import ObjectId
from bson.errors import InvalidId
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, status
from motor.motor_asyncio import AsyncIOMotorClient
from pydantic import BaseModel, Field

load_dotenv()

# ---------------------------------------------------------------------------
# Database
# ---------------------------------------------------------------------------

MONGODB_URL = os.getenv(
    "MONGODB_URL",
    "mongodb+srv://tomgeorgethoughtminds_db_user:SjKZuZDPEYpmTkHM@cluster0.tg13fml.mongodb.net/prometheus?appName=Cluster0tomgeorge@DESKTOP-P8T",
)

motor_client: AsyncIOMotorClient = None  # initialised in lifespan
agents_col = None
teams_col = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global motor_client, agents_col, teams_col
    motor_client = AsyncIOMotorClient(MONGODB_URL)
    db = motor_client.get_default_database()
    agents_col = db["agents"]
    teams_col = db["teams"]
    # Indexes for faster lookups
    await agents_col.create_index("name")
    await teams_col.create_index("name")
    yield
    motor_client.close()


# ---------------------------------------------------------------------------
# App
# ---------------------------------------------------------------------------

app = FastAPI(title="Agno Agent Manager API", version="1.0.0", lifespan=lifespan)

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def parse_object_id(value: str) -> ObjectId:
    try:
        return ObjectId(value)
    except InvalidId:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Invalid id: {value}")


def serialize(doc: dict) -> dict:
    """Convert MongoDB document to a JSON-serialisable dict."""
    doc["id"] = str(doc.pop("_id"))
    return doc


# ---------------------------------------------------------------------------
# Pydantic models
# ---------------------------------------------------------------------------


class AgentCreate(BaseModel):
    name: str = Field(..., examples=["Customer Support Agent"])
    description: str = Field(..., examples=["Handles customer queries politely."])
    instructions: List[str] = Field(
        ...,
        examples=[["Always greet the user first.", "Keep answers concise."]],
    )
    model: str = Field(default="gpt-4o-mini", examples=["gpt-4o-mini", "gpt-4o"])


class AgentResponse(AgentCreate):
    id: str
    created_at: datetime


class TeamCreate(BaseModel):
    name: str = Field(..., examples=["Research Team"])
    description: str = Field(..., examples=["A team that researches and reports on topics."])
    instructions: Optional[List[str]] = Field(
        default=None,
        examples=[["Delegate tasks to the right member.", "Synthesise all outputs into a final report."]],
    )


class TeamResponse(TeamCreate):
    id: str
    agent_ids: List[str]
    created_at: datetime


# ---------------------------------------------------------------------------
# Agent routes
# ---------------------------------------------------------------------------


@app.post("/agents", response_model=AgentResponse, status_code=status.HTTP_201_CREATED, tags=["Agents"])
async def create_agent(payload: AgentCreate):
    """Create a new agent configuration."""
    doc = {**payload.model_dump(), "created_at": datetime.now(timezone.utc)}
    result = await agents_col.insert_one(doc)
    created = await agents_col.find_one({"_id": result.inserted_id})
    return serialize(created)


@app.get("/agents", response_model=List[AgentResponse], tags=["Agents"])
async def list_agents():
    """Return all saved agent configurations."""
    return [serialize(doc) async for doc in agents_col.find()]


@app.get("/agents/{agent_id}", response_model=AgentResponse, tags=["Agents"])
async def get_agent(agent_id: str):
    """Return a single agent by id."""
    doc = await agents_col.find_one({"_id": parse_object_id(agent_id)})
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Agent not found")
    return serialize(doc)


@app.delete("/agents/{agent_id}", status_code=status.HTTP_204_NO_CONTENT, tags=["Agents"])
async def delete_agent(agent_id: str):
    """Delete an agent by id."""
    result = await agents_col.delete_one({"_id": parse_object_id(agent_id)})
    if result.deleted_count == 0:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Agent not found")


# ---------------------------------------------------------------------------
# Team routes
# ---------------------------------------------------------------------------


@app.post("/teams", response_model=TeamResponse, status_code=status.HTTP_201_CREATED, tags=["Teams"])
async def create_team(payload: TeamCreate):
    """Create a new team configuration (no agents yet)."""
    doc = {
        **payload.model_dump(),
        "agent_ids": [],
        "created_at": datetime.now(timezone.utc),
    }
    result = await teams_col.insert_one(doc)
    created = await teams_col.find_one({"_id": result.inserted_id})
    return serialize(created)


@app.get("/teams", response_model=List[TeamResponse], tags=["Teams"])
async def list_teams():
    """Return all saved team configurations."""
    return [serialize(doc) async for doc in teams_col.find()]


@app.get("/teams/{team_id}", response_model=TeamResponse, tags=["Teams"])
async def get_team(team_id: str):
    """Return a single team by id."""
    doc = await teams_col.find_one({"_id": parse_object_id(team_id)})
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Team not found")
    return serialize(doc)


@app.post(
    "/teams/{team_id}/agents/{agent_id}",
    response_model=TeamResponse,
    tags=["Teams"],
)
async def add_agent_to_team(team_id: str, agent_id: str):
    """Add an existing agent to a team (idempotent — duplicate ids are ignored)."""
    # Verify the agent exists
    agent = await agents_col.find_one({"_id": parse_object_id(agent_id)})
    if not agent:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Agent not found")

    result = await teams_col.update_one(
        {"_id": parse_object_id(team_id)},
        {"$addToSet": {"agent_ids": agent_id}},
    )
    if result.matched_count == 0:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Team not found")

    updated = await teams_col.find_one({"_id": parse_object_id(team_id)})
    return serialize(updated)


@app.delete(
    "/teams/{team_id}/agents/{agent_id}",
    response_model=TeamResponse,
    tags=["Teams"],
)
async def remove_agent_from_team(team_id: str, agent_id: str):
    """Remove an agent from a team."""
    result = await teams_col.update_one(
        {"_id": parse_object_id(team_id)},
        {"$pull": {"agent_ids": agent_id}},
    )
    if result.matched_count == 0:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Team not found")

    updated = await teams_col.find_one({"_id": parse_object_id(team_id)})
    return serialize(updated)


@app.delete("/teams/{team_id}", status_code=status.HTTP_204_NO_CONTENT, tags=["Teams"])
async def delete_team(team_id: str):
    """Delete a team by id."""
    result = await teams_col.delete_one({"_id": parse_object_id(team_id)})
    if result.deleted_count == 0:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Team not found")


# ---------------------------------------------------------------------------
# Run
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import uvicorn

    uvicorn.run("api:app", host="0.0.0.0", port=8000, reload=True)
