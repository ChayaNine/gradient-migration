App package for the Gradient backend. Entrypoint is `app/main.py`, which creates the FastAPI instance, configures CORS, and mounts routers.

- `main.py`: FastAPI app and router registration
- `router/`: HTTP endpoints grouped by domain
- `services/`: domain/business logic and integrations
- `models/`: SQLModel entities persisted in Postgres
- `core/`: database sessions and DI (`ServiceFactory`)
- `schemas/`: pydantic request/response types
- `utils/`: helpers (LLM/RAG, LINE, time, files, Google, Firebase)

Configuration and environment variables are defined in `app/config.py`.
