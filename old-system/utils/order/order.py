import json
import os
import traceback
from time import sleep
import pandas as pd


from utils.utils import current_datetime
from services.database import (
    db,
    sheet,
    save_data_to_db,
    load_data_from_db,
    FORM_RESPONSE_GG_SHEET_NAME,
    FORM_RESPONSE_GG_SHEET_URL,
    ORDER_TABLE_NAME,
    FORM_RESPONSE_TABLE_NAME,
    )
# from services.mongodb_services import MongoDBService

# mongo = MongoDBService()


class Order():
    def __init__(self, order_dir:str = "data/response") -> None:
        self.order_dir = order_dir
        self.responses = self.get_responses()
    
    
    def get_form_responses(self, response_link):
        error_count = 0
        data_records = []
        while True:
            try:
                df = sheet.read_df(response_link, sheet_name="Form Responses 1", check_sheet_name=False)
                df["Timestamp"] = pd.to_datetime(df["Timestamp"], format="%m/%d/%Y %H:%M:%S", errors='coerce')
                df = df.dropna(subset=['Timestamp'])
                df = df.astype(str)
                if len(df) == 0:
                    break
                data_records = df.to_dict(orient="records")
                # with open(f"{output_path}.json", "w", encoding="utf-8") as f:
                #     json.dump(data_records, f, indent=4, ensure_ascii=False)
                break
            except:
                if error_count > 3:
                    break
                else:
                    print(f"Error: {error_count}")
                    print(traceback.format_exc())
                    print()
                    error_count += 1
                    sleep(65)
                continue
        return data_records
        
        
    
    def download_responses(self, product: str = "", output_dir: str = ""):
        if output_dir == "":
            output_dir = self.order_dir
        
        # get main sheet
        df_all_response = sheet.read_df(url=FORM_RESPONSE_GG_SHEET_URL, sheet_name=FORM_RESPONSE_GG_SHEET_NAME)
        df_all_response = df_all_response.rename(columns={df_all_response.columns.values.tolist()[0]: "product_name"})
        df_all_response = df_all_response[['product_name', 'Response', 'Response2']]

        for col in df_all_response.columns:
            df_all_response[col] = df_all_response[col].str.strip()

        responses_link = df_all_response.set_index("product_name")["Response"].T.to_dict()
        responses_link_2 = df_all_response.set_index("product_name")["Response2"].T.to_dict()
        
        responses = {}
        
        # i = 0
        for product_name, response_link in responses_link.items():
            sleep(3)
            if product != "" and product_name != product:
                continue
            print(product_name, response_link)
            
            data_records = self.get_form_responses(response_link)
            responses[product_name] = data_records
            if responses_link_2[product_name] != "":
                data_records = self.get_form_responses(responses_link_2[product_name])
                responses[product_name] += data_records
            
        responses = [{"timestamp": current_datetime(), "product_name": k, "responses": json.dumps(v, ensure_ascii=False)} for k, v in responses.items() if len(v) > 0]
        df_responses = pd.DataFrame(responses)
        save_data_to_db(data=df_responses, table_name=FORM_RESPONSE_TABLE_NAME, if_exists="replace")
        # db.truncate_table(table_name=FORM_RESPONSE_TABLE_NAME)
        # for response in responses:
        #     
        # mongo.save_data(data=responses, database_name="form-response", collection_name="responses", _id="0" * 24)
        return responses
    
    
    def get_responses(self):
        # data = mongo.load_data(database_name="form-response", collection_name="responses", _id="0"*24)[0]
        
        # responses = {}
        # for product_name, data_records in data.items():
        #     if product_name == "_id":
        #         continue
        #     df = pd.DataFrame(data_records)
        #     if len(df) == 0:
        #         continue
        #     df["Timestamp"] = pd.to_datetime(df["Timestamp"], format="%Y-%m-%d %H:%M:%S")
        #     responses[product_name] = df
            
        data = load_data_from_db(table_name=FORM_RESPONSE_TABLE_NAME, drop_duplicates="product_name").to_dict(orient="records")
        responses = {}
        for row in data:
            product_name = row["product_name"]
            data_records = json.loads(row["responses"])
            if product_name == "_id":
                continue
            df = pd.DataFrame(data_records)
            if len(df) == 0:
                continue
            df["Timestamp"] = pd.to_datetime(df["Timestamp"], format="%Y-%m-%d %H:%M:%S")
            responses[product_name] = df
            
        return responses
    
    
    def get_col_contains(self, df, keyword="ชื่อเพจ"):
        for col in df.columns:
            if col.lower().startswith(keyword):
                return col
        return None    
    
    
    def get_new_response(self, df: pd.DataFrame, timestamp: str):
        timestamp = pd.to_datetime(timestamp, format="%Y-%m-%d %H:%M:%S")
        new_response = df[df["Timestamp"] >= timestamp]
        
        return new_response
    
    
    def get_match_social_username(self, df: pd.DataFrame, social_username: str, timestamp: str):
        timestamp = pd.to_datetime(timestamp, format="%Y-%m-%d %H:%M:%S")
        df = df[df["Timestamp"] >= timestamp]
        social_username_col = self.get_col_contains(df, keyword="ชื่อเพจ")
        if social_username_col is None:
            social_username_col = self.get_col_contains(df, keyword="ชื่อ Account")
        
        promote_col = self.get_col_contains(df, keyword="รายละเอียดช่องทางการ promote")
        
        social_username = social_username.replace("@", "").strip()
        
        if social_username_col is not None and promote_col is not None:
            df_found = df[(df[social_username_col].str.lower().str.contains(social_username.lower(), na=False)) | (df[promote_col].str.lower().str.contains(social_username.lower(), na=False))]
        else:
            if social_username_col is not None:
                df_found = df[df[social_username_col].str.lower().str.contains(social_username.lower(), na=False)]
            elif promote_col is not None:
                df_found = df[df[promote_col].str.lower().str.contains(social_username.lower(), na=False)]
            else:
                return None
            
        return df_found if len(df_found) > 0 else None
    
    
    def get_all_match_social_username(self, social_username: str, timestamp: str, responses: dict = None):
        if responses is None:
            responses = self.responses
        match_social_username = {}
        for product_name, df in responses.items():
            match_df = self.get_match_social_username(df, social_username, timestamp)
            if match_df is not None:
                match_social_username[product_name] = match_df
            
        return match_social_username
    
    
    def get_order_data(self):
        df_order_data_all = load_data_from_db(table_name=ORDER_TABLE_NAME, drop_duplicates="order_id")
        
        return df_order_data_all
    
    
    def get_order_data_by_id(self, order_id: str):
        df_order_data = self.get_order_data()
        order_data = df_order_data[df_order_data["order_id"] == order_id].iloc[0].to_dict()
        
        return order_data
        
    
    def check_sent(self, order_details: dict):
        for key, value in order_details.items():
            value = str(value).strip()
            if "lot :" in value.lower() or "lot:" in value.lower():
                return True
            
        return False
    
    
    def get_match_order(self, social_username: str, product_name: str, timestamp: str, responses: dict = None):
        if responses is None:
            responses = self.responses
            
        if product_name not in responses.keys():
            return None
        
        df = responses[product_name]
        df.rename(columns={df.columns.values.tolist()[0]: "Timestamp"}, inplace=True)
        df = self.get_match_social_username(df, social_username, timestamp)
        
        if df is None:
            return None
        
        match_order = df[df["Timestamp"] == timestamp].iloc[0]
        
        return match_order
    
    
    def is_parcel_send(self, order_id: str):
        if order_id == "":
            return "No Order ID Provided"
        order_data_dict = self.get_order_data_by_id(order_id=order_id)
        social_username = order_data_dict["social_username"]
        
        order_details_dict = json.loads(order_data_dict["order_details"])
        
        output = False
        
        for product_name, order_details in order_details_dict.items():
            timestamp = order_details["Timestamp"]
            match_order = self.get_match_order(social_username=social_username, product_name=product_name, timestamp=timestamp)
            if match_order is None:
                output = "No Match Order Found"
                continue
            match_order_details = match_order.to_dict()
            output = False
            if self.check_sent(match_order_details):
                output = True
            break
        return output
    
    
    def extract_to_order_data(self, data_dict: dict, user_id: str, social_user_name: str):
        product_name = list(data_dict.keys())
        data = {k: v.astype(str).iloc[0].to_dict() for k, v in data_dict.items() if k != "Timestamp"}

        timestamp = current_datetime()
        order_timestamp = {k: v["Timestamp"] for k, v in data.items()}
        order_details = data
        user_id = user_id
        social_username = social_user_name
        status = ""

        order_data = {
            "timestamp": timestamp,
            "order_timestamp": json.dumps(order_timestamp, ensure_ascii=False),
            "product_name": json.dumps(product_name, ensure_ascii=False),
            "order_details": json.dumps(order_details, ensure_ascii=False),
            "user_id": user_id,
            "social_username": social_username,
            "status": status
        }
    
        return order_data
    
    
    def check_form_complete(self, user):
        try:
            social_username = user.user_process.social_username
        except:
            social_username = user.user_details.social_username

        timestamp = user.user_process.check_order_time
            
        match_social_username = self.get_all_match_social_username(social_username=social_username, timestamp=timestamp)
        
        if len(match_social_username) == 0:
            return False
        else:            
            return match_social_username
    
    
    
    