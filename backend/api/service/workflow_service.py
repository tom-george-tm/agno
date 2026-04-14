"""
Workflow service — CRUD and runner for multi-agent workflows.

Modes:
  sequential — each agent runs in order; the output of agent[n] becomes the
               input of agent[n+1].
  parallel   — all agents run concurrently on the same input; their outputs
               are combined into a single final response.
"""

import asyncio
from datetime import datetime, timezone
from typing import Optional

from agno.agent import Agent
from agno.models.openai import OpenAIChat
from bson import ObjectId
from bson.errors import InvalidId
from fastapi import HTTPException, status

from db import get_db
from ..schema.workflow import WorkflowCreate, WorkflowUpdate
from .tool_service import instantiate_tools


def _oid(v: str) -> ObjectId:
    try:
        return ObjectId(v)
    except (InvalidId, Exception):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Invalid id: {v}")


def _serialize(doc: dict) -> dict:
    doc["id"] = str(doc.pop("_id"))
    return doc


def _build_agent(agent_doc: dict, tool_docs: list[dict]) -> Agent:
    tools = instantiate_tools(tool_docs)
    return Agent(
        name=agent_doc["name"],
        role=agent_doc.get("role") or None,
        description=agent_doc.get("description", ""),
        instructions=agent_doc.get("instructions") or [],
        model=OpenAIChat(id=agent_doc.get("model", "gpt-4o-mini")),
        tools=tools,
        markdown=True,
    )


# ---------------------------------------------------------------------------
# CRUD
# ---------------------------------------------------------------------------


async def create_workflow(payload: WorkflowCreate) -> dict:
    col = get_db()["workflows"]
    doc = {**payload.model_dump(), "created_at": datetime.now(timezone.utc)}
    result = await col.insert_one(doc)
    created = await col.find_one({"_id": result.inserted_id})
    return _serialize(created)


async def list_workflows() -> list:
    col = get_db()["workflows"]
    return [_serialize(doc) async for doc in col.find()]


async def get_workflow(workflow_id: str) -> dict:
    col = get_db()["workflows"]
    doc = await col.find_one({"_id": _oid(workflow_id)})
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Workflow not found")
    return _serialize(doc)


async def update_workflow(workflow_id: str, payload: WorkflowUpdate) -> dict:
    col = get_db()["workflows"]
    updates = {k: v for k, v in payload.model_dump().items() if v is not None}
    if not updates:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No fields to update")
    result = await col.update_one({"_id": _oid(workflow_id)}, {"$set": updates})
    if result.matched_count == 0:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Workflow not found")
    updated = await col.find_one({"_id": _oid(workflow_id)})
    return _serialize(updated)


async def delete_workflow(workflow_id: str) -> None:
    col = get_db()["workflows"]
    result = await col.delete_one({"_id": _oid(workflow_id)})
    if result.deleted_count == 0:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Workflow not found")


async def add_agent(workflow_id: str, agent_id: str) -> dict:
    col = get_db()["workflows"]
    result = await col.update_one(
        {"_id": _oid(workflow_id)},
        {"$addToSet": {"agent_ids": agent_id}},
    )
    if result.matched_count == 0:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Workflow not found")
    updated = await col.find_one({"_id": _oid(workflow_id)})
    return _serialize(updated)


async def remove_agent(workflow_id: str, agent_id: str) -> dict:
    col = get_db()["workflows"]
    result = await col.update_one(
        {"_id": _oid(workflow_id)},
        {"$pull": {"agent_ids": agent_id}},
    )
    if result.matched_count == 0:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Workflow not found")
    updated = await col.find_one({"_id": _oid(workflow_id)})
    return _serialize(updated)


# ---------------------------------------------------------------------------
# Runner
# ---------------------------------------------------------------------------


async def _load_agent_with_tools(agent_id: str, db) -> tuple[dict, Agent]:
    agent_doc = await db["agents"].find_one({"_id": _oid(agent_id)})
    if not agent_doc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Agent {agent_id} not found",
        )
    tool_ids = agent_doc.get("tool_ids") or []
    tool_docs = []
    if tool_ids:
        oids = [_oid(tid) for tid in tool_ids]
        tool_docs = await db["tools"].find({"_id": {"$in": oids}}).to_list(length=None)
    agent = _build_agent(agent_doc, tool_docs)
    return agent_doc, agent


async def run_workflow(workflow_id: str, message: str, session_id: Optional[str] = None) -> dict:
    db = get_db()
    wf_doc = await db["workflows"].find_one({"_id": _oid(workflow_id)})
    if not wf_doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Workflow not found")

    agent_ids = wf_doc.get("agent_ids") or []
    if not agent_ids:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Workflow has no agents — add agents before running.",
        )

    mode = wf_doc.get("mode", "sequential")

    # Load all agents with their tools
    loaded = [await _load_agent_with_tools(aid, db) for aid in agent_ids]

    steps = []

    if mode == "sequential":
        current_input = message
        for agent_doc, agent in loaded:
            result = await asyncio.to_thread(agent.run, current_input)
            output = result.content or ""
            if not isinstance(output, str):
                output = str(output)
            steps.append({
                "agent_name": agent_doc["name"],
                "input": current_input,
                "output": output,
            })
            current_input = output
        final_response = current_input

    else:  # parallel
        async def run_one(agent_doc, agent):
            result = await asyncio.to_thread(agent.run, message)
            output = result.content or ""
            if not isinstance(output, str):
                output = str(output)
            return {"agent_name": agent_doc["name"], "input": message, "output": output}

        steps = await asyncio.gather(*[run_one(ad, a) for ad, a in loaded])
        steps = list(steps)
        combined = "\n\n---\n\n".join(
            f"**{s['agent_name']}**:\n{s['output']}" for s in steps
        )
        final_response = combined

    return {
        "workflow_id": str(wf_doc["_id"]),
        "workflow_name": wf_doc["name"],
        "mode": mode,
        "message": message,
        "final_response": final_response,
        "steps": steps,
    }
