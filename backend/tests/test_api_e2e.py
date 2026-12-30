from __future__ import annotations

import json
import os
import tempfile
import unittest

from fastapi.testclient import TestClient

from app.core.config import AppConfig
from app.main import ApplicationBootstrap


class PulseHealthEndToEndTest(unittest.TestCase):
    """Pure OOP end-to-end test suite verifying all core backend flows."""

    def setUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory()
        db_path = os.path.join(self._tmpdir.name, "test.db")
        upload_dir = os.path.join(self._tmpdir.name, "uploads")
        config = AppConfig(
            database_url=f"sqlite+aiosqlite:///{db_path}",
            jwt_secret="test-secret-key",
            jwt_expire_minutes=60,
            registration_enabled=True,
            cors_origins=["*"],
            upload_dir=upload_dir,
            llm_provider="mock",
        )
        self._app = ApplicationBootstrap(config).create_app()
        self._client_cm = TestClient(self._app)
        self.client = self._client_cm.__enter__()

    def tearDown(self) -> None:
        self._client_cm.__exit__(None, None, None)
        self._tmpdir.cleanup()

    def test_full_demo_hitl_and_multimodal_flow(self) -> None:
        # 1. Health check
        resp = self.client.get("/health")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["status"], "ok")

        # 2. One-click Demo account
        demo_resp = self.client.post("/api/v1/auth/demo", json={"locale": "en-US"})
        self.assertEqual(demo_resp.status_code, 200)
        token = demo_resp.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}", "Accept-Language": "en-US"}

        # 3. Overview, Fitness, Food endpoints
        overview = self.client.get("/api/v1/insights/overview", headers=headers)
        self.assertEqual(overview.status_code, 200)
        ov_data = overview.json()
        self.assertEqual(ov_data["insight"]["severity"], "watch")
        self.assertEqual(ov_data["heart"]["latest_hrv_ms"], 31)

        fitness_before = self.client.get("/api/v1/fitness/daily", headers=headers).json()
        move_before = fitness_before["rings"]["move_kcal"]

        # 4. Create Chat session & send workout logging intent (HITL)
        sess = self.client.post(
            "/api/v1/chat/sessions",
            headers=headers,
            json={"context_module": "fitness", "title": "Fitness Chat"},
        ).json()
        session_id = sess["id"]

        sse_resp = self.client.post(
            f"/api/v1/chat/sessions/{session_id}/messages",
            headers=headers,
            data={"content": "Log a 20 min evening walk", "context_module": "fitness"},
        )
        self.assertEqual(sse_resp.status_code, 200)
        action_card = self._extract_sse_event(sse_resp.text, "action_card")
        self.assertIsNotNone(action_card)
        action_id = action_card["action_id"]

        # 5. Confirm PendingAction and verify Fitness rings update
        confirm_resp = self.client.post(
            f"/api/v1/actions/{action_id}/confirm",
            headers=headers,
            json={},
        )
        self.assertEqual(confirm_resp.status_code, 200)
        self.assertEqual(confirm_resp.json()["status"], "confirmed")

        fitness_after = self.client.get("/api/v1/fitness/daily", headers=headers).json()
        self.assertGreater(fitness_after["rings"]["move_kcal"], move_before)

        # 6. Multimodal meal photo recognition + confirm
        food_before = self.client.get("/api/v1/food/daily", headers=headers).json()
        kcal_before = food_before["totals"]["calories_kcal"]

        photo_resp = self.client.post(
            f"/api/v1/chat/sessions/{session_id}/messages",
            headers=headers,
            data={"content": "Analyze my lunch", "context_module": "food"},
            files={"image": ("lunch.jpg", b"\xff\xd8\xff\xe0fakejpeg", "image/jpeg")},
        )
        self.assertEqual(photo_resp.status_code, 200)
        meal_card = self._extract_sse_event(photo_resp.text, "action_card")
        self.assertIsNotNone(meal_card)
        self.assertEqual(meal_card["action_type"], "log_meal")

        self.client.post(
            f"/api/v1/actions/{meal_card['action_id']}/confirm",
            headers=headers,
            json={},
        )
        food_after = self.client.get("/api/v1/food/daily", headers=headers).json()
        self.assertGreater(food_after["totals"]["calories_kcal"], kcal_before)

        # 7. Memory extraction + listing
        mem_resp = self.client.post(
            f"/api/v1/chat/sessions/{session_id}/messages",
            headers=headers,
            data={"content": "I am allergic to peanuts", "context_module": "food"},
        )
        self.assertEqual(mem_resp.status_code, 200)
        memories = self.client.get("/api/v1/memories", headers=headers).json()
        self.assertTrue(any("peanuts" in m["content"].lower() for m in memories))

        # 8. Safety guardrail check
        guard_resp = self.client.post(
            f"/api/v1/chat/sessions/{session_id}/messages",
            headers=headers,
            data={"content": "I have severe chest pain right now", "context_module": "overview"},
        )
        self.assertEqual(guard_resp.status_code, 200)
        done_evt = self._extract_sse_event(guard_resp.text, "done")
        self.assertTrue(done_evt["escalation"])

    def test_apple_healthkit_webhook_and_deduplication(self) -> None:
        from datetime import datetime, timezone

        reg = self.client.post(
            "/api/v1/auth/register",
            json={
                "email": "hk-user@pulsehealth.local",
                "password": "password123",
                "display_name": "HK Tester",
                "locale": "zh-CN",
            },
        )
        self.assertEqual(reg.status_code, 200)
        token = reg.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}
        now_iso = datetime.now(timezone.utc).replace(microsecond=0).isoformat()

        payload = {
            "data": {
                "metrics": [
                    {
                        "name": "heart_rate",
                        "units": "BPM",
                        "data": [{"date": now_iso, "qty": 76}],
                    },
                    {
                        "name": "heart_rate_variability_sdnn",
                        "units": "ms",
                        "data": [{"date": now_iso, "qty": 52}],
                    },
                    {
                        "name": "step_count",
                        "units": "steps",
                        "data": [{"date": now_iso, "qty": 6500}],
                    },
                    {
                        "name": "active_energy_burned",
                        "units": "kcal",
                        "data": [{"date": now_iso, "qty": 420.5}],
                    },
                    {
                        "name": "apple_exercise_time",
                        "units": "min",
                        "data": [{"date": now_iso, "qty": 38}],
                    },
                    {
                        "name": "sleep_analysis",
                        "units": "hrs",
                        "data": [{"date": now_iso, "qty": 7.2}],
                    },
                ],
                "workouts": [
                    {
                        "title": "Outdoor Run",
                        "category": "run",
                        "duration_min": 32,
                        "calories_kcal": 310,
                        "distance_km": 5.2,
                        "avg_bpm": 152,
                        "start_date": now_iso,
                    }
                ],
            }
        }

        first = self.client.post("/api/v1/data/webhooks/wearable", headers=headers, json=payload)
        self.assertEqual(first.status_code, 200)
        body1 = first.json()
        self.assertEqual(body1["ingested_records"], 6)
        self.assertEqual(body1["ingested_workouts"], 1)
        self.assertEqual(body1["skipped_duplicates"], 0)

        # Re-posting identical payload must be idempotent
        second = self.client.post("/api/v1/data/webhooks/wearable", headers=headers, json=payload)
        self.assertEqual(second.status_code, 200)
        body2 = second.json()
        self.assertEqual(body2["ingested_records"], 0)
        self.assertEqual(body2["ingested_workouts"], 0)
        self.assertEqual(body2["skipped_duplicates"], 7)

        # Verify Fitness daily endpoint reflects HealthKit active energy, exercise time, and workout
        fitness = self.client.get("/api/v1/fitness/daily", headers=headers)
        self.assertEqual(fitness.status_code, 200)
        fit_data = fitness.json()
        self.assertGreaterEqual(fit_data["rings"]["move_kcal"], 420.5)
        self.assertGreaterEqual(fit_data["rings"]["exercise_min"], 38)
        self.assertEqual(fit_data["steps"], 6500)
        self.assertTrue(any(w["title"] == "Outdoor Run" for w in fit_data["workouts"]))

    @staticmethod
    def _extract_sse_event(raw_sse: str, target_event: str) -> dict | None:
        blocks = raw_sse.strip().split("\n\n")
        for block in blocks:
            lines = block.strip().splitlines()
            event_name = ""
            data_str = ""
            for line in lines:
                if line.startswith("event: "):
                    event_name = line[7:].strip()
                elif line.startswith("data: "):
                    data_str = line[6:].strip()
            if event_name == target_event and data_str:
                return json.loads(data_str)
        return None


if __name__ == "__main__":
    unittest.main()
