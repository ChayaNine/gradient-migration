# routers/brand_router.py
import random
from fastapi import APIRouter, Depends, Request
from typing import List
from sqlmodel import Session, select
from app.core.database import get_session
from app.services.kol import KolOrderService, KolProcessService
from app.core.dependencies import get_service_factory_direct
from app.services.tiktok_affiliate import get_creator_service_direct
from app.services.message_processor import get_message_processor_service_direct
from app.services.line_handler import LineHandler, get_line_service_by_brand
from app.models import KolOrder
from app.utils import logger

from app.utils.external_services.google_sheet_services import GoogleSheetServices
from app.models import VideoFormResponse, FormResponse
from app.models.brand import CheckBeforePass
from app.services.brand import (
    VideoFormResponseService,
    FormResponseService,
    get_video_form_response_service,
    get_form_response_service,
    )


router = APIRouter(
    prefix="/cron_job",
    tags=["Cron Job"],
)


@router.get("/video_form_response")
def update_video_form_response(
    service: VideoFormResponseService= Depends(get_video_form_response_service),
):
    """
    Update video form responses in the database.
    """
    # TODO later: Load form with different brand google service account
    video_form_responses: List[VideoFormResponse] = service.list()

    sheet = GoogleSheetServices()

    for response in video_form_responses:
        url = response.url

        if not url:
            continue

        df = sheet.read_df(
            url=url,
            sheet_name="Form responses 1",
            check_sheet_name=False,
        )

        records = df.to_dict(orient="records")
        response.response = records

        service.update(response.id, response)

    return {"message": "Video form responses updated successfully."}


@router.get("/form_response")
def update_form_response(
    service: FormResponseService = Depends(get_form_response_service),
):
    """
    Update form responses in the database.
    """
    # TODO later: Load form with different brand google service account
    form_responses: List[FormResponse] = service.list()

    sheet = GoogleSheetServices()

    for response in form_responses:
        url = response.url

        if not url:
            continue

        df = sheet.read_df(
            url=url,
            sheet_name="Form responses 1",
            check_sheet_name=False,
        )

        records = df.to_dict(orient="records")
        response.response = records

        service.update(response.id, response)

    return {"message": "Form responses updated successfully."}


@router.post("/check_parcel")
async def check_parcel(
    brand_id: int,
    form_service: FormResponseService = Depends(get_form_response_service),
    session: Session = Depends(get_session),
):
    """
    Check parcel status for a given brand. For each FormResponse belonging to
    the brand, attempt to match KolOrders linked to that FormResponse. If the
    configured parcel_check_column/contain matches the matched row, set
    KolOrder.is_parcel_sent=True and force-advance the user's step and send
    messages as configured.
    """
    form_responses: List[FormResponse] = session.exec(
        select(FormResponse).where(FormResponse.brand_id == brand_id)
    ).all()

    kol_order_service = KolOrderService(session)
    kol_process_service = KolProcessService(session)

    processed = 0
    advanced = 0
    processed_details: list = []
    
    for response in form_responses:
        if not response:
            continue

        logger.info("Checking parcel for form_response id=%s", response.id)

        try:
            kol_orders = session.exec(
                select(KolOrder).where(KolOrder.form_response_id == response.id)
            ).all()

            logger.info("Found %s kol_orders for form_response id=%s", len(kol_orders), response.id)

            for kol_order in kol_orders:

   
                match_criteria = kol_order.order_details or {}

                # Check current kol_process step: only proceed if the current
                # chat_step requires FORM_RESPONSE_PARCEL_SENT. If not, skip.
                try:
                    kol_process = kol_process_service.get_current_process(
                        kol_line_id=kol_order.kol_line_id
                    )
                    if not kol_process or not getattr(kol_process, "chat_step", None):
                        logger.debug("Skipping kol_order %s: no current kol_process or chat_step", kol_order.id)
                        continue

                    current_check = getattr(kol_process.chat_step, "check_before_pass", None)
                    if current_check != CheckBeforePass.FORM_RESPONSE_PARCEL_SENT:
                        logger.debug(
                            "Skipping kol_order %s: current chat_step.check_before_pass=%s",
                            kol_order.id,
                            current_check,
                        )
                        continue
                except Exception:
                    logger.exception("Failed to determine kol_process for kol_order %s", kol_order.id)
                    continue
            
                # If the FormResponse defines explicit check keys, use them
                # check_key: the column name in the sheet to compare
                # check_key_form: the key in match_criteria to take expected value from
                check_key_name = "Email address"
                check_key_form = "Email address"
                logger.info(check_key_form)

                matched_row = None
                rows = response.response or []


                if check_key_name and check_key_form:
                    expected = (match_criteria or {}).get(check_key_form)
                    if expected is not None and str(expected).strip() != "":
                        # normalize compare helper
                        def _norm(s):
                            try:
                                return str(s).strip().lower()
                            except Exception:
                                return str(s)

                        # collect candidate rows that match the user's identifier
                        candidates = []
                        for row in rows:
                            try:
                                row_val = row.get(check_key_name)
                                if row_val is None:
                                    continue
                                if _norm(row_val) == _norm(expected):
                                    candidates.append(row)
                                    continue
                                if any(ch.isdigit() for ch in str(expected)) and any(ch.isdigit() for ch in str(row_val)):
                                    # compare digits substring
                                    digits_a = "".join(ch for ch in str(expected) if ch.isdigit())
                                    digits_b = "".join(ch for ch in str(row_val) if ch.isdigit())
                                    if digits_a and (digits_a in digits_b or digits_b in digits_a):
                                        candidates.append(row)
                                        continue
                                if _norm(str(expected)) in _norm(str(row_val)) or _norm(str(row_val)) in _norm(str(expected)):
                                    candidates.append(row)
                                    continue
                            except Exception:
                                continue

                        # If multiple candidate rows, pick the latest by Timestamp field
                        if candidates:
                            from datetime import datetime

                            def _parse_ts(s):
                                if not s:
                                    return None
                                s_str = str(s).strip()
                                # try ISO
                                try:
                                    return datetime.fromisoformat(s_str)
                                except Exception:
                                    pass
                                # try common dd/mm/YYYY HH:MM:SS
                                for fmt in ("%d/%m/%Y %H:%M:%S", "%d/%m/%Y %H:%M", "%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S"):
                                    try:
                                        return datetime.strptime(s_str, fmt)
                                    except Exception:
                                        continue
                                return None

                            best = None
                            best_dt = None
                            for r in candidates:
                                ts = r.get("Timestamp") or r.get("timestamp")
                                dt = _parse_ts(ts)
                                if dt and (best_dt is None or dt > best_dt):
                                    best_dt = dt
                                    best = r
                            # fallback: if no parsable timestamps, choose last candidate
                            matched_row = best if best is not None else candidates[-1]

                logger.info("Test %s", matched_row)

                # fallback to existing service matching if no explicit key or no match found
                if not matched_row:
                    matched_row = form_service.find_match_row(
                        form_response=response, match_criteria=match_criteria
                    )
                if not matched_row:
                    continue
                logger.info("Matched row for kol_order id=%s:", kol_order.id)
                logger.info(matched_row)

                # Determine parcel match
                parcel_col = response.parcel_check_column
                parcel_contain = (response.parcel_check_contain or "").strip()
                parcel_ok = False

                if parcel_col:
                    val = matched_row.get(parcel_col)
                    if val is not None and parcel_contain:
                        parcel_ok = parcel_contain.lower() in str(val).lower()
                    elif val:
                        parcel_ok = True
                else:
                    if parcel_contain:
                        for v in matched_row.values():
                            if isinstance(v, str) and parcel_contain.lower() in v.lower():
                                parcel_ok = True
                                break
                    else:
                        parcel_ok = True

                if parcel_ok and not kol_order.is_parcel_sent:
                    kol_order.is_parcel_sent = True
                    kol_order.order_details = matched_row
                    kol_order_service.update(kol_order.id, kol_order)
                    processed += 1

                    detail = {
                        "kol_order_id": kol_order.id,
                        "kol_line_id": kol_order.kol_line_id,
                        "line_user_id": None,
                        "kol_name": None,
                        "parcel_ok": parcel_ok,
                        "matched_row": matched_row,
                        "criteria_result": None,
                        "sent_messages_count": 0,
                        "sent_messages": [],
                    }

                    # Force-advance: perform manual next-step update and send
                    # the next step responses immediately (do not rely on the
                    # interactive criteria handler). This ensures parcel checks
                    # immediately move the user forward.
                    try:
                        service_factory = get_service_factory_direct()
                        creator_service = get_creator_service_direct()
                        message_processor = get_message_processor_service_direct()

                        line_handler = LineHandler(
                            service_factory=service_factory,
                            creator_service=creator_service,
                            message_processor=message_processor,
                        )

                        fk_services = service_factory.get_kol_services()
                        fk_kol_process_service = fk_services.kol_process

                        kol_process = kol_process_service.get_current_process(
                            kol_line_id=kol_order.kol_line_id
                        )
                        if kol_process:
                            try:
                                fresh_kol_process = fk_kol_process_service.get(kol_process.id)
                                fresh_kol_line = fresh_kol_process.kol_line
                                fresh_kol_campaign = fresh_kol_process.kol_campaign

                                brand_services = service_factory.get_brand_services()
                                chat_step = fresh_kol_process.chat_step

                                check_before_pass = chat_step.check_before_pass

                                if check_before_pass == CheckBeforePass.FORM_RESPONSE_PARCEL_SENT:

                                    new_step = brand_services.brand_campaign.get_next_step(
                                        brand_campaign_id=fresh_kol_process.kol_campaign.brand_campaign.id,
                                        current_step_id=chat_step.id,
                                    )

                                    # If the next step requires FORM_RESPONSE_PARCEL_SENT check,
                                    # skip it and advance to the following step.
                                    while (
                                        new_step
                                        and getattr(new_step, "check_before_pass", None)
                                        == CheckBeforePass.FORM_RESPONSE_PARCEL_SENT
                                    ):
                                        try:
                                            logger.info(
                                                "Skipping chat step %s due to FORM_RESPONSE_PARCEL_SENT",
                                                new_step.id,
                                            )
                                        except Exception:
                                            pass
                                        new_step = brand_services.brand_campaign.get_next_step(
                                            brand_campaign_id=fresh_kol_process.kol_campaign.brand_campaign.id,
                                            current_step_id=new_step.id,
                                        )
                                    logger.info(chat_step.check_before_pass)
                                    if new_step and check_before_pass == CheckBeforePass.FORM_RESPONSE_PARCEL_SENT:
                                        chat_step_service = brand_services.chat_step
                                        next_remind_time = chat_step_service.get_start_remind_time(new_step)
                                        auto_skip_timestamp = chat_step_service.get_auto_skip_timestamp(new_step)
                                        

                                        fk_kol_process_service.update(
                                            fresh_kol_process.id,
                                            fresh_kol_process.__class__(
                                                chat_step_id=new_step.id,
                                                next_remind_time=next_remind_time,
                                                auto_skip_timestamp=auto_skip_timestamp,
                                                remind_count=0,
                                            ),
                                        )

                                        # update kol_campaign completion
                                        kol_campaign = fresh_kol_process.kol_campaign
                                        is_not_completed = brand_services.brand_campaign.get_next_step(
                                            brand_campaign_id=kol_campaign.brand_campaign.id,
                                            current_step_id=new_step.id,
                                        )
                                        kol_campaign.is_completed = not is_not_completed
                                        fk_services.kol_campaign.update(kol_campaign.id, kol_campaign)

                                        # prepare and send messages for the new step
                                        response_messages = chat_step_service.get_response_message(
                                            chat_step=new_step,
                                            response_message_type='pass',
                                        )

                                        response_messages = await line_handler.prepare_response_messages(
                                            response_messages=response_messages,
                                            kol_line=fresh_kol_line,
                                            kol_campaign=fresh_kol_campaign,
                                            brand_services=brand_services,
                                        )


                                        if response_messages:
                                            # log and persist messages
                                            line_handler._log_response_messages(
                                                line_chat_log_service=fk_services.line_chat_log,
                                                brand_id=fresh_kol_campaign.brand_campaign.brand_id,
                                                kol_line_id=fresh_kol_line.id,
                                                response_messages=response_messages,
                                            )
                                            try:
                                                line_service = get_line_service_by_brand(
                                                    brand_id=fresh_kol_campaign.brand_campaign.brand_id,
                                                    session=fk_kol_process_service.session,
                                                )
                                                # debug: log exact payload before pushing
                                                try:
                                                    logger.debug(
                                                        "[check_parcel] push_message payload for kol_line=%s: %s",
                                                        fresh_kol_line.id,
                                                        response_messages,
                                                    )
                                                except Exception:
                                                    logger.exception("Failed to stringify response_messages for debug log")

                                                line_service.push_message(fresh_kol_line.line_user_id, response_messages)
                                                # record messages sent
                                                detail["sent_messages_count"] = len(response_messages)
                                                # store a light summary to avoid returning huge blobs
                                                detail["sent_messages"] = [
                                                    {"type": m.get("type"), "text": m.get("text") if isinstance(m, dict) else None}
                                                    for m in response_messages
                                                ]
                                                logger.info(
                                                    "[check_parcel] pushed %s messages to kol_line=%s for kol_order=%s",
                                                    detail["sent_messages_count"],
                                                    fresh_kol_line.id,
                                                    kol_order.id,
                                                )
                                            except Exception:
                                                logger.exception("Failed to push message for kol_line %s", fresh_kol_line.id)

                                        # mark as advanced and fill detail
                                        advanced += 1
                                        detail["criteria_result"] = {
                                            "is_to_next_step": True,
                                            "forced": True,
                                            "new_step_id": new_step.id,
                                        }
                                        detail["line_user_id"] = getattr(fresh_kol_line, "line_user_id", None)
                                        detail["kol_name"] = getattr(getattr(fresh_kol_line, "kol", None), "name", None)
                            except Exception:
                                logger.exception(
                                    "Failed to re-fetch kol_process %s in handler session",
                                    kol_process.id,
                                )
                        # append detail
                    except Exception:
                        logger.exception("Forced advance failed for kol_order %s", kol_order.id)

                    processed_details.append(detail)

        except Exception:
            logger.exception("Error while checking parcel for form_response %s", response.id)
            # continue to next form_response
    return {"processed": processed, "form_responses": form_responses}
    #return {"processed": processed, "advanced": advanced, "details": processed_details}
