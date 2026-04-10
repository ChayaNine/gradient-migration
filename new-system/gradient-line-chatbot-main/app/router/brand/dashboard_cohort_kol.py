from fastapi import APIRouter, Query, Depends
import pandas as pd
from datetime import date

from app.services.kol import KolCampaignService, KolProcessService
from app.core.dependencies import provide_services

router = APIRouter(
    prefix="/{brand_id}/dashboard/cohort_kol", tags=["Dashboard Cohort Kol"]
)

@router.get("/acceptances")
def get_acceptances(
    brand_id: int,
    start_date = Query(None, description="Start date of the period (YYYY-MM-DD)"),
    end_date = Query(None, description="End date of the period (YYYY-MM-DD)"),
    aggregation=Query(default="daily", description="Aggregate by daily, weekly, monthly, yearly"),
    service: KolCampaignService = Depends(provide_services(KolCampaignService)),
):
    try:
        acceptances_data = service.get_acceptance_number(brand_id=brand_id, start_date=start_date, end_date=end_date, aggregation=aggregation)
        
        df = pd.DataFrame(acceptances_data)
        
        min_date = df["date"].min()
        max_date = df["date"].max()
        return {
            "min_date": min_date,
            "max_date": max_date,
            "data": acceptances_data
        }
    except Exception as e:
        return {"error": str(e)}

@router.get("/acceptances_day")
def get_day_acceptance(
    brand_id: int,
    start_date: date = Query(default_factory=date.today, description="Start date of the period (YYYY-MM-DD)"),
    end_date: date = Query(default_factory=date.today, description="End date of the period (YYYY-MM-DD)"),
    aggregation=Query(default="daily", description="Aggregate by daily, weekly, monthly, yearly"),
    service: KolCampaignService = Depends(provide_services(KolCampaignService)),
):
    
    try:
        return service.get_day_acceptance(brand_id, start_date, end_date, aggregation)
    except Exception as e:
        return {"error": str(e)}

@router.get("/average_time_spent")
def get_average_time_spent(
    brand_id: int,
    brand_campaign_id: int,
    start_date: date = Query(default_factory=date.today, description="Start date of the period (YYYY-MM-DD)"),
    end_date: date = Query(default_factory=date.today, description="End date of the period (YYYY-MM-DD)"),
    aggregation=Query(default="daily", description="Aggregate by daily, weekly, monthly, yearly"),
    service: KolProcessService = Depends(provide_services(KolProcessService)),
):
    return service.get_average_time_spent(brand_id, brand_campaign_id, start_date, end_date, aggregation)