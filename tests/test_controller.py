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
    """Unit tests for the _resolve_stage() pure function.

    Expectations are derived from config.CASCADE_STAGES (not hard-coded phase
    values) so the tests stay valid if the cascade layout changes. The active
    stage at phase p is the one with the greatest interval_fraction <= p.
    """

    def setUp(self):
        # Stages ordered by start phase, as _resolve_stage orders them.
        self.sorted_stages = sorted(
            enumerate(config.CASCADE_STAGES),
            key=lambda x: x[1]["interval_fraction"],
        )

    def test_phase_zero_returns_first_stage(self):
        first_idx, _ = self.sorted_stages[0]
        idx, stage = _resolve_stage(0.0)
        self.assertEqual(idx, first_idx)
        self.assertEqual(stage["interval_fraction"], 0.0)

    def test_phase_before_first_boundary_returns_first_stage(self):
        first_idx, _ = self.sorted_stages[0]
        second_start = self.sorted_stages[1][1]["interval_fraction"]
        idx, _ = _resolve_stage(second_start / 2)
        self.assertEqual(idx, first_idx)

    def test_phase_at_boundary_returns_that_stage(self):
        target_idx, target_stage = self.sorted_stages[5]
        idx, _ = _resolve_stage(target_stage["interval_fraction"])
        self.assertEqual(idx, target_idx)

    def test_phase_within_slot_returns_that_stage(self):
        # A phase between a stage's start and the next stage's start resolves
        # to that stage.
        target_idx, target_stage = self.sorted_stages[3]
        next_start = self.sorted_stages[4][1]["interval_fraction"]
        mid = (target_stage["interval_fraction"] + next_start) / 2
        idx, _ = _resolve_stage(mid)
        self.assertEqual(idx, target_idx)

    def test_phase_approaching_one_returns_last_stage(self):
        last_idx, last_stage = self.sorted_stages[-1]
        idx, stage = _resolve_stage(0.9999999)
        self.assertEqual(idx, last_idx)
        self.assertEqual(stage["interval_fraction"], last_stage["interval_fraction"])


class TestShowControllerLifecycle(unittest.TestCase):
    """Tests for ShowController start/stop/state management."""

    def setUp(self):
        # Shrink the speed floor so single-shot cycles complete in tens of ms
        # instead of MINIMUM_SPEED_MS (5 s), keeping these tests fast.
        self._min_patch = patch.object(config, "MINIMUM_SPEED_MS", 10)
        self._min_patch.start()
        self.transmitter = MagicMock(spec=E131Transmitter)
        self.generator   = MagicMock(spec=PatternGenerator)
        self.generator.render.return_value = {}
        self.controller  = ShowController(self.transmitter, self.generator)

    def tearDown(self):
        self.controller.stop()
        self._min_patch.stop()

    @staticmethod
    def _wait_until(predicate, timeout=3.0):
        """Poll predicate() until true or timeout (seconds). Returns its result."""
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if predicate():
                return True
            time.sleep(0.01)
        return predicate()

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
        self._wait_until(lambda: not self.controller.get_status()["is_running"])
        self.assertFalse(self.controller.get_status()["is_running"])

    def test_restart_after_single_shot(self):
        self.controller.start(speed_ms=200, loop=False)
        self._wait_until(lambda: not self.controller.get_status()["is_running"])
        # Should be able to start again after single-shot completes.
        result = self.controller.start(speed_ms=200, loop=False)
        self.assertTrue(result)


class TestShowControllerStatus(unittest.TestCase):
    """Tests for get_status() snapshot correctness."""

    def setUp(self):
        # Lower the speed floor so set_speed(300) isn't clamped up to the
        # 5 s minimum, letting us assert the value round-trips.
        self._min_patch = patch.object(config, "MINIMUM_SPEED_MS", 10)
        self._min_patch.start()
        self.transmitter = MagicMock(spec=E131Transmitter)
        self.generator   = MagicMock(spec=PatternGenerator)
        self.generator.render.return_value = {}
        self.controller  = ShowController(self.transmitter, self.generator)

    def tearDown(self):
        self.controller.stop()
        self._min_patch.stop()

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
