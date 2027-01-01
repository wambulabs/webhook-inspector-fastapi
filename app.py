import json
import re
import sqlite3

from contextlib import asynccontextmanager, closing
from datetime import datetime, timezone
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware

ROOT = Path(__file__).resolve().parent
MAX_BODY = 65536
MAX_EVENTS = 200

SENSITIVE_FIELDS = (
    "authorization", "password", "passphrase",
    "secret", "token", "apikey", "privatekey",
    "credential", "signature", "cookie",
    "cardnumber", "cvv",
)

VISIBLE_HEADERS = {
    "content-type",
    "content-length",
    "user-agent",
    "x-event-type",
    "x-github-event",
    "x-request-id",
}


def redact(value):
    if isinstance(value, dict):
        result = {}

        for key, item in value.items():
            normalized = re.sub(r"[^a-z0-9]", "", key.lower())

            if any(word in normalized for word in SENSITIVE_FIELDS):
                result[key] = "[REDACTED]"
            else:
                result[key] = redact(item)

        return result

    if isinstance(value, list):
        return [redact(item) for item in value]

    return value


def create_app(database=ROOT / "webhooks.sqlite3"):
    def connect():
        db = sqlite3.connect(database, timeout=10)
        db.row_factory = sqlite3.Row
        return db

    @asynccontextmanager
    async def lifespan(application):
        with closing(connect()) as db, db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    channel TEXT NOT NULL,
                    headers TEXT NOT NULL,
                    payload TEXT NOT NULL,
                    byte_count INTEGER NOT NULL,
                    received_at TEXT NOT NULL
                )
            """)
        yield

    app = FastAPI(
        title="WambuLabs Webhook Inspector",
        lifespan=lifespan,
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
    )

    app.add_middleware(
        TrustedHostMiddleware,
        allowed_hosts=["localhost", "127.0.0.1"],
    )

    @app.middleware("http")
    async def security_headers(request, call_next):
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; style-src 'self' 'unsafe-inline'; "
            "frame-ancestors 'none'; base-uri 'none'"
        )
        return response

    @app.get("/")
    def dashboard():
        return FileResponse(ROOT / "public/index.html")

    @app.post("/webhooks/{channel}", status_code=202)
    async def receive(channel: str, request: Request):
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,40}", channel):
            raise HTTPException(400, "Invalid channel.")

        content_type = request.headers.get("content-type", "")
        media_type = content_type.split(";")[0].strip().lower()

        if media_type != "application/json" and not media_type.endswith("+json"):
            raise HTTPException(415, "JSON payload required.")

        body = bytearray()

        async for chunk in request.stream():
            if len(body) + len(chunk) > MAX_BODY:
                raise HTTPException(413, "Payload exceeds 64 KiB.")
            body.extend(chunk)

        try:
            payload = redact(json.loads(body))
            serialized = json.dumps(payload, allow_nan=False)

        except (ValueError, UnicodeError, RecursionError):
            raise HTTPException(400, "Invalid JSON payload.")

        headers = {
            name: value[:300] if name in VISIBLE_HEADERS else "[REDACTED]"
            for name, value in request.headers.items()
        }

        with closing(connect()) as db, db:
            cursor = db.execute("""
                INSERT INTO events (
                    channel, headers, payload,
                    byte_count, received_at
                ) VALUES (?, ?, ?, ?, ?)
            """, (
                channel,
                json.dumps(headers),
                serialized,
                len(body),
                datetime.now(timezone.utc).isoformat(),
            ))

            event_id = cursor.lastrowid

            db.execute("""
                DELETE FROM events WHERE id NOT IN (
                    SELECT id FROM events ORDER BY id DESC LIMIT ?
                )
            """, (MAX_EVENTS,))

        return {"accepted": True, "id": event_id}

    @app.get("/api/events")
    def events():
        with closing(connect()) as db:
            rows = db.execute("""
                SELECT id, channel, byte_count, received_at
                FROM events ORDER BY id DESC LIMIT 100
            """).fetchall()

        return [dict(row) for row in rows]

    @app.get("/api/events/{event_id}")
    def event_detail(event_id: int):
        with closing(connect()) as db:
            row = db.execute(
                "SELECT * FROM events WHERE id = ?",
                (event_id,),
            ).fetchone()

        if not row:
            raise HTTPException(404, "Event not found.")

        event = dict(row)
        event["headers"] = json.loads(event["headers"])
        event["payload"] = json.loads(event["payload"])
        return event

    app.mount(
        "/static",
        StaticFiles(directory=ROOT / "public"),
        name="static",
    )

    return app


app = create_app()
