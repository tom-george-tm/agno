from typing import List
from ..schema.tool import ToolCreate, ToolUpdate, ToolResponse, ToolTypeInfo
from ..service import tool_service


async def get_tool_types() -> list:
    return tool_service.get_available_tool_types()


async def create_tool(payload: ToolCreate) -> dict:
    return await tool_service.create_tool(payload)


async def list_tools() -> list:
    return await tool_service.list_tools()


async def get_tool(tool_id: str) -> dict:
    return await tool_service.get_tool(tool_id)


async def update_tool(tool_id: str, payload: ToolUpdate) -> dict:
    return await tool_service.update_tool(tool_id, payload)


async def delete_tool(tool_id: str) -> None:
    return await tool_service.delete_tool(tool_id)
