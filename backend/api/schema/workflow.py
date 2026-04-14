from datetime import datetime
from typing import Any, Optional
from pydantic import BaseModel


class WorkflowCreate(BaseModel):
    name: str
    description: str
    instructions: list[str] = []
    agent_ids: list[str] = []
    mode: str = "sequential"   # "sequential" | "parallel"
    model: str = "gpt-4o-mini"


class WorkflowUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    instructions: Optional[list[str]] = None
    agent_ids: Optional[list[str]] = None
    mode: Optional[str] = None
    model: Optional[str] = None


class WorkflowResponse(BaseModel):
    id: str
    name: str
    description: str
    instructions: list[str]
    agent_ids: list[str]
    mode: str
    model: str
    created_at: datetime


class WorkflowRunRequest(BaseModel):
    message: str
    session_id: Optional[str] = None


class StepResponse(BaseModel):
    agent_name: str
    input: str
    output: str


class WorkflowRunResponse(BaseModel):
    workflow_id: str
    workflow_name: str
    mode: str
    message: str
    final_response: str
    steps: list[StepResponse]
