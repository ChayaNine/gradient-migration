from linebot.v3.webhooks import MessageEvent

from utils.utils import current_datetime
from utils.line import get_user_display_name
from services.database import load_data_from_db, save_data_to_db, USER_DETAILS_TABLE_NAME


class UserDetails():
    def __init__(self, user_data: dict = None, event: MessageEvent = None, user_id: str = None):
        self.user_data = user_data
        self.event = event
        
        # default values
        self.timestamp = current_datetime()
        self.user_id = ""
        self.display_name = ""
        self.social_username = ""
        self.name = ""
        self.user_type = ""
        self.is_user = False
        self.is_employee = False
        
        if user_data is None and event is None:
            raise Exception("You must provide either user_data or event.")
        
        self.send_id = (
            user_data['send_id']
            if user_data is not None
            else event.source.group_id if event.source.type == "group" else event.source.user_id
        )
        
        if event is not None:
            self.get_from_event(self.event)
        
        update_exist = self.get_from_db()
            
        if user_data is not None:
            self.get_from_user_data(self.user_data)
        
        self.is_user = True if self.user_type == "user" or self.send_id == self.user_id else False
        self.is_employee = True if self.user_type == "employee" else False
        
        if update_exist:
            self.save_to_db(process_type="update_existing_user")
    
    
    def get_default(self):
        defaults = {
            'user_id': self.user_id,
            'display_name': self.display_name,
            'social_username': self.social_username,
            'name': self.name,
            'user_type': self.user_type,
            'send_id': self.send_id
        }
        
        return defaults    
    
    def get_from_event(self, event: MessageEvent = None):
        if event is None:
            event = self.event
        
        self.user_id = event.source.user_id
        self.display_name = get_user_display_name(event)
        self.is_group = event.source.type == "group"
        
    
    def get_from_user_data(self, user_data: dict = None):
        if user_data is None:
            user_data = self.user_data
            
        defaults = self.get_default()
        
        for attr, default in defaults.items():
            if user_data.get(attr) != "":
                setattr(self, attr, user_data.get(attr, default))
        
        
    def get_from_db(self, user_id: str = None, social_username: str = None):
        if user_id is None or user_id == "":
            user_id = self.user_id
        if social_username is None or social_username == "":
            social_username = self.social_username
        
        user_details = load_data_from_db(table_name=USER_DETAILS_TABLE_NAME, drop_duplicates="user_id")
        user_details = user_details[(user_details['user_id'] == user_id) & (user_details['user_id'] != "")]
        
        if len(user_details) == 0:
            user_details = load_data_from_db(table_name=USER_DETAILS_TABLE_NAME, drop_duplicates="social_username")
            user_details = user_details[(user_details['social_username'] == social_username) & (user_details["social_username"] != "")]
            
        if len(user_details) == 0:
            user_details = load_data_from_db(table_name=USER_DETAILS_TABLE_NAME, drop_duplicates="send_id")
            user_details = user_details[(user_details['send_id'] == self.send_id) & (user_details["send_id"] != "")]
        
        if len(user_details) == 0:
            if self.send_id == self.user_id:
                self.save_to_db(process_type="create")
            return {}
        
        user_details_dict = user_details.iloc[0].to_dict()
        
        # Attributes to update
        attributes = ['user_id', 'display_name', 'social_username', 'name', 'user_type']
        
        update_exists = False
        if (
            ((self.user_id == "" and user_details_dict["user_id"] != "") or 
            (self.social_username == "" and user_details_dict["social_username"] != "") or 
            (self.display_name == "" and user_details_dict["display_name"] != "") or 
            (self.name == "" and user_details_dict["name"] != "")) and
            any([False if self.send_id != user_details_dict["user_id"] and attr == "display_name" else user_details_dict.get(attr) == "" for attr in attributes])
            ):
            update_exists = True
        
        # Update the attributes if they exist in user_details_dict
        for attr in attributes:
            if user_details_dict.get(attr) != "":
                setattr(self, attr, user_details_dict.get(attr, getattr(self, attr)))
        
        return update_exists
    
    
    def save_to_db(self, process_type: str = "update"):        
        user_id = self.user_id if self.is_user else ""
        social_username = self.social_username
        display_name = self.display_name
        name = self.name
        user_type = self.user_type
        send_id = self.send_id
        
        if process_type in ["update_existing_user", "create"]:
            pass
        if process_type.startswith("create_group"):
            create_data = process_type.split(" ")
            name = create_data[1]
            social_username = create_data[2]
            display_name = ""
            user_type = "user"
        
        
        data = {
            "timestamp": current_datetime(),
            "user_id": user_id,
            "display_name": display_name,
            "social_username": social_username,
            "name": name,
            "user_type": user_type if user_type != "" else "user",
            "send_id": send_id
        }
        
        save_data_to_db(data=data, table_name=USER_DETAILS_TABLE_NAME)