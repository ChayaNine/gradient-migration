from utils.utils import current_datetime, convert_millis_timestamp
from utils.line import get_user_display_name
from utils.user.user_details import UserDetails
from services.database import db, CHAT_LOG_TABLE_NAME, USER_DETAILS_TABLE_NAME

from linebot.v3.webhooks import MessageEvent

class ChatLog():
    def __init__(self, event: MessageEvent = None, log_data: dict = None) -> None:
        if event is None and log_data is None:
            raise Exception("You must provide either event or log_data.")
        
        self.event = event
        self.log_data = log_data
        
        # default values
        self.timestamp = ""
        self.message_type = "messageReceived"
        self.send_id = ""
        self.user_id = ""
        self.display_name = ""
        self.name = ""
        self.social_username = ""
        self.message_text = ""
        self.is_group = ""
        self.user_type = ""
        self.is_user = ""
        self.is_employee = ""
        
        if event is not None:
            self.get_event_data()
            
        if log_data is not None:
            self.get_log_data()
        
        if event is not None:
            self.get_user_details()
        
        self.check_user_type()
        
        
    def get_default(self):
        defaults = {
            'timestamp': current_datetime(),
            'message_type': self.message_type,
            'send_id': self.send_id,
            'user_id': self.user_id,
            'display_name': self.display_name,
            'name': self.name,
            'social_username': self.social_username,
            'message_text': self.message_text,
            'is_group': self.is_group,
            'user_type': self.user_type,
            'is_user': self.is_user,
            'is_employee': self.is_employee,
        }
        
        return defaults
    
    
    def get_event_data(self):
        self.timestamp = convert_millis_timestamp(self.event.timestamp)
        self.send_id = self.event.source.group_id if self.event.source.type == "group" else self.event.source.user_id
        self.user_id = self.event.source.user_id
        self.display_name = get_user_display_name(self.event)
        self.message_text = self.event.message.text
    
    
    def get_log_data(self):
        defaults = self.get_default()

        for attr, default in defaults.items():
            setattr(self, attr, self.log_data.get(attr, default))
    
    
    def get_user_details(self):
        user_details = UserDetails(event=self.event)
        
        defaults = self.get_default()
        
        for attr, default in defaults.items():
            setattr(self, attr, user_details.__dict__.get(attr, default))
            
            
    def check_user_type(self):
        if self.user_type == "":
            self.user_type = "user"
            
        if self.user_type == "user":
            self.is_user = True
            self.is_employee = False
        elif self.user_type == "employee":
            self.is_user = False
            self.is_employee = True
        elif self.user_id == self.send_id:
            self.is_user = True
        
        
    def save_log_to_db(self):
        log_data = {
            "timestamp": self.timestamp,
            "message_type": self.message_type,
            "send_id": self.send_id,
            "user_id": self.user_id,
            "display_name": self.display_name,
            "name": self.name,
            "social_username": self.social_username,
            "message_text": self.message_text,
            "is_group": self.is_group,
            "is_user": self.is_user,
            "is_employee": self.is_employee
        }
        
        for attr, value in log_data.items():
            log_data[attr] = str(value)
        
        db.save_data_to_db(data=log_data, table_name=CHAT_LOG_TABLE_NAME)