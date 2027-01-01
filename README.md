# Webhook Inspector - FastAPI

A WambuLabs developer utility for receiving and inspecting
JSON webhooks locally using FastAPI and SQLite.

## Features

- Named webhook channels
- JSON payload inspection
- HTTP header inspection
- Sensitive-field redaction
- Delivery timestamps and payload sizes
- Persistent request history
- Built-in test webhook
- Responsive dashboard

## Installation

    python -m venv .venv
    .venv\Scripts\python.exe -m pip install -r requirements.txt

## Running

    .venv\Scripts\python.exe -m uvicorn app:app --host 127.0.0.1 --port 8001

Open http://127.0.0.1:8001.

## Example webhook

    Invoke-RestMethod -Uri http://127.0.0.1:8001/webhooks/demo -Method Post -ContentType 'application/json' -Body '{"event":"order.created","amount":1000}'

Refresh the dashboard to inspect the delivery.

Different channel names can be used to categorize requests.

## API endpoints

    POST /webhooks/{channel}
    GET /api/events
    GET /api/events/{event_id}

## Automated tests

    .venv\Scripts\python.exe -m unittest -v

Tests use temporary SQLite databases.

## Data handling

The application retains the latest 200 webhook deliveries.
Individual JSON requests are limited to 64 KiB.

Common credential fields are redacted recursively.
Most header values are not retained.

Redaction is best-effort and cannot identify every possible
secret or item of personal information.

This is a local inspection tool, not a production webhook
gateway. It does not authenticate senders or verify provider
signatures. Do not expose the dashboard publicly or submit
real payment credentials or sensitive production payloads.

## License

MIT - WambuLabs
