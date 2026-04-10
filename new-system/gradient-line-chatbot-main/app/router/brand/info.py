from fastapi import APIRouter, Depends
from sqlalchemy import text

from app.models.brand import BrandInfo
from app.services.brand import BrandInfoService
from app.core.dependencies import provide_services
from app.core.database import get_session

from sqlmodel import Session

router = APIRouter(prefix="/{brand_id}/info", tags=["Brand Info"])


@router.get("/", response_model=BrandInfo)
def get_info(
    brand_id: int,
    service: BrandInfoService = Depends(provide_services(BrandInfoService)),
):
    return service.get_by_brand_id(brand_id)


@router.post("/", response_model=BrandInfo)
def create_info(
    brand_id: int,
    info: BrandInfo,
    service: BrandInfoService = Depends(provide_services(BrandInfoService)),
):
    existing = service.get_by_brand_id(brand_id)
    if existing:
        return service.update(existing.id, info)
    info.brand_id = brand_id
    return service.create(info)


@router.put("/", response_model=BrandInfo)
def update_info(
    brand_id: int,
    info: BrandInfo,
    service: BrandInfoService = Depends(provide_services(BrandInfoService)),
):
    existing = service.get_by_brand_id(brand_id)
    if existing:
        return service.update(existing.id, info)
    info.brand_id = brand_id
    return service.create(info)



@router.get("/metrics")
def get_brand_metrics(
    brand_id: int,
    session: Session = Depends(get_session),
):
    """Return three metrics in a single JSON line:
    - latest scraped_at and summary from tiktok_im_user_scrape
    - total count from kol_dm where source='kaloboost'
    - total count where source='kaloboost' AND is_code_applied = true

    The response is a single JSON object with the values.
    """

    # Query 1: latest tiktok scrape
    q_latest = text(
        "SELECT scraped_at, source_data->'summary' AS summary"
        " FROM public.tiktok_im_user_scrape"
        " ORDER BY scraped_at DESC"
        " LIMIT 1"
    )

    # Query 2: total kol_dm from kaloboost
    q_total_kaloboost = text(
        "SELECT COUNT(*) AS total_count FROM public.kol_dm WHERE brand_id = 7"
    )

    # Query 3: total applied codes
    q_total_applied = text(
        "SELECT COUNT(*) AS total_count FROM public.kol_dm"
        " WHERE brand_id = 7 AND is_code_applied = true"
    )

    latest_row = session.exec(q_latest).first()
    total_kalo = session.exec(q_total_kaloboost).first()
    total_applied = session.exec(q_total_applied).first()

    # Normalize results
    latest_scraped_at = None
    latest_summary = None
    if latest_row:
        # latest_row is a SQLModel RowMapping-like object; access by column name or index
        latest_scraped_at = latest_row[0] if len(latest_row) > 0 else None
        latest_summary = latest_row[1] if len(latest_row) > 1 else None

    total_kalo_count = int(total_kalo[0]) if total_kalo and total_kalo[0] is not None else 0
    total_applied_count = int(total_applied[0]) if total_applied and total_applied[0] is not None else 0

    return {
        "latest_scraped_at": latest_scraped_at,
        "latest_summary": latest_summary,
        "kol_dm_kaloboost_total": total_kalo_count,
        "kol_dm_kaloboost_applied_count": total_applied_count,
    }
