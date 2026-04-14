import asyncio
import uuid
from datetime import datetime, timezone
from typing import List, Optional

from agno.agent import Agent
from agno.db.mongo import MongoDb
from agno.models.openai import OpenAIChat
from agno.team import Team
from bson import ObjectId
from bson.errors import InvalidId
from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field

from db import DB_NAME, MONGODB_URL, get_db

router = APIRouter(prefix="/sessions", tags=["Sessions"])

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


def _agno_db() -> MongoDb:
    """
    Agno MongoDb adapter pointing to the same Atlas cluster.
    - session_collection="state"  → agno chat history lives in the `state` collection
    - db_name is parsed from MONGODB_URL (prometheus), so we leave db_name=None
      to let agno inherit it from the URL.
    """
    return MongoDb(db_url=MONGODB_URL, db_name=DB_NAME, session_collection="state")


# ---------------------------------------------------------------------------
# Schemas
# ---------------------------------------------------------------------------


class SessionCreate(BaseModel):
    team_id: str = Field(..., examples=["64f1a2b3c4d5e6f7a8b9c0d1"])
    message: Optional[str] = Field(None, examples=["What are the top AI trends this week?"])


class SessionResponse(BaseModel):
    id: str
    session_id: str
    team_id: str
    created_at: datetime
    last_active: datetime
    message_count: int
    response: Optional[str] = None


class ChatRequest(BaseModel):
    message: str = Field(..., examples=["What are the top AI trends this week?"])


class MemberResponse(BaseModel):
    agent_name: str
    content: str


class ChatResponse(BaseModel):
    session_id: str
    team_id: str
    message: str
    response: str
    member_responses: List[MemberResponse]
    responded_at: datetime


# ---------------------------------------------------------------------------
# Dynamic team builder
# ---------------------------------------------------------------------------


def _build_agno_team(team_doc: dict, agent_docs: list) -> Team:
    """Instantiate an agno Team from config documents loaded from MongoDB."""
    members = [
        Agent(
            name=doc["name"],
            role=doc.get("role") or None,
            description=doc["description"],
            instructions=doc.get("instructions") or [],
            model=OpenAIChat(id=doc.get("model", "gpt-4o-mini")),
        )
        for doc in agent_docs
    ]

    return Team(
        name=team_doc["name"],
        description=team_doc.get("description", ""),
        instructions=team_doc.get("instructions") or [],
        members=members,
        model=OpenAIChat(id=team_doc.get("model", "gpt-4o-mini")),
        # State persisted in the `state` collection via agno's MongoDb adapter
        db=_agno_db(),
        add_history_to_context=True,
        markdown=True,
        mode="route",
    )


# ---------------------------------------------------------------------------
# Routes — session management
# ---------------------------------------------------------------------------


@router.post("", response_model=SessionResponse, status_code=status.HTTP_201_CREATED)
async def create_session(payload: SessionCreate):
    """
    Start a new chat session for a team.
    Returns a session_id (UUID) that must be passed to /sessions/{session_id}/chat.
    If an optional `message` is provided, the team is run immediately.
    """
    db = get_db()

    team_doc = await db["teams"].find_one({"_id": _oid(payload.team_id)})
    if not team_doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Team not found")

    session_id = str(uuid.uuid4())
    now = datetime.now(timezone.utc)
    
    response_content = None
    message_count = 0

    # Build the team to potentially run or just initialize storage
    agent_ids = team_doc.get("agent_ids") or []
    agent_docs: list = []
    if agent_ids:
        oids = [_oid(aid) for aid in agent_ids]
        agent_docs = await db["agents"].find({"_id": {"$in": oids}}).to_list(length=None)

    agno_team = _build_agno_team(team_doc, agent_docs)

    # 1. Run the team if a message is provided
    if payload.message:
        run_result = await asyncio.to_thread(
            agno_team.run,
            payload.message,
            session_id=session_id,
        )
        # Extract response
        content = run_result.content
        if not isinstance(content, str):
            content = str(content) if content is not None else ""
        response_content = content
        message_count = 1
    # (no message — session metadata is saved below; agno state is created on first chat)

    # 3. Save session metadata to our `sessions` collection
    doc = {
        "session_id": session_id,
        "team_id": payload.team_id,
        "created_at": now,
        "last_active": now,
        "message_count": message_count,
    }
    result = await db["sessions"].insert_one(doc)
    created = await db["sessions"].find_one({"_id": result.inserted_id})
    
    # 4. Prepare response
    out = _serialize(created)
    if response_content is not None:
        out["response"] = response_content
    return out


@router.get("", response_model=List[SessionResponse])
async def list_sessions(team_id: Optional[str] = None):
    """List all sessions. Optionally filter by team_id."""
    db = get_db()
    query = {"team_id": team_id} if team_id else {}
    return [_serialize(doc) async for doc in db["sessions"].find(query)]


@router.get("/{session_id}", response_model=SessionResponse)
async def get_session(session_id: str):
    """Get session metadata by its UUID session_id."""
    db = get_db()
    doc = await db["sessions"].find_one({"session_id": session_id})
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found")
    return _serialize(doc)


def _extract_input_content(run: dict) -> str:
    inp = run.get("input") or {}
    raw = inp.get("input_content") or ""
    if isinstance(raw, list):
        return " ".join(
            item.get("content") or item.get("text") or ""
            for item in raw
            if isinstance(item, dict)
        )
    return str(raw)


@router.get("/{session_id}/history")
async def get_session_history(session_id: str):
    """
    Return only top-level team runs (user↔team exchanges).
    Agent sub-runs (identified by having agent_id + parent_run_id) are attached
    as member_responses on their parent team run.
    """
    db = get_db()
    state_doc = await db["state"].find_one({"session_id": session_id})
    if not state_doc:
        return {"session_id": session_id, "runs": []}

    all_runs = state_doc.get("runs") or []

    # Split: team runs have team_id and no agent_id; agent runs have agent_id
    team_runs = [r for r in all_runs if r.get("team_id") and not r.get("agent_id")]
    agent_runs = [r for r in all_runs if r.get("agent_id")]

    # Index agent runs by parent_run_id
    agents_by_parent: dict = {}
    for ar in agent_runs:
        pid = ar.get("parent_run_id")
        if pid:
            agents_by_parent.setdefault(pid, []).append(ar)

    result = []
    for run in team_runs:
        user_message = _extract_input_content(run)
        response = run.get("content") or ""
        if not isinstance(response, str):
            response = str(response)

        m = run.get("metrics") or {}
        member_responses = []
        for ar in agents_by_parent.get(run.get("run_id"), []):
            am = ar.get("metrics") or {}
            member_responses.append(
                {
                    "agent_name": ar.get("agent_name") or ar.get("agent_id") or "Agent",
                    "content": str(ar.get("content") or ""),
                    "metrics": {
                        "input_tokens": am.get("input_tokens"),
                        "output_tokens": am.get("output_tokens"),
                        "total_tokens": am.get("total_tokens"),
                        "duration": am.get("duration"),
                        "time_to_first_token": am.get("time_to_first_token"),
                    },
                }
            )

        result.append(
            {
                "run_id": run.get("run_id"),
                "user_message": user_message,
                "response": response,
                "member_responses": member_responses,
                "created_at": run.get("created_at"),
                "metrics": {
                    "input_tokens": m.get("input_tokens"),
                    "output_tokens": m.get("output_tokens"),
                    "total_tokens": m.get("total_tokens"),
                    "duration": m.get("duration"),
                    "time_to_first_token": m.get("time_to_first_token"),
                },
            }
        )

    return {"session_id": session_id, "runs": result}


@router.get("/{session_id}/analytics")
async def get_session_analytics(session_id: str):
    """
    Return token usage and timing analytics for the entire session.
    Includes session totals, per-turn breakdown, and per-agent sub-run details.
    """
    db = get_db()
    state_doc = await db["state"].find_one({"session_id": session_id})
    if not state_doc:
        return {"session_id": session_id, "session_metrics": {}, "runs": []}

    all_runs = state_doc.get("runs") or []
    session_metrics = (state_doc.get("session_data") or {}).get("session_metrics") or {}

    team_runs = [r for r in all_runs if r.get("team_id") and not r.get("agent_id")]
    agent_runs = [r for r in all_runs if r.get("agent_id")]

    agents_by_parent: dict = {}
    for ar in agent_runs:
        pid = ar.get("parent_run_id")
        if pid:
            agents_by_parent.setdefault(pid, []).append(ar)

    run_analytics = []
    for run in team_runs:
        m = run.get("metrics") or {}
        user_message = _extract_input_content(run)
        preview = user_message[:80] + ("…" if len(user_message) > 80 else "")

        agent_analytics = []
        for ar in agents_by_parent.get(run.get("run_id"), []):
            am = ar.get("metrics") or {}
            agent_analytics.append(
                {
                    "agent_name": ar.get("agent_name") or ar.get("agent_id") or "Agent",
                    "input_tokens": am.get("input_tokens", 0),
                    "output_tokens": am.get("output_tokens", 0),
                    "total_tokens": am.get("total_tokens", 0),
                    "duration": am.get("duration"),
                    "time_to_first_token": am.get("time_to_first_token"),
                }
            )

        run_analytics.append(
            {
                "run_id": run.get("run_id"),
                "user_message_preview": preview,
                "input_tokens": m.get("input_tokens", 0),
                "output_tokens": m.get("output_tokens", 0),
                "total_tokens": m.get("total_tokens", 0),
                "cache_read_tokens": m.get("cache_read_tokens", 0),
                "duration": m.get("duration"),
                "time_to_first_token": m.get("time_to_first_token"),
                "created_at": run.get("created_at"),
                "agent_runs": agent_analytics,
            }
        )

    return {
        "session_id": session_id,
        "session_metrics": session_metrics,
        "runs": run_analytics,
    }


@router.delete("/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_session(session_id: str):
    """Delete a session by its UUID session_id."""
    db = get_db()
    result = await db["sessions"].delete_one({"session_id": session_id})
    if result.deleted_count == 0:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found")


# ---------------------------------------------------------------------------
# Route — chat
# ---------------------------------------------------------------------------


@router.post("/{session_id}/chat", response_model=ChatResponse)
async def chat(session_id: str, payload: ChatRequest):
    """
    Send a message to the team in the given session and receive the response.

    Flow:
      1. Load session metadata from the `sessions` collection.
      2. Load team config from the `teams` collection.
      3. Load all member agent configs from the `agents` collection.
      4. Dynamically instantiate an agno Team from the stored configs.
      5. Run the team (synchronous agno call executed in a thread pool).
         Agno persists conversation history to the `state` collection.
      6. Update session metadata (last_active, message_count).
      7. Return the team response.
    """
    db = get_db()

    # 1. Load session
    session = await db["sessions"].find_one({"session_id": session_id})
    if not session:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found")

    # 2. Load team config
    team_doc = await db["teams"].find_one({"_id": _oid(session["team_id"])})
    if not team_doc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Team config not found — it may have been deleted.",
        )

    # 3. Load agent configs
    agent_ids = team_doc.get("agent_ids") or []
    agent_docs: list = []
    if agent_ids:
        oids = [_oid(aid) for aid in agent_ids]
        agent_docs = await db["agents"].find({"_id": {"$in": oids}}).to_list(length=None)

    # 4. Build agno Team dynamically
    agno_team = _build_agno_team(team_doc, agent_docs)

    # 5. Run (agno is synchronous — offload to thread pool)
    run_result = await asyncio.to_thread(
        agno_team.run,
        payload.message,
        session_id=session_id,
    )

    # Extract top-level content
    content = run_result.content
    if not isinstance(content, str):
        content = str(content) if content is not None else ""

    # Extract per-member responses (if available)
    member_responses: List[MemberResponse] = []
    for mr in getattr(run_result, "member_responses", []) or []:
        member_content = getattr(mr, "content", None)
        if member_content is None:
            continue
        agent_name = getattr(mr, "agent_name", None) or getattr(mr, "name", "agent")
        member_responses.append(
            MemberResponse(
                agent_name=str(agent_name),
                content=str(member_content),
            )
        )

    # 6. Update session metadata
    now = datetime.now(timezone.utc)
    await db["sessions"].update_one(
        {"session_id": session_id},
        {"$set": {"last_active": now}, "$inc": {"message_count": 1}},
    )

    # 7. Return
    return ChatResponse(
        session_id=session_id,
        team_id=session["team_id"],
        message=payload.message,
        response=content,
        member_responses=member_responses,
        responded_at=now,
    )
