from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlmodel import select

from app.models.kol import KolVideo, KolLine, KolCampaign, KolProcess
from app.services.kol import KolVideoService
from app.services.brand import BrandCampaignService, BrandInfoService
from app.utils.external_services.line_services import LineServices
from app.core.dependencies import provide_services

router = APIRouter(prefix="/{brand_id}/kol_videos", tags=["Kol Video"])

@router.get("/", response_model=List[KolVideo])
def list_kol_videos(
    brand_id: int,
    service: KolVideoService = Depends(provide_services(KolVideoService)),
):
    return service.session.exec(
        select(KolVideo).join(KolLine).where(KolLine.brand_id == brand_id)
    ).all()

@router.post("/", response_model=KolVideo)
def create_kol_video(
    kol_video: KolVideo,
    service: KolVideoService = Depends(provide_services(KolVideoService)),
):
    return service.create(kol_video)


@router.post("/sections/{section_number}", response_model=KolVideo)
def create_kol_video_section(
    brand_id: int,
    section_number: int,
    line_user_id: str,
    video_link: str,
    gen_code: Optional[str] = None,
    brand_campaign_id: Optional[int] = None,
    service: KolVideoService = Depends(provide_services(KolVideoService)),
):
    """Create a KolVideo row for a specific section (1 or 2).

    - `kol_line_id` is required to associate the video to a KolLine.
    - Optionally provide `brand_campaign_id`, `gen_code` and `video_link`.
    """

    # find KolLine by line_user_id and ensure it belongs to the brand
    kol_line = service.session.exec(
        select(KolLine).where(KolLine.line_user_id == line_user_id, KolLine.brand_id == brand_id)
    ).first()

    if not kol_line:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="KolLine not found for this brand and line_user_id")

    # infer brand campaign id if not provided
    target_brand_campaign_id = brand_campaign_id
    if not target_brand_campaign_id:
        kol_campaign = service.session.exec(
            select(KolCampaign)
            .where(KolCampaign.kol_line_id == kol_line.id)
            .order_by(KolCampaign.created_at.desc())
        ).first()
        if kol_campaign:
            target_brand_campaign_id = kol_campaign.brand_campaign_id

    # Try to find existing KolVideo for this kol_line + brand_campaign + section
    existing_query = select(KolVideo).where(
        KolVideo.kol_line_id == kol_line.id,
        KolVideo.sections == section_number,
    )
    if target_brand_campaign_id is not None:
        existing_query = existing_query.where(KolVideo.brand_campaign_id == target_brand_campaign_id)
    else:
        # if no campaign inferred, prefer the most recent matching kol_line+section
        existing_query = existing_query.order_by(KolVideo.created_at.desc())

    existing = service.session.exec(existing_query).first()

    if existing:
        # update existing
        existing.video_link = video_link
        existing.gen_code = gen_code
        updated = service.update(existing.id, existing)
        created = updated
    else:
        kol_video = KolVideo(
            brand_campaign_id=target_brand_campaign_id,
            kol_line_id=kol_line.id,
            video_link=video_link,
            gen_code=gen_code,
            sections=section_number,
        )

        created = service.create(kol_video)

    # If this campaign has two section videos (1 & 2), advance the current KolProcess step
    target_brand_campaign_id = brand_campaign_id

    # count videos for this kol_line and brand_campaign
    if target_brand_campaign_id is not None:
        videos = service.session.exec(
            select(KolVideo).where(
                KolVideo.kol_line_id == kol_line.id,
                KolVideo.brand_campaign_id == target_brand_campaign_id,
            )
        ).all()

        if len(videos) >= 1:
            try:
                # advance current KolProcess to next chat step ONLY when the current
                # chat step has check_before_pass set to "VIDEO_FORM"
                kol_process = service.session.exec(
                    select(KolProcess).where(KolProcess.kol_line_id == kol_line.id).order_by(KolProcess.timestamp.desc())
                ).first()

                if kol_process and getattr(kol_process, "kol_campaign", None):
                    current_chat_step = getattr(kol_process, "chat_step", None)
                    if current_chat_step and getattr(current_chat_step, "check_before_pass", "").lower() == "video_form":
                        try:
                            brand_campaign_service = BrandCampaignService(service.session)
                            next_step = brand_campaign_service.get_next_step(
                                brand_campaign_id=target_brand_campaign_id,
                                current_step_id=current_chat_step.id,
                            )
                            if next_step:
                                kol_process.chat_step_id = next_step.id
                                service.session.add(kol_process)
                                service.session.commit()
                                service.session.refresh(kol_process)

                                # send LINE push message to the kol to notify skip
                                try:
                                    brand_info_service = BrandInfoService(service.session)
                                    brand_info = brand_info_service.get_by_brand_id(brand_id)
                                    if brand_info and brand_info.line_access_token and brand_info.line_channel_secret:
                                        line = LineServices(brand_info.line_access_token, brand_info.line_channel_secret)
                                        # Use the next chat step's configured `message` payload (list of dicts/strings).
                                        # Do NOT use `pass_step_prompt` here; fall back to a default text message.
                                        message_payload = getattr(next_step, "message", None)
                                        if not message_payload:
                                            message_payload = [
                                                "ขอบคุณมากๆเลยนะคะ หากมีสินค้าตัวใหม่ ทางเราจะแจ้งให้ทราบอีกครั้งนะคะ 📢😊"
                                            ]

                                        line.push_message(kol_line.line_user_id, message_payload)
                                except Exception:
                                    # don't fail the API if sending message fails
                                    pass
                        except Exception:
                            # don't fail the API if advancing step fails
                            pass
            except Exception:
                # don't fail the API if any of the above fails
                pass

    return created


@router.get("/sections", response_model=List[KolVideo])
def get_kol_videos_by_line_and_campaign(
    brand_id: int,
    line_user_id: str,
    brand_campaign_id: Optional[int] = None,
    service: KolVideoService = Depends(provide_services(KolVideoService)),
):
    """Return all KolVideo rows for a given `line_user_id` and optional `brand_campaign_id`.

    Returns videos for all sections (1 and 2) associated with the KolLine.
    """
    kol_line = service.session.exec(
        select(KolLine).where(KolLine.line_user_id == line_user_id, KolLine.brand_id == brand_id)
    ).first()

    if not kol_line:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="KolLine not found for this brand and line_user_id")

    stmt = select(KolVideo).where(KolVideo.kol_line_id == kol_line.id)
    if brand_campaign_id is not None:
        stmt = stmt.where(KolVideo.brand_campaign_id == brand_campaign_id)

    videos = service.session.exec(stmt.order_by(KolVideo.sections)).all()
    return videos

@router.get("/{video_id}", response_model=KolVideo)
def get_kol_video(
    video_id: int,
    service: KolVideoService = Depends(provide_services(KolVideoService)),
):
    return service.get(video_id)

@router.put("/{video_id}", response_model=KolVideo)
def update_kol_video(
    video_id: int,
    kol_video: KolVideo,
    service: KolVideoService = Depends(provide_services(KolVideoService)),
):
    return service.update(video_id, kol_video)

@router.delete("/{video_id}")
def delete_kol_video(
    video_id: int,
    service: KolVideoService = Depends(provide_services(KolVideoService)),
):
    service.delete(video_id)
    return {"ok": True}
