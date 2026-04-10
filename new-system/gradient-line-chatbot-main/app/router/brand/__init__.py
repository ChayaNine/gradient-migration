from fastapi import APIRouter

from .base import router as base_router
from .info import router as info_router
from .faq_prompt import router as faq_router
from .form_response import router as form_router
from .video_form_response import router as video_form_router
from .product_message import router as product_message_router
from .campaign import router as campaign_router
from .campaign_chat_step import router as campaign_step_router
from .step import router as step_router
from .kol_dm import router as kol_dm_router
from .kol import router as kol_router
from .kol_line import router as kol_line_router
from .kol_campaign import router as kol_campaign_router
from .kol_process import router as kol_process_router
from .kol_order import router as kol_order_router
from .kol_video import router as kol_video_router
from .kol_form_submission import router as kol_form_submission_router
from .line_chat_log import router as line_chat_log_router
from .step_line import router as step_line_router
from .dashboard_cohort_message import router as dashboard_cohort_message_router
from .dashboard_cohort_kol import router as dashboard_cohort_kol_router

router = APIRouter(prefix="/brands")
router.include_router(base_router, tags=["Brands"])
router.include_router(info_router)
router.include_router(faq_router)
router.include_router(form_router)
router.include_router(video_form_router)
router.include_router(product_message_router)
router.include_router(campaign_router)
router.include_router(campaign_step_router)
router.include_router(step_router)
router.include_router(kol_dm_router)
router.include_router(kol_router)
router.include_router(kol_line_router)
router.include_router(kol_campaign_router)
router.include_router(kol_process_router)
router.include_router(kol_order_router)
router.include_router(kol_video_router)
router.include_router(kol_form_submission_router)
router.include_router(line_chat_log_router)
router.include_router(step_line_router)
router.include_router(dashboard_cohort_message_router)
router.include_router(dashboard_cohort_kol_router)
