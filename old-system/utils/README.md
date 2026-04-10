# Utilities

Helper code for chatbot logic, user management, and integrations.

Top-level modules:

- `generate_response.py` – builds replies for each user step.
- `line.py` – wrappers around the LINE Messaging API.
- `process_data.py` – text manipulation and template updates.
- `utils.py` – generic helpers (time, validation, parsing).

Subpackages:

- `campaign/` – campaign metadata and utilities.
- `llm/` – large language model processors.
- `logs/` – chat and debug logging helpers.
- `order/` – order data structures and operations.
- `user/` – user models and state management.