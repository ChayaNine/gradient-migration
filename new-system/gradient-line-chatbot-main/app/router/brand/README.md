Routers for brand-scoped resources. Mounted under the `/brands` prefix (see `__init__.py`).

Common groups:
- `base.py`: list/create brands; `/{brand_id}` CRUD
- `info.py`: `/{brand_id}/info` configuration (includes LINE OA credentials)
- `faq_prompt.py`: brand FAQ prompt tuning
- `campaign.py`, `campaign_chat_step.py`: campaigns and steps
- `step.py`, `step_line.py`: chat steps for brand and LINE channel context
- `kol.py`, `kol_line.py`, `kol_dm.py`, `kol_process.py`, `kol_order.py`, `kol_video.py`: KOL data and flows
- `line_chat_log.py`: per-brand LINE chat logs
- `form_response.py`, `video_form_response.py`, `product_message.py`: forms and product messages

Endpoints use standard CRUD with additional actions where noted (e.g., `start_campaign`, `to_step`, `send_parcel`).
