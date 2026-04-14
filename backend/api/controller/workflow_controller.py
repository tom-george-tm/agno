from typing import Optional
from ..schema.workflow import WorkflowCreate, WorkflowUpdate, WorkflowRunRequest
from ..service import workflow_service


async def create_workflow(payload: WorkflowCreate) -> dict:
    return await workflow_service.create_workflow(payload)


async def list_workflows() -> list:
    return await workflow_service.list_workflows()


async def get_workflow(workflow_id: str) -> dict:
    return await workflow_service.get_workflow(workflow_id)


async def update_workflow(workflow_id: str, payload: WorkflowUpdate) -> dict:
    return await workflow_service.update_workflow(workflow_id, payload)


async def delete_workflow(workflow_id: str) -> None:
    return await workflow_service.delete_workflow(workflow_id)


async def add_agent(workflow_id: str, agent_id: str) -> dict:
    return await workflow_service.add_agent(workflow_id, agent_id)


async def remove_agent(workflow_id: str, agent_id: str) -> dict:
    return await workflow_service.remove_agent(workflow_id, agent_id)


async def run_workflow(workflow_id: str, payload: WorkflowRunRequest) -> dict:
    return await workflow_service.run_workflow(
        workflow_id, payload.message, payload.session_id
    )
