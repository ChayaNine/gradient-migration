HTTP endpoints organized by feature via FastAPI `APIRouter`.

- Top-level routers:
  - `auth_router.py` → `/auth`
  - `line.py` → `/line`
  - `kol.py` → `/kol`
  - `step.py` → `/step`
  - `cron_job.py` → `/cron_job`
- Brand-scoped resources live under `brand/` and are mounted at `/brands`.

See each module for exact paths and models. Most resources follow conventional CRUD patterns with `GET/POST/PUT/DELETE` where applicable.
