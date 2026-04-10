from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from typing import Optional, Dict, Any, Tuple, List
from sqlmodel import select
from sqlalchemy.orm import joinedload

from app.models import KolFormSubmission, KolLine, KolCampaign, KolVideo, KolProcess
from app.services.kol import KolFormSubmissionService, KolVideoService
from app.services.brand import BrandCampaignService, BrandInfoService
from app.utils.external_services.line_services import LineServices
from app.utils.time_operations import get_current_datetime
import re
from app.core.dependencies import provide_services
from pydantic import BaseModel as PydanticBaseModel
import urllib.parse
import logging

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/{brand_id}/form_submissions", tags=["Kol Form Submission"])


class FormSubmissionIn(BaseModel):
    line_user_id: str
    brand_campaign_id: Optional[int] = None

    first_name: str
    last_name: str
    address: str
    phone: str

    platforms: Optional[Dict[str, bool]] = None
    other_platform_text: Optional[str] = None

    tiktok_link: Optional[str] = None
    youtube_link: Optional[str] = None
    facebook_link: Optional[str] = None
    instagram_link: Optional[str] = None
    lemon8_link: Optional[str] = None
    other_link: Optional[str] = None

    consent_given: Optional[bool] = False

    # optional video sections to save together
    section1_video_url: Optional[str] = None
    section1_gen_code: Optional[str] = None
    section2_video_url: Optional[str] = None
    section2_gen_code: Optional[str] = None


@router.post("/", response_model=KolFormSubmission)
def create_form_submission(
    brand_id: int,
    payload: FormSubmissionIn,
    services: Tuple[KolFormSubmissionService, KolVideoService] = Depends(
        provide_services(KolFormSubmissionService, KolVideoService)
    ),
):
    form_service, video_service = services

    # find KolLine
    kol_line = form_service.session.exec(
        select(KolLine).where(KolLine.line_user_id == payload.line_user_id, KolLine.brand_id == brand_id)
    ).first()

    if not kol_line:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="KolLine not found for this brand and line_user_id")

    # infer campaign if not provided
    target_brand_campaign_id = payload.brand_campaign_id
    if not target_brand_campaign_id:
        kol_campaign = form_service.session.exec(
            select(KolCampaign).where(KolCampaign.kol_line_id == kol_line.id).order_by(KolCampaign.created_at.desc())
        ).first()
        if kol_campaign:
            target_brand_campaign_id = kol_campaign.brand_campaign_id

    # create or update submission: if a submission already exists for this
    # kol_line and brand_campaign, update it instead of creating a new row.
    created = None
    try:
        existing_stmt = select(KolFormSubmission).where(
            KolFormSubmission.kol_line_id == kol_line.id,
            KolFormSubmission.brand_campaign_id == target_brand_campaign_id,
        )
        existing = form_service.session.exec(existing_stmt).first()
    except Exception:
        existing = None

    if existing:
        # update fields on existing submission
        existing.first_name = payload.first_name
        existing.last_name = payload.last_name
        existing.address = payload.address
        existing.phone = payload.phone
        existing.platforms = payload.platforms
        existing.other_platform_text = payload.other_platform_text
        existing.tiktok_link = payload.tiktok_link
        existing.youtube_link = payload.youtube_link
        existing.facebook_link = payload.facebook_link
        existing.instagram_link = payload.instagram_link
        existing.lemon8_link = payload.lemon8_link
        existing.other_link = payload.other_link
        existing.consent_given = bool(payload.consent_given)

        form_service.session.add(existing)
        form_service.session.commit()
        form_service.session.refresh(existing)
        created = existing
    else:
        # create submission
        submission = KolFormSubmission(
            brand_campaign_id=target_brand_campaign_id,
            kol_line_id=kol_line.id,
            first_name=payload.first_name,
            last_name=payload.last_name,
            address=payload.address,
            phone=payload.phone,
            platforms=payload.platforms,
            other_platform_text=payload.other_platform_text,
            tiktok_link=payload.tiktok_link,
            youtube_link=payload.youtube_link,
            facebook_link=payload.facebook_link,
            instagram_link=payload.instagram_link,
            lemon8_link=payload.lemon8_link,
            other_link=payload.other_link,
            consent_given=bool(payload.consent_given),
        )

        created = form_service.create(submission)


    # Advance KolProcess to next step when appropriate
    if target_brand_campaign_id is not None:
        try:
            kol_process = form_service.session.exec(
                select(KolProcess).where(KolProcess.kol_line_id == kol_line.id).order_by(KolProcess.timestamp.desc())
            ).first()

            if kol_process and getattr(kol_process, "kol_campaign", None):
                current_chat_step = getattr(kol_process, "chat_step", None)
                if current_chat_step and getattr(current_chat_step, "check_before_pass", "").lower().startswith("form_response"):
                    try:
                        brand_campaign_service = BrandCampaignService(form_service.session)
                        next_step = brand_campaign_service.get_next_step(
                            brand_campaign_id=target_brand_campaign_id,
                            current_step_id=current_chat_step.id,
                        )
                        if next_step:
                            kol_process.chat_step_id = next_step.id
                            form_service.session.add(kol_process)
                            form_service.session.commit()
                            form_service.session.refresh(kol_process)

                            # send LINE push message using next step's message payload
                            try:
                                brand_info_service = BrandInfoService(form_service.session)
                                brand_info = brand_info_service.get_by_brand_id(brand_id)
                                if brand_info and brand_info.line_access_token and brand_info.line_channel_secret:
                                    line = LineServices(brand_info.line_access_token, brand_info.line_channel_secret)
                                    message_payload = getattr(next_step, "message", None)
                                    if not message_payload:
                                        message_payload = [
                                            ""
                                        ]
                                    # Replace placeholders in message_payload:
                                    # - {name} -> payload.first_name + ' ' + payload.last_name
                                    # - {form_response} -> formatted multiline text derived from payload

                                    def extract_tiktok_username(s: str) -> Optional[str]:
                                        try:
                                            if not s:
                                                return None
                                            s2 = str(s).strip()
                                            if s2.startswith("@"):
                                                return s2[1:]
                                            m = re.search(r"@([A-Za-z0-9._-]+)", s2)
                                            if m:
                                                return m.group(1)
                                            # try path style
                                            m2 = re.search(r"/@([A-Za-z0-9._-]+)", s2)
                                            if m2:
                                                return m2.group(1)
                                            return None
                                        except Exception:
                                            return None

                                    def format_form_response(payload_obj) -> str:
                                        # timestamp in ISO format
                                        ts = get_current_datetime().isoformat()
                                        # email not provided in payload; leave empty or attempt to infer
                                        email = getattr(payload_obj, "email", "") or ""
                                        consent = "ยินยอม" if getattr(payload_obj, "consent_given", False) else "ไม่ยินยอม"
                                        tiktok_name = extract_tiktok_username(getattr(payload_obj, "tiktok_link", "")) or ""

                                        # platforms
                                        platforms = getattr(payload_obj, "platforms", {}) or {}
                                        platform_map = {
                                            "tiktok": "Tiktok",
                                            "youtube": "YouTube",
                                            "facebook": "Facebook",
                                            "instagram": "Instagram",
                                            "lemon8": "Lemon8",
                                            "other": "Other",
                                        }
                                        selected = [platform_map.get(k, k) for k, v in platforms.items() if v]
                                        selected_str = ", ".join(selected) if selected else "-"

                                        pieces = [
                                            f"Timestamp: {ts}",
                                            f"การยินยอมให้สิทธิ์ในการใช้ผลงานทางการตลาด: {consent}",
                                            f"ชื่อ TikTok: {tiktok_name}",
                                            f"Link TikTok: {getattr(payload_obj, 'tiktok_link', '') or ''}",
                                            f"ชื่อ: {getattr(payload_obj, 'first_name', '')}",
                                            f"นามสกุล: {getattr(payload_obj, 'last_name', '')}",
                                            f"ที่อยู่ในการจัดส่งตัวอย่าง: {getattr(payload_obj, 'address', '')}",
                                            f"เบอร์โทรศัพท์: {getattr(payload_obj, 'phone', '')}",
                                            f"ช่องทางการลงคลิป: {selected_str}",
                                        ]

                                        return "\n".join(pieces)

                                    def replace_in_obj(obj):
                                        # recursively replace placeholders in strings inside obj
                                        if isinstance(obj, str):
                                            new = obj.replace("{name}", f"{payload.first_name} {payload.last_name}")
                                            new = new.replace("{form_response}", format_form_response(payload))
                                            # replace ems_tracking placeholder with payload.ems_tracking if available
                                            try:
                                                ems_val = getattr(payload, "ems_tracking", "") or ""
                                            except Exception:
                                                ems_val = ""
                                            new = new.replace("{ems_tracking}", ems_val)
                                            return new
                                        elif isinstance(obj, dict):
                                            out = {}
                                            for k, v in obj.items():
                                                out[k] = replace_in_obj(v)
                                            return out
                                        elif isinstance(obj, list):
                                            return [replace_in_obj(v) for v in obj]
                                        else:
                                            return obj

                                    processed_payload = replace_in_obj(message_payload)

                                    line.push_message(kol_line.line_user_id, processed_payload)
                                    # Send a follow-up Flex message with two postback buttons:
                                    # - ยืนยันรับสินค้า -> sets ems_tracking to "Accept Policy"
                                    # - ยกเลิกการรีวิว -> sets ems_tracking to "Cancel"
                                    try:
                                        # ensure we have a string submission id for postback data
                                        submission_id_str = ""
                                        try:
                                            if created and getattr(created, "id", None):
                                                submission_id_str = str(getattr(created, "id"))
                                        except Exception:
                                            submission_id_str = ""

                                        # URL-encode just in case (safe for postback payload)
                                        submission_id_q = urllib.parse.quote_plus(submission_id_str)
                                        logger.info("Constructing flex_confirm postback with submission_id=%s", submission_id_str)

                                        flex_confirm = {
                                            "type": "flex",
                                            "altText": "ยืนยันการรับสินค้า",
                                            "contents": {
                                                "type": "bubble",
                                                "body": {
                                                    "type": "box",
                                                    "layout": "vertical",
                                                    "contents": [
                                                        {"type": "text", "text": "ขอสอบถามครั้งสุดท้ายก่อนจัดส่งสินค้าค่ะ คุณ"+payload.first_name+" ยังยืนยันจะรับ คลิปหนีบสว่านคาดเอว OSTB23401 ไปทำคลิปรีวิวอยู่หรือไม่คะ", "weight": "bold", "size": "md", "wrap": True},
                                                            {"type": "box", "layout": "vertical", "margin": "lg", "contents": [
                                                            {"type": "button", "style": "primary", "action": {"type": "postback", "label": "ยืนยันรับสินค้า", "data": f"action=ems_update&submission_id={submission_id_q}&value=Accept Policy"}},
                                                            {"type": "button", "style": "secondary", "action": {"type": "postback", "label": "ยกเลิกการรีวิว", "data": f"action=ems_update&submission_id={submission_id_q}&value=Cancel"}}
                                                        ]}
                                                    ]
                                                }
                                            }
                                        }
                                        # send as raw flex payload
                                        try:
                                            line.push_raw(kol_line.line_user_id, [flex_confirm])
                                        except Exception:
                                            # best-effort: if raw push fails, try normal push
                                            try:
                                                line.push_message(kol_line.line_user_id, [flex_confirm])
                                            except Exception:
                                                pass
                                    except Exception:
                                        # swallow errors to avoid breaking the flow
                                        pass

                                   
                            except Exception:
                                pass
                    except Exception:
                        pass
        except Exception:
            pass

    return created


class EmsTrackingIn(PydanticBaseModel):
    ems_tracking: str


@router.post("/{submission_id}/ems_tracking")
def set_ems_tracking(
    brand_id: int,
    submission_id: int,
    payload: EmsTrackingIn,
    service: KolFormSubmissionService = Depends(provide_services(KolFormSubmissionService)),
):
    """Set EMS tracking for a KolFormSubmission (admin-only).

    When EMS tracking is set, the current KolProcess for the kol_line will be
    advanced to the next step (if applicable) and the next step's message will
    be pushed to the user via LINE.
    """
    # find submission and ensure it belongs to brand via KolLine
    stmt = select(KolFormSubmission).join(KolLine).where(KolFormSubmission.id == submission_id, KolLine.brand_id == brand_id)
    submission = service.session.exec(stmt).first()
    if not submission:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="KolFormSubmission not found for this brand")

    # set the ems_tracking (admin responsibility to call this endpoint only)
    prev_ems = submission.ems_tracking
    submission.ems_tracking = payload.ems_tracking
    service.session.add(submission)
    service.session.commit()
    service.session.refresh(submission)
    # Immediately attempt to advance the KolProcess step and notify via LINE
    try:
        kol_line = service.session.get(KolLine, submission.kol_line_id)
        if kol_line:
            kol_process = service.session.exec(
                select(KolProcess).where(KolProcess.kol_line_id == kol_line.id).order_by(KolProcess.timestamp.desc())
            ).first()

            if kol_process and getattr(kol_process, "kol_campaign", None):
                current_chat_step = getattr(kol_process, "chat_step", None)
                    
                try:
                    step_name = (getattr(current_chat_step, "name", "") or "").lower()
                except Exception:
                    step_name = ""

                if "briefing" not in step_name:
                    return
                
                if current_chat_step:
                    # We allow skipping regardless of the exact check_before_pass when admin sets tracking
                    try:
                        brand_campaign_service = BrandCampaignService(service.session)
                        next_step = brand_campaign_service.get_next_step(
                            brand_campaign_id=submission.brand_campaign_id,
                            current_step_id=current_chat_step.id,
                        )
                        if next_step:
                            kol_process.chat_step_id = next_step.id
                            service.session.add(kol_process)
                            service.session.commit()
                            service.session.refresh(kol_process)

                            # Push LINE message for the next step (with placeholder replacement like earlier)
                            try:
                                brand_info_service = BrandInfoService(service.session)
                                brand_info = brand_info_service.get_by_brand_id(brand_id)
                                if brand_info and brand_info.line_access_token and brand_info.line_channel_secret:
                                    line = LineServices(brand_info.line_access_token, brand_info.line_channel_secret)
                                    message_payload = getattr(next_step, "message", None)
                                    if not message_payload:
                                        message_payload = [
                                            ""
                                        ]

                                    def replace_in_obj_for_admin(obj):
                                        if isinstance(obj, str):
                                            # Replace {name} using submission data
                                            new = obj.replace("{name}", f"{submission.first_name or ''} {submission.last_name or ''}".strip())
                                            # If present, replace {ems_tracking} with the submission value (safe fallback to empty string)
                                            try:
                                                ems_val = getattr(submission, "ems_tracking", "") or ""
                                            except Exception:
                                                ems_val = ""
                                            new = new.replace("{ems_tracking}", ems_val)
                                            # reuse form_response replacement if you later add it here
                                            return new
                                        elif isinstance(obj, dict):
                                            return {k: replace_in_obj_for_admin(v) for k, v in obj.items()}
                                        elif isinstance(obj, list):
                                            return [replace_in_obj_for_admin(v) for v in obj]
                                        else:
                                            return obj

                                    processed = replace_in_obj_for_admin(message_payload)
                                    
                                    try:
                                        # Safely extract a title text from the processed payload.
                                        title_text = ""
                                        try:
                                            if isinstance(processed, list) and len(processed) > 0:
                                                first = processed[0]
                                                if isinstance(first, dict):
                                                    # common keys: 'text', 'altText'
                                                    title_text = first.get("text") or first.get("altText") or ""
                                                elif hasattr(first, "text"):
                                                    title_text = getattr(first, "text") or ""
                                                else:
                                                    title_text = str(first)
                                            else:
                                                title_text = str(processed)
                                        except Exception:
                                            title_text = ""

                                        flex = {
                                            "type": "flex",
                                            "altText": "ได้รับสินค้าแล้ว",
                                            "contents": {
                                                "type": "bubble",
                                                "body": {
                                                    "type": "box",
                                                    "layout": "vertical",
                                                    "contents": [
                                                        {"type": "text", "text": title_text, "weight": "bold", "size": "md", "wrap": True},
                                                        {"type": "text", "text": "หากได้รับสินค้าแล้วให้กดปุ่มด้านล่าง", "size": "md", "wrap": True},
                                                        {"type": "box", "layout": "vertical", "margin": "lg", "contents": [
                                                            {"type": "button", "style": "primary", "action": {"type": "postback", "label": "กดปุ่มนี้เมื่อได้รับสินค้าแล้วเท่านั้น", "data": f"action=parcel_received&submission_id={submission.id}"}}
                                                        ]}
                                                    ]
                                                }
                                            }
                                        }
                                        line.push_raw(kol_line.line_user_id, [flex])

                                    except Exception:
                                        try:
                                            line.push_message(kol_line.line_user_id, processed)
                                        except Exception:
                                            pass
                            except Exception:
                                pass
                    except Exception:
                        pass
    except Exception:
        pass

    return submission


@router.get("/", response_model=List[Dict[str, Any]])
def list_form_submissions(
    brand_id: int,
    service: KolFormSubmissionService = Depends(provide_services(KolFormSubmissionService)),
):
    """List KolFormSubmission rows for a brand.

    - If `line_user_id` is provided, only submissions for that KolLine are returned.
    - Each returned item is a dict representation of `KolFormSubmission` with an
      added top-level `line_user_id` field (sourced from the related `KolLine`).
    """
    stmt = select(KolFormSubmission).options(
        joinedload(KolFormSubmission.kol_line).joinedload(KolLine.kol)
    ).join(KolLine)

    # filter by brand via KolLine.brand_id
    stmt = stmt.where(KolLine.brand_id == brand_id)

    # return all submissions for the brand (no line_user_id filter)

    results = service.session.exec(stmt).all()

    out: List[Dict[str, Any]] = []
    for r in results:
        # use model_dump for a serializable dict, then attach line_user_id top-level
        try:
            row = r.model_dump() if hasattr(r, "model_dump") else r.dict()
        except Exception:
            # fallback: shallow manual dict
            row = {
                "id": getattr(r, "id", None),
                "brand_campaign_id": getattr(r, "brand_campaign_id", None),
                "kol_line_id": getattr(r, "kol_line_id", None),
                "first_name": getattr(r, "first_name", None),
                "last_name": getattr(r, "last_name", None),
            }

        line_uid = None
        try:
            if getattr(r, "kol_line", None) and getattr(r.kol_line, "line_user_id", None):
                line_uid = r.kol_line.line_user_id
        except Exception:
            line_uid = None

        row["line_user_id"] = line_uid
        out.append(row)

    return out
