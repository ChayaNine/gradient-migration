import os
from dotenv import load_dotenv

load_dotenv()

# Running port
PORT=os.environ.get("PORT")

# Bot name
BOT_NAME = "น้องจี"

# google sheets
GOOGLE_APPLICATION_CREDENTIALS = os.environ.get("GOOGLE_APPLICATION_CREDENTIALS")

# Firebase
FIREBASE_SERVICE_ACCOUNT_PATH = os.environ.get("FIREBASE_SERVICE_ACCOUNT_PATH")
FIREBASE_PROJECT_ID = os.environ.get("FIREBASE_PROJECT_ID")


# GPT Functions and reply message templates
TEMPLATE_FILE_PATH = os.environ.get("TEMPLATE_FILE_PATH")
FUNCTION_SHEET_NAME = os.environ.get("FUNCTION_SHEET_NAME")
MESSAGE_TEMPLATE_SHEET_NAME = os.environ.get("MESSAGE_TEMPLATE_SHEET_NAME")


STEPS = [
    "",
    "First contact",
    "Reason for Refusal",
    "Awaiting Submission",
    "Form Verification",
    "Form Confirmation",
    "Form Editing Request",
    "Parcel Preparation",
    "Parcel Dispatched",
    "Tracking number Request",
    "Video Creation",
    "Video Review Link",
    "Complete",
]


UPDATE_STEPS = {
    "": "First contact",
    "First contact": "Awaiting Submission",
    "Form Verification": "Form Confirmation",
    "Awaiting Submission": "Form Confirmation",
    "Form Confirmation": "Parcel Preparation",
    "Form Editing Request": "Parcel Preparation",
    "Parcel Preparation": "Parcel Dispatched",
    "Tracking number Request": "Parcel Dispatched",
    "Parcel Dispatched": "Video Creation",
    "Video Creation": "Complete",
    "Video Review Link": "Complete",

    "Event Welcome": "Event Awaiting Tiktok Link Registration",
    "Event Awaiting Tiktok Link Registration": "Event Awaiting Check-in",
    "Event Awaiting Check-in": "Event Awaiting Submission",
    "Event Form Verification": "Event Form Confirmation",
    "Event Awaiting Submission": "Event Form Confirmation",
    "Event Form Confirmation": "Event Parcel Preparation",
    "Event Form Editing Request": "Event Parcel Preparation",
    "Event Parcel Preparation": "Event Parcel Dispatched",
    "Event Tracking number Request": "Event Parcel Dispatched",
    "Event Parcel Dispatched": "Event Video Creation",
    "Event Video Creation": "Complete",
    "Event Video Review Link": "Complete",
    "Event Awaiting KOL Send Video Link": "Complete",
}


ORDER_STATUS = [
    "Waiting for conformation",
    "Parcel Preparation",
    "Parcel Dispatched",
    "Complete",
]


ORDER_UPDATE_STATUS = {
    "Waiting for conformation": "Parcel Preparation",
    "Parcel Preparation": "Parcel Dispatched",
    "Parcel Dispatched": "Complete",
    "Complete": "Complete",
}


STEP_TO_FUNCTION_NAME = {
    "Awaiting Submission": "fill_form_no",
    "Parcel Dispatched": "check_parcel",
    "Video Creation": "video_link_send_no",

    "Event Awaiting Submission": "fill_form_no",
    "Event Parcel Dispatched": "check_parcel",
    "Event Video Creation": "video_link_send_no",
}


UPDATE_FUNCTIONS = [
    "first_contact",
    "first_contact_response",
    "product_details_first_contact",
    "fill_form_yes",
    "form_correct", 
    "tracking_num",
    "parcel_arrived",
    "update_parcel_status",
    "video_link_confirm",

    "event_welcome_response",
]


STEP_TO_UPDATE_FUNCTION_NAME = {
    "First contact": "first_contact_response",
    "Reason for Refusal": "get_reason_response",
    "Awaiting Submission": "form_fill",
    "Form Confirmation": "form_correct",
    "Form Editing Request": "form_edited",
    "Parcel Preparation": "update_parcel_status",
    "Parcel Dispatched": "parcel_arrived",
    "Video Creation": "video_link_send",
    "Video Review Link": "video_link_send",

    "Event Welcome": "event_welcome_response",
    "Event Awaiting Check-in": "event_awaiting_check_in",
    "Event Awaiting Submission": "form_fill",
    "Event Form Confirmation": "form_correct",
    "Event Form Editing Request": "form_edited",
    "Event Parcel Preparation": "update_parcel_status",
    "Event Parcel Dispatched": "parcel_arrived",
    "Event Video Creation": "video_link_send",
    "Event Video Review Link": "video_link_send",
}


TO_STEP_FUNCTION_NAME = {
    "First contact": "first_contact",
    "Reason for Refusal": "get_reason",
    "Awaiting Submission": "first_contact_response",
    "Form Verification": "check_form",
    "Form Confirmation": "fill_form_yes",
    "Form Editing Request": "form_incorrect",
    "Parcel Preparation": "form_correct",
    "Parcel Dispatched": "parcel_send",
    "Tracking number Request": "request_tracking_num",
    "Video Creation": "parcel_arrived",
    "Video Review Link": "video_link_correct",
    "Complete": "video_link_correct",

    "Event Welcome": "event_welcome_response",
    "Event Awaiting Submission": "first_contact_response",
    "Event Form Verification": "check_form",
    "Event Form Confirmation": "fill_form_yes",
    "Event Form Editing Request": "form_incorrect",
    "Event Parcel Preparation": "form_correct",
    "Event Parcel Dispatched": "parcel_send",
    "Event Tracking number Request": "request_tracking_num",
    "Event Video Creation": "parcel_arrived",
    "Event Video Review Link": "video_link_correct",
}


VIDEO_PATTERN = r"(?i)\W*tiktok video's link\W*:\W*https://(\S+)\W*code\W*:.*#(\S+)=.*"
PAUSE_BOT_PATTERN = rf"{BOT_NAME}ไปพักก่อนนะ.*"
RESUME_BOT_PATTERN = rf"{BOT_NAME}กลับมาแล้วนะคะ.*"