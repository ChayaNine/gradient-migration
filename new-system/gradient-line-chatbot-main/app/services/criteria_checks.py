from typing import Any, Dict
from sqlmodel import Session, select
import asyncio
from app.utils import logger

from enum import Enum
from app.utils.criteria_logic import CriteriaLogic
from app.utils.file_utils import load_md
from app.utils.external_services.google_ai_services import GoogleGenAIService
from app.models import KolProcess, ChatStep, FormResponse
from .kol_dm import KolDMService


class ResponseType(str, Enum):
    """Possible response types returned after checking criteria."""

    PASS = "pass"
    NOT_PASS = "not-pass"
    DENIED = "denied"
    NOT_RELATED = "not-related"
    REMIND = "remind"


def _get_is_passed_result(result: Dict[str, Any]) -> bool:
    return result.get("is_passed", False)


class CriteriaCheckHandler:
    def __init__(self, session: Session) -> None:
        self.session = session
        self.criteria_logic = CriteriaLogic()

    async def handle(
        self,
        check_name: str,
        kol_process: KolProcess,
        message: str,
        chat_step: ChatStep,
        delay: bool = True,
    ) -> Dict[str, Any]:
        logger.info("CriteriaCheckHandler.handle.entry: check_name=%s", check_name)
        if not check_name:
            logger.info("CriteriaCheckHandler.handle.exit: returning empty for empty check_name")
            return {}

        if check_name == "activate_code":
            result = self._activate_code(kol_process, message, chat_step)
            logger.info("CriteriaCheckHandler.handle.exit: result for %s = %s", check_name, result)
            return result
        if check_name == "form_response":
            max_retry = 25 if delay else 1
            delay_seconds = 5

            for i in range(max_retry):
                try:
                    logger.info(f"Retrying form_response check, attempt {i + 1}")
                    result = await asyncio.to_thread(
                        self._form_response,
                        brand_id=kol_process.kol_campaign.brand_campaign.brand_id,
                        tiktok_account=kol_process.kol_campaign.kol_line.kol.tiktok_account,
                        start_timestamp=kol_process.start_timestamp,
                    )
                    if result.get("is_to_next_step"):
                        break
                except Exception as e:
                    logger.info(f"error occurred during form_response check: {e}")
                    if i < max_retry - 1:
                        pass

                await asyncio.sleep(delay_seconds)
            logger.info("CriteriaCheckHandler.handle.exit: result for %s = %s", check_name, result)
            return result
        if check_name == "video_link_text":
            result = self._video_link_text(message)
            logger.info("CriteriaCheckHandler.handle.exit: result for %s = %s", check_name, result)
            return result
        if check_name == "check_video":
            result = self._only_video_text(message)
            logger.info("CriteriaCheckHandler.handle.exit: result for %s = %s", check_name, result)
            return result
        if check_name == "gen_code_text":
            result = self._gen_code_text(message)
            logger.info("CriteriaCheckHandler.handle.exit: result for %s = %s", check_name, result)
            return result
        if check_name == "video_link_form":
            result = self._video_link_form(kol_process)
            logger.info("CriteriaCheckHandler.handle.exit: result for %s = %s", check_name, result)
            return result
        if check_name.startswith("tiktok_aff"):
            result = self._tiktok_affiliate(check_name, kol_process)
            logger.info("CriteriaCheckHandler.handle.exit: result for %s = %s", check_name, result)
            return result
        if check_name == "nickname_tel_text":
            llm_api_key = (
                kol_process.kol_campaign.brand_campaign.brand.brand_info.llm_api_key
            )
            result = self._nickname_tel_text(llm_api_key, message)
            logger.info("CriteriaCheckHandler.handle.exit: result for %s = %s", check_name, result)
            return result
        if check_name.startswith("form_response-check_col:"):
            result = self._form_response_check(check_name, kol_process)
            logger.info("CriteriaCheckHandler.handle.exit: result for %s = %s", check_name, result)
            return result
        if check_name == "form_response_skip_to_step":
            result = self._form_response_skip_to_step(kol_process)
            logger.info("CriteriaCheckHandler.handle.exit: result for %s = %s", check_name, result)
            return result
        logger.info("CriteriaCheckHandler.handle.exit: default empty result for %s", check_name)
        return {}

    def _form_response_skip_to_step(self, kol_process: KolProcess) -> Dict[str, Any]:
        output = {
            "is_to_next_step": True,
            "response_message_type": ResponseType.PASS,
            "data": None,
            "update_kol_data": None,
        }

        kol_order = kol_process.kol_campaign.kol_order
        if not kol_order or not kol_order.form_response:
            return output
        form_response = kol_order.form_response

        check_to_step = form_response.check_to_step
        if check_to_step:
            pass_criteria = True
            for col, value in check_to_step.items():
                kol_response = kol_order.order_details
                if col not in kol_response or kol_response[col] != value:
                    pass_criteria = False
                    break
            if pass_criteria:
                output["data"] = {"to_chat_step_id": form_response.to_chat_step_id}
        return output

    def _form_response_check(
        self,
        check_name: str,
        kol_process: KolProcess,
    ):
        output = {
            "is_to_next_step": False,
            "response_message_type": ResponseType.NOT_PASS,
            "data": None,
            "update_kol_data": None,
        }

        check_status = check_name.split(":", 1)[-1]
        kol_order = kol_process.kol_campaign.kol_order
        if not kol_order or not kol_order.form_response:
            return output
        form_response = kol_order.form_response

        if check_status == "parcel_sent":
            check_column = form_response.parcel_check_column
            check_contain = form_response.parcel_check_contain
        elif check_status == "custom_check":
            check_column = form_response.custom_check_column
            check_contain = form_response.custom_check_contain
        elif check_status == "custom_check_2":
            check_column = form_response.custom_2_check_column
            check_contain = form_response.custom_2_check_contain
        # logger.info(f"check_column: {check_column}, check_contain: {check_contain}")

        if not check_column and not check_contain:
            return output
        else:
            kol_response = kol_order.order_details
            if not check_column:
                if any(
                    isinstance(value, str) and check_contain.lower() in value.lower()
                    for value in kol_response.values()
                ):
                    output["is_to_next_step"] = True
                    output["response_message_type"] = ResponseType.PASS
            else:
                if kol_response.get(check_column):
                    if (
                        check_contain
                        and check_contain.lower()
                        in str(kol_response.get(check_column, "")).lower()
                    ) or (not check_contain and kol_response.get(check_column, "")):
                        output["is_to_next_step"] = True
                        output["response_message_type"] = ResponseType.PASS
        return output

    def _activate_code(
        self,
        kol_process: KolProcess,
        message: str,
        chat_step: ChatStep,
    ) -> Dict[str, Any]:
        kol_dm_service = KolDMService(self.session)
        non_activate_codes = kol_dm_service.get_non_activate_codes(
            brand_ids=chat_step.brand_id
        )
        result = self.criteria_logic.is_activate_code(
            message=message, non_activate_codes=non_activate_codes
        )
        used_activate_code = result.get("used_activate_code")
        if used_activate_code:
            kol_dm_service.update(used_activate_code.id, used_activate_code)
        is_passed = _get_is_passed_result(result)

        output = {
            "is_to_next_step": False,
            "response_message_type": ResponseType.NOT_PASS,
            "data": None,
            "update_kol_data": None,
        }

        if is_passed:
            brand_campaign_id = result.get("brand_campaign_id")
            output["response_message_type"] = ResponseType.PASS
            if (
                not brand_campaign_id
                or brand_campaign_id == kol_process.kol_campaign.brand_campaign_id
            ):
                output["is_to_next_step"] = True
                output["data"] = result
                output["update_kol_data"] = "activate_code"
            else:
                output["update_kol_data"] = "new_campaign"
                output["data"] = result
        return output

    def _form_response(
        self,
        brand_id: int,
        tiktok_account: str,
        start_timestamp,
        # kol_process: KolProcess,
    ) -> Dict[str, Any]:
        kol_tiktok_account = tiktok_account
        form_responses: list[FormResponse] = self.session.exec(
            select(FormResponse).where(FormResponse.brand_id == brand_id)
        ).all()

        # Debug logs: show what we loaded and what we're about to check
        try:
            logger.info(
                "_form_response: brand_id=%s tiktok_account=%s start_timestamp=%s loaded_form_responses=%s",
                brand_id,
                kol_tiktok_account,
                str(start_timestamp),
                len(form_responses),
            )
        except Exception:
            logger.info("_form_response: brand_id=%s loaded_form_responses=%s", brand_id, len(form_responses))

        # Prepare a small summary of up to 5 form_responses to aid debugging
        sample_list = []
        for fr in form_responses[:5]:
            try:
                # Prepare a preview of the response content: if it's a list, include first 10 items;
                # otherwise convert to string and truncate to 1000 chars.
                raw_resp = getattr(fr, "response", None)
                if isinstance(raw_resp, list):
                    resp_preview = raw_resp[:10]
                else:
                    resp_preview = str(raw_resp)[:1000] if raw_resp is not None else None

                fr_summary = {
                    "id": getattr(fr, "id", None),
                    "created_at": str(getattr(fr, "created_at", None)),
                    "response_len": len(raw_resp or []) if hasattr(raw_resp, "__len__") else None,
                    "response_preview": resp_preview,
                }
            except Exception:
                fr_summary = str(fr)
            sample_list.append(fr_summary)

        logger.info("_form_response: sample_form_responses=%s", sample_list)

        result = self.criteria_logic.form_response(
            tiktok_account=kol_tiktok_account,
            form_responses=form_responses,
            check_after_timestamp=start_timestamp,
        )
        is_passed = _get_is_passed_result(result)

        # Log result for debugging why is_passed may be False
        try:
            logger.info("_form_response: criteria_logic.result=%s", result)
        except Exception:
            logger.info("_form_response: criteria_logic.result (str)=%s", str(result))

        output = {
            "is_to_next_step": False,
            "response_message_type": None,
            "data": None,
            "update_kol_data": None,
        }

        if is_passed:
            output["data"] = {
                "form_response_id": result.get("form_response_id"),
                "order_details": result.get("order_details"),
            }
            output["update_kol_data"] = "order_details"
            output["is_to_next_step"] = True
        else:
            output["response_message_type"] = ResponseType.NOT_PASS
        return output

    def _video_link_text(self, message: str) -> Dict[str, Any]:
        result = self.criteria_logic.video_link_text(message)
        is_passed = _get_is_passed_result(result)

        output = {
            "is_to_next_step": False,
            "response_message_type": None,
            "data": None,
            "update_kol_data": None,
        }

        if is_passed:
            output["data"] = result.get("data")
            output["update_kol_data"] = "video_data"
            output["is_to_next_step"] = True
        else:
            output["response_message_type"] = ResponseType.NOT_PASS
        return output

    def _only_video_text(self, message: str) -> Dict[str, Any]:
        result = self.criteria_logic.only_video_text(message)
        is_passed = _get_is_passed_result(result)

        output = {
            "is_to_next_step": False,
            "response_message_type": None,
            "data": None,
            "update_kol_data": None,
        }

        if is_passed:
            output["data"] = result.get("data")
            output["update_kol_data"] = "video_data"
            output["is_to_next_step"] = True
        else:
            output["response_message_type"] = ResponseType.NOT_PASS
        return output

    def _video_link_form(self, kol_process: KolProcess) -> Dict[str, Any]:
        result = self.criteria_logic.video_link_form(
            kol_account=kol_process.kol_campaign.kol_line.kol.name,
            check_after_timestamp=kol_process.start_timestamp,
            video_form_response=kol_process.kol_campaign.brand_campaign.brand.video_form_response,
        )
        is_passed = _get_is_passed_result(result)

        output = {
            "is_to_next_step": False,
            "response_message_type": None,
            "data": None,
            "update_kol_data": None,
        }

        if is_passed:
            output["data"] = result.get("video_data")
            output["update_kol_data"] = "video_data"
            output["is_to_next_step"] = True
        else:
            output["response_message_type"] = ResponseType.NOT_PASS
        return output

    def _tiktok_affiliate(
        self, check_name: str, kol_process: KolProcess
    ) -> Dict[str, Any]:
        check_status = check_name.split(":")[1]
        tiktok_shop_id = (
            kol_process.kol_campaign.brand_campaign.brand.brand_info.tiktok_shop_id
        )
        tiktok_creator_id = kol_process.kol_campaign.kol_line.kol.tiktok_creator_id

        result = self.criteria_logic.tiktok_affiliate_sample(
            tiktok_shop_id=tiktok_shop_id,
            tiktok_creator_id=tiktok_creator_id,
            check_status=check_status,
            after_timestamp=kol_process.start_timestamp,
        )
        is_passed = _get_is_passed_result(result)

        output = {
            "is_to_next_step": False,
            "response_message_type": None,
            "data": None,
            "update_kol_data": None,
        }

        if is_passed:
            output["data"] = {
                "order_details": result.get("order_details"),
                "next_step": result.get("next_step"),
                "to_status": result.get("to_status"),
            }
            output["update_kol_data"] = "order_details"
            output["is_to_next_step"] = True
        else:
            output["response_message_type"] = ResponseType.NOT_PASS
        return output

    def _gen_code_text(self, message: str) -> Dict[str, Any]:
        result = self.criteria_logic.gen_code_text(message)

        is_passed = _get_is_passed_result(result)

        output = {
            "is_to_next_step": False,
            "response_message_type": None,
            "data": None,
            "update_kol_data": None,
        }

        if is_passed:
            output["data"] = {"gen_code": result.get("gen_code")}
            output["update_kol_data"] = "video_data"
            output["is_to_next_step"] = True
        else:
            output["response_message_type"] = ResponseType.NOT_PASS

        return output

    def _nickname_tel_text(self, llm_api_key: str, message: str) -> Dict[str, Any]:
        output = {
            "is_to_next_step": False,
            "response_message_type": ResponseType.NOT_PASS,
            "data": None,
            "update_kol_data": None,
        }

        llm = GoogleGenAIService(api_key=llm_api_key)

        prompt_template = load_md(
            "app/utils/llm/prompt_template/get_nickname_and_tel_num.md"
        )

        prompt = prompt_template.replace("{message}", message)

        response: dict = llm.generate_content(contents=[prompt], response_format="json")

        if response.get("nickname", None) and response.get("telephone_number", None):
            output = {
                "is_to_next_step": True,
                "response_message_type": ResponseType.PASS,
                "data": response,
                "update_kol_data": "kol_details",
            }

        return output
