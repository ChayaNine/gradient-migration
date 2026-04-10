import re
import json
from time import sleep
import pandas as pd
import random
import numpy as np

from services.database import get_func_to_message, RANDOM_REMINDER, sheet, PRODUCT_LINK_URL
from utils.utils import check_video_pattern
from utils.user.user import User
from utils.order.order import Order
from utils.line import send_waiting_message, send_event_check_in_flex_message
from configs import BOT_NAME, STEP_TO_FUNCTION_NAME, STEP_TO_UPDATE_FUNCTION_NAME

func_to_message = get_func_to_message()

def update_video_link(user: User, video_link: str, gen_code: str, current_timestamp: bool = True, update_user_process: bool = False):
    user.user_process.video_link = video_link
    user.user_process.gen_code = gen_code

    if update_user_process:
        if f"tiktok.com/@{user.user_process.social_username}/video" not in video_link:
            user.user_process.save_to_db(process_type="review_video")
        else:
            user.user_process.save_to_db(process_type="update")

    user.user_video.video_link = video_link
    user.user_video.gen_code = gen_code
    user.user_video.save_to_db(current_timestamp)

    return user


def process_function(function_name: str, function_args: dict, user: User, waiting_msg:bool = True, is_sleep: bool = True):
    if "user_response" in function_args.keys():
        if not function_args["user_response"]:
            function_name = "get_reason"
    elif function_name == "form_fill":
        if function_args["is_fill_in_form"]:
            user.user_process.save_to_db(process_type="check_form")
            sleep(1)
            if waiting_msg and user.user_process.form_not_found <= 2:
                send_waiting_message(user.send_id)
            order = Order()
            match = order.check_form_complete(user)

            if is_sleep and match is False:
                for i in range(8):
                    if match is False:
                        if is_sleep:
                            sleep(60)
                        order = Order()
                        match = order.check_form_complete(user)
                        if match is not False:
                            break

            if match is not False:
                order_data = order.extract_to_order_data(match, user.user_process.user_id, user.user_process.social_username)
                user.user_order.get_from_order_data(order_data=order_data)
                user.user_order.save_to_db(process_type="create")
                user.user_process.save_to_db(process_type=f"create_order {user.user_order.order_id}")
                function_name = "fill_form_yes"
                user.user_process.form_not_found = 0
            else:
                user.user_process.save_to_db(process_type="fill_form")
                function_name = "fill_form_no"
    elif function_name == "form_edited":
        user.user_process.form_not_found = 0
        user.user_process.save_to_db(process_type="check_form")
        if waiting_msg:
            send_waiting_message(user.send_id)
        if is_sleep:
            sleep(300)
        order = Order()
        match = order.check_form_complete(user)
        order_data = order.extract_to_order_data(match, user.user_process.user_id, user.user_process.social_username)
        user.user_order.get_from_order_data(order_data=order_data)
        user.user_order.save_to_db(process_type="update_details")
        function_name = "fill_form_yes"
    elif function_name == "form_correct":
        user.user_order.save_to_db(process_type="update")
    elif function_name == "form_incorrect":
        user.user_process.save_to_db(process_type="edit_form")
    elif function_name == "check_parcel":
        if function_args.get("is_parcel_arrived", True):
            function_name = "parcel_arrived"
        else:
            function_name = "parcel_arrived_no"
    elif function_name == "video_link_send":
        video_link, gen_code = check_video_pattern(user.user_message_text)

        if video_link:
            if f"tiktok.com" in video_link:
                user = update_video_link(user, video_link, gen_code, update_user_process=True, current_timestamp=True)
                function_name = "video_link_correct"
            else:
                function_name = "video_link_incorrect"
        else:
            function_name = "video_wrong_format"
    elif function_name == "form_fill_check":
        if function_args["is_fill_in_form"]:
            function_name = "form_fill_check"
        else:
            function_name = "form_fill_no"
    elif function_name == "product_details" and user.user_process.step == "First contact":
        function_name = "product_details_first_contact"
    elif function_name == "request_tracking_num":
        user.user_process.save_to_db(process_type="request_tracking_num")
    elif function_name == "user_decline":
        function_name = "get_reason"
    elif function_name == "event_check_in_response":
        send_event_check_in_flex_message(user.send_id)

    return function_name, user


def update_func_to_message():
    global func_to_message
    func_to_message = get_func_to_message()


def get_update_function(user: User):
    cur_step = user.user_process.step
    function_name = STEP_TO_UPDATE_FUNCTION_NAME[cur_step]
    function_args = {}

    if cur_step in ["Awaiting Submission", "Event Awaiting Submission"]:
        function_args["is_fill_in_form"] = True

    return function_name, json.dumps(function_args)


def get_product_link():
    for i in range(3):
        try:
            df_product_link = sheet.read_df(PRODUCT_LINK_URL)
            df_product_link.columns = df_product_link.iloc[0]  # Set the first row as the header
            df_product_link = df_product_link.drop(df_product_link.index[0])  # Remove the first row from the DataFrame
            df_product_link = df_product_link.reset_index(drop=True)  # Reset the index
            df_product_link["Product"].replace('', np.nan, inplace=True)
            df_product_link["Product"] = df_product_link["Product"].ffill()
            break
        except Exception as e:
            sleep(2)

    return df_product_link


def get_product_tt_link(user: User):
    default_link = "https://shorturl.at/QRMWt"
    try:
        df_product_link = get_product_link()
        product_name = eval(user.user_order.product_name)[0]
        product_data = json.loads(user.user_order.order_details)[product_name]

        found_product = df_product_link[df_product_link["Product"] == product_data["สินค้าที่ต้องการรับ"]]

        link_col = "Link ตะกร้า Tiktok"

        if found_product.empty:
            link = default_link
        elif len(found_product) == 1:
            link = found_product[link_col].values[0]
        else:
            if "all" in found_product["type"].values:
                link = " ,\n".join(found_product[link_col])
            else:
                order_details = eval(user.user_order.order_details)[product_name]
                values = order_details.values()

                found_row = None
                for i, row in found_product.iterrows():
                    found_sku = list(set(row.values) & set(values))
                    found_sku = [x for x in found_sku if x]
                    if found_sku:
                        found_row = row
                        break

                if found_sku:
                    link = found_row[link_col]
                else:
                    link = default_link
    except Exception as e:
        print(e)
        link = default_link

    return link


def fill_f_str_text(f_str: str, user: User, function_name: str = ""):
    if "{name}" in f_str:
        f_str = f_str.replace("{name}", user.user_process.name if user.user_process.name != "" and function_name not in ["add_emp", "del_emp"] else user.user_details.name)
    if "{social_username}" in f_str:
        f_str = f_str.replace("{social_username}", user.user_process.social_username if user.user_process.social_username != "" and function_name not in ["add_emp", "del_emp"] else user.user_details.social_username)
    if "{bot_name}" in f_str:
        f_str = f_str.replace("{bot_name}", BOT_NAME)
    if "{order_details}" in f_str:
        f_str = f_str.replace("{order_details}", user.user_order.get_order_details_str())
    if "{social_username}" in f_str:
        f_str = f_str.replace("{social_username}", user.user_process.social_username if user.user_process.social_username != "" and function_name not in ["add_emp", "del_emp"] else user.user_details.social_username)
    if "{product_link}" in f_str:
        f_str = f_str.replace("{product_link}", get_product_tt_link(user))

    return f_str


def generate_response_message(user: User, function_name: str, llm_response_content: str, random_reminder: bool = False):
    print(function_name)
    response_text = None


    step = user.user_process.step
    if random_reminder and step in RANDOM_REMINDER.keys() and function_name != "parcel_send" and function_name != "fill_form_yes":
        response_text = random.choice(RANDOM_REMINDER[step])
    elif function_name == "":
        response_text = ""
    elif function_name == "terminate":
        if user.user_process.send_id != user.user_process.user_id:
            response_text = """ขอบคุณ {name} มากนะคะที่อย่างน้อย ได้มีความสนใจร่วมงานกับ GQ Apparel 💕
{bot_name}อยากจะรบกวนให้ {name} add line {bot_name}เอาไว้  เพื่อให้เราสามารถติดต่อกลับ {name} ในกรณีที่มีข่าวสาร หรือ product ใหม่ๆ ให้ได้ทดลองใช้ค่า
(หากไม่ได้ add line {bot_name} จะไม่สามารถติดต่อสำหรับแคมเปญใหม่ๆได้นะคะ🥺)
และขออนุญาตปิดกลุ่มนี้นะคะ 🙏🏻"""
        else:
            return None
    elif function_name in ["other"]:
        response_text = llm_response_content
    elif function_name == "pause":
        response_text = f"ขอบคุณค่ะ {BOT_NAME}จะพักผ่อนชั่วคราว เรียกใช้{BOT_NAME}ได้เสมอเลยนะคะ"
    elif function_name == "resume":
        response_text = f"สวัสดีค่ะ {BOT_NAME}กลับมาแล้ว"
    elif function_name == "fill_form_no" and user.user_process.form_not_found > 2:
        response_text = ""
    else:
        global func_to_message
        if function_name == "get_reason_response":
            function_name = "decline"
        if function_name in func_to_message.keys():
            response_text = func_to_message[function_name]


    # if user.user_process.new_campaign != {}:
    #     response_text += f"<split>{user.user_process.new_campaign['start_message']}"

    response_text = fill_f_str_text(f_str=response_text, user=user, function_name=function_name) if response_text is not None else None

    return response_text