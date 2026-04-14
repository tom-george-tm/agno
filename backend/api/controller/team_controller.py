"""
Team controller — thin handlers that call the service layer.
"""

from typing import List

from ..schema.team import TeamCreate, TeamResponse, TeamUpdate
from ..service import team_service


async def create_team(payload: TeamCreate) -> TeamResponse:
    return await team_service.create_team(payload)


async def list_teams() -> List[TeamResponse]:
    return await team_service.list_teams()


async def get_team(team_id: str) -> TeamResponse:
    return await team_service.get_team(team_id)


async def update_team(team_id: str, payload: TeamUpdate) -> TeamResponse:
    return await team_service.update_team(team_id, payload)


async def add_agent_to_team(team_id: str, agent_id: str) -> TeamResponse:
    return await team_service.add_agent_to_team(team_id, agent_id)


async def remove_agent_from_team(team_id: str, agent_id: str) -> TeamResponse:
    return await team_service.remove_agent_from_team(team_id, agent_id)


async def delete_team(team_id: str) -> None:
    return await team_service.delete_team(team_id)
