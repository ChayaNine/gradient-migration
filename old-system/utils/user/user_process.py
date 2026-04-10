from linebot.v3.webhooks import MessageEvent
from datetime import datetime, timedelta
from time import sleep

from utils.utils import current_datetime
from utils.line import get_user_display_name
from utils.campaign.campaign_data import CampaignData
from utils.user.user_details import UserDetails
from services.database import load_data_from_db, save_data_to_db, USER_PROCESS_TABLE_NAME, USER_DETAILS_TABLE_NAME, ORDER_TABLE_NAME
from configs import UPDATE_STEPS, STEPS


def get_first_remind_date(step=""):
    if step not in ["Awaiting Submission", "Event Awaiting Submission", "Form Confirmation", "Event Form Confirmation", "Parcel Dispatched", "Event Parcel Dispatched", "Video Creation", "Event Video Creation", "Event Awaiting KOL Send Video Link"]:
        return ""

    cur_date = datetime.strptime(current_datetime(), "%Y-%m-%d %H:%M:%S")

    if step in ["Awaiting Submission", "Event Awaiting Submission"]:
        next_remind_date = cur_date + timedelta(days=1)
    if step in ["Parcel Dispatched", "Event Parcel Dispatched"]:
        next_remind_date = cur_date + timedelta(days=5)
    if step in ["Video Creation", "Event Video Creation", "Event Awaiting KOL Send Video Link"]:
        next_remind_date = cur_date + timedelta(days=5)
    if step in ["Form Confirmation", "Event Form Confirmation"]:
        next_remind_date = cur_date + timedelta(days=1)
    next_remind_date = next_remind_date.strftime("%Y-%m-%d")

    return next_remind_date


class UserProcess():
    def __init__(self, event: MessageEvent = None, send_id: str = "", user_details: UserDetails = None, user_data: dict = None):
        # if event is None and send_id == "":
        #     raise Exception("You must provide either event or send_id.")

        self.event = event
        self.user_details = user_details
        self.user_data = user_data

        self.send_id = (
            send_id
            if send_id != ""
            else user_data["send_id"] if user_data is not None and user_data.get("send_id") is not None
            else event.source.group_id if event.source.type == "group" else event.source.user_id
        )

        self.timestamp = ""
        self.user_id = ""
        self.display_name = ""
        self.social_username = ""
        self.name = ""
        self.step = ""
        self.status = ""
        self.order_id = ""
        self.check_order_time = ""
        self.video_link = ""
        self.gen_code = ""
        self.next_remind_date = ""
        self.remind_count = "0"
        self.bot_status = True
        self.need_help = False
        self.current_campaign = 0
        self.form_not_found = 0

        self.new_campaign = {}

        if event is not None:
            self.get_from_event()

        if user_details is not None and user_details.is_user:
            self.get_from_user_details()

        self.get_from_db()

        if user_data is not None:
            self.get_from_user_data()


    def get_default(self):
        defaults = {
            'timestamp': self.timestamp,
            'send_id': self.send_id,
            'user_id': self.user_id,
            'display_name': self.display_name,
            'social_username': self.social_username,
            'name': self.name,
            'step': self.step,
            'status': self.status,
            'order_id': self.order_id,
            'check_order_time': self.check_order_time,
            'video_link': self.video_link,
            'gen_code': self.gen_code,
            'next_remind_date': self.next_remind_date,
            'remind_count': self.remind_count,
            'bot_status': self.bot_status,
            'need_help': self.need_help,
            'current_campaign': self.current_campaign,
            'form_not_found': self.form_not_found,
        }

        return defaults


    def get_previous_history(self, limit: int = 5):
        df = load_data_from_db(USER_PROCESS_TABLE_NAME)
        df = df.loc[df['send_id'] == self.send_id].reset_index(drop=True).loc[:limit]
        return df


    def get_from_event(self, event: MessageEvent = None):
        if event is None:
            event = self.event

        self.send_id = event.source.group_id if event.source.type == "group" else event.source.user_id
        self.user_id = event.source.user_id
        self.display_name = get_user_display_name(event)


    def get_from_user_details(self, user_details: UserDetails = None):
        if user_details is None:
            user_details = self.user_details

        defaults = self.get_default()

        user_details = user_details.__dict__

        for attr, default in defaults.items():
            if user_details.get(attr) != "":
                setattr(self, attr, user_details.get(attr, default))


    def get_from_user_data(self, user_data: dict = None):
        if user_data is None:
            user_data = self.user_data

        defaults = self.get_default()

        for attr, default in defaults.items():
            if user_data.get(attr) != "":
                setattr(self, attr, user_data.get(attr, default))


    def get_from_db(self, send_id: str = None):
        if send_id is None:
            send_id = self.send_id

        user_process = load_data_from_db(USER_PROCESS_TABLE_NAME)
        user_process = user_process[(user_process['send_id'] == send_id) & (user_process["step"] != "")]
        user_process.drop_duplicates(subset="send_id", inplace=True)

        if len(user_process) == 0:
            # self.save_to_db(USER_PROCESS_TABLE_NAME, process_type="create")
            return {}
        else:
            defaults = self.get_default()
            user_process = user_process.iloc[0].to_dict()

            for attr, default in defaults.items():
                if user_process.get(attr) != "":
                    setattr(self, attr, user_process.get(attr, default))

            return user_process


    def save_to_db(self, process_type: str = "update"):
        self.status = "On-going"
        sleep(1)
        timestamp = current_datetime()
        if process_type == "create":
            self.step = "First contact"
            self.order_id = ""
            self.check_order_time = current_datetime()
            self.current_campaign = 0
            self.bot_status = True
            self.need_help = False
            self.remind_count = "0"
        if process_type == "create_from_event":
            self.step = "Event Welcome"
            self.order_id = ""
            self.check_order_time = current_datetime()
            self.current_campaign = 0
            self.bot_status = True
            self.need_help = False
            self.remind_count = "0"
        if process_type.startswith("create_group"):
            create_data = process_type.split(" ")
            self.step = "First contact"
            self.user_id = ""
            self.social_username = create_data[2]
            self.name = create_data[1]
            self.display_name = ""
            self.order_id = ""
            self.check_order_time = current_datetime()
            self.current_campaign = 0
            self.bot_status = True
            self.need_help = False
            self.remind_count = "0"
        if process_type == "update":
            cur_step = self.step
            self.step = UPDATE_STEPS[cur_step]

            if self.step in ["Awaiting Submission", "Event Awaiting Submission", "Form Confirmation", "Event Form Confirmation", "Parcel Dispatched", "Event Parcel Dispatched", "Video Creation", "Event Video Creation"]:
                self.next_remind_date = get_first_remind_date(step=self.step)
                self.remind_count = "0" 
        elif process_type == "update_event_check_in_completed":
            self.step = "Event Awaiting KOL Send Video Link"
        elif process_type == "decline":
            self.status = "Decline"
            self.bot_status = False
            self.step = "First contact"
        elif process_type == "fill_form":
            if self.step in ["Form Verification", "Event Form Verification"]:
                self.form_not_found += 1
            if self.step.startswith("Event"):
                self.step = "Event Awaiting Submission"
            else:
                self.step = "Awaiting Submission"
        elif process_type == "edit_form":
            if self.step.startswith("Event"):
                self.step = "Event Form Editing Request"
            else:
                self.step = "Form Editing Request"
        elif process_type == "check_form":
            if self.step.startswith("Event"):
                self.step = "Event Form Verification"
            else:
                self.step = "Form Verification"
        elif process_type == "get_reason":
            self.step = "Reason for Refusal"
            self.remind_count = "0"
        elif process_type.startswith("create_order"):
            self.order_id = process_type.split(" ", 1)[1]
        elif process_type == "request_tracking_num":
            if self.step.startswith("Event"):
                self.step = "Event Tracking number Request"
            else:
                self.step = "Tracking number Request"
        elif process_type == "review_video":
            if self.step.startswith("Event"):
                self.step = "Event Video Review Link"
            else:
                self.step = "Video Review Link"
            self.remind_count = "0"
        elif process_type in STEPS:
            self.step = process_type
        elif process_type == "pause":
            self.step = "PAUSE"
        elif process_type == "resume":
            if self.step.startswith("Event"):
                self.step = "Event Awaiting Submission"
            else:
                self.step = "Awaiting Submission"
            self.status = "On-going"
            self.order_id = ""
            self.video_link = ""
            self.gen_code = ""
            self.check_order_time = current_datetime()
        elif process_type == "other":
            self.need_help = True
        elif process_type == "admin_answer":
            self.need_help = False
        elif process_type.startswith("update_remind_time"):
            self.next_remind_date = datetime.strftime(datetime.strptime(current_datetime(), '%Y-%m-%d %H:%M:%S') + timedelta(days=int(process_type.split(" ", 1)[1])), '%Y-%m-%d')
            self.remind_count = str(int(self.remind_count) + 1)
        elif process_type.startswith("new campaign"):
            new_campaign_id = int(process_type.split(" ", 2)[2])

            if self.step.startswith("Event"):
                self.step = "Event Awaiting Submission"
            else:
                self.step = "Awaiting Submission"
            self.status = "On-going"
            self.order_id = ""
            self.check_order_time = current_datetime()
            self.video_link = ""
            self.gen_code = ""
            self.next_remind_date = get_first_remind_date(step=self.step)
            self.remind_count = "0"
            self.current_campaign = new_campaign_id
        elif process_type == "terminate":
            self.status = "Terminate"


        print("Process type", process_type)
        print("Currrent step", self.step)

        data = {
            'timestamp': timestamp,
            'send_id': self.send_id,
            'user_id': self.user_id,
            'display_name': self.display_name,
            'social_username': self.social_username,
            'name': self.name,
            'step': self.step,
            'status': self.status,
            'order_id': self.order_id,
            'check_order_time': self.check_order_time,
            'video_link': self.video_link,
            'gen_code': self.gen_code,
            'next_remind_date': self.next_remind_date,
            'remind_count': self.remind_count,
            'bot_status': self.bot_status,
            'need_help': self.need_help,
            'current_campaign': self.current_campaign,
            'form_not_found': self.form_not_found,
        }

        save_data_to_db(data=data, table_name=USER_PROCESS_TABLE_NAME)

        # Send the next campaign
        # if self.step in ["Video Review Link", "Event Video Review Link", "Complete"]:
        #     print("check_new_campaign")
        #     new_campaign = CampaignData().check_new_campaign(user_process=self)

        #     if new_campaign != {}:
        #         print("new_campaign")
        #         self.new_campaign = new_campaign
        #         self.current_campaign = new_campaign["id"]

        return