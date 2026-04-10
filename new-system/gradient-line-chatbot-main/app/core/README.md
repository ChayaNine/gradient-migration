Core infrastructure: database and dependency injection.

- `database.py`:
  - `get_session()`: primary SQLModel session from `POSTGRESQL_CONNECTION_STRING`
  - `get_session_affiliated()`: affiliate DB session from `AFFILIATE_POSTGRESQL_CONNECTION_STRING`
- `dependencies.py`:
  - `provide_services(...)`: DI factory for services with a shared request session
  - `get_service_factory()`: bundles brand/kol/affiliate services
- `service_factory.py`: `ServiceFactory` implementation
