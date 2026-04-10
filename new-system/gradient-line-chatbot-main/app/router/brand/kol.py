from typing import List, Dict
from fastapi import APIRouter, Depends
from sqlmodel import select

from app.models.kol import Kol, KolLine, KolVideo
from app.services.kol import KolService
from app.core.dependencies import provide_services
from collections import defaultdict
from app.services.kol import (
    KolService,
    KolLineService,
    KolProcessService,
    KolVideoService,
    get_kol_service,
    get_kol_line_service,
    get_kol_process_service,
)

router = APIRouter(prefix="/{brand_id}/kols", tags=["Kol"])


@router.get("/")
def list_kols(
    brand_id: int,
    kol_service: KolService = Depends(get_kol_service),
    kol_line_service: KolLineService = Depends(get_kol_line_service),
    kol_process_service: KolProcessService = Depends(get_kol_process_service),
    kol_video_service: KolVideoService = Depends(provide_services(KolVideoService)),
):
    """
    List all KOLs for a brand, enriched with:
      - current_process (with campaign_id)
      - kol_line
      - is_active (from KolLine)
      - videos: all KolVideo rows for the brand's KolLine (latest first)
    """
    if not brand_id:
        return []

    session = kol_service.session

    # 1) Get KOLs that have a KolLine in this brand
    kols: List[Kol] = session.exec(
        select(Kol).join(KolLine).where(KolLine.brand_id == brand_id)
    ).all()

    # 2) Collect the brand's KolLine IDs we care about
    kol_line_ids: List[int] = []
    brand_kol_line_by_kol_id: Dict[int, KolLine] = {}

    for kol in kols:
        brand_kol_line = next((ln for ln in kol.kol_lines if ln.brand_id == brand_id), None)
        if brand_kol_line:
            brand_kol_line_by_kol_id[kol.id] = brand_kol_line
            kol_line_ids.append(brand_kol_line.id)

    # 3) Batch-load all videos for these KolLine IDs (latest first)
    videos = kol_video_service.session.exec(
        select(KolVideo)
        .where(KolVideo.kol_line_id.in_(kol_line_ids) if kol_line_ids else False)
        .order_by(KolVideo.timestamp.desc())
    ).all() if kol_line_ids else []

    videos_by_kol_line: Dict[int, List[KolVideo]] = defaultdict(list)
    for v in videos:
        videos_by_kol_line[v.kol_line_id].append(v)

    # 4) Build enriched payload
    enriched_kols = []
    for kol in kols:
        brand_kol_line = brand_kol_line_by_kol_id.get(kol.id)

        # current process (if any)
        current_process = None
        if brand_kol_line:
            current = kol_process_service.get_current_process(kol_line_id=brand_kol_line.id)
            if current:
                current_process = {
                    **current.model_dump(),
                    "campaign_id": current.kol_campaign.brand_campaign_id if current.kol_campaign else None,
                }

        # is_active from KolLine
        kol_line = kol_line_service.get_by_kol_id(kol.id)
        is_active = kol_line.is_active if kol_line else None

        # videos for this brand's KolLine
        videos_payload = []
        if brand_kol_line:
            for v in videos_by_kol_line.get(brand_kol_line.id, []):
                # keep it light; include the essentials (expand if you need more fields)
                videos_payload.append({
                    **v.model_dump(),
                    # convenience fields:
                    "brand_campaign_id": v.brand_campaign_id,
                    "kol_line_id": v.kol_line_id,
                })

        kol_dict = kol.model_dump()
        kol_dict["current_process"] = current_process
        kol_dict["kol_line"] = brand_kol_line.model_dump() if brand_kol_line else None
        kol_dict["is_active"] = is_active
        kol_dict["videos"] = videos_payload  # <- added

        enriched_kols.append(kol_dict)

    return enriched_kols

@router.post("/", response_model=Kol)
def create_kol(
    kol: Kol,
    service: KolService = Depends(provide_services(KolService)),
):
    return service.create(kol)


@router.get("/{kol_id}", response_model=Kol)
def get_kol(
    kol_id: int,
    service: KolService = Depends(provide_services(KolService)),
):
    return service.get(kol_id)


@router.put("/{kol_id}", response_model=Kol)
def update_kol(
    kol_id: int,
    kol: Kol,
    service: KolService = Depends(provide_services(KolService)),
):
    return service.update(kol_id, kol)


@router.delete("/{kol_id}")
def delete_kol(
    kol_id: int,
    service: KolService = Depends(provide_services(KolService)),
):
    service.delete(kol_id)
    return {"ok": True}
