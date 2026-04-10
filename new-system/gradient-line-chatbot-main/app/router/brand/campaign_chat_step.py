from fastapi import APIRouter, Depends
from sqlmodel import select
from typing import List

from app.models.brand import BrandCampaignChatStep
from app.services.brand import BrandCampaignChatStepService
from app.core.dependencies import provide_services

router = APIRouter(
    prefix="/{brand_id}/campaigns/{campaign_id}/steps", tags=["Campaign Steps"]
)


@router.get("/", response_model=List[BrandCampaignChatStep])
def list_steps(
    campaign_id: int,
    service: BrandCampaignChatStepService = Depends(
        provide_services(BrandCampaignChatStepService)
    ),
):
    return service.session.exec(
        select(BrandCampaignChatStep).where(
            BrandCampaignChatStep.brand_campaign_id == campaign_id
        )
    ).all()


@router.post("/", response_model=BrandCampaignChatStep)
def create_step(
    campaign_id: int,
    step: BrandCampaignChatStep,
    service: BrandCampaignChatStepService = Depends(
        provide_services(BrandCampaignChatStepService)
    ),
):
    step.brand_campaign_id = campaign_id
    return service.create(step)


@router.put("/{step_id}", response_model=BrandCampaignChatStep)
def update_step(
    campaign_id: int,
    step_id: int,
    step: BrandCampaignChatStep,
    service: BrandCampaignChatStepService = Depends(
        provide_services(BrandCampaignChatStepService)
    ),
):
    existing = service.get(step_id)
    if existing:
        step.brand_campaign_id = campaign_id
        return service.update(step_id, step)
    step.brand_campaign_id = campaign_id
    return service.create(step)


@router.delete("/{step_id}")
def delete_step(
    step_id: int,
    service: BrandCampaignChatStepService = Depends(
        provide_services(BrandCampaignChatStepService)
    ),
):
    service.delete(step_id)
    return {"ok": True}
