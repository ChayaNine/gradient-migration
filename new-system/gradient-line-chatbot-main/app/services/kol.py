import pandas as pd
import json
from app.utils import logging
from fastapi import HTTPException, status, Depends
from sqlmodel import Session, select, col, func, text
from sqlalchemy import update
from sqlalchemy.orm import selectinload
from sqlalchemy.orm import joinedload
from dataclasses import dataclass
from typing import Optional, Any, List
from datetime import datetime
from sqlmodel import SQLModel, Session, select
from typing import Type, TypeVar, List, Optional
from fastapi import HTTPException, status, Depends
from app.core.database import get_session

ModelType = TypeVar("ModelType", bound=SQLModel)


from app.utils import logger
from app.utils.criteria_logic import CriteriaLogic
from app.services.base import BaseService
from app.services.tiktok_affiliate import TikTokAffiliateAPI
from app.services.criteria_checks import CriteriaCheckHandler, ResponseType
from app.services.kol_dm import KolDMService
from app.services.brand import FormResponseService
from app.models import (
    KolDM,
    Kol,
    KolLine,
    KolCampaign,
    KolProcess,
    KolProcessLog,
    KolOrder,
    KolVideo,
    LineChatLog,
    KolReadTime,
    TikTokProductMessage,
    BrandCampaign,
    Brand,
    ChatStep,
)
from app.core.database import get_session


def _apply_aggregation_and_fill_dates(df: pd.DataFrame, date_col: str, start_date: str, end_date: str, aggregation: str = "daily", is_cumsum: bool = False) -> pd.DataFrame:
    """
    Helper function to apply aggregation and fill missing dates.
    
    Args:
        df: DataFrame with date column and count column
        date_col: Name of the date column
        start_date: Start date string (YYYY-MM-DD)
        end_date: End date string (YYYY-MM-DD)
        aggregation: Aggregation type ('daily', 'weekly', 'monthly', 'yearly')
    
    Returns:
        DataFrame with filled dates and applied aggregation
    """
    # Create complete date range and fill missing dates
    start_date_obj = datetime.strptime(start_date, "%Y-%m-%d").date()
    end_date_obj = datetime.strptime(end_date, "%Y-%m-%d").date()
    
    complete_dates = pd.date_range(start=start_date_obj, end=end_date_obj, freq='D')
    complete_df = pd.DataFrame({date_col: complete_dates.date})
    complete_df[date_col] = complete_df[date_col].astype(str)
    
    # Merge with actual data to fill missing dates with 0
    df[date_col] = df[date_col].astype(str)
    df = pd.merge(complete_df, df, on=date_col, how='left')
    df['count'] = df['count'].fillna(0)
    
    # Apply aggregation if not daily
    if aggregation != "daily":
        # Convert date column to datetime for proper resampling
        df[date_col] = pd.to_datetime(df[date_col])
        df = df.set_index(date_col)
        
        if aggregation == "weekly":
            # Resample to weekly (Monday as start of week)
            df = df.resample('W-MON').sum()
        elif aggregation == "monthly":
            # Resample to monthly (first day of month)
            df = df.resample('MS').sum()
        elif aggregation == "yearly":
            # Resample to yearly (January 1st)
            df = df.resample('YS').sum()
        
        # Reset index to get date column back
        df = df.reset_index()
        
        # Filter to stay within the original date range
        # Convert start_date_obj and end_date_obj to datetime for comparison
        start_datetime = pd.to_datetime(start_date_obj)
        end_datetime = pd.to_datetime(end_date_obj)
        df = df[(df[date_col] >= start_datetime) & (df[date_col] <= end_datetime)]
        
        # Convert date back to string format
        df[date_col] = df[date_col].dt.strftime('%Y-%m-%d')
    
    # Calculate cumulative sum
    if is_cumsum:
        df['count'] = df['count'].cumsum()

    
    # Convert numpy types to Python native types for JSON serialization
    df['count'] = df['count'].astype(int)
    
    return df.to_dict(orient="records")


class KolService(BaseService):
    def __init__(self, session: Session):
        super().__init__(Kol, session)

    def get_by_name(self, name: str) -> Optional[Kol]:
        """
        Get the Kol by the given name.
        """
        return self.session.exec(select(Kol).where(Kol.name == name)).first()


class KolLineService(BaseService):
    def __init__(self, session: Session):
        super().__init__(KolLine, session)

    def get_by_kol_id(self, kol_id: int) -> Optional[KolLine]:
        """
        Get the KolLine by the given kol_id.
        """
        return self.session.exec(
            select(KolLine).where(KolLine.kol_id == kol_id)
        ).first()

    def get_kol_lines_by_brand(self, brand_id: int) -> List[KolLine]:
        """
        Get all KolLines associated with a specific brand.
        """
        return self.session.exec(
            select(KolLine).where(KolLine.brand_id == brand_id)
        ).all()

    def update_or_create_kol(
        self,
        brand_id: int,
        line_user_id: str,
        display_name: str,
        picture_url: str,
        kol_type: str = "kol",
    ) -> KolLine:
        """Update or create a kol and associated KolLine."""
        try:
            kol_line = self.session.exec(
                select(KolLine).where(
                    KolLine.line_user_id == line_user_id,
                    KolLine.brand_id == brand_id,
                )
            ).first()

            if kol_line:
                kol = kol_line.kol
                if not kol:
                    kol = Kol(
                        name=display_name,
                        picture_url=picture_url,
                        kol_type=kol_type,
                    )
                    self.session.add(kol)
                    self.session.commit()
                    self.session.refresh(kol)

                kol.name = display_name
                kol.picture_url = picture_url
                self.session.add(kol)
            else:
                kol = self.session.exec(
                    select(Kol).where(Kol.name == display_name)
                ).first()

                if not kol:
                    kol = Kol(
                        name=display_name,
                        picture_url=picture_url,
                        kol_type=kol_type,
                    )
                    self.session.add(kol)
                    self.session.commit()
                    self.session.refresh(kol)

                kol_line = KolLine(
                    line_user_id=line_user_id,
                    kol_id=kol.id,
                    brand_id=brand_id,
                )
                self.session.add(kol_line)

            self.session.commit()
            self.session.refresh(kol_line)
            return kol_line

        except Exception as e:
            logger.error(f"Error updating or creating KolLine: {str(e)}")
            self.session.rollback()
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Database Error: {str(e)}",
            )


class KolCampaignService(BaseService):
    def __init__(self, session: Session):
        super().__init__(KolCampaign, session)

    def get_current_campaign(
        self,
        kol_line_id: int,
        brand_id: int,
    ):
        """
        Get the current campaign for a KolLine.
        """

        kol_campaign = self.session.exec(
            select(KolCampaign)
            .options(
                joinedload(KolCampaign.kol_order).joinedload(KolOrder.form_response)
            )
            .join(KolCampaign.brand_campaign)
            .join(BrandCampaign.brand)
            .where(
                KolCampaign.kol_line_id == kol_line_id,
                Brand.id == brand_id,
            )
            .order_by(KolCampaign.created_at.desc())
        ).first()

        return kol_campaign

    def is_kol_processing_in_campaign(
        self,
        kol_id: int,
        check_brand_ids: Optional[List[int]] = None,
    ) -> Optional[KolCampaign]:
        """
        Check if a KolLine is currently processing in any campaign.
        """
        query = (
            select(KolCampaign)
            .join(KolCampaign.kol_line)
            .join(KolCampaign.brand_campaign)
            .where(KolLine.kol_id == kol_id, KolCampaign.is_completed == False)
        )

        if check_brand_ids:
            query = query.join(BrandCampaign.brand).where(Brand.id.in_(check_brand_ids))

        return self.session.exec(query).first()
    
    def get_cumsum_at_campaign_started(self, brand_id: int, start_date: str, end_date: str, aggregation: str = "daily"):
        # First, get all kol_campaigns for the brand to find when each person first joined
        from app.models.brand import BrandCampaign
        
        all_kol_campaigns = self.session.exec(
            select(KolCampaign)
            .join(BrandCampaign, KolCampaign.brand_campaign_id == BrandCampaign.id)
            .where(BrandCampaign.brand_id == brand_id)
        ).all()
        
        # convert to dataframe and find first created_at for each kol_line_id
        df = pd.DataFrame([campaign.model_dump() for campaign in all_kol_campaigns])
        df_first_join = df.groupby("kol_line_id").agg({"created_at": "min"}).reset_index()

        # convert created_at to date only
        df_first_join["created_at"] = df_first_join["created_at"].apply(lambda x: x.date())
        
        # filter people who first joined within the specified date range
        start_date_obj = datetime.strptime(start_date, "%Y-%m-%d").date()
        end_date_obj = datetime.strptime(end_date, "%Y-%m-%d").date()
        
        df_filtered = df_first_join[
            (df_first_join["created_at"] >= start_date_obj) & 
            (df_first_join["created_at"] <= end_date_obj)
        ]
        
        # group by date and count the number of people joining each day
        daily_join_count = df_filtered.groupby("created_at").size().reset_index(name="count")
        
        # sort by date
        daily_join_count = daily_join_count.sort_values("created_at")
        
        # Apply aggregation, fill missing dates, and calculate cumulative sum
        result = _apply_aggregation_and_fill_dates(daily_join_count, "created_at", start_date, end_date, aggregation, is_cumsum=True)
        
        # Convert numpy types to Python native types for JSON serialization
        for item in result:
            if 'count' in item:
                item['count'] = int(item['count'])
        
        return result
        

    def get_cumsum_at_campaign_completed(self, brand_id: int, start_date: str, end_date: str, aggregation: str = "daily"):
        # First, get all completed kol_campaigns for the brand to find when each person first completed
        from app.models.brand import BrandCampaign
        
        completed_kol_campaigns = self.session.exec(
            select(KolCampaign)
            .join(BrandCampaign, KolCampaign.brand_campaign_id == BrandCampaign.id)
            .where(
                BrandCampaign.brand_id == brand_id,
                KolCampaign.is_completed
            )
        ).all()
        
        # convert to dataframe and find first updated_at (completion date) for each kol_line_id
        df = pd.DataFrame([campaign.model_dump() for campaign in completed_kol_campaigns])
        df_first_completed = df.groupby("kol_line_id").agg({"updated_at": "min"}).reset_index()
        
        # convert updated_at to date only
        df_first_completed["updated_at"] = df_first_completed["updated_at"].apply(lambda x: x.date())
        
        # filter people who first completed campaigns within the specified date range
        start_date_obj = datetime.strptime(start_date, "%Y-%m-%d").date()
        end_date_obj = datetime.strptime(end_date, "%Y-%m-%d").date()
        
        df_filtered = df_first_completed[
            (df_first_completed["updated_at"] >= start_date_obj) & 
            (df_first_completed["updated_at"] <= end_date_obj)
        ]
        
        # group by date and count the number of people completing campaigns each day
        daily_completion_count = df_filtered.groupby("updated_at").size().reset_index(name="count")
        
        # sort by date
        daily_completion_count = daily_completion_count.sort_values("updated_at")
        
        # Apply aggregation, fill missing dates, and calculate cumulative sum
        result = _apply_aggregation_and_fill_dates(daily_completion_count, "updated_at", start_date, end_date, aggregation, is_cumsum=True)
        
        # Convert numpy types to Python native types for JSON serialization
        for item in result:
            if 'count' in item:
                item['count'] = int(item['count'])
        
        return result

    def get_acceptance_number(self, brand_id: int, start_date: str, end_date: str, aggregation: str = "daily"):
        # Get kol_campaigns that are in "Awaiting Submission" step (not completed, not rejected)
        from app.models.brand import BrandCampaign
        
        acceptance_campaigns = self.session.exec(
            select(KolCampaign)
            .join(BrandCampaign, KolCampaign.brand_campaign_id == BrandCampaign.id)
            .where(
                BrandCampaign.brand_id == brand_id,
            )
        ).all()
        
        # Convert to dataframe
        df_acceptance = pd.DataFrame([campaign.model_dump() for campaign in acceptance_campaigns])
        
        if df_acceptance.empty:
            return []
        
        # Convert created_at to datetime and extract date
        df_acceptance["created_at"] = pd.to_datetime(df_acceptance["created_at"])
        df_acceptance["date"] = df_acceptance["created_at"].dt.date  # Extract only date
        
        # Count people by date
        date_count = (
            df_acceptance.groupby("date").size().reset_index(name="count")
        )
        
        # Convert date to string for consistency
        date_count["date"] = date_count["date"].astype(str)
        
        # Filter by date range if provided
        if start_date and end_date:
            start_date_obj = pd.to_datetime(start_date).date()
            end_date_obj = pd.to_datetime(end_date).date()
            date_count["date"] = pd.to_datetime(date_count["date"]).dt.date
            date_count = date_count[
                (date_count["date"] >= start_date_obj) & (date_count["date"] <= end_date_obj)
            ]
        
        # Sort by date
        date_count = date_count.sort_values("date")
        
        # Apply aggregation, fill missing dates, and calculate cumulative sum
        result = _apply_aggregation_and_fill_dates(date_count, "date", start_date, end_date, aggregation)
        
        # Convert numpy types to Python native types for JSON serialization
        for item in result:
            if 'count' in item:
                item['acceptances'] = int(item['count'])
        
        return result
    
    def get_day_acceptance(self, brand_id: int, start_date: str, end_date: str, aggregation: str = "daily"):        
        query = text("""
        WITH first_campaign AS (
            SELECT DISTINCT ON (campaign.kol_line_id)
                DATE(campaign.created_at) AS date,
                kol.name AS display_name,
                kol.tiktok_account AS social_username,
                DATE(kol_dm.timestamp) AS dm_date,
                DATE(campaign.created_at) - DATE(kol_dm.timestamp) AS date_diff
            FROM public.kol_campaign AS campaign
            LEFT JOIN public.kol_line AS kol_line 
                ON campaign.kol_line_id = kol_line.id
            LEFT JOIN public.kol AS kol
                ON kol_line.kol_id = kol.id
            LEFT JOIN public.kol_dm AS kol_dm
                ON kol.tiktok_account = kol_dm.tiktok_account
            WHERE kol_dm.brand_id = :brand_id
            ORDER BY campaign.kol_line_id, campaign.id ASC
        )
        SELECT *
        FROM first_campaign
        WHERE date BETWEEN :start_date AND :end_date;
        """)
        
        bound_query = query.bindparams(
            brand_id=brand_id, 
            start_date=start_date, 
            end_date=end_date
        )
        
        records = self.session.exec(bound_query).all()
        
        if not records:
            return []
            
        data_list = []
        for record in records:
            row_dict = {}
            for key in record._mapping.keys():
                row_dict[key] = record._mapping[key]
            data_list.append(row_dict)

        # Convert to DataFrame for aggregation processing
        df = pd.DataFrame(data_list)
        
        if df.empty:
            return {"total": 0, "data": []}
        
        # Convert date to datetime for proper processing and handle None values
        df['date'] = pd.to_datetime(df['date'])
        
        # Handle dm_date column - convert to datetime and handle None values
        if 'dm_date' in df.columns:
            # Replace None/NaT with a default date or drop rows with None dm_date
            df = df.dropna(subset=['dm_date'])
            if not df.empty:
                df['dm_date'] = pd.to_datetime(df['dm_date'])
            else:
                return {"total": 0, "data": []}
        else:
            # If dm_date column doesn't exist, create a dummy column
            df['dm_date'] = pd.to_datetime('1900-01-01')
        
        # Apply aggregation if not daily
        if aggregation != "daily":
            # Set date as index for resampling
            df = df.set_index('date')
            
            if aggregation == "weekly":
                # Resample to weekly (Monday as start of week)
                df = df.resample('W-MON').agg({
                    'display_name': 'first',
                    'social_username': 'first',
                    'dm_date': 'first',
                    'date_diff': 'mean'
                }).reset_index()
            elif aggregation == "monthly":
                # Resample to monthly (first day of month)
                df = df.resample('MS').agg({
                    'display_name': 'first',
                    'social_username': 'first',
                    'dm_date': 'first',
                    'date_diff': 'mean'
                }).reset_index()
            elif aggregation == "yearly":
                # Resample to yearly (January 1st)
                df = df.resample('YS').agg({
                    'display_name': 'first',
                    'social_username': 'first',
                    'dm_date': 'first',
                    'date_diff': 'mean'
                }).reset_index()
            
            # Convert date back to string format
            df['date'] = df['date'].dt.strftime('%Y-%m-%d')
            df['dm_date'] = df['dm_date'].dt.strftime('%Y-%m-%d')
        else:
            # For daily aggregation, convert date to string format
            df['date'] = df['date'].dt.strftime('%Y-%m-%d')
            df['dm_date'] = df['dm_date'].dt.strftime('%Y-%m-%d')
        
        # Convert back to list of dictionaries
        data_list = df.to_dict(orient="records")
        
        return {
            "total": len(data_list), 
            "data": data_list
        }


    def get_latest_campaign(
        self,
        kol_id: int,
        check_brand_ids: Optional[List[int]] = None,
    ) -> Optional[KolCampaign]:
        """
        Get the latest campaign for a KolLine.
        """
        query = (
            select(KolCampaign)
            .join(KolCampaign.kol_line)
            .join(KolCampaign.brand_campaign)
            .where(KolLine.kol_id == kol_id)
            .order_by(KolCampaign.created_at.desc())
        )

        if check_brand_ids:
            query = query.join(BrandCampaign.brand).where(Brand.id.in_(check_brand_ids))

        return self.session.exec(query).first()


class KolProcessService(BaseService):
    def __init__(self, session: Session):
        super().__init__(KolProcess, session)

    def create(self, kol_process: KolProcess) -> KolProcess:
        kol_process = super().create(kol_process)
        kol_process_log = KolProcessLog(
            kol_line_id=kol_process.kol_line_id,
            kol_campaign_id=kol_process.kol_campaign_id,
            chat_step_id=kol_process.chat_step_id,
        )
        self.session.add(kol_process_log)
        self.session.commit()
        self.session.refresh(kol_process_log)

        return kol_process

    def update(self, obj_id: int, kol_process: KolProcess) -> KolProcess:
        """Update a KolProcess by id with the provided KolProcess data.

        This matches the BaseService.update signature used across the codebase.
        """
        kol_process_query = self.session.get(KolProcess, obj_id)
        if not kol_process_query:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"KolProcess not found")

        # Perform the base update which applies fields from kol_process onto db object
        kol_process_result = super().update(obj_id, kol_process)

        # If chat_step progressed, create a KolProcessLog
        try:
            new_step_id = getattr(kol_process, "chat_step_id", None)
            old_step_id = getattr(kol_process_query, "chat_step_id", None)
            if new_step_id and old_step_id and new_step_id > old_step_id:
                kol_process_log = KolProcessLog(
                    kol_line_id=kol_process.kol_line_id,
                    kol_campaign_id=kol_process.kol_campaign_id,
                    chat_step_id=kol_process.chat_step_id,
                )
                self.session.add(kol_process_log)
                self.session.commit()
                self.session.refresh(kol_process_log)
        except Exception:
            # don't fail update if logging the step fails
            logger.exception("Failed to create KolProcessLog after update")

        return kol_process_result

    def get_average_time_spent(self, brand_id: int, brand_campaign_id: int, start_date: str, end_date: str, aggregation: str = "daily"):
        query = text("""
        SELECT campaign.id, campaign.brand_id, campaign.name, campaign_chat_step.chat_step_id, chat_step.name, campaign_chat_step.step_order from public.brand_campaign as campaign
        JOIN public.brand_campaign_chat_steps as campaign_chat_step ON campaign.id = campaign_chat_step.brand_campaign_id
        JOIN public.chat_step as chat_step ON campaign_chat_step.chat_step_id = chat_step.id
        WHERE campaign.brand_id = :brand_id and campaign.id = :brand_campaign_id
        ORDER BY campaign_chat_step.step_order
        """)
        
        bound_query = query.bindparams(
            brand_id=brand_id, 
            brand_campaign_id=brand_campaign_id
        )
        
        records = self.session.exec(bound_query).all()
        
        if not records:
            return []
            
        chat_step = {}
        data_list = []
        for record in records:
            row_dict = {}
            for key in record._mapping.keys():
                row_dict[key] = record._mapping[key]
            data_list.append(row_dict)
            chat_step[row_dict["name"]] = 0
        
        return {
            "total_kol": len(data_list),
            "data": chat_step
        }

    
    def get_is_passed_result(self, result: dict) -> bool:
        """
        Check if the result is passed.
        """
        return result.get("is_passed", False)

    def get_current_process(self, kol_line_id: int) -> KolProcess:
        """
        Get the current process for a KolLine and KolCampaign.
        """
        kol_process = self.session.exec(
            select(KolProcess)
            .where(KolProcess.kol_line_id == kol_line_id)
            .order_by(KolProcess.timestamp.desc())
        ).first()

        return kol_process

    async def set_in_process(self, kol_process_id: int, value: bool) -> None:
        self.session.exec(
            update(KolProcess)
            .where(KolProcess.id == kol_process_id)
            .values(is_in_process=value)
        )
        self.session.commit()

    async def check_criteria(
        self,
        kol_process_id: int,
        message: str = None,
        current_conversation: str = None,
        delay: bool = True,
    ) -> dict[str, Any]:
        """Evaluate chat step criteria for the current message.

        Parameters
        ----------
        kol_process: KolProcess
            Current process object associated with the chat.
        message: str, optional
            Incoming user message.
        current_conversation: str, optional
            The conversation history used for LLM checks.

        Returns
        -------
        Dict[str, Any]
            Dictionary containing ``is_to_next_step`` flag, the
            ``response_message_type`` (:class:`ResponseType`), any ``data``
            produced during the check and the ``update_kol_data`` action.

        Side Effects
        ------------
        Database models may be created or updated depending on the checks.
        """

        kol_process: KolProcess = self.get(kol_process_id)

        criteria_logic = CriteriaLogic()
        chat_step: ChatStep = kol_process.chat_step
        brand_id = kol_process.kol_campaign.brand_campaign.brand.id
        criteria_checker = CriteriaCheckHandler(self.session)
        to_brand_campaign_id = chat_step.to_brand_campaign_id

        # Default output
        is_to_next_step = False
        response_message_type: ResponseType | None = None
        order_details = None
        video_details = None
        data = None
        update_kol_data = None
        result_dict = {}

        logger.info("KolProcessService.check_criteria.entry: kol_process_id=%s, message=%s", kol_process_id, message)
        logger.info(f"Chat Step ID: {chat_step.id}, Name: {chat_step.name}")
        # Check all criteria logic(prompt & other criteria)
        ## Check if the message is pass step or others if the message is not None
        pass_step_prompt = chat_step.pass_step_prompt
        is_prompt_passed = False

        if pass_step_prompt and message not in [None, ""]:
            result = criteria_logic.pass_step_prompt(
                message=message,
                condition_prompt=pass_step_prompt,
                current_conversation=current_conversation,
            )

            if self.get_is_passed_result(result):
                result = result.get("result")
                if result == "pass":
                    is_to_next_step = True
                    is_prompt_passed = True
                elif result == "denied":
                    response_message_type = ResponseType.DENIED
        elif message in [None, ""] and not chat_step.check_before_pass:
            is_prompt_passed = False
        else:
            is_prompt_passed = True

        ## Check if it's pass the criteria
        check_before_pass = chat_step.check_before_pass

        if check_before_pass and is_prompt_passed:
            # logger.info(
            #     f"KolProcessService.check_criteria: Running check '{check_before_pass}' for KolProcess ID {kol_process.id}"
            # )

            if check_before_pass.startswith("form_response-check_col:"):
                form_response_service = FormResponseService(self.session)
                kol_order = kol_process.kol_campaign.kol_order

                if kol_order and kol_order.form_response_id:
                    form_response = kol_order.form_response

                    matched_row = form_response_service.find_match_row(
                        form_response=form_response, match_criteria=kol_order.order_details
                    )

                    if matched_row:
                        kol_order.order_details = matched_row
                        kol_order_service = KolOrderService(self.session)
                        kol_order_service.update(kol_order.id, kol_order)
            logger.info(f"check_before_pass: {check_before_pass}")
            try:
                result_dict = await criteria_checker.handle(
                    check_name=check_before_pass,
                    kol_process=kol_process,
                    message=message,
                    chat_step=chat_step,
                    delay=delay,
                )
            except Exception as e:
                logger.error(f"Error occurred while handling criteria: {e}")
                result_dict = {}
            logger.info("process done")

            if result_dict:
                is_to_next_step = result_dict.get("is_to_next_step", False)
                if not is_to_next_step:
                    response_message_type = result_dict.get("response_message_type")
                else:
                    response_message_type = ResponseType.PASS
                data = result_dict.get("data")
                update_kol_data = result_dict.get("update_kol_data")

        if result_dict.get("is_to_next_step", is_prompt_passed) and to_brand_campaign_id:
            update_kol_data = "new_campaign"
            is_to_next_step = True
            data = {
                "brand_campaign_id": to_brand_campaign_id,
            }

        output = {
            "is_to_next_step": is_to_next_step,
            "response_message_type": (
                response_message_type if not is_to_next_step else ResponseType.PASS
            ),
            "data": data if data else {},
            "update_kol_data": update_kol_data,
        }
        try:
            logger.info("KolProcessService.check_criteria.exit: output=%s", json.dumps(output, default=lambda o: str(o), ensure_ascii=False))
        except Exception:
            logger.info("KolProcessService.check_criteria.exit: output=%s", str(output))
        return output


class KolOrderService(BaseService):
    def __init__(self, session: Session):
        super().__init__(KolOrder, session)

    def get_brand_product_message(
        self,
        kol_order: KolOrder,
    ) -> dict:
        """
        Get the brand product message for a KolOrder.
        """
        if kol_order.form_response_id:
            product_message = kol_order.form_response
        else:
            product_message = self.session.exec(
                select(TikTokProductMessage).where(
                    TikTokProductMessage.tiktok_product_id
                    == kol_order.order_details.get("tiktok_product_id"),
                    TikTokProductMessage.brand_id
                    == kol_order.kol_campaign.brand_campaign.brand.id,
                )
            ).first()

        if product_message:
            return {
                "key_message": product_message.key_message,
                "spec": product_message.spec,
            }
        return None


class KolVideoService(BaseService):
    def __init__(self, session: Session):
        super().__init__(KolVideo, session)


class KolFormSubmissionService(BaseService):
    def __init__(self, session: Session):
        from app.models import KolFormSubmission

        super().__init__(KolFormSubmission, session)


class LineChatLogService(BaseService):
    def __init__(self, session: Session):
        super().__init__(LineChatLog, session)

    def get_chat_history_for_user(
        self,
        brand_id: int,
        kol_line_id: int,
    ) -> List[LineChatLog]:
        """
        Return all chat logs (chronologically) for a single KolLine (user).
        """
        return self.session.exec(
            select(LineChatLog)
            .where(
                LineChatLog.brand_id == brand_id,
                LineChatLog.kol_line_id == kol_line_id,
            )
            .order_by(LineChatLog.created_at)
        ).all()

    def list_users_with_latest_and_all(self, brand_id: int) -> List[dict[str, Any]]:
        kol_lines = self.session.exec(
            select(KolLine)
            .where(KolLine.brand_id == brand_id, KolLine.is_active == True)
            .options(joinedload(KolLine.kol))
        ).all()

        read_time_rows = self.session.exec(
            select(KolReadTime).where(KolReadTime.brand_id == brand_id)
        ).all()
        read_time_map = {row.kol_line_id: row.read_time for row in read_time_rows}

        result: List[dict[str, Any]] = []
        for kl in kol_lines:
            logs = self.session.exec(
                select(LineChatLog)
                .where(
                    LineChatLog.brand_id == brand_id,
                    LineChatLog.kol_line_id == kl.id,
                )
                .order_by(LineChatLog.created_at.desc())
            ).first()

            if not logs:
                continue

            read_time = read_time_map.get(kl.id)
            latest_message_read = bool(read_time and logs.created_at <= read_time)

            result.append(
                {
                    "kol_line_id": kl.id,
                    "line_user_id": kl.line_user_id,
                    "image_url": kl.kol.picture_url,
                    "kol_name": kl.kol.name,
                    "latest_message": logs,
                    "read_time": read_time,
                    "latest_message_read": latest_message_read,
                }
            )

        result.sort(
            key=lambda entry: entry["latest_message"].created_at
            if entry["latest_message"] and entry["latest_message"].created_at
            else datetime.min,
            reverse=True,
        )

        return result

    def get_latest_chat_log(self, kol_line_id: int, brand_id: int):
        """
        Get the latest chat log for a KolLine.
        """
        chat_log = self.session.exec(
            select(LineChatLog)
            .where(
                LineChatLog.kol_line_id == kol_line_id,
                LineChatLog.brand_id == brand_id,
            )
            .order_by(LineChatLog.created_at.desc())
        ).first()

        if not chat_log:
            return None
        return chat_log

    def get_current_conversation(self, kol_line_id: int, brand_id: int):
        """
        Get the current conversation for a KolLine.
        """
        chat_log = self.session.exec(
            select(LineChatLog)
            .where(
                LineChatLog.kol_line_id == kol_line_id,
                LineChatLog.brand_id == brand_id,
            )
            .order_by(LineChatLog.created_at.desc())
        ).first()

        return chat_log.current_conversation if chat_log else None

    def insert_new_chat_log(self, line_chat_log: LineChatLog) -> LineChatLog:
        """
        Insert a new chat log for a KolLine.
        """
        latest_line_chat_log = self.get_latest_chat_log(
            kol_line_id=line_chat_log.kol_line_id,
            brand_id=line_chat_log.brand_id,
        )

        if latest_line_chat_log:
            line_chat_log.current_conversation = (
                latest_line_chat_log.current_conversation
            )

        return self.create(line_chat_log)


# Dependency Injection
def get_kol_dm_service(session: Session = Depends(get_session)) -> KolDMService:
    """
    Dependency to get the KolDMService instance.
    """
    return KolDMService(session)


def get_kol_service(session: Session = Depends(get_session)) -> KolService:
    """
    Dependency to get the KolService instance.
    """
    return KolService(session)


def get_kol_line_service(session: Session = Depends(get_session)) -> KolLineService:
    """
    Dependency to get the KolLineService instance.
    """
    return KolLineService(session)


def get_kol_campaign_service(
    session: Session = Depends(get_session),
) -> KolCampaignService:
    """
    Dependency to get the KolCampaignService instance.
    """
    return KolCampaignService(session)


def get_kol_process_service(
    session: Session = Depends(get_session),
) -> KolProcessService:
    """
    Dependency to get the KolProcessService instance.
    """
    return KolProcessService(session)


def get_kol_order_service(session: Session = Depends(get_session)) -> KolOrderService:
    """

    Dependency to get the KolOrderService instance.
    """
    return KolOrderService(session)


def get_kol_video_service(session: Session = Depends(get_session)) -> KolVideoService:
    """
    Dependency to get the KolVideoService instance.
    """
    return KolVideoService(session)


def get_kol_form_submission_service(session: Session = Depends(get_session)) -> KolFormSubmissionService:
    """
    Dependency to get the KolFormSubmissionService instance.
    """
    return KolFormSubmissionService(session)


def get_line_chat_log_service(
    session: Session = Depends(get_session),
) -> LineChatLogService:
    """
    Dependency to get the LineChatLogService instance.
    """
    return LineChatLogService(session)


@dataclass
class KolServices:
    kol_dm: KolDMService
    kol: KolService
    kol_line: KolLineService
    kol_campaign: KolCampaignService
    kol_process: KolProcessService
    kol_order: KolOrderService
    kol_video: KolVideoService
    kol_form_submission: KolFormSubmissionService
    line_chat_log: LineChatLogService


def get_kol_services(session: Session = Depends(get_session)) -> KolServices:
    return KolServices(
        kol=KolService(session),
        kol_line=KolLineService(session),
        kol_campaign=KolCampaignService(session),
        kol_process=KolProcessService(session),
        kol_order=KolOrderService(session),
        kol_video=KolVideoService(session),
        kol_form_submission=KolFormSubmissionService(session),
        line_chat_log=LineChatLogService(session),
        kol_dm=KolDMService(session),
    )
