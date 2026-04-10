import pytest
from app.services.message_processor import MessageProcessor, get_message_processor_service
from app.services.kol import KolProcessService, LineChatLogService
from app.services.brand import ChatStepService


class DummySession:
    pass


class DummyBrandInfo:
    llm_api_key = "dummy"


def make_services():
    session = DummySession()
    return (
        KolProcessService(session),
        ChatStepService(session),
        LineChatLogService(session),
    )


def test_message_processor_init():
    kol_service, chat_service, log_service = make_services()
    mp = MessageProcessor(
        kol_process_service=kol_service,
        chat_step_service=chat_service,
        line_chat_log_service=log_service,
    )
    assert mp.kol_process_service is kol_service
    assert mp.chat_step_service is chat_service
    assert mp.line_chat_log_service is log_service


def test_get_message_processor_service():
    kol_service, chat_service, log_service = make_services()
    mp = get_message_processor_service(
        kol_process_service=kol_service,
        chat_step_service=chat_service,
        line_chat_log_service=log_service,
    )
    assert isinstance(mp, MessageProcessor)
    assert mp.kol_process_service is kol_service
    assert mp.chat_step_service is chat_service
    assert mp.line_chat_log_service is log_service


def test_faq_brand_1_predefined_match(monkeypatch):
    mp = MessageProcessor()

    def fake_classifier(message, brand_info):
        return {"intent": "faq_1", "confidence": 0.95}

    monkeypatch.setattr(mp, "classify_brand_1_faq_intent", fake_classifier)
    result = mp.faq_brand_1_predefined(
        message="มีสินค้าอื่นไหม",
        brand_info=DummyBrandInfo(),
    )
    assert result["intent"] == "faq_1"
    assert len(result["response_messages"]) == 1
    assert "คลิปหนีบสว่าน" in result["response_messages"][0]["text"]


def test_faq_brand_1_predefined_no_match(monkeypatch):
    mp = MessageProcessor()

    def fake_classifier(message, brand_info):
        return {"intent": "no_match", "confidence": 0.92}

    monkeypatch.setattr(mp, "classify_brand_1_faq_intent", fake_classifier)
    result = mp.faq_brand_1_predefined(
        message="ข้อความที่ไม่เกี่ยวกับ FAQ",
        brand_info=DummyBrandInfo(),
    )
    assert result["intent"] == "no_match"
    assert result["response_messages"] == []
