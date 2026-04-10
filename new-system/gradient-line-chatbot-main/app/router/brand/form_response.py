from fastapi import APIRouter, Depends
from sqlmodel import select
from typing import List

from app.models.brand import FormResponse
from app.schemas.form_response import FormResponseWithoutResponse
from app.services.brand import FormResponseService
from app.core.dependencies import provide_services

router = APIRouter(prefix="/{brand_id}/forms", tags=["Form Response"])


@router.get("/", response_model=List[FormResponseWithoutResponse])
def list_forms(
    brand_id: int,
    service: FormResponseService = Depends(provide_services(FormResponseService)),
):
    return service.session.exec(
        select(FormResponse).where(FormResponse.brand_id == brand_id)
    ).all()


@router.post("/", response_model=FormResponse)
def create_form(
    brand_id: int,
    form: FormResponse,
    service: FormResponseService = Depends(provide_services(FormResponseService)),
):
    form.brand_id = brand_id
    form = service.create(form)
    form.columns = service.get_form_response_column_names(form)
    form.columns_for_send = service.get_default_columns_for_send(form)

    return service.update(form.id, form)


@router.get("/{form_id}", response_model=FormResponse)
def get_form(
    brand_id: int,
    form_id: int,
    service: FormResponseService = Depends(provide_services(FormResponseService)),
):
    return service.session.exec(
        select(FormResponse).where(
            FormResponse.brand_id == brand_id, FormResponse.id == form_id
        )
    ).first()


@router.put("/{form_id}", response_model=FormResponse)
def update_form(
    brand_id: int,
    form_id: int,
    form: FormResponse,
    service: FormResponseService = Depends(provide_services(FormResponseService)),
):
    existing = service.session.exec(
        select(FormResponse).where(
            FormResponse.brand_id == brand_id, FormResponse.id == form_id
        )
    ).first()
    if existing:
        if form.url and existing.url != form.url:
            form.columns = service.get_form_response_column_names(form)
            form.columns_for_send = service.get_default_columns_for_send(form)
        return service.update(existing.id, form)
    form.brand_id = brand_id
    return service.create(form)


@router.delete("/{form_id}")
def delete_form(
    brand_id: int,
    form_id: int,
    service: FormResponseService = Depends(provide_services(FormResponseService)),
):
    existing = service.session.exec(
        select(FormResponse).where(
            FormResponse.brand_id == brand_id, FormResponse.id == form_id
        )
    ).first()
    if existing:
        service.delete(existing.id)
    return {"ok": True}
