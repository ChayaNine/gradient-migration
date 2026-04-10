import os
from dotenv import load_dotenv

load_dotenv()


class Config:
    VIDEO_LINK_PATTERN = r"(?i)\W*(?:Link\W*:\W*)?https://(\S+)\W*(?:Code\W*:\W*)?#(\S+)=.*"
    ONLY_VIDEO_PATTERN = r"(?i)\W*(?:Link\W*:\W*)?https://(\S+).*"
    GEN_CODE_PATTERN = r".*#(\S+)=.*"
    MESSAGE_PLACEHOLDERS = [
        "name",
        "tiktok_account",
        "order_details",
        "form_response",
        "product_key_message",
        "product_name",
        "product_spec",
        "form_name",
        "form_key_message",
        "form_details",
    ]

    DEFAULT_BRAND_ID = int(os.getenv("DEFAULT_BRAND_ID", 3))

    GOOGLE_APPLICATION_CREDENTIALS = ".service_account/google-service-account.json"
    FIREBASE_SERVICE_ACCOUNT_PATH = ".service_account/firebase-service-account.json"

    TIKTOK_AFFILIATE_MICRO_SERVICE_URL = (
        "https://tiktok-shop-affiliate-api-390589080797.asia-southeast1.run.app/"
    )
    TIKTOK_AFFILIATE_MICRO_SERVICE_KEY = os.getenv("TIKTOK_AFFILIATE_MICRO_SERVICE_KEY")

    GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

    POSTGRESQL_CONNECTION_STRING = os.getenv("POSTGRESQL_CONNECTION_STRING")
    AFFILIATE_POSTGRESQL_CONNECTION_STRING = os.getenv(
        "AFFILIATE_POSTGRESQL_CONNECTION_STRING"
    )

    LINE_CHANNEL_ACCESS_TOKEN = os.getenv("LINE_CHANNEL_ACCESS_TOKEN")
    LINE_CHANNEL_SECRET = os.getenv("LINE_CHANNEL_SECRET")
