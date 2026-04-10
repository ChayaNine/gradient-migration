import json
from utils.utils import current_datetime
from utils.user.user import User
from utils.line import send_new_campaign
from services.database import load_data_from_db, save_data_to_db, DEBUG_LOG_TABLE_NAME


class DebugLog():
    def __init__(self, log_data: dict = None, user: User = None, user_data: dict = None):
        if log_data is None and user is None and user_data is None:
            raise Exception("You must provide either log_data, user or user_data.")
        
        self.log_data = log_data
        self.user = user
        self.user_data = user_data
        
        # default values
        self.timestamp = current_datetime()
        
        # from user
        self.send_id = ""
        self.user_id = ""
        self.display_name = ""
        self.name = ""
        self.social_username = ""
        self.user_message_text = ""
        
        # from function_calling
        self.reply_message_text = ""
        self.function_name = ""
        self.function_args_str = ""
        self.prompt = ""
        
        # from user
        self.user_type = ""
        self.is_user = ""
        self.is_employee = ""
        self.step = ""
        self.status = ""
        self.error_message = ""
        
        if log_data is not None:
            self.get_from_log_data()
        if user is not None:
            self.get_from_user()
            self.user_message_text = user.user_message_text
        if user_data is not None:
            self.get_from_user_data()
        
        
    def get_default(self):
        defaults = {key: value for key, value in self.__dict__.items() if key not in ["log_data", "user", "user_data"]}
        return defaults
        
        
    def get_from_log_data(self, log_data: dict = None):
        if log_data is None:
            log_data = self.log_data
            
        defaults = self.get_default()
        
        for attr, default in defaults.items():
            setattr(self, attr, log_data.get(attr, default))
            
            
    def get_from_user(self, user: User = None):
        if user is None:
            user = self.user
            
        defaults = self.get_default()
        
        user_details = user.user_details.__dict__
        user_process = user.user_process.__dict__
        
        for attr, default in defaults.items():
            if user_details.get(attr) != "" and attr in user_details:
                setattr(self, attr, user_details.get(attr, default))
            elif user_process.get(attr) != "":
                setattr(self, attr, user_process.get(attr, default))
        
        
    def get_from_user_data(self, user_data: dict = None):
        if user_data is None:
            user_data = self.user_data
            
        defaults = self.get_default()
        
        for attr, default in defaults.items():
            if user_data.get(attr) != "":
                setattr(self, attr, user_data.get(attr, default))
                
                
    def save_log_to_db(self):
        save_data = self.get_default()
        for attr, value in save_data.items():
            if isinstance(value, dict):
                save_data[attr] = json.dumps(value)
            elif isinstance(value, list):
                save_data[attr] = str(value)
        if save_data["error_message"] != "":
            send_new_campaign(send_id="U687cebc0c85815e3d57a5acb54f447b8", start_message=save_data["error_message"])
        save_data_to_db(data=save_data, table_name=DEBUG_LOG_TABLE_NAME)