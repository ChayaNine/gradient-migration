# routers/brand_router.py
from fastapi import APIRouter, Depends
from typing import List

from app.models.brand import Brand
from app.services.brand import BrandService

from app.core.dependencies import provide_services

router = APIRouter()


@router.get("/", response_model=List[Brand])
def list_brands(brand_service: BrandService = Depends(provide_services(BrandService))):
    return brand_service.list()


@router.post("/", response_model=Brand)
def create_brand(
    brand: Brand, brand_service: BrandService = Depends(provide_services(BrandService))
):
    return brand_service.create(brand)


@router.get("/{brand_id}", response_model=Brand)
def get_brand(
    brand_id: int, brand_service: BrandService = Depends(provide_services(BrandService))
):
    return brand_service.get(brand_id)


@router.put("/{brand_id}", response_model=Brand)
def update_brand(
    brand_id: int,
    brand: Brand,
    brand_service: BrandService = Depends(provide_services(BrandService)),
):
    return brand_service.update(brand_id, brand)


@router.delete("/{brand_id}")
def delete_brand(
    brand_id: int, brand_service: BrandService = Depends(provide_services(BrandService))
):
    return brand_service.delete(brand_id)
