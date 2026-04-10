import re
import pandas as pd
import json
import requests
from datetime import datetime
from typing import List, Dict, Any, Optional, Tuple
from pydantic import BaseModel

from app.models import KolDM, VideoFormResponse, FormResponse
from app.config import Config
from app.services.tiktok_affiliate import TikTokAffiliateAPI
from app.services.kol_dm import KolDMService
from app.utils.external_services.google_ai_services import GoogleGenAIService
from app.utils.file_utils import load_md
from app.utils import logger


class CriteriaLogic:
    def __init__(
        self,
    ):
        pass

    def is_activate_code(
        self,
        message: str,
        non_activate_codes: List[KolDM],
    ) -> Dict[str, Any]:
        is_passed = False
        brand_id = None
        brand_campaign_id = None
        tiktok_account = None
        kol_type = None
        used_activate_code = None

        # Check if the message is a start process message return with brand_campaign_id

        if message:
            messages_list = [msg.strip() for msg in message.split() if msg.strip()]

            for i, code in enumerate(messages_list):
                for non_activate_code in non_activate_codes:
                    code_words = non_activate_code.code.split()
                    code_len = len(code_words)

                    if code_len <= 1:
                        check_code = code
                    else:
                        check_code = " ".join(messages_list[i : i + code_len])

                    if check_code == non_activate_code.code:
                        is_passed = True
                        brand_id = non_activate_code.brand_id
                        brand_campaign_id = non_activate_code.brand_campaign_id
                        tiktok_account = non_activate_code.tiktok_account
                        kol_type = non_activate_code.type or "kol"
                        used_activate_code = non_activate_code.model_copy()
                        used_activate_code.is_code_applied = True
                        break

                if is_passed:
                    break

        return {
            "is_passed": is_passed,
            "brand_id": brand_id,
            "brand_campaign_id": brand_campaign_id,
            "tiktok_account": tiktok_account,
            "kol_type": kol_type,
            "response_message_type": "pass" if is_passed else None,
            "used_activate_code": used_activate_code,
        }

    def pass_step_prompt(
        self, message: str, condition_prompt: str, current_conversation: str = None
    ):
        """
        check by prompt
        """
        is_passed = False

        prompt_template = load_md("app/utils/llm/prompt_template/check_step.md")

        input_dict = {
            "user_message": message,
            "current_conversation": current_conversation,
            "condition": condition_prompt,
        }

        input_dict = json.dumps(input_dict, indent=2, ensure_ascii=False)
        prompt = prompt_template.replace("{input}", input_dict)
        response = GoogleGenAIService().generate_content(prompt, response_format="json")

        result = response.get("result", "not-related")
        if result != "not-related":
            is_passed = True

        return {"is_passed": is_passed, "result": result}

    def form_response(
        self,
        tiktok_account: str,
        form_responses: List[FormResponse],
        check_after_timestamp: datetime,
    ):
        """
        check by form response
        """
        is_passed = False
        form_response_id = None
        order_details = {}

        # Normalize check_after_timestamp and log for debugging
        try:
            logger.info("CriteriaLogic.form_response: check_after_timestamp=%s", str(check_after_timestamp))
            check_after_ts = pd.to_datetime(check_after_timestamp)
        except Exception:
            check_after_ts = check_after_timestamp

        for form_response in form_responses:
            form_response = form_response.model_copy()
            if not form_response.response:
                continue
            df = pd.DataFrame(form_response.response)
            try:
                logger.info("CriteriaLogic.form_response: dataframe columns=%s", df.columns.tolist())
            except Exception:
                logger.exception("CriteriaLogic.form_response: failed to log dataframe columns")
            
            if "Timestamp" not in df.columns:
                df = df.rename(columns={df.columns[0]: "Timestamp"})

            # Parse Timestamp column explicitly with dayfirst to handle dd/mm/YYYY formats
            df["Timestamp"] = pd.to_datetime(df["Timestamp"], errors="coerce", dayfirst=True)
            try:
                logger.info(
                    "CriteriaLogic.form_response: df Timestamp range min=%s max=%s",
                    df["Timestamp"].min(),
                    df["Timestamp"].max(),
                )
            except Exception:
                pass

            # filter rows after the provided timestamp
            # df = df[df["Timestamp"] >= check_after_ts]

            # broaden matching: check for account string and '@account' inside any column (case-insensitive)
            # ensure we don't convert None -> 'None'
            search_account = (tiktok_account or "").strip().lower()
            account_with_at = f"@{search_account}" if search_account else ""
            logger.info("CriteriaLogic.form_response: searching for account='%s' or '%s' in %d rows", search_account, account_with_at, len(df))

            # helper to extract potential tiktok usernames from common URL patterns and plain @names
            def extract_usernames_from_text(text: str) -> list:
                if not text:
                    return []
                text = str(text)
                text_lower = text.lower()
                results = []
                # direct @username occurrences
                for m in re.findall(r"@([a-z0-9_.-]+)", text_lower):
                    results.append(m)
                # tiktok URL patterns like tiktok.com/@username or https://www.tiktok.com/@username
                for m in re.findall(r"tiktok\.com/(?:@)([a-z0-9_.-]+)", text_lower):
                    results.append(m)
                # username-like words separated by spaces (fallback)
                for m in re.findall(r"\b([a-z0-9_.-]{3,30})\b", text_lower):
                    results.append(m)
                # dedupe preserving order
                seen = set()
                ordered = []
                for u in results:
                    if u not in seen:
                        seen.add(u)
                        ordered.append(u)
                return ordered

            def row_contains_account(row):
                try:
                    if not search_account:
                        return False
                    # convert all values to string and lowercase once
                    s = row.astype(str).str.lower()

                    # fast path: any cell contains the raw account or @account substring
                    if s.str.contains(search_account, na=False).any():
                        return True
                    if account_with_at and s.str.contains(account_with_at, na=False).any():
                        return True

                    # slower path: try regex extraction from each cell and match extracted usernames
                    for val in s.values:
                        for username in extract_usernames_from_text(val):
                            if username == search_account:
                                return True
                    return False
                except Exception:
                    return False

            # apply filter and add debug info: if result empty, log a short sample of inspected cells to understand why
            df_filtered = df[df.apply(row_contains_account, axis=1)]
            if df_filtered.empty:
                try:
                    # show first 5 rows and their concatenated text for debugging
                    sample_preview = []
                    for _, r in df.head(5).iterrows():
                        concatenated = " ".join([str(x) for x in r.values if pd.notna(x)])
                        sample_preview.append(concatenated[:400])
                    logger.info("CriteriaLogic.form_response: filtered out all rows for account=%s; sample rows: %s", search_account, sample_preview)
                except Exception:
                    logger.exception("CriteriaLogic.form_response: failed to create sample preview for debugging")
            else:
                logger.info("CriteriaLogic.form_response: matched %d rows for account=%s", len(df_filtered), search_account)

            df = df_filtered
            if df.empty:
                continue

            df.sort_values(by="Timestamp", ascending=False, inplace=True)

            # select the first row
            is_passed = True
            raw_order_details = df.iloc[0].to_dict()

            # sanitize order_details to JSON-serializable types (convert pandas.Timestamp, numpy types, etc.)
            def sanitize_value(v):
                try:
                    # pandas.Timestamp
                    if hasattr(v, "isoformat") and hasattr(v, "tzinfo"):
                        return v.isoformat()
                    # numpy scalar
                    if hasattr(v, "item"):
                        try:
                            return v.item()
                        except Exception:
                            pass
                    # default: ensure basic python types
                    if isinstance(v, (str, int, float, bool)) or v is None:
                        return v
                    # convert lists/dicts recursively
                    if isinstance(v, (list, tuple)):
                        return [sanitize_value(x) for x in v]
                    if isinstance(v, dict):
                        return {k: sanitize_value(val) for k, val in v.items()}
                    # fallback: cast to string
                    return str(v)
                except Exception:
                    return str(v)

            order_details = {k: sanitize_value(v) for k, v in raw_order_details.items()}
            form_response_id = form_response.id
            break

        return {
            "is_passed": is_passed,
            "form_response_id": form_response_id,
            "order_details": order_details,
        }

    def video_link_form(
        self,
        kol_account: str,
        check_after_timestamp: datetime,
        video_form_response: VideoFormResponse,
    ):
        """
        check by video link form
        """
        is_passed = False
        video_link = None
        gen_code = None

        # Video link form logic
        df_video_form_response = pd.DataFrame(video_form_response.response)

        if "Timestamp" not in df_video_form_response.columns:
            df_video_form_response.columns = ["Timestamp"] + list(
                df_video_form_response.columns[1:]
            )

        df_video_form_response["Timestamp"] = pd.to_datetime(
            df_video_form_response["Timestamp"], errors="coerce"
        )

        df_video_form_response = df_video_form_response[
            df_video_form_response["Timestamp"] >= check_after_timestamp
        ]

        # check if any row has the kol_account in any of the columns
        if not df_video_form_response.empty:
            for index, row in df_video_form_response.iterrows():
                if kol_account in row.values:
                    is_passed = True
                    video_link = row.get("Video URL")
                    gen_code = row.get("Gen code")

                    if video_link:
                        video_link = f"https://{video_link}"
                    if gen_code and not gen_code.startswith("#"):
                        gen_code = gen_code

                    break

        return {
            "is_passed": is_passed,
            "video_data": {
                "video_link": video_link,
                "gen_code": gen_code,
            },
        }

    def video_link_text(
        self,
        message: str,
        video_pattern: str = Config.VIDEO_LINK_PATTERN,
    ):
        """
        check by video link
        """
        is_passed = False
        video_link = None
        gen_code = None

        if message:
            regex = re.compile(video_pattern)
            match_obj = regex.search(message)

            if match_obj:
                is_passed = True
                video_link, gen_code = match_obj.groups()
                video_link = f"https://{video_link}"
                gen_code = f"#{gen_code}="

        return {
            "is_passed": is_passed,
            "data": {
                "video_link": video_link,
                "gen_code": gen_code,
            },
        }

    def only_video_text(
        self,
        message: str,
        video_pattern: str = Config.ONLY_VIDEO_PATTERN,
    ):
        is_passed = False
        video_link = None
        gen_code = None

        if message:
            regex = re.compile(video_pattern)
            match_obj = regex.search(message)

            if match_obj:
                is_passed = True
                video_link = match_obj.group(1)
                video_link = f"https://{video_link}"

        return {
            "is_passed": is_passed,
            "data": {
                "video_link": video_link,
                "gen_code": gen_code,
            },
        }

    def is_aff_status_pass(
        self, status_list: list[str], check_status: str, current_status: str
    ) -> bool:
        try:
            return status_list.index(check_status) <= status_list.index(current_status)
        except ValueError:
            # If either status is not in the list, handle it as needed (e.g., return False or raise)
            return False

    def tiktok_affiliate_sample(
        self,
        tiktok_shop_id,
        tiktok_creator_id,
        check_status: str,
        after_timestamp: datetime,
        page: int = 1,
        page_size: int = 10,
    ):
        is_passed = False
        next_step = None
        to_status = None
        product_details = {}

        responses = TikTokAffiliateAPI().get_creator_request_status(
            shop_id=tiktok_shop_id,
            creator_id=tiktok_creator_id,
        )

        if responses:
            for response in responses:
                if after_timestamp:
                    response_timestamp = datetime.fromisoformat(response["created_at"])
                    if response_timestamp < after_timestamp:
                        continue

                status = response["status"]
                product_details = response["product_details"]

                if status == check_status:
                    is_passed = True
                    next_step = True
                    break

                if self.is_aff_status_pass(
                    status_list=[
                        "to_review",
                        "ready_to_ship",
                        "shipped",
                        "in_progress",
                        "completed",
                    ],
                    check_status=check_status,
                    current_status=status,
                ):
                    is_passed = True
                    next_step = False
                    to_status = status
                    break

        return {
            "is_passed": is_passed,
            "order_details": product_details,
            "next_step": next_step,
            "to_aff_status": to_status,
        }

    def gen_code_text(
        self,
        message: str,
        gen_code_pattern: str = Config.GEN_CODE_PATTERN,
    ):
        is_passed = False

        regex = re.compile(gen_code_pattern)
        match_obj = regex.search(message)

        if match_obj:
            is_passed = True
            gen_code = match_obj.group(1)
            gen_code = f"#{gen_code}="
        else:
            gen_code = None

        return {
            "is_passed": is_passed,
            "gen_code": gen_code,
        }
