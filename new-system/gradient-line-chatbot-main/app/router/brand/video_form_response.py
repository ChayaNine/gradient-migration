from fastapi import APIRouter, Depends
from sqlmodel import select

from app.models.brand import VideoFormResponse
from app.services.brand import VideoFormResponseService
from app.core.dependencies import provide_services

router = APIRouter(prefix="/{brand_id}/video_form", tags=["Video Form Response"])


@router.get("/", response_model=VideoFormResponse)
def get_video_form(
    brand_id: int,
    service: VideoFormResponseService = Depends(
        provide_services(VideoFormResponseService)
    ),
):
    return service.session.exec(
        select(VideoFormResponse).where(VideoFormResponse.brand_id == brand_id)
    ).first()


@router.post("/", response_model=VideoFormResponse)
def create_video_form(
    brand_id: int,
    form: VideoFormResponse,
    service: VideoFormResponseService = Depends(
        provide_services(VideoFormResponseService)
    ),
):
    form.brand_id = brand_id
    return service.create(form)


@router.put("/{video_form_response_id}", response_model=VideoFormResponse)
def update_video_form(
    brand_id: int,
    video_form_response_id: int,
    form: VideoFormResponse,
    service: VideoFormResponseService = Depends(
        provide_services(VideoFormResponseService)
    ),
):
    existing = service.session.exec(
        select(VideoFormResponse).where(VideoFormResponse.id == video_form_response_id)
    ).first()
    if existing:
        return service.update(existing.id, form)
    form.brand_id = brand_id
    return service.create(form)
