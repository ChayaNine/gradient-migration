from typing import List, Optional, Dict, Any
from fastapi import APIRouter, Depends
from sqlmodel import select
from sqlalchemy import or_
from collections import defaultdict

from app.models.kol import KolLine, KolVideo, Kol
from app.models import KolCampaign
from app.models.brand import BrandCampaignChatStep, ChatStep
from app.services.kol import (
    KolService,
    KolLineService,
    KolProcessService,
    KolVideoService,
    KolCampaignService,
    get_kol_service,
    get_kol_line_service,
    get_kol_process_service,
    get_kol_video_service,
    get_kol_campaign_service,
)

router = APIRouter(prefix="/kol_lines_admin", tags=["Kol Line Admin"])


@router.get("/", response_model=List[Dict[str, Any]])
def get_kol_lines_admin(
    brand_id: Optional[int] = None,
    search: Optional[str] = None,
    offset: int = 0,
    limit: int = 50,
    kol_service: KolService = Depends(get_kol_service),
    kol_line_service: KolLineService = Depends(get_kol_line_service),
    kol_process_service: KolProcessService = Depends(get_kol_process_service),
    kol_video_service: KolVideoService = Depends(get_kol_video_service),
):
    """
    Admin endpoint to list KolLine records with pagination and enriched fields.

    For each KolLine returned the payload includes:
      - current_process: current KolProcess (with campaign_id)
      - kol: the related Kol info
      - is_active: KolLine.is_active
      - videos: list of KolVideo rows for that KolLine (latest first)
    """
    session = kol_line_service.session

    # 1) Fetch KolLines (filtered by brand_id if provided)
    stmt = select(KolLine)
    # If a search term is provided, join to Kol and filter by kol.name or kol.tiktok_account
    if search:
        pattern = f"%{search}%"
        stmt = stmt.join(Kol).where(
            or_(Kol.name.ilike(pattern), Kol.tiktok_account.ilike(pattern))
        )
        if brand_id is not None:
            stmt = stmt.where(KolLine.brand_id == brand_id)
    else:
        if brand_id is not None:
            stmt = stmt.where(KolLine.brand_id == brand_id)
    stmt = stmt.offset(offset).limit(limit)
    kol_lines: List[KolLine] = session.exec(stmt).all()

    # 2) Batch-load videos for these KolLine ids (latest first)
    kol_line_ids: List[int] = [ln.id for ln in kol_lines]
    videos = (
        kol_video_service.session.exec(
            select(KolVideo)
            .where(KolVideo.kol_line_id.in_(kol_line_ids) if kol_line_ids else False)
            .order_by(KolVideo.timestamp.desc())
        ).all()
        if kol_line_ids
        else []
    )

    videos_by_kol_line: Dict[int, List[KolVideo]] = defaultdict(list)
    for v in videos:
        videos_by_kol_line[v.kol_line_id].append(v)

    # 3) Build enriched payload
    enriched: List[Dict[str, Any]] = []
    for ln in kol_lines:
        ln_dict = ln.model_dump()

        # current process
        current_process = None
        current = kol_process_service.get_current_process(kol_line_id=ln.id)
        if current:
            # include nested chat_step data for the current process
            current_process = {
                **current.model_dump(),
                "campaign_id": current.kol_campaign.brand_campaign_id if current.kol_campaign else None,
                "chat_step": current.chat_step.model_dump() if getattr(current, "chat_step", None) else None,
            }

        # kol info
        kol_payload = ln.kol.model_dump() if ln.kol else None

        # videos for this kol_line
        videos_payload: List[Dict[str, Any]] = []
        for v in videos_by_kol_line.get(ln.id, []):
            videos_payload.append({
                **v.model_dump(),
                "brand_campaign_id": v.brand_campaign_id,
                "kol_line_id": v.kol_line_id,
            })

        ln_dict["current_process"] = current_process
        ln_dict["kol"] = kol_payload
        ln_dict["is_active"] = ln.is_active
        ln_dict["videos"] = videos_payload

        enriched.append(ln_dict)

    return enriched
