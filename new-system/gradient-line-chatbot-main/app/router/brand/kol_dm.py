from typing import List
from fastapi import APIRouter, Depends
from sqlmodel import select

from app.models.kol import KolDM
from app.services.kol import KolDMService
from app.core.dependencies import provide_services

router = APIRouter(prefix="/{brand_id}/kol_dms", tags=["Kol DM"])

@router.get("/", response_model=List[KolDM])
def list_kol_dms(
    brand_id: int,
    service: KolDMService = Depends(provide_services(KolDMService)),
):
    return service.session.exec(
        select(KolDM).where(KolDM.brand_id == brand_id)
    ).all()

@router.post("/", response_model=KolDM)
def create_kol_dm(
    brand_id: int,
    kol_dm: KolDM,
    service: KolDMService = Depends(provide_services(KolDMService)),
):
    kol_dm.brand_id = brand_id
    return service.create(kol_dm)

@router.get("/{dm_id}", response_model=KolDM)
def get_kol_dm(
    dm_id: int,
    service: KolDMService = Depends(provide_services(KolDMService)),
):
    return service.get(dm_id)

@router.put("/{dm_id}", response_model=KolDM)
def update_kol_dm(
    brand_id: int,
    dm_id: int,
    kol_dm: KolDM,
    service: KolDMService = Depends(provide_services(KolDMService)),
):
    existing = service.get(dm_id)
    if existing:
        kol_dm.brand_id = brand_id
        return service.update(dm_id, kol_dm)
    kol_dm.brand_id = brand_id
    return service.create(kol_dm)

@router.delete("/{dm_id}")
def delete_kol_dm(
    dm_id: int,
    service: KolDMService = Depends(provide_services(KolDMService)),
):
    service.delete(dm_id)
    return {"ok": True}
