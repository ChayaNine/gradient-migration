import os
from dotenv import load_dotenv
from linebot import LineBotApi
from linebot.models import MessageEvent, TextSendMessage, ImageSendMessage, FlexSendMessage
from linebot.v3.messaging import (
    MessagingApi,
    ReplyMessageRequest,
    TextMessage,
    ImageMessage,
)

from utils.utils import current_datetime
from configs import BOT_NAME


load_dotenv()
line_channel_access_token = os.getenv("LINE_CHANNEL_ACCESS_TOKEN")
line_bot_api = LineBotApi(line_channel_access_token)


def get_line_message(message: str, send_type: str = "reply"):

    if send_type == "reply":
        text_message = TextMessage
        image_message = ImageMessage
    elif send_type == "push":
        text_message = TextSendMessage
        image_message = ImageSendMessage
    else:
        raise Exception("send_type must be either 'reply' or 'push'")

    messages = []
    sent_messages = []
    message_types = []
    for i, message in enumerate(message.split("<split>")):
        if message == "":
            continue

        if message.startswith("\n"):
            message.replace("\n", "", 1)
        if message.endswith("\n"):
            message.replace("\n", "", -1)

        if "<img>" not in message:
            message = message.strip()
            messages.append(text_message(text=message))
            sent_messages.append(message)
            message_types.append("text")
        else:
            message = message.replace("<img>", "")
            messages.append(
                image_message(original_content_url=message, preview_image_url=message)
            )
            sent_messages.append("None")
            message_types.append("image")

    return messages, sent_messages, message_types


def echo_message(api_client, reply_token, reply_log):
    reply_message = reply_log.reply_message_text

    messages, sent_messages, message_types = get_line_message(
        reply_message, send_type="reply"
    )

    line_bot_api = MessagingApi(api_client)

    try:
        response = line_bot_api.reply_message_with_http_info(
            ReplyMessageRequest(reply_token=reply_token, messages=messages)
        )
    except:
        messages, sent_messages, message_types = get_line_message(
            reply_message, send_type="push"
        )
        line_bot_api.push_message(reply_log.send_id, messages)

    print(response)


def send_waiting_message(send_id):
    waiting_message = f"เดี๋ยว{BOT_NAME}ตรวจสอบให้สักครู่นะคะ"
    message = TextSendMessage(text=waiting_message)

    try:
        line_bot_api.push_message(send_id, messages=message)
    except:
        pass

def send_event_check_in_flex_message(send_id):
    flex_message = {
        "type": "bubble",
        "footer": {
            "type": "box",
            "layout": "vertical",
            "spacing": "sm",
            "contents": [
            {
                "type": "button",
                "style": "primary",
                "height": "sm",
                "action": {
                "type": "message",
                "label": "Complete",
                "text": "Completed"
                }
            },
            {
                "type": "button",
                "style": "secondary",
                "height": "sm",
                "action": {
                "type": "message",
                "label": "Request",
                "text": "Requested"
                }
            },
            {
                "type": "box",
                "layout": "vertical",
                "contents": [],
                "margin": "sm"
            }
            ],
            "flex": 0
        }
    }
    message = FlexSendMessage(alt_text="Check-in", contents=flex_message)
    try:
        line_bot_api.push_message(send_id, messages=message)
    except:
        pass

def send_new_campaign(send_id, start_message):
    message = TextSendMessage(text=start_message)

    try:
        line_bot_api.push_message(send_id, messages=message)
    except:
        pass


def get_user_display_name(event: MessageEvent):
    """
    Retrieve the display name of the user who sent the message in a LINE bot.

    :param event: The MessageEvent object received in your LINE bot webhook.
    :return: The display name of the user.
    """

    try:
        # Get user ID from the event
        user_id = event.source.user_id
        # Get the user's profile
        # profile = ""
        profile = line_bot_api.get_profile(user_id)
        # Return the user's display name
        return profile.display_name
    except:
        return ""
