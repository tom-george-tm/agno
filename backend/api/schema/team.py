from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field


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
    reasoning: bool = Field(default=False, examples=[True, False])
    planning: bool = Field(default=False, examples=[True, False])
    stream: bool = Field(default=False, examples=[True, False])


class TeamUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    instructions: Optional[List[str]] = None
    model: Optional[str] = None
    reasoning: Optional[bool] = None
    planning: Optional[bool] = None
    stream: Optional[bool] = None


class TeamResponse(TeamCreate):
    id: str
    agent_ids: List[str]
    created_at: datetime
