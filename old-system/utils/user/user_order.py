import uuid
import json

from linebot.v3.webhooks import MessageEvent

from utils.utils import current_datetime
from utils.line import get_user_display_name
from configs import ORDER_STATUS, ORDER_UPDATE_STATUS
from services.database import load_data_from_db, save_data_to_db, USER_PROCESS_TABLE_NAME, USER_DETAILS_TABLE_NAME, ORDER_TABLE_NAME


class UserOrder():
    def __init__(self, order_id: str = "", order_data: dict = None):
        
        self.timestamp = ""
        self.order_id = order_id
        self.social_username = ""
        self.product_name = ""
        self.status = ""
        self.order_timestamp = ""
        self.order_details = ""
        
        if order_data is not None:
            self.get_from_order_data(order_data)
        self.get_from_db()
        
    def get_default(self):
        defaults = {
            'timestamp': self.timestamp,
            'order_id': self.order_id,
            'social_username': self.social_username,
            'product_name': self.product_name,
            'status': self.status,
            'order_timestamp': self.order_timestamp,
            'order_details': self.order_details,
        }
        
        return defaults
    
    
    def get_from_order_data(self, order_data: dict = None):
        if order_data is None:
            order_data = self.order_data
            
        defaults = self.get_default()
        
        for attr, default in defaults.items():
            setattr(self, attr, order_data.get(attr, default))
        
        
    def get_from_db(self, order_id: str = None):
        if order_id is None:
            order_id = self.order_id
        if order_id != "":
            defaults = self.get_default()
            
            order = load_data_from_db(ORDER_TABLE_NAME, drop_duplicates='order_id')
            order = order[order['order_id'] == order_id]
            
            if len(order) != 0:
                order = order.iloc[0].to_dict()
                
                for attr, default in defaults.items():
                    setattr(self, attr, order.get(attr, default))
    
    
    def get_order_details_str(self, order_details: dict = None):
        if order_details == None:
            if self.order_details == None or self.order_details == "":
                return ""
            else:
                order_details = json.loads(self.order_details)
        
        order_details_str = ""
        
        for i, (product_name, order_detail) in enumerate(order_details.items()):
            if i > 0:
                order_details_str += "\n"
                
            order_detail = {k.split("*")[0].split("(")[0].replace("โปรดระบุ", ""): str(v) for k, v in order_detail.items() if k != "Timestamp" and v != ""}
            
            order_details_str += product_name + "\n"
            for key, value in order_detail.items():
                if "Unnamed" in key or "status" in key.lower():
                    continue
                order_details_str += f"{key}: {value}\n"
            
        return order_details_str
        
        
    def save_to_db(self, process_type: str = "update"):
        if process_type == "create":
            self.order_id = current_datetime() + str(uuid.uuid4())
        self.status = ""
        
        
        self.order_data = {
            'timestamp': self.timestamp,
            'social_username': self.social_username,
            'product_name': self.product_name,
            'order_id': self.order_id,
            'status': self.status,
            'order_timestamp': self.order_timestamp,
            'order_details': self.order_details,
        }
        save_data_to_db( data = self.order_data, table_name = ORDER_TABLE_NAME)