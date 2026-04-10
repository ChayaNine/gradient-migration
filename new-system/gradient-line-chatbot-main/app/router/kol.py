from typing import List, Dict, Optional
from fastapi import APIRouter, Depends, Query
from sqlmodel import select
from sqlalchemy import func

from app.models.kol import Kol, KolLine, KolProcess, KolVideo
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
    # ── Pagination ──────────────────────────────────────────────
    page: int = Query(default=1, ge=1, description="Page number (1-based)"),
    limit: int = Query(default=50, ge=1, le=500, description="Items per page"),
    # ── Filters ─────────────────────────────────────────────────
    search: Optional[str] = Query(default=None, description="Search by name or TikTok account"),
    step_id: Optional[int] = Query(default=None, description="Filter by current chat step ID"),
    # ── Services ─────────────────────────────────────────────────
    kol_service: KolService = Depends(get_kol_service),
    kol_line_service: KolLineService = Depends(get_kol_line_service),
    kol_process_service: KolProcessService = Depends(get_kol_process_service),
    kol_video_service: KolVideoService = Depends(provide_services(KolVideoService)),
):
    """
    List KOLs for a brand with server-side pagination, search, and step filter.

    Returns a paginated envelope:
        { items, total, page, limit, total_pages }

    Performance improvements vs the original endpoint:
    - Processes are batch-loaded in ONE query (no more N+1)
    - KolLine is already available from the JOIN (no extra per-KOL query)
    - Videos are batch-loaded for the page slice only
    - Search and step filter happen at the DB level
    """
    if not brand_id:
        return {"items": [], "total": 0, "page": page, "limit": limit, "total_pages": 0}

    session = kol_service.session
    offset = (page - 1) * limit

    # ── Step 1: Get all KolLine IDs for this brand ────────────────────────────
    # We use this as a base for both the step filter and the main query.
    all_brand_kol_lines: List[KolLine] = session.exec(
        select(KolLine).where(KolLine.brand_id == brand_id)
    ).all()

    brand_kol_line_ids = [kl.id for kl in all_brand_kol_lines]
    kol_line_by_id: Dict[int, KolLine] = {kl.id: kl for kl in all_brand_kol_lines}
    kol_id_to_kol_line: Dict[int, KolLine] = {kl.kol_id: kl for kl in all_brand_kol_lines}

    if not brand_kol_line_ids:
        return {"items": [], "total": 0, "page": page, "limit": limit, "total_pages": 0}

    # ── Step 2: Optional step_id filter ──────────────────────────────────────
    # Find kol_line_ids whose LATEST process is at the requested step.
    filtered_kol_line_ids = brand_kol_line_ids  # default: all
    if step_id is not None:
        # Subquery: max(KolProcess.id) per kol_line_id  →  that's the "current" process
        latest_id_subq = (
            select(func.max(KolProcess.id).label("max_id"))
            .where(KolProcess.kol_line_id.in_(brand_kol_line_ids))
            .group_by(KolProcess.kol_line_id)
            .subquery()
        )
        step_filtered_rows = session.exec(
            select(KolProcess.kol_line_id)
            .where(
                KolProcess.id.in_(select(latest_id_subq.c.max_id)),
                KolProcess.chat_step_id == step_id,
            )
        ).all()
        filtered_kol_line_ids = list(step_filtered_rows)
        if not filtered_kol_line_ids:
            return {"items": [], "total": 0, "page": page, "limit": limit, "total_pages": 0}

    # kol_ids that pass the step filter
    filtered_kol_ids = [
        kl.kol_id for kl in all_brand_kol_lines if kl.id in filtered_kol_line_ids
    ]

    # ── Step 3: Build base KOL query with optional search ────────────────────
    base_stmt = select(Kol).where(Kol.id.in_(filtered_kol_ids))

    if search:
        pattern = f"%{search.strip()}%"
        base_stmt = base_stmt.where(
            Kol.name.ilike(pattern) | Kol.tiktok_account.ilike(pattern)
        )

    # ── Step 4: Count total (for pagination envelope) ─────────────────────────
    count_stmt = select(func.count()).select_from(base_stmt.subquery())
    total: int = session.exec(count_stmt).one()

    total_pages = max(1, (total + limit - 1) // limit)

    # ── Step 5: Fetch the page slice ─────────────────────────────────────────
    page_kols: List[Kol] = session.exec(
        base_stmt
        .order_by(Kol.id.desc())
        .offset(offset)
        .limit(limit)
    ).all()

    if not page_kols:
        return {"items": [], "total": total, "page": page, "limit": limit, "total_pages": total_pages}

    # ── Step 6: Batch-load current processes (ONE query, no N+1) ─────────────
    page_kol_ids = [k.id for k in page_kols]
    page_kol_line_ids = [
        kol_id_to_kol_line[k.id].id
        for k in page_kols
        if k.id in kol_id_to_kol_line
    ]

    current_process_by_kol_line: Dict[int, KolProcess] = {}
    if page_kol_line_ids:
        # Get the latest KolProcess per kol_line_id in one query
        latest_process_id_subq = (
            select(func.max(KolProcess.id).label("max_id"))
            .where(KolProcess.kol_line_id.in_(page_kol_line_ids))
            .group_by(KolProcess.kol_line_id)
            .subquery()
        )
        current_processes: List[KolProcess] = session.exec(
            select(KolProcess).where(
                KolProcess.id.in_(select(latest_process_id_subq.c.max_id))
            )
        ).all()
        for proc in current_processes:
            current_process_by_kol_line[proc.kol_line_id] = proc

    # ── Step 7: Batch-load videos (ONE query, no N+1) ─────────────────────────
    videos_by_kol_line: Dict[int, List[KolVideo]] = defaultdict(list)
    if page_kol_line_ids:
        page_videos: List[KolVideo] = session.exec(
            select(KolVideo)
            .where(KolVideo.kol_line_id.in_(page_kol_line_ids))
            .order_by(KolVideo.timestamp.desc())
        ).all()
        for v in page_videos:
            videos_by_kol_line[v.kol_line_id].append(v)

    # ── Step 8: Build enriched response payload ───────────────────────────────
    items = []
    for kol in page_kols:
        brand_kol_line = kol_id_to_kol_line.get(kol.id)

        # Current process (already batch-loaded)
        current_process = None
        if brand_kol_line:
            proc = current_process_by_kol_line.get(brand_kol_line.id)
            if proc:
                current_process = {
                    **proc.model_dump(),
                    "campaign_id": (
                        proc.kol_campaign.brand_campaign_id
                        if proc.kol_campaign
                        else None
                    ),
                }

        # is_active from KolLine (already loaded, no extra query)
        is_active = brand_kol_line.is_active if brand_kol_line else None

        # Videos (already batch-loaded)
        videos_payload = []
        if brand_kol_line:
            for v in videos_by_kol_line.get(brand_kol_line.id, []):
                videos_payload.append({
                    **v.model_dump(),
                    "brand_campaign_id": v.brand_campaign_id,
                    "kol_line_id": v.kol_line_id,
                })

        kol_dict = kol.model_dump()
        kol_dict["current_process"] = current_process
        kol_dict["kol_line"] = brand_kol_line.model_dump() if brand_kol_line else None
        kol_dict["is_active"] = is_active
        kol_dict["videos"] = videos_payload

        items.append(kol_dict)

    return {
        "items": items,
        "total": total,
        "page": page,
        "limit": limit,
        "total_pages": total_pages,
    }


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