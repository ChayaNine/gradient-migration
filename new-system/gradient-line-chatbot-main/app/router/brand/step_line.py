# app/api/line_steps.py

from fastapi import APIRouter, Depends, Query, HTTPException
from sqlmodel import select
from typing import List, Optional

from app.models.brand import LineChatStep
from app.services.brand import get_line_chat_step_service, LineChatStepService
from app.core.database import get_session

router = APIRouter(prefix="/{brand_id}/line-steps", tags=["LINE Chat Steps"])


@router.get("/", response_model=List[LineChatStep])
def list_line_steps(
    brand_id: int,
    service: LineChatStepService = Depends(get_line_chat_step_service),
):
    """
    List all LINE chat steps for a brand.
    """
    query = select(LineChatStep).where(LineChatStep.brand_id == brand_id)
    return service.session.exec(query.order_by(LineChatStep.created_at.asc())).all()


@router.post("/", response_model=LineChatStep)
def create_line_step(
    brand_id: int,
    step: LineChatStep,
    service: LineChatStepService = Depends(get_line_chat_step_service),
):
    """
    Create a new LINE chat step under the given brand.
    """
    step.brand_id = brand_id
    return service.create(step)


@router.put("/{step_id}", response_model=LineChatStep)
def update_line_step(
    brand_id: int,
    step_id: int,
    step_data: LineChatStep,
    service: LineChatStepService = Depends(get_line_chat_step_service),
):
    """
    Update an existing LINE chat step (or create if not exists).
    """
    existing = service.session.get(LineChatStep, step_id)
    if existing:
        if existing.brand_id != brand_id:
            raise HTTPException(status_code=404, detail="LINE step not found")
        step_data.id = step_id
        step_data.brand_id = brand_id
        return service.update(step_id,step_data)
    # if not exist, treat as create
    step_data.brand_id = brand_id
    return service.create(step_data)


@router.delete("/{step_id}")
def delete_line_step(
    brand_id: int,
    step_id: int,
    service: LineChatStepService = Depends(get_line_chat_step_service),
):
    """
    Delete a LINE chat step.
    """
    existing = service.session.get(LineChatStep, step_id)
    if not existing or existing.brand_id != brand_id:
        raise HTTPException(status_code=404, detail="LINE step not found")
    service.delete(step_id)
    return {"message": "LINE step deleted successfully"}


@router.get("/{step_id}", response_model=LineChatStep)
def get_line_step(
    brand_id: int,
    step_id: int,
    service: LineChatStepService = Depends(get_line_chat_step_service),
):
    """
    Get a single LINE chat step by ID.
    """
    existing = service.session.get(LineChatStep, step_id)
    if not existing or existing.brand_id != brand_id:
        raise HTTPException(status_code=404, detail="LINE step not found")
    return existing
