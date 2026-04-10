from fastapi import APIRouter, Depends

from sqlmodel import select

from app.models.brand import BrandFAQPrompt
from app.services.brand import BrandFAQPromptService
from app.core.dependencies import provide_services

router = APIRouter(prefix="/{brand_id}/faq", tags=["Brand FAQ prompt"])


@router.get("/", response_model=BrandFAQPrompt)
def get_faq(
    brand_id: int,
    service: BrandFAQPromptService = Depends(provide_services(BrandFAQPromptService)),
):
    return service.session.exec(
        select(BrandFAQPrompt).where(BrandFAQPrompt.brand_id == brand_id)
    ).first()


@router.put("/", response_model=BrandFAQPrompt)
def update_faq(
    brand_id: int,
    faq: BrandFAQPrompt,
    service: BrandFAQPromptService = Depends(provide_services(BrandFAQPromptService)),
):
    existing = service.session.exec(
        select(BrandFAQPrompt).where(BrandFAQPrompt.brand_id == brand_id)
    ).first()
    if existing:
        return service.update(existing.id, faq)
    faq.brand_id = brand_id
    return service.create(faq)
