from linebot.v3.webhooks import MessageEvent

from utils.utils import current_datetime
from utils.line import get_user_display_name
from utils.user.user_details import UserDetails
from utils.user.user_process import UserProcess
from utils.user.user_order import UserOrder
from utils.user.user_video import UserVideo
from services.database import load_data_from_db, save_data_to_db, USER_PROCESS_TABLE_NAME, USER_DETAILS_TABLE_NAME, ORDER_TABLE_NAME, CHAT_LOG_TABLE_NAME


class User():
    def __init__(self, event: MessageEvent = None, user_data: dict = None):
        if user_data is None and event is None:
            raise Exception("You must provide either user_data or event.")

        self.event = event
        self.user_data = user_data

        self.send_id = (
            user_data['send_id']
            if user_data is not None
            else event.source.group_id if event.source.type == "group" else event.source.user_id
        )

        self.user_message_text = ""
        self.user_details = UserDetails(event=event, user_data=user_data)
        self.user_process = UserProcess(event=event, user_details=self.user_details, user_data=user_data)
        self.user_order = UserOrder(order_id=self.user_process.order_id)
        self.user_video = UserVideo(user_process=self.user_process)

        if event is not None:
            self.get_from_event()

    def get_message_history(self, limit: int = 5):
        df = load_data_from_db(CHAT_LOG_TABLE_NAME)
        df = df.loc[df['send_id'] == self.send_id].reset_index(drop=True).loc[:limit]
        return df

    def get_from_event(self, event: MessageEvent = None):
        if event is None:
            event = self.event

        if event.message.type == "sticker":
            self.user_message_text = f"Sticker\npackage_id: {event.message.package_id}\nsticker_id: {event.message.sticker_id}\nkeyword: {event.message.keywords}"
        else:
            self.user_message_text = event.message.text