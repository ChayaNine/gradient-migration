import os
from typing import Literal
from dotenv import load_dotenv
from linebot import WebhookHandler
from linebot.v3.messaging import (
    Configuration,
    ApiClient,
    MessagingApi,
    TextMessage,
    ImageMessage,
    ReplyMessageRequest,
    PushMessageRequest,
    BroadcastRequest,
)
from app.utils import logger
import requests

# load_dotenv()
# line_channel_access_token = os.getenv('LINE_CHANNEL_ACCESS_TOKEN')
# line_channel_secret = os.getenv('LINE_CHANNEL_SECRET')


class LineServices:
    def __init__(self, channel_access_token: str, channel_secret: str):
        self.configuration = Configuration(access_token=channel_access_token)
        self.handler = WebhookHandler(channel_secret)

    def get_handler(self):
        return self.handler

    def get_user_profile(self, user_id: str):
        """
        Retrieve the user's profile using v3 API.
        """
        try:
            with ApiClient(self.configuration) as api_client:
                line_api = MessagingApi(api_client)
                profile = line_api.get_profile(user_id)
                return profile
        except Exception as e:
            logger.error(f"Error getting user profile [{user_id}]: {e}")
            return None

    def get_line_message(self, messages: list, split_by: str = "<split>"):
        response_messages = []
        sent_messages = []
        message_types = []

        for msg in messages:
            if isinstance(msg, dict):
                message_text = msg.get("text", "").strip()
            elif isinstance(msg, str):
                message_text = msg.strip()
            else:
                continue

            if message_text == "":
                continue

            if message_text.startswith("<img>"):
                message_text = message_text.replace("<img>", "")
                response_messages.append(ImageMessage(original_content_url=message_text, preview_image_url=message_text))
                sent_messages.append("None")
                message_types.append("Image")
            else:
                response_messages.append(TextMessage(text=message_text))
                sent_messages.append(message_text)
                if message_text.startswith("<Sticker>"):
                    message_types.append("Sticker")
                else:
                    message_types.append("Text")

        return {
            "response_messages": response_messages,
            "sent_messages": sent_messages,
            "message_types": message_types
        }


    def push_message(self, user_id: str, text_messages: list):
        try:
            response_line_message = self.get_line_message(text_messages)
            with ApiClient(self.configuration) as api_client:
                line_api = MessagingApi(api_client)
                request = PushMessageRequest(
                    to=user_id,
                    messages=response_line_message.get("response_messages", [])
                )
                line_api.push_message(request)
            return response_line_message
        except Exception as e:
            logger.error(f"Error pushing message to {user_id}: {e}")
            return None

    def push_raw(self, user_id: str, messages_payload: list):
        """Push raw message payloads (dicts) to LINE Messaging API using HTTP request.
        This bypasses SDK model validation and is useful for Flex messages.
        """
        try:
            if not messages_payload or not isinstance(messages_payload, list):
                logger.error("push_raw requires a non-empty list of messages")
                return None

            url = "https://api.line.me/v2/bot/message/push"
            headers = {
                "Authorization": f"Bearer {self.configuration.access_token}",
                "Content-Type": "application/json",
            }
            body = {"to": user_id, "messages": messages_payload}
            resp = requests.post(url, headers=headers, json=body, timeout=10)
            if not resp.ok:
                logger.error(f"LINE push_raw failed for {user_id}: {resp.status_code} {resp.text}")
                return None
            return resp.json() if resp.text else {}
        except Exception as e:
            logger.exception(f"Error pushing raw message to {user_id}: {e}")
            return None

    def reply_message(self, reply_token: str, text_messages: list):
        try:
            response_line_message = self.get_line_message(text_messages)
            with ApiClient(self.configuration) as api_client:
                line_api = MessagingApi(api_client)
                request = ReplyMessageRequest(
                    reply_token=reply_token,
                    messages=response_line_message.get("response_messages", [])
                )
                line_api.reply_message(request)
            return response_line_message
        except Exception as e:
            logger.error(f"Error replying message: {e}")
            return None

    def broadcast_message(self, text_messages: list):
        try:
            response_line_message = self.get_line_message(text_messages)
            with ApiClient(self.configuration) as api_client:
                line_api = MessagingApi(api_client)
                request = BroadcastRequest(
                    messages=response_line_message.get("response_messages", [])
                )
                line_api.broadcast(request)
            return response_line_message
        except Exception as e:
            logger.error(f"Error broadcasting message: {e}")
            return None
