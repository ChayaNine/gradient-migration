from sqlmodel import Session, select, and_
from typing import Optional, List, Union, Literal
import pandas as pd
from datetime import datetime

from app.services.base import BaseService
from app.models import KolDM


def fill_missing_date(df: pd.DataFrame, start_date: str, end_date: str) -> pd.DataFrame:
    """
    Fill missing dates in the dataframe with 0 values.
    
    Args:
        df: DataFrame with 'date' column
        start_date: Start date string (YYYY-MM-DD)
        end_date: End date string (YYYY-MM-DD)
    
    Returns:
        DataFrame with all dates filled
    """
    # Convert dates to datetime
    start_dt = pd.to_datetime(start_date)
    end_dt = pd.to_datetime(end_date)
    
    # Create complete date range
    date_range = pd.date_range(start=start_dt, end=end_dt, freq='D')
    
    # Create a complete dataframe with all dates
    complete_df = pd.DataFrame({'date': date_range})
    
    # Convert date column in complete_df to string format to match df
    complete_df['date'] = complete_df['date'].dt.strftime('%Y-%m-%d')
    
    # Merge with original dataframe to fill missing dates
    result_df = pd.merge(complete_df, df, on='date', how='left')
    
    # Fill NaN values with 0 for numeric columns
    numeric_columns = result_df.select_dtypes(include=['number']).columns
    result_df[numeric_columns] = result_df[numeric_columns].fillna(0)
    
    return result_df


def fill_missing_dates_by_aggregate(
    df: pd.DataFrame, 
    start_date: str, 
    end_date: str, 
    aggregate: str
) -> pd.DataFrame:
    """
    Fill missing dates in the dataframe based on aggregation type.
    
    Args:
        df: DataFrame with 'date' column
        start_date: Start date string (YYYY-MM-DD)
        end_date: End date string (YYYY-MM-DD)
        aggregate: Aggregation type ('daily', 'weekly', 'monthly', 'yearly')
    
    Returns:
        DataFrame with all dates filled according to aggregation
    """
    # Convert dates to datetime
    start_dt = pd.to_datetime(start_date)
    end_dt = pd.to_datetime(end_date)
    
    # Determine frequency based on aggregate
    if aggregate == "daily":
        freq = 'D'
    elif aggregate == "weekly":
        freq = 'W-MON'  # Monday as start of week
    elif aggregate == "monthly":
        freq = 'MS'     # Month start
    elif aggregate == "yearly":
        freq = 'YS'     # Year start
    else:
        raise ValueError(f"Invalid aggregate: {aggregate}")
    
    # Create complete date range
    date_range = pd.date_range(start=start_dt, end=end_dt, freq=freq)
    
    # Create a complete dataframe with all dates
    complete_df = pd.DataFrame({'date': date_range})
    
    # Convert date column in complete_df to string format to match df
    complete_df['date'] = complete_df['date'].dt.strftime('%Y-%m-%d')
    
    # Merge with original dataframe to fill missing dates
    result_df = pd.merge(complete_df, df, on='date', how='left')
    
    # Fill NaN values with 0 for numeric columns
    numeric_columns = result_df.select_dtypes(include=['number']).columns
    result_df[numeric_columns] = result_df[numeric_columns].fillna(0)
    
    return result_df


class KolDMService(BaseService):
    def __init__(self, session: Session):
        super().__init__(KolDM, session)

    def get_non_activate_codes(
        self,
        brand_ids: Optional[Union[List[int], int]] = None,
    ):
        """
        Get non-activated KolDM codes, optionally filtered by brand_id.
        """
        stmt = select(KolDM).where(KolDM.is_code_applied == False)

        if brand_ids is not None:
            if isinstance(brand_ids, int):
                brand_ids = [brand_ids]

            stmt = stmt.where(KolDM.brand_id.in_(brand_ids))

        non_activate_codes = self.session.exec(stmt)
        return non_activate_codes.all()
    
    def get_min_max_date(self, brand_id: int):
        min_stmt = select(KolDM.timestamp).where(KolDM.brand_id == brand_id).order_by(KolDM.timestamp.asc()).limit(1)
        min_date = self.session.exec(min_stmt).first()

        max_stmt = select(KolDM.timestamp).where(KolDM.brand_id == brand_id).order_by(KolDM.timestamp.desc()).limit(1)
        max_date = self.session.exec(max_stmt).first()
        
        if min_date and max_date:
            return {
                "min_date": min_date.strftime("%Y-%m-%d"),
                "max_date": max_date.strftime("%Y-%m-%d")
            }
        else:
            return {
                "min_date": None,
                "max_date": None
            }
    
    def get_dm_count(
        self,
        brand_id: int = 1,
        by: Literal["status", "source"] = "status",
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        only_today: bool = False,
        aggregation: Literal["daily", "weekly", "monthly", "yearly"] = "daily"
    ):
        conditions = []

        if brand_id:
            conditions.append(KolDM.brand_id == brand_id)
        
        if only_today:
            today = datetime.now().strftime("%Y-%m-%d")
            today_dt = datetime.strptime(today, "%Y-%m-%d")
            conditions.append(KolDM.timestamp >= today_dt)
        elif start_date and not end_date:
            start_dt = datetime.strptime(start_date, "%Y-%m-%d")
            conditions.append(KolDM.timestamp >= start_dt)
        elif start_date and end_date:
            start_dt = datetime.strptime(start_date, "%Y-%m-%d")
            end_dt = datetime.strptime(end_date, "%Y-%m-%d")
            conditions.append(and_(KolDM.timestamp >= start_dt, KolDM.timestamp <= end_dt))
        
        stmt = select(KolDM)

        if conditions:
            combined_condition = conditions[0]
            for condition in conditions[1:]:
                combined_condition = and_(combined_condition, condition)
            
            stmt = stmt.where(combined_condition)

        dm_records = self.session.exec(stmt).all()
        
        if not dm_records:
            return []

        dm_data = []
        for record in dm_records:
            dm_data.append({
                'date': record.timestamp.strftime('%Y-%m-%d'),
                'status': record.status,
                'source': record.source
            })
        
        df_dm = pd.DataFrame(dm_data)

        df_dm["status"] = df_dm["status"].str.replace("message sent ", "message sent")
        df_dm = df_dm[df_dm["status"].isin(['message sent', 'user not found'])]
        
        if by == "status":
            df_dm["status"] = df_dm["status"].str.replace("message sent", "successful")
            df_dm["status"] = df_dm["status"].str.replace("user not found", "failed")
        elif by == "source":
            df_dm = df_dm[
                (df_dm["source"].isin(["Apify", "Kalodata", "Tiktok", "Doctor", "Line"])) &
                (df_dm["status"].isin(['message sent']))
            ]
        else:
            raise ValueError("Invalid value for 'by'. Must be either 'status' or 'source'.")
        
        df_count = df_dm.groupby("date")[by].value_counts().unstack().fillna(0).reset_index()
        df_count = df_count.sort_values("date", ascending=True).reset_index(drop=True)
        
        # Add aggregation logic based on the aggregation parameter
        if aggregation != "daily":
            # Convert date column to datetime for proper resampling
            df_count['date'] = pd.to_datetime(df_count['date'])
            df_count = df_count.set_index('date')
            
            if aggregation == "weekly":
                # Resample to weekly (Monday as start of week)
                df_count = df_count.resample('W-MON').sum()
            elif aggregation == "monthly":
                # Resample to monthly (first day of month)
                df_count = df_count.resample('MS').sum()
            elif aggregation == "yearly":
                # Resample to yearly (January 1st)
                df_count = df_count.resample('YS').sum()
            
            # Reset index to get date column back
            df_count = df_count.reset_index()
            # Convert date back to string format
            df_count['date'] = df_count['date'].dt.strftime('%Y-%m-%d')
        
        if start_date and end_date:
            # Fill missing dates based on aggregate type
            if aggregation == "daily":
                df_count = fill_missing_date(df_count, start_date, end_date)
            else:
                # Convert dates to datetime for proper resampling
                start_dt = pd.to_datetime(start_date)
                end_dt = pd.to_datetime(end_date)
                
                # Determine frequency based on aggregate
                if aggregation == "weekly":
                    freq = 'W-MON'  # Monday as start of week
                elif aggregation == "monthly":
                    freq = 'MS'     # Month start
                elif aggregation == "yearly":
                    freq = 'YS'     # Year start
                
                # Create complete date range
                date_range = pd.date_range(start=start_dt, end=end_dt, freq=freq)
                
                # Create a complete dataframe with all dates
                complete_df = pd.DataFrame({'date': date_range})
                complete_df['date'] = complete_df['date'].dt.strftime('%Y-%m-%d')
                
                # Merge with original dataframe to fill missing dates
                df_count = pd.merge(complete_df, df_count, on='date', how='left')
                
                # Fill NaN values with 0 for numeric columns
                numeric_columns = df_count.select_dtypes(include=['number']).columns
                df_count[numeric_columns] = df_count[numeric_columns].fillna(0)
        
        cum_cols = df_count.columns[1:]
        df_count["total"] = df_count[cum_cols].sum(axis=1)
        
        return df_count.to_dict(orient="records")

    def get_moving_average(
        self,
        brand_id: int,
        start_date: Optional[str],
        end_date: Optional[str],
        by: Literal["status", "source"] = "status",
        window: int = 15,
        aggregation: Literal["daily", "weekly", "monthly", "yearly"] = "daily"
    ):
        """
        Get moving average of DM counts.
        
        Args:
            brand_id: Brand ID to filter by
            start_date: Start date string (YYYY-MM-DD)
            end_date: End date string (YYYY-MM-DD)
            by: Group by "status" or "source"
            window: Window size for moving average calculation
            aggregation: Aggregation type ('daily', 'weekly', 'monthly', 'yearly')
        
        Returns:
            List of dictionaries with date and moving average
        """
        ma_col = f"MA{window}"
        
        # Calculate new start date for moving average calculation
        new_start_date = None
        if start_date:
            start_dt = pd.to_datetime(start_date)
            new_start_dt = start_dt - pd.Timedelta(days=window)
            new_start_date = new_start_dt.strftime("%Y-%m-%d")
        
        # Get DM count data with extended date range
        dm_records = self.get_dm_count(
            brand_id=brand_id,
            by=by, 
            start_date=new_start_date, 
            end_date=end_date,
            aggregation=aggregation
        )
        
        # Convert to DataFrame
        df_dm = pd.DataFrame(dm_records)
        df_dm["date"] = pd.to_datetime(df_dm["date"])
        
        # Calculate moving average
        df_dm[ma_col] = df_dm["successful"].rolling(window=window).mean()
        
        # Filter to original date range if start_date is provided
        if start_date:
            start_dt = pd.to_datetime(start_date)
            df_dm = df_dm[df_dm["date"] >= start_dt]
        
        # Select only date and moving average columns
        df_dm = df_dm[["date", ma_col]]
        
        # Format date back to string
        df_dm["date"] = df_dm["date"].dt.strftime("%Y-%m-%d")
        
        # Fill NaN values and round to 2 decimal places
        df_dm[ma_col] = df_dm[ma_col].fillna(0)
        df_dm[ma_col] = df_dm[ma_col].astype(float).round(2)
        
        return df_dm.to_dict(orient="records")
