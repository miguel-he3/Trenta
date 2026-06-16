import logging
import config

logger = logging.getLogger(__name__)

DMX_PAYLOAD_BYTES: int = 512
BYTES_PER_PIXEL: int = 4
PIXELS_PER_UNIVERSE: int = DMX_PAYLOAD_BYTES // BYTES_PER_PIXEL  # 128


class PatternGenerator:
    """Generates RGBW DMX pixel frames for the active cascade stage."""

    def render(self, active_universes, brightness, phase, stage_index):
        dark = bytes(DMX_PAYLOAD_BYTES)
        return {
            u: (self._solid_frame(u, brightness)
                if u in active_universes else dark)
            for u in config.ALL_UNIVERSES
        }

    def _solid_frame(self, universe, brightness):
        overrides = getattr(config, "UNIVERSE_COLORS_RGBW", {})
        base_r, base_g, base_b, base_w = overrides.get(universe, config.SHOW_COLOR_RGBW)
        scale = brightness / 255.0
        r = int(base_r * scale)
        g = int(base_g * scale)
        b = int(base_b * scale)
        w = int(base_w * scale)
        return bytes([r, g, b, w] * PIXELS_PER_UNIVERSE)
