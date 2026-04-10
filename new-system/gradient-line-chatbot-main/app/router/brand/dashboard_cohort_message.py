from fastapi import APIRouter, Query, Depends
import pandas as pd

from app.services.kol import KolDMService
from app.services.kol import KolCampaignService
from app.core.dependencies import provide_services

router = APIRouter(
    prefix="/{brand_id}/dashboard/cohort_message", tags=["Dashboard Cohort Message"]
)


@router.get("/total_messages")
def list_dashboard_cohort_messages(
    brand_id: int,
    start_date=Query(None, description="Start date of the period (YYYY-MM-DD)"),
    end_date=Query(None, description="End date of the period (YYYY-MM-DD)"),
    aggregation=Query(default="daily", description="Aggregate by daily, weekly, monthly, yearly"),
    service: KolDMService = Depends(provide_services(KolDMService)),
):
    try:
        return service.get_dm_count(
            brand_id=brand_id, start_date=start_date, end_date=end_date, aggregation=aggregation
        )
    except Exception as e:
        return {"error": str(e)}


@router.get("/total_messages_source")
def get_total_messages_source(
    brand_id: int,
    start_date=Query(None, description="Start date of the period (YYYY-MM-DD)"),
    end_date=Query(None, description="End date of the period (YYYY-MM-DD)"),
    aggregation=Query(default="daily", description="Aggregate by daily, weekly, monthly, yearly"),
    service: KolDMService = Depends(provide_services(KolDMService)),
):
    try:
        return service.get_dm_count(
            brand_id=brand_id, start_date=start_date, end_date=end_date, by="source", aggregation=aggregation
        )
    except Exception as e:
        return {"error": str(e)}
    
@router.get("/min_max_date")
def get_available_date(
    brand_id: int,
    service: KolDMService = Depends(provide_services(KolDMService)),
):
    try:
        return service.get_min_max_date(brand_id=brand_id)
    except Exception as e:
        return {"error": str(e)}
    
@router.get("/moving_average")
def get_moving_average(
    brand_id: int,
    start_date = Query(None, description="Start date of the period (YYYY-MM-DD)"),
    end_date = Query(None, description="End date of the period (YYYY-MM-DD)"),
    aggregation=Query(default="daily", description="Aggregate by daily, weekly, monthly, yearly"),
    service: KolDMService = Depends(provide_services(KolDMService)),
):
    try:
        rec_15 = service.get_moving_average(brand_id=brand_id, start_date=start_date, end_date=end_date, window=15, aggregation=aggregation)
        rec_30 = service.get_moving_average(brand_id=brand_id, start_date=start_date, end_date=end_date, window=30, aggregation=aggregation)

        df15 = pd.DataFrame(rec_15)
        df30 = pd.DataFrame(rec_30)
        
        df = pd.merge(df15, df30, on="date", suffixes=("_15", "_30"))
        
        return df.to_dict(orient="records")
    except Exception as e:
        return {"error": str(e)}
    
@router.get("/cumsum_start_complete")
def get_cumsum_start_complete(
    brand_id: int,
    start_date = Query(None, description="Start date of the period (YYYY-MM-DD)"),
    end_date = Query(None, description="End date of the period (YYYY-MM-DD)"),
    aggregation=Query(default="daily", description="Aggregate by daily, weekly, monthly, yearly"),
    service: KolCampaignService = Depends(provide_services(KolCampaignService)),
):
    try:
        # Fetch data and convert to DataFrames
        cumsum_start = service.get_cumsum_at_campaign_started(brand_id=brand_id, start_date=start_date, end_date=end_date, aggregation=aggregation)
        cumsum_complete = service.get_cumsum_at_campaign_completed(brand_id=brand_id, start_date=start_date, end_date=end_date, aggregation=aggregation)

        df_start = pd.DataFrame(cumsum_start)
        df_complete = pd.DataFrame(cumsum_complete)
        
        # Debugging: Check if DataFrames are empty
        if df_start.empty:
            print("df_start is empty")
        if df_complete.empty:
            print("df_complete is empty")

        # Ensure 'created_at' and 'updated_at' columns exist before merging
        if 'created_at' not in df_start.columns:
            print("Warning: 'created_at' column missing in df_start")
        if 'updated_at' not in df_complete.columns:
            print("Warning: 'updated_at' column missing in df_complete")

        # Rename columns for clarity and merge
        df_start = df_start.rename(columns={"created_at": "date", "count": "count_start"})
        df_complete = df_complete.rename(columns={"updated_at": "date", "count": "count_complete"})

        # Merge on 'date' with an outer join
        df = pd.merge(df_start, df_complete, on="date", suffixes=("_start", "_complete"), how="outer")

        # Fill missing values
        df = df.ffill()
        df.fillna(0, inplace=True)
        df = df.astype({"count_start": "int", "count_complete": "int"}, errors="ignore")

        return df.to_dict(orient="records")
    except Exception as e:
        return {"error": str(e)}
