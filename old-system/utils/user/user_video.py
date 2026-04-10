from utils.utils import current_datetime, expand_short_url
from utils.user.user_process import UserProcess
from services.database import db, USER_VIDEO_TABLE_NAME



class UserVideo():
    def __init__(self, user_data:dict = None, user_process: UserProcess = None) -> None:
        self.timestamp = None
        self.user_id = ""
        self.video_link = ""
        self.gen_code = ""
        self.current_campaign = ""
        self.social_username = ""
        self.send_id = ""
        self.name = ""


        if user_process is not None:
            self.get_from_user_process(user_process)

        if user_data is not None:
            self.get_from_user_data()

        if self.send_id != "" and user_data is None and user_process is None:
            self.get_from_send_id()


    def get_from_user_data(self, user_data: dict = None):
        if user_data is None:
            user_data = self.user_data

        current_data = self.__dict__

        for attr, default in current_data.items():
            if user_data.get(attr) != "":
                setattr(self, attr, user_data.get(attr, default))

    def get_from_user_process(self, user_process: UserProcess = None):
        if user_process is None:
            return False

        self.user_id = user_process.user_id
        self.video_link = user_process.video_link
        self.gen_code = user_process.gen_code
        self.current_campaign = user_process.current_campaign
        self.social_username = user_process.social_username
        self.send_id = user_process.send_id
        self.name = user_process.name

        if user_process is not None:
            self.timestamp = user_process.timestamp
        return True

    def get_from_send_id(self, send_id: str = None):
        if send_id is None:
            send_id = self.send_id

        if self.send_id == "":
            return False

        user_process = UserProcess(send_id=send_id)

        return self.get_from_user_process(user_process)


    def check_video_link(self):
        if self.video_link:
            if "@" not in self.video_link:
                try:
                    self.video_link = expand_short_url(self.video_link)
                except:
                    pass


    def save_to_db(self, current_timestamp: bool = True):
        df_db = db.fetch_data_from_db(table_name=USER_VIDEO_TABLE_NAME)

        print(self.send_id, self.video_link, self.gen_code)
        df_check = df_db[(df_db["send_id"] == self.send_id) & (df_db["video_link"] == self.video_link) & (df_db["gen_code"] == self.gen_code)]

        if len(df_check) > 0:
            return "Already exists"

        data = self.__dict__

        if current_timestamp:
            data["timestamp"] = current_datetime()

        db.save_data_to_db(data, table_name="user_video")