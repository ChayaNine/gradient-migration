import os.path as osp
import json
from pathlib import Path
from fastapi import Depends

from typing import Optional, List, Dict, Any
from app.utils.external_services.google_ai_services import GoogleGenAIService
from app.models import KolLine, KolOrder, BrandInfo, KolCampaign
from app.models.tiktok_affiliate.models import Product
from app.services.kol import (
    KolProcessService,
    LineChatLogService,
    get_kol_process_service,
    get_line_chat_log_service,
)
from app.services.brand import get_chat_step_service, ChatStepService, TikTokProductMessageService
from app.services.tiktok_affiliate import TikTokAffiliateServices
from app.config import Config
from app.utils.llm.rag_processor import RAGProcessor
from app.utils.file_utils import download_file
from app.core.database import get_session


BRAND_1_FAQ_INTENTS_FALLBACK: Dict[str, Dict[str, str]] = {
    "faq_1": {
        "question": "มีสินค้าอื่นไหม",
        "answer": "ตอนนี้จะเป็นแคมเปญ คลิปหนีบสว่าน คาดเอว OSTB23401 หากมีแคมเปญอื่นแอดมินแจ้งไปนะคะ",
    },
    "faq_2": {
        "question": "คลิปหนีบสว่าน ใช้ได้กับทุกแบรนด์ไหม",
        "answer": "ถ้ามีสินค้า OSUKA ให้ใช้กับ OSUKA ในการทำคลิปค่ะ แต่ถ้าไม่มีสว่านของ OSUKA จริงๆ ใช้ของแบรนด์อื่นก่อนได้นะคะ",
    },
    "faq_3": {
        "question": "กรณีข้อความหมายถึงไม่มี/ยังไม่มี/ไม่ได้ใช้สว่านโอซูกะ",
        "answer": "รับทราบค่ะ สามารถรีวิวสินค้ากับแบรนด์อื่นได้เลยค่ะ",
    },
    "faq_4": {
        "question": "ให้รีวิวสินค้าอะไร",
        "answer": "คลิปหนีบสว่าน",
    },
}


class MessageProcessor:
    """Service for processing incoming messages."""

    def __init__(
        self,
        kol_process_service: KolProcessService = None,
        chat_step_service: ChatStepService = None,
        line_chat_log_service: LineChatLogService = None,
    ) -> None:
        self.message_placeholders = Config.MESSAGE_PLACEHOLDERS
        self.kol_process_service = kol_process_service
        self.chat_step_service = chat_step_service
        self.line_chat_log_service = line_chat_log_service
        self.brand_1_faq_intents = self._load_brand_1_faq_intents()

    def _load_brand_1_faq_intents(self) -> Dict[str, Dict[str, str]]:
        """Load brand 1 FAQ intents from JSON file with safe fallback."""
        faq_file = Path("data") / "brand_1_faq.json"
        try:
            with faq_file.open("r", encoding="utf-8") as f:
                payload = json.load(f)
            if not isinstance(payload, dict):
                return BRAND_1_FAQ_INTENTS_FALLBACK
            return payload
        except Exception:
            return BRAND_1_FAQ_INTENTS_FALLBACK

    def faq(
        self,
        message: str,
        brand_info: BrandInfo,
        current_conversation: str = None,
    ) -> Dict[str, Any]:
        rag_retriever_folder = brand_info.rag_retriever_folder

        documents_path = osp.join(rag_retriever_folder, "documents.json")
        index_folder = osp.join(rag_retriever_folder, "index")

        rag_processor = RAGProcessor(
            llm_provider=brand_info.llm_provider,
            llm_model_name=brand_info.llm_model_name,
            llm_api_key=brand_info.llm_api_key,
            index=None,
            documents_path=documents_path,
            index_folder=index_folder,
        )

        response = rag_processor.generate_response(
            message=message,
            brand_faq_prompt=brand_info.brand.brand_faq_prompt,
            current_conversation=current_conversation,
        )

        response_messages = response.get("answer", "")
        response_messages = (
            [response_messages]
            if isinstance(response_messages, str)
            else response_messages
        )
        response_messages = [
            {"type": "text", "text": msg.strip()} for msg in response_messages
        ]

        return {
            "response": response.get("response", ""),
            "response_messages": response_messages,
            "selected_documents": response.get("contexts", ""),
        }

    def classify_brand_1_faq_intent(self, message: str, brand_info: BrandInfo) -> Dict[str, Any]:
        """Classify message into one of brand-1 FAQ intents or no_match."""
        output = {"intent": "no_match", "confidence": 0.0}
        if not message or not message.strip():
            return output

        llm = GoogleGenAIService(api_key=brand_info.llm_api_key)
        intents_text = "\n".join(
            f"- {intent}: {data['question']}" for intent, data in self.brand_1_faq_intents.items()
        )
        prompt = (
            "You are an intent classifier for Thai LINE chat.\n"
            "Classify the user message to exactly one label from:\n"
            f"{intents_text}\n"
            "- no_match: message does not fit any of the above intents.\n\n"
            "Important rules:\n"
            "1) Only map to faq_3 when meaning is clearly about not having/using OSUKA drill/product.\n"
            "2) If uncertain, return no_match.\n"
            "3) Return only JSON object with fields intent and confidence.\n\n"
            f"User message:\n{message}"
        )

        try:
            result = llm.generate_content(contents=[prompt], response_format="json")
        except Exception:
            return output

        if not isinstance(result, dict):
            return output

        intent = result.get("intent", "no_match")
        confidence = result.get("confidence", 0.0)
        try:
            confidence = float(confidence)
        except (TypeError, ValueError):
            confidence = 0.0

        valid_intents = set(self.brand_1_faq_intents.keys()) | {"no_match"}
        if intent not in valid_intents:
            intent = "no_match"
            confidence = 0.0

        return {"intent": intent, "confidence": max(0.0, min(1.0, confidence))}

    def faq_brand_1_predefined(
        self,
        message: str,
        brand_info: BrandInfo,
        confidence_threshold: float = 0.6,
    ) -> Dict[str, Any]:
        """Return predefined FAQ response for brand 1 or empty response for strict silence."""
        classified = self.classify_brand_1_faq_intent(message=message, brand_info=brand_info)
        intent = classified.get("intent", "no_match")
        confidence = classified.get("confidence", 0.0)

        if intent not in self.brand_1_faq_intents or confidence < confidence_threshold:
            return {"response_messages": [], "intent": "no_match", "confidence": confidence}

        answer = self.brand_1_faq_intents[intent]["answer"]
        return {
            "response_messages": [{"type": "text", "text": answer}],
            "intent": intent,
            "confidence": confidence,
        }

    def get_placeholder_values(
        self,
        kol_line: KolLine,
        kol_campaign: Optional[KolCampaign] = None,
        tiktok_affiliate_services: Optional[TikTokAffiliateServices] = None,
        tiktok_product_message_service: Optional[TikTokProductMessageService] = None,
    ) -> Dict[str, Any]:
        """Get the placeholder values for the message."""
        kol = kol_line.kol

        placeholder_values = {
            "name": kol.name,
            "tiktok_account": kol.tiktok_account,
        }

        if kol_campaign and kol_campaign.kol_order:
            kol_order = kol_campaign.kol_order

            if kol_order.form_response_id:

                if not kol_order.form_response.columns_for_send:
                    placeholder_values["form_response"] = kol_campaign.kol_order.order_details
                else:
                    columns_for_send = kol_order.form_response.columns_for_send
                    order_details = kol_campaign.kol_order.order_details

                    form_response_message = {}
                    for column, rename_column in columns_for_send:
                        if column in order_details and order_details[column]:
                            form_response_message[rename_column] = order_details[column]
                    placeholder_values["form_response"] = form_response_message

                form_response = kol_order.form_response
                placeholder_values["form_key_message"] = (
                    form_response.key_message if form_response else ""
                )
                placeholder_values["form_details"] = (
                    form_response.details if form_response else ""
                )
                placeholder_values["form_name"] = (
                    form_response.name if form_response else ""
                )

            if tiktok_affiliate_services and tiktok_product_message_service:
                product_service = tiktok_affiliate_services.product_service
                product_id = kol_order.order_details.get("id")
                product: Product = product_service.get(product_id) if product_id else None

                if product:
                    product_message = tiktok_product_message_service.get_product_message_by_tiktok_product_id(
                        tiktok_product_id=product.tiktok_product_id if product else None
                    )
                    placeholder_values["product_key_message"] = (
                        product_message.key_message if product_message else ""
                    )
                    placeholder_values["product_spec"] = (
                        product_message.spec if product_message else ""
                    )
                    placeholder_values["product_name"] = product.title if product else ""

        return placeholder_values

    def refine_response_messages(
        self,
        messages: List[Dict[str, Any]],
        data: Dict[str, Any],
    ) -> List[Dict[str, Any]]:
        if not messages:
            return None

        if not isinstance(messages, list):
            if isinstance(messages, dict):
                messages = [messages]
            else:
                raise ValueError("Messages must be a list or a dictionary.")

        output_messages = []
        for message in messages:
            if not isinstance(message, dict):
                raise ValueError("Message must be a dictionary.")

            message_text: str = message.get("text", None)
            if not message_text:
                continue
            message_text = message_text.strip()

            for placeholder in self.message_placeholders:
                tag = f"{{{placeholder}}}"  # Format the placeholder as `{name}`, `{tiktok_account}`, etc.
                if tag in message_text:
                    field = data.get(placeholder, "")

                    if isinstance(field, dict):
                        dict_field = field
                        field = ""
                        for key, value in dict_field.items():
                            field += f"{key}: {value}\n"
                    elif isinstance(field, list):
                        field = "\n".join(str(item) for item in field)
                    elif not isinstance(field, str):
                        field = str(field)

                    if not field:
                        field = ""

                    message_text = message_text.replace(tag, field)
            message["text"] = message_text
            output_messages.append(message)
        return output_messages


def get_message_processor_service(
    kol_process_service: KolProcessService = Depends(get_kol_process_service),
    chat_step_service: ChatStepService = Depends(get_chat_step_service),
    line_chat_log_service: LineChatLogService = Depends(get_line_chat_log_service),
) -> MessageProcessor:
    """Dependency provider for MessageProcessor."""
    return MessageProcessor(
        kol_process_service=kol_process_service,
        chat_step_service=chat_step_service,
        line_chat_log_service=line_chat_log_service,
    )


def get_message_processor_service_direct() -> MessageProcessor:
    session = next(get_session())

    kol_process_service = get_kol_process_service(session=session)
    chat_step_service = get_chat_step_service(session=session)
    line_chat_log_service = get_line_chat_log_service(session=session)

    return MessageProcessor(
        kol_process_service=kol_process_service,
        chat_step_service=chat_step_service,
        line_chat_log_service=line_chat_log_service,
    )
