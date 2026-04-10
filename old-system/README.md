# gq_chatbot# GQ Chatbot Backend

A Flask-based backend for the GQ chatbot that interacts with LINE messaging and various data sources such as PostgreSQL and Google Sheets.

## Setup

1. Ensure Python 3 and [pip](https://pip.pypa.io/) are installed.
2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
3. Configure environment variables for LINE, databases, and Google Sheets. Important variables include `LINE_CHANNEL_ACCESS_TOKEN`, `LINE_CHANNEL_SECRET`, `PORT`, and sheet/database connection strings.
4. Run the application:
   ```bash
   python main.py
   ```

## Folder Structure

```
.
├── main.py               # Flask application entry point
├── configs.py            # Environment-based configuration
├── services/             # External service integrations
├── utils/                # Helper modules and domain logic
├── requirements.txt      # Python dependencies
├── Dockerfile            # Container build file
└── docker-compose.yaml   # Example Docker Compose setup
```

Additional documentation is available in the `services` and `utils` directories.

## API Endpoints

| Method | Path                   | Description |
| ------ | ---------------------- | ----------- |
| GET    | `/`                    | Health check endpoint that returns a simple HTML message. |
| GET    | `/update_message_template` | Refreshes message templates from Google Sheets. |
| POST   | `/send_message`        | Pushes templated messages to specified users. |
| POST   | `/next_step`           | Advances a user to the next step in the workflow and sends messages. |
| POST   | `/to_step`             | Jumps a user to a specified step; can optionally send messages. |
| POST   | `/start_campaign`      | Sends the start message for a campaign. |
| POST   | `/callback`            | LINE webhook endpoint for incoming messages. |