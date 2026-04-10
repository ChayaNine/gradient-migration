from datetime import datetime
from utils.line import send_new_campaign
from utils.utils import current_datetime
from services.database import load_data_from_db, save_data_to_db, CAMPAIGN_DATA_TABLE_NAME, USER_PROCESS_TABLE_NAME


class CampaignData():
    def __init__(self, id: int = None, campaign_name: str = None, timestamp: datetime = None, start_message: str = None, activate: bool = False):
        self.id = id
        self.timestamp = timestamp
        self.campaign_name = campaign_name
        self.start_message = start_message
        self.activate = activate
        
        if (
            any([False if v == None else True for k, v in self.__dict__.items() if k not in ["id", "campaign_name"]]) and
            (self.id is not None or self.campaign_name is not None)
        ):
            if self.id is not None:
                self.get_from_db(by="id")
            elif self.campaign_name is not None:
                self.get_from_db(by="campaign_name")
                
    def get_dict(self):
        return self.__dict__
        
        
    def get_from_db(self, by: str = "id"):
        key = by
        value = getattr(self, by)
        
        data = load_data_from_db(table_name=CAMPAIGN_DATA_TABLE_NAME, drop_duplicates="id")
        data = data[data[key] == value]

        if len(data) != 0:
            data = data.iloc[0].to_dict()
            for k, v in data.items():
                setattr(self, k, v)
        else:
            data = {}
        
        return data
    
    
    def create_campaign(self):
        data = load_data_from_db(table_name=CAMPAIGN_DATA_TABLE_NAME, drop_duplicates="id")
        if len(data) == 0:
            max_id = 0
        else:
            max_id = data["id"].max()
            max_id += 1
        
        self.id = max_id
        self.timestamp = current_datetime()
        self.update_campaign()
    
    
    def get_activate_campaign(self):
        data = load_data_from_db(table_name=CAMPAIGN_DATA_TABLE_NAME, drop_duplicates="id")
        
        if len(data) == 0:
            return {}
        else:
            data = data[data["activate"] == True].to_dict(orient="records")[0]
            return data
        
        
    def check_new_campaign(self, user_process):
        next_campaign = self.get_activate_campaign()
            
        if next_campaign == {}:
            return {}
        
        data = load_data_from_db(table_name=USER_PROCESS_TABLE_NAME)
        data = data[(data["send_id"] == user_process.send_id)].drop_duplicates(subset="current_campaign")
        
        if len(data) == 0:
            return {}
        
        done_campaign = data["current_campaign"].values.tolist()
        if next_campaign["id"] in done_campaign:
            return {}
        
        return next_campaign
    
    
    def update_campaign(self):
        save_data_to_db(data={
            "id": self.id,
            "timestamp": current_datetime(),
            "campaign_name": self.campaign_name,
            "start_message": self.start_message,
            "activate": self.activate
        }, table_name=CAMPAIGN_DATA_TABLE_NAME, if_exists="append")