# tests/test_controller.py
# Author: Miguel
# Version: 1.2.0
# Date: 2026-06-08
# Purpose: Unit tests for ShowController lifecycle and _resolve_stage().
#          E131Transmitter and PatternGenerator are mocked so tests run
#          without hardware or network access.

import threading
import time
import unittest
from unittest.mock import MagicMock, call, patch

import config
from show.controller import ShowController, _resolve_stage
from show.pattern_generator import PatternGenerator
from lighting.e131_transmitter import E131Transmitter


class TestResolveStage(unittest.TestCase):
    """Unit tests for the _resolve_stage() pure function."""

    def test_phase_zero_returns_first_stage(self):
        idx, stage = _resolve_stage(0.0)
        self.assertEqual(stage["interval_fraction"], 0.0)

    def test_phase_mid_returns_correct_stage(self):
        # 0.7 is past 0.5 — should return stage at 0.5
        idx, stage = _resolve_stage(0.7)
        self.assertEqual(stage["interval_fraction"], 0.5)

    def test_phase_at_boundary_returns_that_stage(self):
        idx, stage = _resolve_stage(0.5)
        self.assertEqual(stage["interval_fraction"], 0.5)

    def test_phase_approaching_one_returns_last_stage(self):
        # Floating-point value just below 1.0 — must clamp to last stage (0.5).
        idx, stage = _resolve_stage(0.9999999)
        self.assertEqual(stage["interval_fraction"], 0.5)

    def test_returns_correct_index(self):
        idx, _ = _resolve_stage(0.0)
        self.assertEqual(idx, 0)
        idx, _ = _resolve_stage(0.9)
        self.assertEqual(idx, 1)


class TestShowControllerLifecycle(unittest.TestCase):
    """Tests for ShowController start/stop/state management."""

    def setUp(self):
        self.transmitter = MagicMock(spec=E131Transmitter)
        self.generator   = MagicMock(spec=PatternGenerator)
        self.generator.render.return_value = {}
        self.controller  = ShowController(self.transmitter, self.generator)

    def tearDown(self):
        self.controller.stop()

    def test_start_returns_true_when_idle(self):
        result = self.controller.start(speed_ms=200, loop=False)
        self.assertTrue(result)

    def test_start_returns_false_when_already_running(self):
        self.controller.start(speed_ms=500, loop=True)
        result = self.controller.start(speed_ms=500, loop=True)
        self.assertFalse(result)

    def test_stop_clears_is_running(self):
        self.controller.start(speed_ms=200, loop=True)
        self.controller.stop()
        self.assertFalse(self.controller.get_status()["is_running"])

    def test_blackout_called_on_stop(self):
        self.controller.start(speed_ms=200, loop=True)
        self.controller.stop()
        self.transmitter.blackout_all.assert_called()

    def test_set_speed_enforces_minimum(self):
        self.controller.set_speed(0)
        self.assertEqual(self.controller.get_status()["speed_ms"], config.MINIMUM_SPEED_MS)

    def test_set_brightness_clamps_upper(self):
        self.controller.set_brightness(999)
        self.assertEqual(self.controller.get_status()["brightness"], 255)

    def test_set_brightness_clamps_lower(self):
        self.controller.set_brightness(-10)
        self.assertEqual(self.controller.get_status()["brightness"], 0)

    def test_single_shot_completes_and_clears_running(self):
        self.controller.start(speed_ms=200, loop=False)
        # Give the single-shot run time to complete.
        time.sleep(0.5)
        self.assertFalse(self.controller.get_status()["is_running"])

    def test_restart_after_single_shot(self):
        self.controller.start(speed_ms=200, loop=False)
        time.sleep(0.5)
        # Should be able to start again after single-shot completes.
        result = self.controller.start(speed_ms=200, loop=False)
        self.assertTrue(result)


class TestShowControllerStatus(unittest.TestCase):
    """Tests for get_status() snapshot correctness."""

    def setUp(self):
        self.transmitter = MagicMock(spec=E131Transmitter)
        self.generator   = MagicMock(spec=PatternGenerator)
        self.generator.render.return_value = {}
        self.controller  = ShowController(self.transmitter, self.generator)

    def tearDown(self):
        self.controller.stop()

    def test_initial_status(self):
        status = self.controller.get_status()
        self.assertFalse(status["is_running"])
        self.assertEqual(status["speed_ms"],   config.DEFAULT_SPEED_MS)
        self.assertEqual(status["brightness"], config.DEFAULT_BRIGHTNESS)

    def test_status_reflects_speed_update(self):
        self.controller.set_speed(300)
        self.assertEqual(self.controller.get_status()["speed_ms"], 300)


if __name__ == "__main__":
    unittest.main()
