from typing import List
from fastapi import APIRouter, status
from ..controller import tool_controller
from ..schema.tool import ToolCreate, ToolUpdate, ToolResponse, ToolTypeInfo

router = APIRouter(prefix="/tools", tags=["Tools"])


@router.get("/types", response_model=List[ToolTypeInfo])
async def get_tool_types():
    """Return all supported tool types with their config schema."""
    return await tool_controller.get_tool_types()


@router.post("", response_model=ToolResponse, status_code=status.HTTP_201_CREATED)
async def create_tool(payload: ToolCreate):
    """Create a new tool configuration."""
    return await tool_controller.create_tool(payload)


@router.get("", response_model=List[ToolResponse])
async def list_tools():
    """List all configured tools."""
    return await tool_controller.list_tools()


@router.get("/{tool_id}", response_model=ToolResponse)
async def get_tool(tool_id: str):
    """Get a tool by ID."""
    return await tool_controller.get_tool(tool_id)


@router.patch("/{tool_id}", response_model=ToolResponse)
async def update_tool(tool_id: str, payload: ToolUpdate):
    """Update a tool configuration."""
    return await tool_controller.update_tool(tool_id, payload)


@router.delete("/{tool_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_tool(tool_id: str):
    """Delete a tool."""
    return await tool_controller.delete_tool(tool_id)
