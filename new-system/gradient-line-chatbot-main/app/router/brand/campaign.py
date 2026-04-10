from fastapi import APIRouter, Depends
from sqlmodel import select
from typing import List
from pydantic import BaseModel
from app.utils import to_camel

from app.models.brand import BrandCampaign, ChatStep, BrandCampaignChatStep
from app.services.brand import BrandCampaignService, BrandCampaignChatStepService, BrandServices, get_brand_services
from app.core.dependencies import provide_services

router = APIRouter(prefix="/{brand_id}/campaigns", tags=["Brand Campaign"])


class CreateCampaignRequest(BaseModel):
    campaign: BrandCampaign
    steps: List[ChatStep] = []

    class Config:
        alias_generator = to_camel
        populate_by_name = True
        from_attributes = True  # If using ORM models


@router.get("/", response_model=List[CreateCampaignRequest])
def list_campaigns(
    brand_id: int,
    service: BrandServices = Depends(get_brand_services),
):
    # 1. Get all campaigns for this brand
    campaigns = service.brand_campaign.session.exec(
        select(BrandCampaign).where(BrandCampaign.brand_id == brand_id)
    ).all()

    results: List[CreateCampaignRequest] = []

    for campaign in campaigns:
        # 2. Get all associated BrandCampaignChatSteps ordered by step_order
        campaign_chat_steps = service.brand_campaign_chat_step.session.exec(
            select(BrandCampaignChatStep)
            .where(BrandCampaignChatStep.brand_campaign_id == campaign.id)
            .order_by(BrandCampaignChatStep.step_order.asc())
        ).all()

        # 3. Collect ChatSteps from the relationships
        steps = [chat_step.chat_step for chat_step in campaign_chat_steps if chat_step.chat_step]

        # 4. Append to result list
        results.append(CreateCampaignRequest(campaign=campaign, steps=steps))

    return results


@router.post("/", response_model=CreateCampaignRequest)
def create_campaign(
    brand_id: int,
    data: CreateCampaignRequest,
    service: BrandCampaignService = Depends(provide_services(BrandCampaignService)),
    brand_campaign_chat_step_service: BrandCampaignChatStepService = Depends(
        provide_services(BrandCampaignChatStepService)
    ),
):
    campaign = data.campaign
    steps = data.steps

    campaign.brand_id = brand_id

    campaign = service.create(campaign)

    chat_step_orders = [
        BrandCampaignChatStep(
            brand_campaign_id=campaign.id,
            chat_step_id=step.id,
            step_order=index + 1,  # Step order starts from 1
        )
        for index, step in enumerate(steps)
    ]

    brand_campaign_chat_step_service.remove_all_steps_by_campaign_id(campaign.id)

    if chat_step_orders:
        brand_campaign_chat_step_service.create_many(chat_step_orders)

    return {
        "campaign": campaign,
        "steps": steps,
    }


@router.put("/{campaign_id}", response_model=CreateCampaignRequest)
def update_campaign(
    brand_id: int,
    campaign_id: int,
    data: CreateCampaignRequest,
    service: BrandCampaignService = Depends(provide_services(BrandCampaignService)),
    brand_campaign_chat_step_service: BrandCampaignChatStepService = Depends(
        provide_services(BrandCampaignChatStepService)
    ),
):
    campaign = data.campaign
    steps = data.steps

    existing = service.get(campaign_id)
    if existing:
        campaign.brand_id = brand_id
        campaign = service.update(campaign_id, campaign)
    else:
        campaign.brand_id = brand_id
        campaign = service.create(campaign)

    chat_step_orders = [
        BrandCampaignChatStep(
            brand_campaign_id=campaign.id,
            chat_step_id=step.id,
            step_order=index + 1,  # Step order starts from 1
        )
        for index, step in enumerate(steps)
    ]

    brand_campaign_chat_step_service.remove_all_steps_by_campaign_id(campaign.id)

    if chat_step_orders:
        brand_campaign_chat_step_service.create_many(chat_step_orders)

    return {
        "campaign": campaign,
        "steps": steps,
    }


@router.delete("/{campaign_id}")
def delete_campaign(
    campaign_id: int,
    service: BrandCampaignService = Depends(provide_services(BrandCampaignService)),
    brand_campaign_chat_step_service: BrandCampaignChatStepService = Depends(
        provide_services(BrandCampaignChatStepService)
    ),
):
    brand_campaign_chat_step_service.remove_all_steps_by_campaign_id(campaign_id)
    service.delete(campaign_id)
    return {"ok": True}


@router.get("/{campaign_id}/steps", response_model=List[ChatStep])
def list_campaign_steps(
    campaign_id: int,
    service: BrandCampaignChatStepService = Depends(provide_services(BrandCampaignChatStepService)),
):
    # Get all associated BrandCampaignChatSteps ordered by step_order
    campaign_chat_steps = service.session.exec(
        select(BrandCampaignChatStep)
        .where(BrandCampaignChatStep.brand_campaign_id == campaign_id)
        .order_by(BrandCampaignChatStep.step_order.asc())
    ).all()

    # Collect ChatSteps from the relationships
    steps = [chat_step.chat_step for chat_step in campaign_chat_steps if chat_step.chat_step]

    return steps
