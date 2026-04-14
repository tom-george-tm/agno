from typing import List
from fastapi import APIRouter, status
from ..controller import workflow_controller
from ..schema.workflow import (
    WorkflowCreate, WorkflowUpdate, WorkflowResponse,
    WorkflowRunRequest, WorkflowRunResponse,
)

router = APIRouter(prefix="/workflows", tags=["Workflows"])


@router.post("", response_model=WorkflowResponse, status_code=status.HTTP_201_CREATED)
async def create_workflow(payload: WorkflowCreate):
    """Create a new workflow."""
    return await workflow_controller.create_workflow(payload)


@router.get("", response_model=List[WorkflowResponse])
async def list_workflows():
    """List all workflows."""
    return await workflow_controller.list_workflows()


@router.get("/{workflow_id}", response_model=WorkflowResponse)
async def get_workflow(workflow_id: str):
    """Get a workflow by ID."""
    return await workflow_controller.get_workflow(workflow_id)


@router.patch("/{workflow_id}", response_model=WorkflowResponse)
async def update_workflow(workflow_id: str, payload: WorkflowUpdate):
    """Update a workflow."""
    return await workflow_controller.update_workflow(workflow_id, payload)


@router.delete("/{workflow_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_workflow(workflow_id: str):
    """Delete a workflow."""
    return await workflow_controller.delete_workflow(workflow_id)


@router.post("/{workflow_id}/agents/{agent_id}", response_model=WorkflowResponse)
async def add_agent(workflow_id: str, agent_id: str):
    """Add an agent to a workflow."""
    return await workflow_controller.add_agent(workflow_id, agent_id)


@router.delete("/{workflow_id}/agents/{agent_id}", response_model=WorkflowResponse)
async def remove_agent(workflow_id: str, agent_id: str):
    """Remove an agent from a workflow."""
    return await workflow_controller.remove_agent(workflow_id, agent_id)


@router.post("/{workflow_id}/run", response_model=WorkflowRunResponse)
async def run_workflow(workflow_id: str, payload: WorkflowRunRequest):
    """Run a workflow with the given message."""
    return await workflow_controller.run_workflow(workflow_id, payload)
