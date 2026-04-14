from datetime import datetime
from typing import Any, Optional
from pydantic import BaseModel


class ToolCreate(BaseModel):
    name: str
    description: str
    tool_type: str
    config: dict[str, Any] = {}


class ToolUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    config: Optional[dict[str, Any]] = None


class ToolResponse(BaseModel):
    id: str
    name: str
    description: str
    tool_type: str
    config: dict[str, Any]
    created_at: datetime


class ToolTypeInfo(BaseModel):
    tool_type: str
    label: str
    description: str
    config_schema: dict[str, Any]
