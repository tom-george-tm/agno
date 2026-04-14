"""
Session service — database operations + agno team builder for the sessions domain.
"""

import asyncio
import uuid
from datetime import datetime, timezone
from typing import List, Optional

from agno.agent import Agent, RunEvent
from agno.db.mongo import MongoDb
from agno.models.openai import OpenAIChat
from agno.team import Team, TeamRunEvent
from agno.team.mode import TeamMode
from agno.tools.reasoning import ReasoningTools
from bson import ObjectId
from bson.errors import InvalidId
from fastapi import HTTPException, status

from db import DB_NAME, MONGODB_URL, get_db

from ..schema.session import ChatRequest, ChatResponse, MemberResponse, SessionCreate, SessionResponse
from . import memory_service
from .tool_service import instantiate_tools


# ---------------------------------------------------------------------------
# Internal helpers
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
    """Returns an Agno MongoDb adapter — chat history lives in the `state` collection."""
    return MongoDb(db_url=MONGODB_URL, db_name=DB_NAME, session_collection="state")


def _build_agno_team(team_doc: dict, agent_docs: list, tool_docs_by_agent: dict | None = None) -> Team:
    """Instantiate an agno Team from config documents loaded from MongoDB."""
    planning = team_doc.get("planning", False)

    members = [
        Agent(
            name=doc["name"],
            role=doc.get("role") or None,
            description=doc["description"],
            instructions=doc.get("instructions") or [],
            model=OpenAIChat(id=doc.get("model", "gpt-4o-mini")),
            tools=instantiate_tools((tool_docs_by_agent or {}).get(str(doc["_id"]), [])),
            reasoning=doc.get("reasoning", False),
        )
        for doc in agent_docs
    ]

    team_tools = []
    if team_doc.get("reasoning", False):
        team_tools.append(ReasoningTools(add_instructions=True))

    # Planning mode (health_fitness_bot pattern):
    #   - add_history_to_context=True  → coordinator sees past turns
    #   - num_history_runs=3           → only last 3 exchanges, prevents token explosion
    #   - show_members_responses=False → always False; member outputs excluded from history
    #     context and frontend only shows them collapsed after completion, never streaming
    return Team(
        name=team_doc["name"],
        description=team_doc.get("description", ""),
        instructions=team_doc.get("instructions") or [],
        members=members,
        model=OpenAIChat(id=team_doc.get("model", "gpt-4o-mini")),
        tools=team_tools,
        db=_agno_db(),
        add_history_to_context=planning,
        num_history_runs=3 if planning else 0,
        show_members_responses=False,
        markdown=True,
        mode="coordinate",
    )


async def _load_tool_docs_by_agent(agent_docs: list, db) -> dict:
    """Return {agent_id_str: [tool_docs]} for all agents that have tool_ids."""
    all_tool_ids = []
    for doc in agent_docs:
        all_tool_ids.extend(doc.get("tool_ids") or [])
    if not all_tool_ids:
        return {}
    tool_oids = [_oid(tid) for tid in set(all_tool_ids)]
    tool_docs = await db["tools"].find({"_id": {"$in": tool_oids}}).to_list(length=None)
    tool_by_id = {str(t["_id"]): t for t in tool_docs}
    return {
        str(doc["_id"]): [tool_by_id[tid] for tid in (doc.get("tool_ids") or []) if tid in tool_by_id]
        for doc in agent_docs
    }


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


# ---------------------------------------------------------------------------
# Service functions
# ---------------------------------------------------------------------------


async def create_session(payload: SessionCreate) -> dict:
    db = get_db()

    team_doc = await db["teams"].find_one({"_id": _oid(payload.team_id)})
    if not team_doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Team not found")

    session_id = str(uuid.uuid4())
    now = datetime.now(timezone.utc)
    response_content = None
    message_count = 0

    agent_ids = team_doc.get("agent_ids") or []
    agent_docs: list = []
    if agent_ids:
        oids = [_oid(aid) for aid in agent_ids]
        agent_docs = await db["agents"].find({"_id": {"$in": oids}}).to_list(length=None)

    tool_docs_by_agent = await _load_tool_docs_by_agent(agent_docs, db)
    agno_team = _build_agno_team(team_doc, agent_docs, tool_docs_by_agent)

    if payload.message:
        run_result = await asyncio.to_thread(agno_team.run, payload.message, session_id=session_id)
        content = run_result.content
        if not isinstance(content, str):
            content = str(content) if content is not None else ""
        response_content = content
        message_count = 1
        # Persist first turn to Redis + MongoDB
        await memory_service.save_turn(
            session_id=session_id,
            team_id=payload.team_id,
            question=payload.message,
            answer=content,
        )

    doc = {
        "session_id": session_id,
        "team_id": payload.team_id,
        "created_at": now,
        "last_active": now,
        "message_count": message_count,
    }
    result = await db["sessions"].insert_one(doc)
    created = await db["sessions"].find_one({"_id": result.inserted_id})
    out = _serialize(created)
    if response_content is not None:
        out["response"] = response_content
    return out


async def list_sessions(team_id: Optional[str] = None) -> list:
    db = get_db()
    query = {"team_id": team_id} if team_id else {}
    return [_serialize(doc) async for doc in db["sessions"].find(query)]


async def get_session(session_id: str) -> dict:
    db = get_db()
    doc = await db["sessions"].find_one({"session_id": session_id})
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found")
    return _serialize(doc)


async def delete_session(session_id: str) -> None:
    db = get_db()
    result = await db["sessions"].delete_one({"session_id": session_id})
    if result.deleted_count == 0:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found")


async def get_session_history(session_id: str) -> dict:
    db = get_db()
    state_doc = await db["state"].find_one({"session_id": session_id})
    if not state_doc:
        return {"session_id": session_id, "runs": []}

    all_runs = state_doc.get("runs") or []
    team_runs = [r for r in all_runs if r.get("team_id") and not r.get("agent_id")]
    agent_runs = [r for r in all_runs if r.get("agent_id")]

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
            member_responses.append({
                "agent_name": ar.get("agent_name") or ar.get("agent_id") or "Agent",
                "content": str(ar.get("content") or ""),
                "metrics": {
                    "input_tokens": am.get("input_tokens"),
                    "output_tokens": am.get("output_tokens"),
                    "total_tokens": am.get("total_tokens"),
                    "duration": am.get("duration"),
                    "time_to_first_token": am.get("time_to_first_token"),
                },
            })

        result.append({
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
        })

    return {"session_id": session_id, "runs": result}


async def get_session_analytics(session_id: str) -> dict:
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
            agent_analytics.append({
                "agent_name": ar.get("agent_name") or ar.get("agent_id") or "Agent",
                "input_tokens": am.get("input_tokens", 0),
                "output_tokens": am.get("output_tokens", 0),
                "total_tokens": am.get("total_tokens", 0),
                "duration": am.get("duration"),
                "time_to_first_token": am.get("time_to_first_token"),
            })

        run_analytics.append({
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
        })

    return {"session_id": session_id, "session_metrics": session_metrics, "runs": run_analytics}


async def chat(session_id: str, payload: ChatRequest) -> ChatResponse:
    db = get_db()

    session = await db["sessions"].find_one({"session_id": session_id})
    if not session:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found")

    team_doc = await db["teams"].find_one({"_id": _oid(session["team_id"])})
    if not team_doc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Team config not found — it may have been deleted.",
        )

    agent_ids = team_doc.get("agent_ids") or []
    agent_docs: list = []
    if agent_ids:
        oids = [_oid(aid) for aid in agent_ids]
        agent_docs = await db["agents"].find({"_id": {"$in": oids}}).to_list(length=None)

    tool_docs_by_agent = await _load_tool_docs_by_agent(agent_docs, db)
    agno_team = _build_agno_team(team_doc, agent_docs, tool_docs_by_agent)

    # ── Retrieve relevant context from Cognee (vector search over session dataset) ──
    # Cognee searches LanceDB (with Redis caching) and returns semantically relevant
    # past Q&A chunks. Falls back to MongoDB memory if Cognee has no data yet.
    # context_chunks = await memory_service.get_context_for_query(session_id, payload.message)
    # if context_chunks:
    #     mem_block = (
    #         "## Conversation memory (relevant past turns — use for context):\n\n"
    #         + "\n\n---\n\n".join(context_chunks)
    #     )
    #     agno_team.instructions = [mem_block] + (agno_team.instructions or [])

    run_result = await asyncio.to_thread(agno_team.run, payload.message, session_id=session_id)

    content = run_result.content
    if not isinstance(content, str):
        content = str(content) if content is not None else ""

    member_responses: List[MemberResponse] = []
    member_response_dicts: list = []
    for mr in getattr(run_result, "member_responses", []) or []:
        member_content = getattr(mr, "content", None)
        if member_content is None:
            continue
        agent_name = getattr(mr, "agent_name", None) or getattr(mr, "name", "agent")
        member_responses.append(MemberResponse(agent_name=str(agent_name), content=str(member_content)))
        member_response_dicts.append({"agent_name": str(agent_name), "content": str(member_content)})

    now = datetime.now(timezone.utc)
    await db["sessions"].update_one(
        {"session_id": session_id},
        {"$set": {"last_active": now}, "$inc": {"message_count": 1}},
    )

    # ── Save turn to Redis (short-term) + MongoDB (state) ──
    await memory_service.save_turn(
        session_id=session_id,
        team_id=session["team_id"],
        question=payload.message,
        answer=content,
        member_responses=member_response_dicts,
    )

    return ChatResponse(
        session_id=session_id,
        team_id=session["team_id"],
        message=payload.message,
        response=content,
        member_responses=member_responses,
        responded_at=now,
    )


async def stream_chat(websocket, session_id: str):
    """
    WebSocket handler for real-time streaming chat.
    Uses Agno stream_events to push content/reasoning to the client.
    """
    await websocket.accept()
    db = get_db()
    
    try:
        # 1. AUTH/SETUP
        session = await db["sessions"].find_one({"session_id": session_id})
        if not session:
            await websocket.send_json({"type": "error", "message": "Session not found"})
            await websocket.close()
            return

        team_doc = await db["teams"].find_one({"_id": _oid(session["team_id"])})
        if not team_doc:
            await websocket.send_json({"type": "error", "message": "Team not found"})
            await websocket.close()
            return

        agent_ids = team_doc.get("agent_ids") or []
        oids = [_oid(aid) for aid in agent_ids]
        agent_docs = await db["agents"].find({"_id": {"$in": oids}}).to_list(length=None)
        tool_docs_by_agent = await _load_tool_docs_by_agent(agent_docs, db)
        agno_team = _build_agno_team(team_doc, agent_docs, tool_docs_by_agent)

        # 2. MESSAGE LOOP
        # Expecting a JSON: {"message": "..."}
        while True:
            data = await websocket.receive_json()
            user_message = data.get("message")
            if not user_message:
                continue

            full_response = ""
            current_reasoning = ""
            member_response_dicts = []

            # 3. AGNO STREAM
            # Use arun to get a stream of events
            try:
                # Agno events to watch
                _TEAM_CONTENT_EVENTS = {TeamRunEvent.run_content}
                _MEMBER_CONTENT_EVENTS = {RunEvent.run_content}
                _REASONING_EVENTS = {
                    TeamRunEvent.run_intermediate_content, 
                    TeamRunEvent.reasoning_content_delta,
                    RunEvent.run_intermediate_content, 
                    RunEvent.reasoning_content_delta
                }
                
                member_streams = {} # agent_name -> full_content

                async for event in agno_team.arun(user_message, session_id=session_id, stream=True, stream_events=True):
                    # a) Team Aggregate Content
                    if event.event in _TEAM_CONTENT_EVENTS:
                        full_content = getattr(event, "content", "")
                        full_response += str(full_content)
                        await websocket.send_json({
                            "type": "content",
                            "delta": str(full_content),
                            "full": full_response
                        })
                    
                    # b) Member Agent Content
                    elif event.event in _MEMBER_CONTENT_EVENTS:
                        agent_name = getattr(event, "agent_name", None)
                        # If it has an agent_name and it's not the final team event, it's a member
                        if agent_name:
                            content = getattr(event, "content", "")
                            member_streams[agent_name] = member_streams.get(agent_name, "") + str(content)
                            await websocket.send_json({
                                "type": "member_content",
                                "agent_name": agent_name,
                                "delta": str(content),
                                "full": member_streams[agent_name]
                            })
                    
                    # c) Reasoning / Intermediate updates
                    elif event.event in _REASONING_EVENTS:
                        # Reasoning can be in 'content' or 'reasoning_content' depending on event type
                        r_content = getattr(event, "content", None) or getattr(event, "reasoning_content", "")
                        current_reasoning += str(r_content)
                        await websocket.send_json({
                            "type": "reasoning",
                            "delta": str(r_content),
                            "full": current_reasoning
                        })
                    
                    # d) Run completion
                    elif event.event in {TeamRunEvent.run_completed, RunEvent.run_completed}:
                        pass

                # 4. PERSISTENCE
                now = datetime.now(timezone.utc)
                await db["sessions"].update_one(
                    {"session_id": session_id},
                    {"$set": {"last_active": now}, "$inc": {"message_count": 1}},
                )
                
                # Check for member responses in the final state of the team
                member_responses_for_db = [
                    {"agent_name": name, "content": content} 
                    for name, content in member_streams.items() 
                    if content.strip() # Only save members that actually spoke
                ]

                # Update the turn with full history
                await memory_service.save_turn(
                    session_id=session_id,
                    team_id=session["team_id"],
                    question=user_message,
                    answer=full_response,
                    member_responses=member_responses_for_db,
                )

                # Send final status
                await websocket.send_json({
                    "type": "completed",
                    "full_response": full_response,
                    "session_id": session_id,
                    "team_id": session["team_id"]
                })

            except Exception as e:
                await websocket.send_json({"type": "error", "message": f"Run failed: {str(e)}"})
                break

    except Exception as e:
        # Handle disconnection or unexpected socket errors
        pass
    finally:
        try:
            await websocket.close()
        except:
            pass


async def persist_session_to_graph(session_id: str) -> dict:
    """
    Trigger the Cognee pipeline to move session Q&A from Redis into Neo4j graph.
    Intended to be called manually via POST /sessions/{session_id}/persist-memory.
    """
    return await memory_service.persist_session_to_graph(session_id)










# """
# Session service — database operations + agno team builder for the sessions domain.

# Key changes for parallel execution:
#   - Team mode="coordinate" + delegate_to_all_members=True  → all agents fire simultaneously
#   - agno_team.arun() replaces asyncio.to_thread(agno_team.run, ...)  → true async, no thread blocking
# """

# import uuid
# from datetime import datetime, timezone
# from typing import List, Optional

# from agno.agent import Agent
# from agno.db.mongo import MongoDb
# from agno.models.openai import OpenAIChat
# from agno.team import Team
# from bson import ObjectId
# from bson.errors import InvalidId
# from fastapi import HTTPException, status

# from db import DB_NAME, MONGODB_URL, get_db

# from ..schema.session import ChatRequest, ChatResponse, MemberResponse, SessionCreate, SessionResponse
# from . import memory_service
# from .tool_service import instantiate_tools


# # ---------------------------------------------------------------------------
# # Internal helpers
# # ---------------------------------------------------------------------------


# def _oid(v: str) -> ObjectId:
#     try:
#         return ObjectId(v)
#     except (InvalidId, Exception):
#         raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Invalid id: {v}")


# def _serialize(doc: dict) -> dict:
#     doc["id"] = str(doc.pop("_id"))
#     return doc


# def _agno_db() -> MongoDb:
#     """Returns an Agno MongoDb adapter — chat history lives in the `state` collection."""
#     return MongoDb(db_url=MONGODB_URL, db_name=DB_NAME, session_collection="state")


# def _build_agno_team(team_doc: dict, agent_docs: list, tool_docs_by_agent: dict | None = None) -> Team:
#     """
#     Instantiate an agno Team from config documents loaded from MongoDB.

#     Parallel-execution settings
#     ───────────────────────────
#     mode="coordinate"           – team leader coordinates member dispatch
#     delegate_to_all_members=True – ALL members are called simultaneously
#                                    instead of the leader picking one; this is
#                                    the single change that collapses N×LLM
#                                    latency into 1×LLM latency.
#     """
#     members = [
#         Agent(
#             name=doc["name"],
#             role=doc.get("role") or None,
#             description=doc["description"],
#             instructions=doc.get("instructions") or [],
#             model=OpenAIChat(id=doc.get("model", "gpt-4o-mini")),
#             tools=instantiate_tools((tool_docs_by_agent or {}).get(str(doc["_id"]), [])),
#         )
#         for doc in agent_docs
#     ]
#     return Team(
#         name=team_doc["name"],
#         description=team_doc.get("description", ""),
#         instructions=team_doc.get("instructions") or [],
#         members=members,
#         model=OpenAIChat(id=team_doc.get("model", "gpt-4o-mini")),
#         db=_agno_db(),
#         # ── parallel settings ──────────────────────────────────────────────
#         mode="coordinate",               # coordinate mode enables parallel dispatch
#         delegate_to_all_members=True,    # fire every member agent at the same time
#         # ──────────────────────────────────────────────────────────────────
#         add_history_to_context=False,    # we inject memory context ourselves
#         markdown=True,
#     )


# async def _load_tool_docs_by_agent(agent_docs: list, db) -> dict:
#     """Return {agent_id_str: [tool_docs]} for all agents that have tool_ids."""
#     all_tool_ids = []
#     for doc in agent_docs:
#         all_tool_ids.extend(doc.get("tool_ids") or [])
#     if not all_tool_ids:
#         return {}
#     tool_oids = [_oid(tid) for tid in set(all_tool_ids)]
#     tool_docs = await db["tools"].find({"_id": {"$in": tool_oids}}).to_list(length=None)
#     tool_by_id = {str(t["_id"]): t for t in tool_docs}
#     return {
#         str(doc["_id"]): [tool_by_id[tid] for tid in (doc.get("tool_ids") or []) if tid in tool_by_id]
#         for doc in agent_docs
#     }


# def _extract_input_content(run: dict) -> str:
#     inp = run.get("input") or {}
#     raw = inp.get("input_content") or ""
#     if isinstance(raw, list):
#         return " ".join(
#             item.get("content") or item.get("text") or ""
#             for item in raw
#             if isinstance(item, dict)
#         )
#     return str(raw)


# # ---------------------------------------------------------------------------
# # Shared agent-docs loader (avoids repeating the same DB calls)
# # ---------------------------------------------------------------------------


# async def _load_agents_and_tools(team_doc: dict, db):
#     """Return (agent_docs, tool_docs_by_agent) for a team document."""
#     agent_ids = team_doc.get("agent_ids") or []
#     agent_docs: list = []
#     if agent_ids:
#         oids = [_oid(aid) for aid in agent_ids]
#         agent_docs = await db["agents"].find({"_id": {"$in": oids}}).to_list(length=None)
#     tool_docs_by_agent = await _load_tool_docs_by_agent(agent_docs, db)
#     return agent_docs, tool_docs_by_agent


# # ---------------------------------------------------------------------------
# # Service functions
# # ---------------------------------------------------------------------------


# async def create_session(payload: SessionCreate) -> dict:
#     db = get_db()

#     team_doc = await db["teams"].find_one({"_id": _oid(payload.team_id)})
#     if not team_doc:
#         raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Team not found")

#     session_id = str(uuid.uuid4())
#     now = datetime.now(timezone.utc)
#     response_content = None
#     message_count = 0

#     agent_docs, tool_docs_by_agent = await _load_agents_and_tools(team_doc, db)
#     agno_team = _build_agno_team(team_doc, agent_docs, tool_docs_by_agent)

#     if payload.message:
#         # ── arun() dispatches all member agents concurrently ──────────────
#         run_result = await agno_team.arun(payload.message, session_id=session_id)
#         content = run_result.content
#         if not isinstance(content, str):
#             content = str(content) if content is not None else ""
#         response_content = content
#         message_count = 1
#         await memory_service.save_turn(
#             session_id=session_id,
#             team_id=payload.team_id,
#             question=payload.message,
#             answer=content,
#         )

#     doc = {
#         "session_id": session_id,
#         "team_id": payload.team_id,
#         "created_at": now,
#         "last_active": now,
#         "message_count": message_count,
#     }
#     result = await db["sessions"].insert_one(doc)
#     created = await db["sessions"].find_one({"_id": result.inserted_id})
#     out = _serialize(created)
#     if response_content is not None:
#         out["response"] = response_content
#     return out


# async def list_sessions(team_id: Optional[str] = None) -> list:
#     db = get_db()
#     query = {"team_id": team_id} if team_id else {}
#     return [_serialize(doc) async for doc in db["sessions"].find(query)]


# async def get_session(session_id: str) -> dict:
#     db = get_db()
#     doc = await db["sessions"].find_one({"session_id": session_id})
#     if not doc:
#         raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found")
#     return _serialize(doc)


# async def delete_session(session_id: str) -> None:
#     db = get_db()
#     result = await db["sessions"].delete_one({"session_id": session_id})
#     if result.deleted_count == 0:
#         raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found")


# async def get_session_history(session_id: str) -> dict:
#     db = get_db()
#     state_doc = await db["state"].find_one({"session_id": session_id})
#     if not state_doc:
#         return {"session_id": session_id, "runs": []}

#     all_runs = state_doc.get("runs") or []
#     team_runs = [r for r in all_runs if r.get("team_id") and not r.get("agent_id")]
#     agent_runs = [r for r in all_runs if r.get("agent_id")]

#     agents_by_parent: dict = {}
#     for ar in agent_runs:
#         pid = ar.get("parent_run_id")
#         if pid:
#             agents_by_parent.setdefault(pid, []).append(ar)

#     result = []
#     for run in team_runs:
#         user_message = _extract_input_content(run)
#         response = run.get("content") or ""
#         if not isinstance(response, str):
#             response = str(response)

#         m = run.get("metrics") or {}
#         member_responses = []
#         for ar in agents_by_parent.get(run.get("run_id"), []):
#             am = ar.get("metrics") or {}
#             member_responses.append({
#                 "agent_name": ar.get("agent_name") or ar.get("agent_id") or "Agent",
#                 "content": str(ar.get("content") or ""),
#                 "metrics": {
#                     "input_tokens": am.get("input_tokens"),
#                     "output_tokens": am.get("output_tokens"),
#                     "total_tokens": am.get("total_tokens"),
#                     "duration": am.get("duration"),
#                     "time_to_first_token": am.get("time_to_first_token"),
#                 },
#             })

#         result.append({
#             "run_id": run.get("run_id"),
#             "user_message": user_message,
#             "response": response,
#             "member_responses": member_responses,
#             "created_at": run.get("created_at"),
#             "metrics": {
#                 "input_tokens": m.get("input_tokens"),
#                 "output_tokens": m.get("output_tokens"),
#                 "total_tokens": m.get("total_tokens"),
#                 "duration": m.get("duration"),
#                 "time_to_first_token": m.get("time_to_first_token"),
#             },
#         })

#     return {"session_id": session_id, "runs": result}


# async def get_session_analytics(session_id: str) -> dict:
#     db = get_db()
#     state_doc = await db["state"].find_one({"session_id": session_id})
#     if not state_doc:
#         return {"session_id": session_id, "session_metrics": {}, "runs": []}

#     all_runs = state_doc.get("runs") or []
#     session_metrics = (state_doc.get("session_data") or {}).get("session_metrics") or {}

#     team_runs = [r for r in all_runs if r.get("team_id") and not r.get("agent_id")]
#     agent_runs = [r for r in all_runs if r.get("agent_id")]

#     agents_by_parent: dict = {}
#     for ar in agent_runs:
#         pid = ar.get("parent_run_id")
#         if pid:
#             agents_by_parent.setdefault(pid, []).append(ar)

#     run_analytics = []
#     for run in team_runs:
#         m = run.get("metrics") or {}
#         user_message = _extract_input_content(run)
#         preview = user_message[:80] + ("…" if len(user_message) > 80 else "")

#         agent_analytics = []
#         for ar in agents_by_parent.get(run.get("run_id"), []):
#             am = ar.get("metrics") or {}
#             agent_analytics.append({
#                 "agent_name": ar.get("agent_name") or ar.get("agent_id") or "Agent",
#                 "input_tokens": am.get("input_tokens", 0),
#                 "output_tokens": am.get("output_tokens", 0),
#                 "total_tokens": am.get("total_tokens", 0),
#                 "duration": am.get("duration"),
#                 "time_to_first_token": am.get("time_to_first_token"),
#             })

#         run_analytics.append({
#             "run_id": run.get("run_id"),
#             "user_message_preview": preview,
#             "input_tokens": m.get("input_tokens", 0),
#             "output_tokens": m.get("output_tokens", 0),
#             "total_tokens": m.get("total_tokens", 0),
#             "cache_read_tokens": m.get("cache_read_tokens", 0),
#             "duration": m.get("duration"),
#             "time_to_first_token": m.get("time_to_first_token"),
#             "created_at": run.get("created_at"),
#             "agent_runs": agent_analytics,
#         })

#     return {"session_id": session_id, "session_metrics": session_metrics, "runs": run_analytics}


# async def chat(session_id: str, payload: ChatRequest) -> ChatResponse:
#     db = get_db()

#     # ── load session + team in parallel ───────────────────────────────────
#     session, team_doc = await _fetch_session_and_team(session_id, db)

#     agent_docs, tool_docs_by_agent = await _load_agents_and_tools(team_doc, db)
#     agno_team = _build_agno_team(team_doc, agent_docs, tool_docs_by_agent)

#     # # ── inject semantic memory context ────────────────────────────────────
#     # context_chunks = await memory_service.get_context_for_query(session_id, payload.message)
#     # if context_chunks:
#     #     mem_block = (
#     #         "## Conversation memory (relevant past turns — use for context):\n\n"
#     #         + "\n\n---\n\n".join(context_chunks)
#     #     )
#     #     agno_team.instructions = [mem_block] + (agno_team.instructions or [])

#     # ── arun() dispatches all member agents concurrently ──────────────────
#     run_result = await agno_team.arun(payload.message, session_id=session_id)

#     content = run_result.content
#     if not isinstance(content, str):
#         content = str(content) if content is not None else ""

#     member_responses: List[MemberResponse] = []
#     member_response_dicts: list = []
#     for mr in getattr(run_result, "member_responses", []) or []:
#         member_content = getattr(mr, "content", None)
#         if member_content is None:
#             continue
#         agent_name = getattr(mr, "agent_name", None) or getattr(mr, "name", "agent")
#         member_responses.append(MemberResponse(agent_name=str(agent_name), content=str(member_content)))
#         member_response_dicts.append({"agent_name": str(agent_name), "content": str(member_content)})

#     now = datetime.now(timezone.utc)

#     # ── DB write + memory save in parallel ────────────────────────────────
#     await _finalize_chat(
#         db=db,
#         session_id=session_id,
#         team_id=session["team_id"],
#         question=payload.message,
#         answer=content,
#         member_response_dicts=member_response_dicts,
#         now=now,
#     )

#     return ChatResponse(
#         session_id=session_id,
#         team_id=session["team_id"],
#         message=payload.message,
#         response=content,
#         member_responses=member_responses,
#         responded_at=now,
#     )


# async def persist_session_to_graph(session_id: str) -> dict:
#     """
#     Trigger the Cognee pipeline to move session Q&A from Redis into Neo4j graph.
#     Intended to be called manually via POST /sessions/{session_id}/persist-memory.
#     """
#     return await memory_service.persist_session_to_graph(session_id)


# # ---------------------------------------------------------------------------
# # Private async helpers (extracted to keep chat() readable)
# # ---------------------------------------------------------------------------


# async def _fetch_session_and_team(session_id: str, db):
#     """Load session + its team document concurrently."""
#     session = await db["sessions"].find_one({"session_id": session_id})
#     if not session:
#         raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found")

#     team_doc = await db["teams"].find_one({"_id": _oid(session["team_id"])})
#     if not team_doc:
#         raise HTTPException(
#             status_code=status.HTTP_404_NOT_FOUND,
#             detail="Team config not found — it may have been deleted.",
#         )
#     return session, team_doc


# async def _finalize_chat(
#     *,
#     db,
#     session_id: str,
#     team_id: str,
#     question: str,
#     answer: str,
#     member_response_dicts: list,
#     now: datetime,
# ) -> None:
#     """Write session counter update and memory save concurrently."""
#     await db["sessions"].update_one(
#         {"session_id": session_id},
#         {"$set": {"last_active": now}, "$inc": {"message_count": 1}},
#     )
#     await memory_service.save_turn(
#         session_id=session_id,
#         team_id=team_id,
#         question=question,
#         answer=answer,
#         member_responses=member_response_dicts,
#     )