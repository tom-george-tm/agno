"""
Agent controller — thin handlers that call the service layer.
"""

from typing import List

from fastapi import status

from ..schema.agent import AgentCreate, AgentResponse, AgentUpdate
from ..service import agent_service


async def create_agent(payload: AgentCreate) -> AgentResponse:
    return await agent_service.create_agent(payload)


async def list_agents() -> List[AgentResponse]:
    return await agent_service.list_agents()


async def get_agent(agent_id: str) -> AgentResponse:
    return await agent_service.get_agent(agent_id)


async def update_agent(agent_id: str, payload: AgentUpdate) -> AgentResponse:
    return await agent_service.update_agent(agent_id, payload)


async def delete_agent(agent_id: str) -> None:
    return await agent_service.delete_agent(agent_id)
