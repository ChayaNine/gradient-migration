Services encapsulate business logic and persistence operations.

- `base.py`: `BaseService` provides generic CRUD for SQLModel entities
- Feature services: group under brand/KOL/tiktok affiliate domains
- `line_handler.py`, `message_processor.py`: conversational orchestration and templating
- `criteria_checks.py`: criteria evaluation helpers for step transitions

Dependency Injection:
- Prefer DI via `app/core/dependencies.py`:
  - `provide_services(ServiceCls)` returns an instance bound to request-scoped DB session
  - `ServiceFactory` aggregates service groups (brand, kol, affiliate)
