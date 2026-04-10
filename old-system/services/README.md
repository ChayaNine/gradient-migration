# Services

Modules that interface with external systems and data stores.

- `database.py` – high-level helpers for loading and saving data using PostgreSQL and Google Sheets.
- `postgresql_services.py` – SQLAlchemy-based PostgreSQL helper.
- `google_sheet_services.py` – wrapper around the Google Sheets API.
- `firebase_services.py` – utilities for Firebase Storage and Firestore.
- `mongodb_services.py` – simple MongoDB client functions.
- `singletion.py` – metaclass providing a basic Singleton pattern.