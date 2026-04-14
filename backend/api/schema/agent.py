from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field


class AgentCreate(BaseModel):
    name: str = Field(..., examples=["Customer Support Agent"])
    role: Optional[str] = Field(None, examples=["Expert Nutritionist"])
    description: str = Field(..., examples=["Handles customer queries politely and professionally."])
    instructions: List[str] = Field(
        ...,
        examples=[["Always greet the user by name.", "Keep answers concise and friendly."]],
    )
    model: str = Field(default="gpt-4o-mini", examples=["gpt-4o-mini", "gpt-4o"])
    reasoning: bool = Field(default=False, examples=[True, False])
    planning: bool = Field(default=False, examples=[True, False])
    stream: bool = Field(default=False, examples=[True, False])
    tool_ids: List[str] = Field(default_factory=list)


class AgentUpdate(BaseModel):
    name: Optional[str] = None
    role: Optional[str] = None
    description: Optional[str] = None
    instructions: Optional[List[str]] = None
    model: Optional[str] = None
    reasoning: Optional[bool] = None
    planning: Optional[bool] = None
    stream: Optional[bool] = None
    tool_ids: Optional[List[str]] = None


class AgentResponse(AgentCreate):
    id: str
    created_at: datetime
