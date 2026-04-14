"""
Session controller — thin handlers that call the service layer.
"""

from typing import List, Optional

from ..schema.session import ChatRequest, ChatResponse, SessionCreate, SessionResponse
from ..service import session_service


async def create_session(payload: SessionCreate) -> SessionResponse:
    return await session_service.create_session(payload)


async def list_sessions(team_id: Optional[str] = None) -> List[SessionResponse]:
    return await session_service.list_sessions(team_id)


async def get_session(session_id: str) -> SessionResponse:
    return await session_service.get_session(session_id)


async def delete_session(session_id: str) -> None:
    return await session_service.delete_session(session_id)


async def get_session_history(session_id: str) -> dict:
    return await session_service.get_session_history(session_id)


async def get_session_analytics(session_id: str) -> dict:
    return await session_service.get_session_analytics(session_id)


async def chat(session_id: str, payload: ChatRequest) -> ChatResponse:
    return await session_service.chat(session_id, payload)


async def chat_ws(websocket, session_id: str):
    return await session_service.stream_chat(websocket, session_id)


async def persist_memory(session_id: str) -> dict:
    return await session_service.persist_session_to_graph(session_id)


async def get_short_term_memory(session_id: str) -> dict:
    from ..service import memory_service
    turns = await memory_service.get_mongo_history(session_id, last_n=10)
    return {"session_id": session_id, "turns": turns}
