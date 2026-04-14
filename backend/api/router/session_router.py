"""
Session router — URL bindings only. Logic lives in the controller / service layers.
"""

from typing import List, Optional

from fastapi import APIRouter, WebSocket, status

from ..controller import session_controller
from ..schema.session import ChatRequest, ChatResponse, SessionCreate, SessionResponse

router = APIRouter(prefix="/sessions", tags=["Sessions"])


@router.post("", response_model=SessionResponse, status_code=status.HTTP_201_CREATED)
async def create_session(payload: SessionCreate):
    """
    Start a new chat session for a team.
    Pass an optional `message` to immediately run the team and get a first response.
    """
    return await session_controller.create_session(payload)


@router.get("", response_model=List[SessionResponse])
async def list_sessions(team_id: Optional[str] = None):
    """List all sessions. Optionally filter by team_id."""
    return await session_controller.list_sessions(team_id)


@router.get("/{session_id}", response_model=SessionResponse)
async def get_session(session_id: str):
    """Get session metadata by its UUID session_id."""
    return await session_controller.get_session(session_id)


@router.delete("/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_session(session_id: str):
    """Delete a session by its UUID session_id."""
    return await session_controller.delete_session(session_id)


@router.get("/{session_id}/history")
async def get_session_history(session_id: str):
    """Return the full chat history (user↔team exchanges) for a session."""
    return await session_controller.get_session_history(session_id)


@router.get("/{session_id}/analytics")
async def get_session_analytics(session_id: str):
    """Return token usage and timing analytics for the entire session."""
    return await session_controller.get_session_analytics(session_id)


@router.post("/{session_id}/chat", response_model=ChatResponse)
async def chat(session_id: str, payload: ChatRequest):
    """Send a message to the team and receive the response."""
    return await session_controller.chat(session_id, payload)


@router.websocket("/{session_id}/ws")
async def chat_ws(websocket: WebSocket, session_id: str):
    """WebSocket endpoint for real-time streaming chat with reasoning."""
    await session_controller.chat_ws(websocket, session_id)


@router.post("/{session_id}/persist-memory", status_code=status.HTTP_200_OK)
async def persist_memory(session_id: str):
    """Ingest this session's Q&A turns into the Cognee/Neo4j long-term knowledge graph."""
    return await session_controller.persist_memory(session_id)


@router.get("/{session_id}/memory")
async def get_short_term_memory(session_id: str):
    """Return the short-term Redis memory (last N turns) for a session."""
    return await session_controller.get_short_term_memory(session_id)
