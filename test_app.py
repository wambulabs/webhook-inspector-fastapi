import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient
from app import create_app


class WebhookTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)

        self.client = TestClient(
            create_app(Path(temporary.name) / "test.sqlite3"),
            base_url="http://127.0.0.1",
        )

        self.client.__enter__()
        self.addCleanup(self.client.__exit__, None, None, None)

    def test_dashboard(self):
        self.assertEqual(self.client.get("/").status_code, 200)

    def test_receive_and_inspect(self):
        response = self.client.post(
            "/webhooks/orders",
            json={"event": "order.created"},
        )

        self.assertEqual(response.status_code, 202)

        event_id = response.json()["id"]
        event = self.client.get(f"/api/events/{event_id}").json()

        self.assertEqual(event["channel"], "orders")
        self.assertEqual(event["payload"]["event"], "order.created")

    def test_sensitive_fields_redacted(self):
        response = self.client.post(
            "/webhooks/demo",
            headers={"Authorization": "Bearer private-token"},
            json={"data": {"password": "private-password"}},
        )

        event_id = response.json()["id"]
        event = self.client.get(f"/api/events/{event_id}").json()

        self.assertEqual(event["headers"]["authorization"], "[REDACTED]")
        self.assertEqual(event["payload"]["data"]["password"], "[REDACTED]")

    def test_history(self):
        self.client.post("/webhooks/demo", json={"test": True})
        self.assertEqual(len(self.client.get("/api/events").json()), 1)

    def test_invalid_json(self):
        response = self.client.post(
            "/webhooks/demo",
            content="{invalid",
            headers={"Content-Type": "application/json"},
        )
        self.assertEqual(response.status_code, 400)

    def test_unsupported_content_type(self):
        response = self.client.post("/webhooks/demo", content="test")
        self.assertEqual(response.status_code, 415)

    def test_size_limit(self):
        response = self.client.post(
            "/webhooks/demo",
            content="A" * 65537,
            headers={"Content-Type": "application/json"},
        )
        self.assertEqual(response.status_code, 413)


if __name__ == "__main__":
    unittest.main()
