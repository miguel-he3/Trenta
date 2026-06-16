# tests/test_api.py
# Author: Miguel
# Version: 1.2.0
# Date: 2026-06-08
# Purpose: Integration tests for the Flask API layer.
#          ShowController is mocked so tests exercise routing, validation,
#          and response shapes without requiring hardware or a running thread.

import unittest
from unittest.mock import MagicMock

from server.api import create_app
from show.controller import ShowController


class TestAPI(unittest.TestCase):

    def setUp(self):
        self.controller = MagicMock(spec=ShowController)
        self.controller.get_status.return_value = {
            "is_running": False,
            "speed_ms":   600,
            "brightness": 200,
        }
        app = create_app(self.controller)
        app.config["TESTING"] = True
        self.client = app.test_client()

    # ------------------------------------------------------------------
    # /start
    # ------------------------------------------------------------------

    def test_start_returns_200_when_idle(self):
        self.controller.start.return_value = True
        resp = self.client.post("/start", json={"speed_ms": 400, "loop": True})
        self.assertEqual(resp.status_code, 200)
        self.controller.start.assert_called_once_with(speed_ms=400, loop=True)

    def test_start_returns_409_when_running(self):
        self.controller.start.return_value = False
        resp = self.client.post("/start", json={"speed_ms": 400, "loop": True})
        self.assertEqual(resp.status_code, 409)

    def test_start_returns_400_for_negative_speed(self):
        resp = self.client.post("/start", json={"speed_ms": -100, "loop": False})
        self.assertEqual(resp.status_code, 400)

    def test_start_uses_defaults_when_body_empty(self):
        self.controller.start.return_value = True
        resp = self.client.post("/start", json={})
        self.assertEqual(resp.status_code, 200)

    # ------------------------------------------------------------------
    # /stop
    # ------------------------------------------------------------------

    def test_stop_returns_200(self):
        resp = self.client.post("/stop")
        self.assertEqual(resp.status_code, 200)
        self.controller.stop.assert_called_once()

    # ------------------------------------------------------------------
    # /speed
    # ------------------------------------------------------------------

    def test_set_speed_returns_200(self):
        resp = self.client.post("/speed", json={"speed_ms": 300})
        self.assertEqual(resp.status_code, 200)
        self.controller.set_speed.assert_called_once_with(300)

    def test_set_speed_returns_400_for_invalid(self):
        resp = self.client.post("/speed", json={"speed_ms": -1})
        self.assertEqual(resp.status_code, 400)

    # ------------------------------------------------------------------
    # /brightness
    # ------------------------------------------------------------------

    def test_set_brightness_returns_200(self):
        resp = self.client.post("/brightness", json={"brightness": 150})
        self.assertEqual(resp.status_code, 200)
        self.controller.set_brightness.assert_called_once_with(150)

    def test_set_brightness_returns_400_out_of_range(self):
        resp = self.client.post("/brightness", json={"brightness": 300})
        self.assertEqual(resp.status_code, 400)

    # ------------------------------------------------------------------
    # /status
    # ------------------------------------------------------------------

    def test_status_returns_controller_state(self):
        resp = self.client.get("/status")
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertIn("is_running",  data)
        self.assertIn("speed_ms",    data)
        self.assertIn("brightness",  data)


if __name__ == "__main__":
    unittest.main()
