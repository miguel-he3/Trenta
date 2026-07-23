# tests/test_pattern_generator.py
# Author: Miguel
# Version: 1.2.0
# Date: 2026-06-08
# Purpose: Unit tests for PatternGenerator.render().
#          Verifies frame dict structure, RGBW payload sizes, blackout behavior,
#          brightness scaling, fade-in envelope, and demo-color correctness.
#          No network I/O.

import unittest

import config
from show.pattern_generator import (
    PatternGenerator,
    DMX_PAYLOAD_BYTES,
    PIXELS_PER_UNIVERSE,
    BYTES_PER_PIXEL,
)


class TestPatternGenerator(unittest.TestCase):

    def setUp(self):
        self.generator = PatternGenerator()

    def test_render_returns_all_universes(self):
        frames = self.generator.render(
            boards=["bb1"], brightness=200, phase=0.5, stage_index=0
        )
        self.assertEqual(set(frames.keys()), set(config.ALL_UNIVERSES))

    def test_active_board_universe_nonzero(self):
        frames = self.generator.render(
            boards=["bb1"], brightness=255, phase=0.5, stage_index=0
        )
        for u in config.UNIVERSE_MAP["bb1"]:
            self.assertNotEqual(frames[u], bytes(DMX_PAYLOAD_BYTES))

    def test_inactive_board_universe_is_blackout(self):
        frames = self.generator.render(
            boards=["bb1"], brightness=255, phase=0.5, stage_index=0
        )
        for u in config.UNIVERSE_MAP["bb5"]:
            self.assertEqual(frames[u], bytes(DMX_PAYLOAD_BYTES))

    def test_all_payloads_are_512_bytes(self):
        frames = self.generator.render(
            boards=["bb1", "bb2", "bb4", "bb5"], brightness=200, phase=0.4, stage_index=1
        )
        for u, payload in frames.items():
            self.assertEqual(len(payload), DMX_PAYLOAD_BYTES, f"Universe {u} wrong length")

    def test_rgbw_pixel_math(self):
        # 4 bytes per pixel, 128 pixels, 512 bytes total.
        self.assertEqual(BYTES_PER_PIXEL, 4)
        self.assertEqual(PIXELS_PER_UNIVERSE, 128)
        self.assertEqual(BYTES_PER_PIXEL * PIXELS_PER_UNIVERSE, DMX_PAYLOAD_BYTES)

    def test_zero_brightness_produces_blackout(self):
        frames = self.generator.render(
            boards=["bb1"], brightness=0, phase=0.5, stage_index=0
        )
        for u in config.UNIVERSE_MAP["bb1"]:
            self.assertEqual(frames[u], bytes(DMX_PAYLOAD_BYTES))

    def test_phase_zero_fade_in_is_dark(self):
        # At phase=0.0 the fade-in scalar is 0, so active output is black.
        frames = self.generator.render(
            boards=["bb1"], brightness=255, phase=0.0, stage_index=0
        )
        for u in config.UNIVERSE_MAP["bb1"]:
            self.assertEqual(frames[u], bytes(DMX_PAYLOAD_BYTES))

    def test_demo_color_at_full_brightness(self):
        # Past the fade-in window at full brightness, the first pixel must equal
        # the configured demo color exactly.
        frames = self.generator.render(
            boards=["bb1"], brightness=255, phase=0.5, stage_index=0
        )
        first_pixel = tuple(frames[1][0:4])
        self.assertEqual(first_pixel, config.SHOW_COLOR_RGBW)

    def test_brightness_scaling(self):
        # At 50% brightness past the fade window, each channel scales linearly.
        frames = self.generator.render(
            boards=["bb1"], brightness=128, phase=0.5, stage_index=0
        )
        first_pixel = tuple(frames[1][0:4])
        expected = tuple(int(c * 128 / 255) for c in config.SHOW_COLOR_RGBW)
        self.assertEqual(first_pixel, expected)

    def test_color_uniform_across_all_pixels_in_universe(self):
        # Solid color: every pixel in the universe is identical.
        frames = self.generator.render(
            boards=["bb1"], brightness=255, phase=0.5, stage_index=0
        )
        payload = frames[1]
        first_pixel = payload[0:4]
        for i in range(0, DMX_PAYLOAD_BYTES, BYTES_PER_PIXEL):
            self.assertEqual(payload[i:i + 4], first_pixel)


if __name__ == "__main__":
    unittest.main()
