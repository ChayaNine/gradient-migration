import os
import re
import json
import pandas as pd
from dotenv import load_dotenv
import traceback
import cachetools
from cachetools import TTLCache

from utils.utils import current_datetime, check_intro_user, check_skip_step, check_pause_bot, check_resume_bot, check_video_pattern, get_tiktok_username
from utils.process_data import process_function, generate_response_message, get_update_function, update_video_link
from utils.user.register_code import RegisterCode
from utils.user.user import User
from utils.order.order import Order
from utils.logs.debug_log import DebugLog
from utils.llm.llm_processor import LLMProcessor
from configs import BOT_NAME, UPDATE_FUNCTIONS, STEP_TO_FUNCTION_NAME, VIDEO_PATTERN, PAUSE_BOT_PATTERN, RESUME_BOT_PATTERN
from utils.user.user_process import get_first_remind_date

load_dotenv()
ADD_EMP_CODE = os.getenv("ADD_EMP_CODE")
EVENT_CODE = os.getenv("EVENT_CODE")
EVENT_CHECK_IN_CODE = os.getenv("EVENT_CHECK_IN_CODE")


def check_edit_employee(user: User):
    user_message = user.user_message_text
    if user_message.startswith(f"/add_emp {ADD_EMP_CODE}"):
        split_message = user_message.split(" ")
        if len(split_message) != 4:
            return "add_failed"
        name = split_message[2]
        social_username = split_message[3]
        user.user_details.name = name
        user.user_details.social_username = social_username
        user.user_details.user_type = "employee"
        user.user_details.save_to_db()
        return "add_emp", user
    elif user_message.startswith(f"/del_emp {ADD_EMP_CODE}"):
        user.user_details.user_type = "user"
        user.user_details.save_to_db()
        return "del_emp", user
    else:
        return "", user


def check_register_kol(user_message: str):
    delimiters = [" ", "\n", ":"]

    for delimiter in delimiters:
        user_message = " ".join(user_message.split(delimiter))

    split_message = user_message.split()

    register_obj = RegisterCode(kol_name="", code="")
    data = register_obj.data
    not_registered = data[data["registered"] == False]
    not_registered = data
    kol_username = not_registered["social_username"].tolist()

    found_kol_username = [False if s_msg not in kol_username else s_msg for s_msg in split_message]

    if any(found_kol_username):
        kol_username = [username for username in found_kol_username if username][0]

        codes = not_registered[not_registered["social_username"] == kol_username]["code"].tolist()

        found_code = False
        for code in codes:
            found_code =  [False if s_msg != code else code for s_msg in split_message]
            if any(found_code):
                break

        if any(found_code):
            kol_code = [code for code in found_code if code][0]
            code_row = not_registered[(not_registered["code"] == kol_code) & (not_registered["social_username"] == kol_username)]
            function_name = code_row["function_name"].values[0] if "function_name" in code_row.columns else None
            return RegisterCode(kol_name=kol_username, code=kol_code).is_correct_code(), kol_username, function_name
        else:
            return False, kol_username, None
    else:
        return False, kol_username, None


def is_sticker(user_message: str):
    return user_message.startswith("Sticker\npackage_id: ")


def generate_response(user: User):

    user_message = user.user_message_text

    # defualt values
    function_name = ""
    function_args_str = "{}"
    llm_response_content = ""
    prompt_messages = ""
    response_text = ""
    error_message = ""

    try:
        function_name, user = check_edit_employee(user)

        print("GENERATE RESPONSE")
        print(user.user_details.user_id, user.user_process.step, user.user_details.social_username, user.user_details.display_name, user.user_details.name, user.user_details.user_type)

        if function_name == "":
            step = user.user_process.step

            print("[in generate_response]User Process Step:", user.user_process.step)

            video_link, gen_code = check_video_pattern(user.user_message_text)
            if video_link and (step in ["Video Creation", "Event Video Creation", "Video Review Link", "Event Video Review Link", "Complete", "Event Awaiting KOL Send Video Link"] or user.user_process.current_campaign != 0):
                print("CHECK VIDEO PATTERN")
                function_name = "video_link_correct"
                update_user_process = True if step in ["Video Creation", "Event Video Creation", "Event Awaiting KOL Send Video Link"] else False
                user = update_video_link(user, video_link, gen_code, update_user_process=update_user_process, current_timestamp=True)
            if user.user_details.is_employee:
                intro = check_intro_user(user_message)
                if intro:
                    process_type = "create_group " + " ".join(intro)
                    user.user_process.save_to_db(process_type=process_type)
                    user.user_details.save_to_db(process_type=process_type)
                    function_name = "first_contact_response"
                elif user_message.startswith("/start"):
                    user.user_process.save_to_db(process_type="create")
                    function_name = "first_contact"
                elif check_skip_step(user_message):
                    function_name, function_args_str = get_update_function(user)
                elif check_pause_bot(user_message):
                    user.user_process.save_to_db(process_type="pause")
                    function_name = "pause"
                elif check_resume_bot(user_message):
                    user.user_process.save_to_db(process_type="resume")
                    function_name = "resume"

            print("[in generate_response]User Process Step:", user.user_process.step)

            if not function_name:
                correct_code, kol_username, function_name = check_register_kol(user_message)
                if correct_code:
                    social_username = kol_username
                    name = "คุณ " + user.user_details.display_name

                    user = User(user_data={
                        "send_id": user.user_process.send_id,
                        "name": name,
                        "social_username": social_username,
                        })

                    user.user_details.save_to_db(process_type="create")
                    user.user_process.save_to_db(process_type="create")
                    function_name = "first_contact_response" if not function_name else function_name
                
                elif user_message.startswith(EVENT_CODE):
                    user.user_process.save_to_db(process_type="create_from_event")
                    function_name = "event_welcome_response" if not function_name else function_name

            print("[in generate_response]User Process Step:", user.user_process.step)

            if current_datetime() > "2024-08-09" and current_datetime() < "2024-08-13" and function_name != "first_contact_response":
                log_data = {
                    "reply_message_text": response_text,
                    "function_name": function_name,
                    "function_args_str": function_args_str,
                    "prompt": prompt_messages,
                    "error_message": error_message
                }

                debug_log = DebugLog(user=user, log_data=log_data)

                return debug_log
            
            # Event
            if not function_name and user.user_process.step == "Event Awaiting Tiktok Link Registration":
                tiktok_username = get_tiktok_username(user.user_message_text)
                if tiktok_username:
                    user.user_process.social_username = tiktok_username
                    user.user_process.save_to_db(process_type="update")
                    user.user_details.social_username = tiktok_username
                    user.user_details.name = "คุณ " + user.user_details.display_name
                    user.user_details.save_to_db(process_type="update_existing_user")
                    function_name = "event_awaiting_check_in"
                else:
                    function_name = "event_tiktok_link_registration_not_match"
            elif not function_name and user.user_process.step == "Event Awaiting Check-in":
                if user_message.startswith("Completed"):
                    function_name = "event_awaiting_kol_send_video_link"
                elif user_message.startswith("Requested"):
                    function_name = "user_response"
                    user.user_process.name = "คุณ " + user.user_details.display_name
                    user.user_process.save_to_db(process_type="update")

            
            if not function_name and user.user_process.step != "" and user.user_process.step != "PAUSE":
                if is_sticker(user_message):
                    if user.user_process.step in ["Form Confirmation", "Event Form Confirmation"]:
                        function_name = "form_correct"
                else:
                    print("LLM PROCESS")
                    llm_obj = LLMProcessor(user=user)
                    llm_obj.calling_function()
                    function_name = llm_obj.function_name
                    function_args_str = llm_obj.function_args_str
                    llm_response_content = llm_obj.llm_response_content
                    prompt_messages = llm_obj.prompt_messages

                    # check if user is in the middle of a process
                    if step in ["Form Confirmation", "Event Form Confirmation"] and user.event != None:
                        if function_name in ["form_correct", "form_incorrect"]:
                            message_history = user.get_message_history()
                            message_history = message_history[message_history["message_text"] == user.user_message_text]
                            if len(message_history) > 0:
                                message_history.reset_index(drop=True, inplace=True)
                                current_message_time = message_history.loc[0, "timestamp"]
                                previous_user_proccess = user.user_process.get_previous_history(limit=1)
                                previous_user_time = previous_user_proccess.loc[0, "timestamp"]

                                if current_message_time < previous_user_time:
                                    function_name = ""

        print("function_name", function_name)
        print("function_args_str", function_args_str)

        try:
            function_args = json.loads(function_args_str)
        except:
            function_args = {}

        if function_name in ["request_tracking_num", "more_than_one_product", "product_details", "more_than_one_product", "get_reason_response", "product_details", "user_decline", "ratecard"]:
            function_name = ""

        function_name, user = process_function(function_name=function_name, function_args=function_args, user=user)
        if function_name == "get_reason":
            function_name = ""

        print("function_name", function_name)

        if function_name == "fill_form_no":
            function_name = "fill_form_not_found"
        if function_name == "parcel_arrived":
            user.user_process.save_to_db(process_type="Video Creation")
        elif function_name in UPDATE_FUNCTIONS:
            user.user_process.save_to_db(process_type="update")
        if function_name in ["decline", "ratecard", "get_reason_response"]:
            user.user_process.save_to_db(process_type="decline")
        if function_name in ["get_reason"]:
            user.user_process.save_to_db(process_type="get_reason")
        if function_name == "other":
            user.user_process.save_to_db(process_type="other")
        if function_name == "event_awaiting_kol_send_video_link":
            user.user_process.next_remind_date = get_first_remind_date(step=user.user_process.step)
            user.user_process.save_to_db(process_type="update_event_check_in_completed")
        if user.user_details.is_employee == True and user.user_process.need_help == True:
            user.user_process.save_to_db(process_type="admin_answer")

        # if user.user_process.new_campaign != {}:
        #     user.user_process.save_to_db(process_type=f"new campaign {user.user_process.new_campaign['id']}")

        response_text = generate_response_message(user=user, function_name=function_name, llm_response_content=llm_response_content)
    except:
        if user.user_process.step in ["Form Verification", "Event Form Verification"]:
            user.user_process.save_to_db(process_type="fill_form")
        error_message = traceback.format_exc()

    if function_name == "other":
        response_text = ""

    log_data = {
        "reply_message_text": response_text,
        "function_name": function_name,
        "function_args_str": function_args_str,
        "prompt": prompt_messages,
        "error_message": error_message
    }

    print(log_data)

    debug_log = DebugLog(user=user, log_data=log_data)

    return debug_log


def generate_message_from_step(user: User):
    step = user.user_process.step
    print("step", step)
    print("user.user_process.step", user.user_process.step)

    if step in ["Parcel Preparation", "Event Parcel Preparation"]:
        order = Order()
        if not user.user_process.order_id:
            is_parcel_send = False
        else:
            is_parcel_send = order.is_parcel_send(order_id=user.user_process.order_id)

        if is_parcel_send not in [True, False]:
            raise Exception(f"{is_parcel_send}")

        if is_parcel_send:
            function_name = "parcel_send"
            user.user_process.save_to_db(process_type="update")
            user.user_order.save_to_db(process_type="update")
        else:
            return None
    elif step in ["Awaiting Submission", "Event Awaiting Submission"]:
        function_name, user = process_function(function_name="form_fill", function_args={"is_fill_in_form": True}, user=user, waiting_msg=False, is_sleep=False)
        if function_name == "fill_form_yes":
            user.user_process.save_to_db(process_type="update")
        elif int(user.user_process.remind_count) > 14:
            user.user_process.save_to_db(process_type="terminate")
            function_name = "terminate"
        else:
            user.user_process.save_to_db(process_type="update_remind_time 1")
    else:
        if step in STEP_TO_FUNCTION_NAME:
            function_name = STEP_TO_FUNCTION_NAME[step]
            user.user_process.save_to_db(process_type="update_remind_time 3")
        else:
            function_name = ""

    response_text = generate_response_message(user=user, function_name=function_name, llm_response_content="", random_reminder=True)

    return response_text


def generate_message_video_link_send(user: User, video_link: str, gen_code: str):
    step = user.user_process.step

    if step in ["Event Awaiting KOL Send Video Link", "Event Video Creation", "Event Video Review Link", "Complete"]:
        print("CHECK VIDEO PATTERN")
        function_name = "video_link_correct"
        update_user_process = True if step in ["Video Creation", "Event Video Creation", "Event Awaiting KOL Send Video Link"] else False
        user = update_video_link(user, video_link, gen_code, update_user_process=update_user_process, current_timestamp=True)
        user.user_process.video_link = video_link
        user.user_process.gen_code = gen_code
        user.user_process.save_to_db(process_type="update")
    else:
        return None

    response_text = generate_response_message(user=user, function_name=function_name, llm_response_content="", random_reminder=True)

    return response_text




