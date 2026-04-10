from typing import List
from fastapi import APIRouter, Depends
from sqlmodel import select

from app.models.kol import KolLine
from app.services.kol import KolLineService
from app.core.dependencies import provide_services

router = APIRouter(prefix="/{brand_id}/kol_lines", tags=["Kol Line"])

@router.get("/", response_model=List[KolLine])
def list_kol_lines(
    brand_id: int,
    service: KolLineService = Depends(provide_services(KolLineService)),
):
    return service.session.exec(
        select(KolLine).where(KolLine.brand_id == brand_id)
    ).all()

@router.post("/", response_model=KolLine)
def create_kol_line(
    brand_id: int,
    kol_line: KolLine,
    service: KolLineService = Depends(provide_services(KolLineService)),
):
    kol_line.brand_id = brand_id
    return service.create(kol_line)

@router.get("/{line_id}", response_model=KolLine)
def get_kol_line(
    line_id: int,
    service: KolLineService = Depends(provide_services(KolLineService)),
):
    return service.get(line_id)

@router.put("/{line_id}", response_model=KolLine)
def update_kol_line(
    brand_id: int,
    line_id: int,
    kol_line: KolLine,
    service: KolLineService = Depends(provide_services(KolLineService)),
):
    existing = service.get(line_id)
    if existing:
        kol_line.brand_id = brand_id
        return service.update(line_id, kol_line)
    kol_line.brand_id = brand_id
    return service.create(kol_line)

@router.delete("/{line_id}")
def delete_kol_line(
    line_id: int,
    service: KolLineService = Depends(provide_services(KolLineService)),
):
    service.delete(line_id)
    return {"ok": True}