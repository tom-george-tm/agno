from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field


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
