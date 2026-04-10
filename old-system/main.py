import os
import json
import traceback
from time import sleep
from queue import Queue
from dotenv import load_dotenv

# import firebase_admin
# from firebase_admin import credentials

from flask import Flask, request, abort
from flask_cors import CORS

from linebot import LineBotApi
from linebot.v3.messaging import Configuration, ApiClient
from linebot.v3 import WebhookHandler
from linebot.models import (
    TextSendMessage,
    ImageSendMessage,
    StickerMessage,
    StickerSendMessage,
)
from linebot.v3.exceptions import InvalidSignatureError
from linebot.v3.webhooks import MessageEvent, TextMessageContent, StickerMessageContent
from linebot.v3.messaging import (
    MessagingApi,
    ReplyMessageRequest,
    TextMessage,
    ImageMessage,
)

from utils.utils import current_datetime, convert_millis_timestamp
from utils.line import echo_message, send_event_check_in_flex_message
from utils.generate_response import (
    generate_response,
    generate_message_from_step,
    generate_response_message,
    generate_message_video_link_send,
)
from utils.process_data import update_func_to_message, fill_f_str_text
from utils.user.user import User
from utils.user.user_order import UserOrder
from utils.order.order import Order
from utils.user.user_process import get_first_remind_date
from utils.campaign.campaign_data import CampaignData
from utils.logs.chat_log import ChatLog
from utils.logs.debug_log import DebugLog
from services.database import (
    load_data_from_db,
    USER_PROCESS_TABLE_NAME,
    save_data_to_db,
)
from configs import TO_STEP_FUNCTION_NAME
import traceback

import warnings

warnings.filterwarnings("ignore")

# load environment variables
load_dotenv()
line_channel_access_token = os.getenv("LINE_CHANNEL_ACCESS_TOKEN")
line_channel_secret = os.getenv("LINE_CHANNEL_SECRET")
PORT = os.getenv("PORT")

print(f"LINE_CHANNEL_ACCESS_TOKEN: {line_channel_access_token}")
print(f"LINE_CHANNEL_SECRET: {line_channel_secret}")
print(f"PORT: {PORT}")

CHAT_LOG_TABLE_NAME = os.getenv("CHAT_LOG_TABLE_NAME")
USER_PROCESS_TABLE_NAME = os.getenv("USER_PROCESS_TABLE_NAME")

app = Flask(__name__)
CORS(app)

line_bot_api = LineBotApi(line_channel_access_token)
configuration = Configuration(access_token=line_channel_access_token)
handler = WebhookHandler(line_channel_secret)

user_queues = {}
user_memory = {}

BLOCKED_SOCIAL_USERNAMES = {
    "sunanta_nui",
    "pongsathonpik",
    "theerapat451",
    "theerakorn43",
    "kell.4289",
    "ko_patongko",
    "meilingwang9",
    "kcsctg",
    "coachballmesixpack",
    "teelek112",
    "iwan.review",
    "10kcalmuscle",
    "pure_taichifit",
    "ple_ple_89",
    "kenarthur36",
    "bumbimning",
    "phooli_ice",
    "happynanareview",
    "ordinaryj.official",
    "totoeystyle",
    "mamarevieww",
    "peekker_ch",
    "toey_review",
    "bossywsb",
    "jumpper.th",
    ".nnnatc",
    "maxx.zss",
    "pcwur",
    "hello_promax",
    "armreview_5555",
    "valvevalve888",
    "26.12kksv",
    "namnam2910",
    "birdphansit",
    "kumpunlow",
    "narongdech_jeeng",
    "my_happiness480",
    "dt.linn",
    "sexologyclub",
    "bigbankgoodcontent",
    "chaokuay12345",
    "imrondachuda",
    "diloyz.thwn",
    "chai_dream",
    "khun_pat00",
    "jamez.s",
    "tackprapat",
    "tnd2228",
    "fujitharnthip",
    "rainyjourney",
    "iradareview",
    "goodreview56",
    "koontuishop",
    "etoomreview",
    "sasichoat",
    "mayyy607164",
    "lb_james20",
    "yuzzshop",
    "iyungying",
    "way_345",
    "chatchawan2534",
    "nuttasui",
    "jinjin_sp",
    "joefitzone",
    "nut_metison",
    "kcpinkno.2",
    "pokaewstyle",
    "ploylin_may",
    "chalisaice",
    "uptoyo.store111",
    "verykae.studio",
    "nuidararatd",
    "pat.manita",
    "siifqh",
    "kan_wana",
    "nunnymom",
    "kxlxdey459",
    "panthitsar103",
    "toomshoetwo",
    "tanputthapon",
    "dresskaning",
    "longtangtamtarn",
    "rreview79",
    "dd_star282",
    "ruayruenrom_88888",
    "pb.mini",
    "oneway_story",
    "mainychannel",
    "angsuma.healthybeauty",
    "nnnoom9",
    "meljaidee",
    "win.msk8",
    "29nhdax",
    "wannasa_aui",
    "warista.studio",
    "faii_jirapa9494",
    "shudder_reviwe",
    "yammieruby_yam",
    "dew.pattana16",
    "alsxms",
    "b0yfri3nd4",
    "atumreview",
    "witya_89",
    "wanvisa_dee",
    "smithh1995",
    "longreview22",
    "chanonsnon",
    "vender6566",
    "rambbo728",
    "nani.thunnaree",
    "khunphark",
    "peem6pack",
    "boyza2024",
    "peemai_2622",
    "terbadbro",
    "momentummmmm",
    "madeaw235",
    "panyakongkeaw",
    "janon.kas",
    "firstputanate",
    "bankbankll",
    "userhmtq1fau3r",
    "mutsuemomo",
    "kenwarit",
    "watkins.fit",
    "xt_200xx",
    "mnoi_anuchit",
    "storytuck4956",
    "user312334397796",
    "nonsrj2003",
    "motunaru",
    "reallyk090",
    "danimden1",
    "cheetungshop",
    "puchong1949",
    "lotlaek",
    "lai...wanwar",
    "buffy.gonewide",
    "beersosad6",
    "eartz2023",
    "pjt1137",
    "jeab_secret",
    "bigreview88",
    "fucktoung",
    "phatchru",
    "minava.shops",
    "chtteng",
    "ongartty",
    "tutu.story",
    "pongpanodketkaew",
}

BLOCKED_STEPS = {
    "Form Editing Request",
    "Parcel Preparation",
    "Parcel Dispatched",
    "Tracking number Request",
    "Video Creation",
    "Video Review Link",
    "Complete",
}


def _normalize_social_username(social_username: str) -> str:
    if not isinstance(social_username, str):
        return ""
    return social_username.strip().lower().lstrip("@")


def _is_blocked_user_step(user: User) -> bool:
    social_username = _normalize_social_username(user.user_process.social_username)
    return (
        social_username in BLOCKED_SOCIAL_USERNAMES
        and user.user_process.step in BLOCKED_STEPS
    )


@app.route("/")
def hello_world():
    return f"<br/>GQ BOT API<br/>"


@app.route("/update_message_template", methods=["GET"])
def update_message_template():
    update_func_to_message()
    return "OK"


@app.route("/send_message", methods=["POST"])
def send_message():
    print("Send Message")
    data = request.get_json()
    if len(data) != 0:
        for user_data in data:
            user = User(user_data=user_data)

            try:
                messages = generate_message_from_step(user=user)
            except:
                print(traceback.format_exc())

            if messages is None or messages == "":
                continue

            user_process_df = load_data_from_db(
                table_name=USER_PROCESS_TABLE_NAME, drop_duplicates="send_id"
            ).reset_index(drop=True)

            if (
                user_process_df[user_process_df["send_id"] == user.send_id][
                    "step"
                ].tolist()[0]
                == user.user_process.step
            ):
                messages = [message for message in messages.split("<split>")]
                for message in messages:
                    if message.startswith("\n"):
                        message.replace("\n", "", 1)
                    if message.endswith("\n"):
                        message.replace("\n", "", -1)
                    message = TextSendMessage(text=message)
                    try:
                        line_bot_api.push_message(user.user_process.send_id, message)
                    except:
                        pass

    return "OK"

@app.route("/send_event_video", methods=["POST"])
def send_event_video():
    print("Send Event Video")
    data = request.get_json()
    print(data)
    json_data = {
        "send_id": data["line_user_id"],
        "tiktok_video_link": data["tiktok_video_link"],
        "tiktok_gen_code": data["tiktok_gen_code"],
    }

    user = User(user_data=json_data)
    
    try:
        messages = generate_message_video_link_send(user=user, video_link=data["tiktok_video_link"], gen_code=data["tiktok_gen_code"])
    except:
        print(traceback.format_exc())

    if messages is None or messages == "":
        return "OK"

    user_process_df = load_data_from_db(
        table_name=USER_PROCESS_TABLE_NAME, drop_duplicates="send_id"
    ).reset_index(drop=True)

    if (
        user_process_df[user_process_df["send_id"] == user.send_id][
            "step"
        ].tolist()[0]
        == user.user_process.step
    ):
        messages = [message for message in messages.split("<split>")]
        for message in messages:
            if message.startswith("\n"):
                message.replace("\n", "", 1)
            if message.endswith("\n"):
                message.replace("\n", "", -1)
            message = TextSendMessage(text=message)
            try:
                line_bot_api.push_message(user.user_process.send_id, message)
            except:
                pass

    return {
        "status": "ok",
    }

@app.route("/next_step", methods=["POST"])
def next_step():
    print("Next Step")
    data = request.get_json()
    print(data)
    for user_data in data:
        user = User(user_data=user_data)
        user.user_details.is_employee = True
        user.user_message_text = "น้องจีไปขั้นตอนต่อไปได้เลย"

        step = user.user_process.step

        reply_log = generate_response(user=user)
        reply_log.timestamp = current_datetime()
        reply_log.save_log_to_db()

        reply_message = reply_log.reply_message_text

        messages = []
        sent_messages = []
        message_types = []
        for i, message in enumerate(reply_message.split("<split>")):
            if message == "":
                continue

            if message.startswith("\n"):
                message.replace("\n", "", 1)
            if message.endswith("\n"):
                message.replace("\n", "", -1)

            if "<img>" not in message:
                message = message.strip()
                messages.append(TextSendMessage(text=message))
                sent_messages.append(message)
                message_types.append("text")
            else:
                message = message.replace("<img>", "")
                messages.append(
                    ImageSendMessage(
                        original_content_url=message, preview_image_url=message
                    )
                )
                sent_messages.append("None")
                message_types.append("image")

        line_bot_api.push_message(user.user_process.send_id, messages)

    return "OK"


@app.route("/to_step", methods=["POST"])
def to_step():
    print("To Step")
    data = request.get_json()
    user_data = data["user_data"]

    target_step = data["target_step"]

    video_link = data.get("video_link", "")
    gen_code = data.get("gen_code", "")

    without_messsaage = data.get("without_message", False)

    print(user_data)
    print(target_step)

    user = User(user_data=user_data)

    print(user.user_process.step)

    if target_step in ["Awaiting Submission", "Event Awaiting Submission"] and without_messsaage:
        if target_step.startswith("Event"):
            user.user_process.step = "Event Awaiting Submission"
        else:
            user.user_process.step = "Awaiting Submission"
        user.user_process.order_id = ""
        user.user_order = UserOrder()
        response_messages = ""
    else:
        function_name = TO_STEP_FUNCTION_NAME[target_step]

        # check user_order
        if function_name == "fill_form_yes":
            if user.user_process.step in ["Form Editing Request", "Event Form Editing Request"]:
                sleep(300)

            if user.user_process.step.startswith("Event"):
                user.user_process.step = "Event Awaiting Submission"
            else:
                user.user_process.step = "Awaiting Submission"
            user.user_process.save_to_db(process_type="check_form")

            order = Order()
            match = order.check_form_complete(user)
            for i in range(5):
                if match is False:
                    sleep(60)
                    order = Order()
                    match = order.check_form_complete(user)
                    if match is not False:
                        break

            if match is not False:
                order_data = order.extract_to_order_data(
                    match, user.user_process.user_id, user.user_process.social_username
                )
                user.user_order.get_from_order_data(order_data=order_data)
                user.user_order.save_to_db(process_type="create")
                user.user_process.save_to_db(
                    process_type=f"create_order {user.user_order.order_id}"
                )
                function_name = "fill_form_yes"
            else:
                user.user_process.save_to_db(process_type="fill_form")
                function_name = "fill_form_no"

        if without_messsaage:
            response_messages = ""
        else:
            response_messages = generate_response_message(
                user=user,
                function_name=function_name,
                llm_response_content="",
                random_reminder=False,
            )

        user.user_process.step = target_step
        user.user_process.next_remind_date = get_first_remind_date(step=target_step)

        if target_step in ["Video Review Link", "Event Video Review Link", "Complete"]:
            if video_link != "":
                user.user_video.video_link = video_link
            if gen_code != "":
                user.user_video.gen_code = gen_code
            user.user_video.save_to_db()

    user_process_data = user.user_process.get_default()
    sleep(1)
    user_process_data["timestamp"] = current_datetime()
    save_data_to_db(user_process_data, USER_PROCESS_TABLE_NAME)

    # new campaign
    # if user.user_process.step in ["Video Review Link", "Event Video Review Link", "Complete"]:
    #     new_campaign = CampaignData().check_new_campaign(send_id=user.user_process)

    #     if new_campaign != {}:
    #         user.user_process.current_campaign = new_campaign["id"]
    #         user.user_process.save_to_db(process_type=f"new campaign {new_campaign['id']}")

    if response_messages != "":
        messages = []
        sent_messages = []
        message_types = []
        for i, message in enumerate(response_messages.split("<split>")):
            if message == "":
                continue

            if message.startswith("\n"):
                message.replace("\n", "", 1)
            if message.endswith("\n"):
                message.replace("\n", "", -1)

            if "<img>" not in message:
                message = message.strip()
                messages.append(TextSendMessage(text=message))
                sent_messages.append(message)
                message_types.append("text")
            else:
                message = message.replace("<img>", "")
                messages.append(
                    ImageSendMessage(
                        original_content_url=message, preview_image_url=message
                    )
                )
                sent_messages.append("None")
                message_types.append("image")

        line_bot_api.push_message(user.user_process.send_id, messages)

    return "OK"


@app.route("/start_campaign", methods=["POST"])
def start_campaign():
    data = request.get_json()
    user_data = data["user_data"]
    campaign_id = int(data["campaign_id"])

    user = User(user_data=user_data)
    campaign_obj = CampaignData(id=campaign_id)
    massage = campaign_obj.start_message

    response_messages = fill_f_str_text(massage, user)

    messages = []
    sent_messages = []
    message_types = []
    for i, message in enumerate(response_messages.split("<split>")):
        if message == "":
            continue

        if message.startswith("\n"):
            message.replace("\n", "", 1)
        if message.endswith("\n"):
            message.replace("\n", "", -1)

        if "<img>" not in message:
            message = message.strip()
            messages.append(TextSendMessage(text=message))
            sent_messages.append(message)
            message_types.append("text")
        else:
            message = message.replace("<img>", "")
            messages.append(
                ImageSendMessage(
                    original_content_url=message, preview_image_url=message
                )
            )
            sent_messages.append("None")
            message_types.append("image")

    user.user_process.save_to_db(process_type=f"new campaign {campaign_id}")
    line_bot_api.push_message(user.user_process.send_id, messages)

    return "OK"


@app.route("/callback", methods=["POST"])
def callback():
    # Get X-Line-Signature header value
    signature = request.headers["X-Line-Signature"]

    # Get request body as text
    body = request.get_data(as_text=True)
    app.logger.info("Request body: " + body)

    # Handle webhook body
    try:
        print("Handled Webhook")
        handler.handle(body, signature)
    except InvalidSignatureError:
        print(traceback.format_exc())
        app.logger.info(
            "Invalid signature. Please check your channel access token/channel secret."
        )
        abort(400)

    return "OK"


@handler.add(MessageEvent, message=StickerMessageContent)
def handle_sticker_message(event):
    print("Handling Sticker Message Event")
    if event.source.type == "group":
        send_id = event.source.group_id
    else:
        send_id = event.source.user_id

    chat_log = ChatLog(event=event)
    chat_log.message_text = f"Sticker\npackage_id: {event.message.package_id}\nsticker_id: {event.message.sticker_id}\nkeyword: {event.message.keywords}"
    chat_log.save_log_to_db()

    if send_id not in user_queues:
        user_queues[send_id] = Queue()

    user_queues[send_id].put((event))

    if user_queues[send_id].qsize() == 1:
        process_user_queue(send_id)

    return "OK"


@handler.add(MessageEvent, message=TextMessageContent)
def handle_message(event: MessageEvent):
    # Get the common details from the event.
    print("Handling Message Event")

    if event.source.type == "group":
        send_id = event.source.group_id
    else:
        send_id = event.source.user_id

    chat_log = ChatLog(event=event)
    chat_log.save_log_to_db()

    if send_id not in user_queues:
        user_queues[send_id] = Queue()

    user_queues[send_id].put((event))

    if user_queues[send_id].qsize() == 1:
        process_user_queue(send_id)


def process_user_queue(send_id: str, user_mem: dict = None):
    if user_queues[send_id].qsize() >= 1:
        print("Processing User Queue")
        try:
            event = user_queues[send_id].queue[0]

            user = User(event=event)
            if user.user_process.bot_status == True:
                temp_stop_step = []
                print(user.user_process.step)

                if _is_blocked_user_step(user):
                    user_queues[send_id].get()
                    process_user_queue(send_id, None)
                    return

                reply_log = generate_response(user=user)
                reply_log.timestamp = current_datetime()
                reply_log.save_log_to_db()

                if user.user_process.step in temp_stop_step:
                    user_queues[send_id].get()
                    process_user_queue(send_id, None)
                    return

                print(reply_log.reply_message_text)

                if (
                    reply_log.reply_message_text is not None
                    and reply_log.reply_message_text
                    and isinstance(reply_log.reply_message_text, str)
                ):
                    with ApiClient(configuration) as api_client:
                        echo_message(api_client, event.reply_token, reply_log)
                        
                        if reply_log.function_name == "event_awaiting_check_in":
                            send_event_check_in_flex_message(user.send_id)

                        chat_log = ChatLog(log_data=reply_log.__dict__)
                        chat_log.message_type = "messageSent"
                        chat_log.message_text = reply_log.reply_message_text
                        chat_log.save_log_to_db()
                # Check for more messages and continue processing
        except:
            print("Error while processing user queue")
            user = None
            try:
                user = User(event=event)
            except:
                pass
            error_message = traceback.format_exc()
            reply_log = DebugLog(log_data={"error_message": error_message}, user=user)
            reply_log.save_log_to_db()

        user_queues[send_id].get()
        process_user_queue(send_id, None)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(PORT))
