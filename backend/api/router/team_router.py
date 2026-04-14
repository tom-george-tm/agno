"""
Team router — URL bindings only. Logic lives in the controller / service layers.
"""

from typing import List

from fastapi import APIRouter, status

from ..controller import team_controller
from ..schema.team import TeamCreate, TeamResponse, TeamUpdate

router = APIRouter(prefix="/teams", tags=["Teams"])


@router.post("", response_model=TeamResponse, status_code=status.HTTP_201_CREATED)
async def create_team(payload: TeamCreate):
    """Create a new team configuration."""
    return await team_controller.create_team(payload)


@router.get("", response_model=List[TeamResponse])
async def list_teams():
    """Return all saved team configurations."""
    return await team_controller.list_teams()


@router.get("/{team_id}", response_model=TeamResponse)
async def get_team(team_id: str):
    """Return a single team by its MongoDB id."""
    return await team_controller.get_team(team_id)


@router.patch("/{team_id}", response_model=TeamResponse)
async def update_team(team_id: str, payload: TeamUpdate):
    """Partially update a team's config."""
    return await team_controller.update_team(team_id, payload)


@router.post("/{team_id}/agents/{agent_id}", response_model=TeamResponse)
async def add_agent_to_team(team_id: str, agent_id: str):
    """Add an existing agent to a team. Duplicate additions are ignored."""
    return await team_controller.add_agent_to_team(team_id, agent_id)


@router.delete("/{team_id}/agents/{agent_id}", response_model=TeamResponse)
async def remove_agent_from_team(team_id: str, agent_id: str):
    """Remove an agent from a team."""
    return await team_controller.remove_agent_from_team(team_id, agent_id)


@router.delete("/{team_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_team(team_id: str):
    """Delete a team by its MongoDB id."""
    return await team_controller.delete_team(team_id)
