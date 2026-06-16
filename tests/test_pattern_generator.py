# tests/test_pattern_generator.py
# Purpose: Unit tests for PatternGenerator.render().
#          Verifies frame dict structure, RGBW payload sizes, blackout behavior,
#          brightness scaling, per-universe color resolution, and pixel
#          uniformity. No network I/O.
#
#          render() takes the active universes directly (timing, fade, and the
#          on/off envelope are the ShowController's job — see test_controller.py).

import unittest

import config
from show.pattern_generator import (
    PatternGenerator,
    DMX_PAYLOAD_BYTES,
    PIXELS_PER_UNIVERSE,
    BYTES_PER_PIXEL,
)


def _expected_color(universe: int) -> tuple[int, int, int, int]:
    """The RGBW the generator should use for a universe: per-universe override
    if present, else the global show color. Mirrors PatternGenerator._solid_frame."""
    overrides = getattr(config, "UNIVERSE_COLORS_RGBW", {})
    return overrides.get(universe, config.SHOW_COLOR_RGBW)


class TestPatternGenerator(unittest.TestCase):

    def setUp(self):
        self.generator = PatternGenerator()

    def test_render_returns_all_universes(self):
        frames = self.generator.render(
            active_universes=config.UNIVERSE_MAP["bb1"],
            brightness=200, phase=0.5, stage_index=0,
        )
        self.assertEqual(set(frames.keys()), set(config.ALL_UNIVERSES))

    def test_active_universe_nonzero(self):
        frames = self.generator.render(
            active_universes=config.UNIVERSE_MAP["bb1"],
            brightness=255, phase=0.5, stage_index=0,
        )
        for u in config.UNIVERSE_MAP["bb1"]:
            self.assertNotEqual(frames[u], bytes(DMX_PAYLOAD_BYTES))

    def test_inactive_universe_is_blackout(self):
        # bb1 active -> bb5's universes must be fully dark.
        frames = self.generator.render(
            active_universes=config.UNIVERSE_MAP["bb1"],
            brightness=255, phase=0.5, stage_index=0,
        )
        for u in config.UNIVERSE_MAP["bb5"]:
            self.assertEqual(frames[u], bytes(DMX_PAYLOAD_BYTES))

    def test_all_payloads_are_512_bytes(self):
        active = (config.UNIVERSE_MAP["bb1"] + config.UNIVERSE_MAP["bb2"]
                  + config.UNIVERSE_MAP["bb5"])
        frames = self.generator.render(
            active_universes=active, brightness=200, phase=0.4, stage_index=1,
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
            active_universes=config.UNIVERSE_MAP["bb1"],
            brightness=0, phase=0.5, stage_index=0,
        )
        for u in config.UNIVERSE_MAP["bb1"]:
            self.assertEqual(frames[u], bytes(DMX_PAYLOAD_BYTES))

    def test_empty_active_list_is_all_dark(self):
        # No active universes -> every universe is a blackout frame.
        frames = self.generator.render(
            active_universes=[], brightness=255, phase=0.5, stage_index=0,
        )
        for u in config.ALL_UNIVERSES:
            self.assertEqual(frames[u], bytes(DMX_PAYLOAD_BYTES))

    def test_color_at_full_brightness_matches_config(self):
        # At full brightness every active universe's first pixel equals the
        # color configured for it (global show color or per-universe override).
        frames = self.generator.render(
            active_universes=config.ALL_UNIVERSES,
            brightness=255, phase=0.5, stage_index=0,
        )
        for u in config.ALL_UNIVERSES:
            first_pixel = tuple(frames[u][0:4])
            self.assertEqual(first_pixel, _expected_color(u), f"Universe {u} color")

    def test_per_universe_override_is_applied(self):
        # Any universe with an entry in UNIVERSE_COLORS_RGBW must render that
        # color, not the global SHOW_COLOR_RGBW. Skips cleanly if no overrides
        # differ from the show color.
        overrides = getattr(config, "UNIVERSE_COLORS_RGBW", {})
        distinct = {u: c for u, c in overrides.items() if c != config.SHOW_COLOR_RGBW}
        if not distinct:
            self.skipTest("no per-universe overrides differ from SHOW_COLOR_RGBW")
        frames = self.generator.render(
            active_universes=list(distinct), brightness=255, phase=0.5, stage_index=0,
        )
        for u, color in distinct.items():
            self.assertEqual(tuple(frames[u][0:4]), color, f"Universe {u} override")

    def test_brightness_scaling(self):
        # At 50% brightness each channel scales linearly (floor).
        frames = self.generator.render(
            active_universes=config.UNIVERSE_MAP["bb1"],
            brightness=128, phase=0.5, stage_index=0,
        )
        u = config.UNIVERSE_MAP["bb1"][0]
        first_pixel = tuple(frames[u][0:4])
        expected = tuple(int(c * 128 / 255) for c in _expected_color(u))
        self.assertEqual(first_pixel, expected)

    def test_color_uniform_across_all_pixels_in_universe(self):
        # Solid color: every pixel in the universe is identical.
        frames = self.generator.render(
            active_universes=config.UNIVERSE_MAP["bb1"],
            brightness=255, phase=0.5, stage_index=0,
        )
        u = config.UNIVERSE_MAP["bb1"][0]
        payload = frames[u]
        first_pixel = payload[0:4]
        for i in range(0, DMX_PAYLOAD_BYTES, BYTES_PER_PIXEL):
            self.assertEqual(payload[i:i + 4], first_pixel)


if __name__ == "__main__":
    unittest.main()
