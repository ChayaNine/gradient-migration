# Gradient Backend (FastAPI)

FastAPI backend for Gradient’s LINE OA chatbot, KOL campaign flow, and brand management. It exposes REST APIs for brands, KOLs, campaigns, steps, LINE webhooks, authentication, and cron‑style utilities. Services encapsulate domain logic, SQLModel models map to Postgres, and utilities integrate external providers (LINE, Google, Firebase, LLM/RAG).

## Setup

- Python: 3.11+
- Install dependencies:
  - `pip install -r requirements.txt`
- Environment: create a `.env` in repo root (see below) or export variables.
- Service accounts: place credentials in `.service_account/` as referenced by config.

Required environment variables (see `app/config.py`):
- `POSTGRESQL_CONNECTION_STRING`: primary DB DSN
- `AFFILIATE_POSTGRESQL_CONNECTION_STRING`: affiliate DB DSN
- `LINE_CHANNEL_ACCESS_TOKEN`, `LINE_CHANNEL_SECRET`: LINE OA credentials
- `TIKTOK_AFFILIATE_MICRO_SERVICE_KEY`: TikTok affiliate microservice key
- `GEMINI_API_KEY`: Google Gemini key (LLM + embeddings)
- Optional: `DEFAULT_BRAND_ID`

## Project Structure

High‑level folders and purpose:
- `app/main.py`: FastAPI app bootstrap; mounts routers and CORS.
- `app/router/`: API route modules (auth, line, kol, step, cron). Brand‑scoped routes under `app/router/brand/`.
- `app/services/`: Domain services and orchestrators; shared CRUD via `BaseService`.
- `app/models/`: SQLModel entities (brands, kols, auth, tiktok_affiliate).
- `app/core/`: DB sessions, DI helpers, `ServiceFactory` for grouping services.
- `app/schemas/`: Pydantic schemas for request/response payloads.
- `app/utils/`: Helpers (criteria logic, time ops, file utils, external services, LLM/RAG).
- `app/utils/llm/`: RAG pipeline, hybrid retriever, prompt templates.
- `app/tests/`: Unit tests for services/processors.
- `kol_chatbot/`: Example/document corpora and built RAG index artifacts.

## API Endpoints (Overview)

Base URL: `/` returns `{ "message": "Gradient LineOA API" }`

- `/auth` (Auth):
  - `POST /auth/register`: create user
  - `POST /auth/login`: OAuth2 password flow (returns `Token`)
  - `GET /auth/me`: current user by bearer token
  - `POST /auth/logout`: revoke token

- `/line` (LINE integration):
  - `POST /line/send-message`: admin push messages to a specific `brand_id` + `user_id`
  - `POST /line/webhook/{brand_id}`: brand‑scoped webhook receiver
  - `POST /line/webhook`: single OA webhook (multi‑brand dispatch)

- `/step` (Global chat steps prototypes):
  - `GET /step/`: list steps
  - `POST /step/`: create step
  - `POST /step/test_prompt`: evaluate a step prompt with message

- `/cron_job` (Maintenance):
  - `GET /cron_job/video_form_response`: sync video form responses from Google Sheets
  - `GET /cron_job/form_response`: sync generic form responses from Google Sheets

- `/kol` (KOL admin utilities):
  - `GET /kol/lines`: list KOL line records
  - `GET /kol/remind`: process reminders and next‑step transitions

- `/brands` (Brand‑scoped resources):
  - `GET/POST /brands/`; `GET/PUT/DELETE /brands/{brand_id}`
  - `/{brand_id}/info` GET/POST/PUT: brand config inc. LINE credentials
  - `/{brand_id}/faq` GET/PUT: FAQ prompt tuning
  - `/{brand_id}/campaigns` GET/POST/PUT/DELETE; `/{campaign_id}/steps` list
  - `/{brand_id}/kol_campaigns` CRUD; `POST /start_campaign`
  - `/{brand_id}/steps` CRUD; `/{brand_id}/line-steps` CRUD
  - `/{brand_id}/kols` CRUD; `/{brand_id}/kol_lines` CRUD; `/{brand_id}/kol_dms` CRUD
  - `/{brand_id}/kol_processes` CRUD; `POST /{process_id}/to_step/{step_id}`
  - `/{brand_id}/kol_orders` CRUD; `PUT /send_parcel/{order_id}`
  - `/{brand_id}/kol_videos` CRUD
  - `/{brand_id}/line_chat_logs` list, query, CRUD

Notes:
- See `app/router/` and `app/router/brand/` for precise request/response models.
- OAuth2 bearer token is used for authenticated routes where applied.

## Running

- Uvicorn (local):
  - `uvicorn app.main:app --reload --host 0.0.0.0 --port 8000`
- Docker Compose:
  - `docker-compose up --build`

## Testing

- Tests live in `app/tests`. Run with:
- `pytest`

## Additional Docs

Concise per‑folder READMEs exist under `app/` and subfolders to help navigation.
