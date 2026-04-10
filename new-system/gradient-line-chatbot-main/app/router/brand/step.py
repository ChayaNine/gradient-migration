from fastapi import APIRouter, Depends, Query
from sqlmodel import select
from typing import List, Optional

from app.models.brand import ChatStep
from app.services.brand import ChatStepService
from app.core.dependencies import provide_services

router = APIRouter(prefix="/{brand_id}/steps", tags=["Chat Steps"])


@router.get("/", response_model=List[ChatStep])
def list_steps(
    brand_id: int,
    is_line: Optional[bool] = Query(
        False, description="Filter by is_line flag (true or false)"
    ),
    service: ChatStepService = Depends(provide_services(ChatStepService)),
):
    query = select(ChatStep).where(ChatStep.brand_id == brand_id)
    if is_line is not None:
        query = query.where(ChatStep.is_line == is_line)

    return service.session.exec(query.order_by(ChatStep.created_at.asc())).all()


@router.post("/", response_model=ChatStep)
def create_step(
    brand_id: int,
    step: ChatStep,
    service: ChatStepService = Depends(provide_services(ChatStepService)),
):
    step.brand_id = brand_id
    return service.create(step)


@router.put("/{step_id}", response_model=ChatStep)
def update_step(
    brand_id: int,
    step_id: int,
    step: ChatStep,
    service: ChatStepService = Depends(provide_services(ChatStepService)),
):
    print(step.dict())
    existing = service.get(step_id)
    if existing:
        step.brand_id = brand_id
        return service.update(step_id, step)
    step.brand_id = brand_id
    return service.create(step)


@router.delete("/{step_id}")
def delete_step(
    step_id: int, service: ChatStepService = Depends(provide_services(ChatStepService))
):
    service.delete(step_id)
    return {"message": "Step deleted successfully"}


@router.get("/{step_id}", response_model=ChatStep)
def get_step(
    step_id: int, service: ChatStepService = Depends(provide_services(ChatStepService))
):
    return service.get(step_id)


