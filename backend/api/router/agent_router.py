"""
Agent router — URL bindings only. Logic lives in the controller / service layers.
"""

from typing import List

from fastapi import APIRouter, status

from ..controller import agent_controller
from ..schema.agent import AgentCreate, AgentResponse, AgentUpdate

router = APIRouter(prefix="/agents", tags=["Agents"])


@router.post("", response_model=AgentResponse, status_code=status.HTTP_201_CREATED)
async def create_agent(payload: AgentCreate):
    """Create a new agent configuration."""
    return await agent_controller.create_agent(payload)


@router.get("", response_model=List[AgentResponse])
async def list_agents():
    """Return all saved agent configurations."""
    return await agent_controller.list_agents()


@router.get("/{agent_id}", response_model=AgentResponse)
async def get_agent(agent_id: str):
    """Return a single agent by its MongoDB id."""
    return await agent_controller.get_agent(agent_id)


@router.patch("/{agent_id}", response_model=AgentResponse)
async def update_agent(agent_id: str, payload: AgentUpdate):
    """Partially update an agent configuration."""
    return await agent_controller.update_agent(agent_id, payload)


@router.delete("/{agent_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_agent(agent_id: str):
    """Delete an agent by its MongoDB id."""
    return await agent_controller.delete_agent(agent_id)
