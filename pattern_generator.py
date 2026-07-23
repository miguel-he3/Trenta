# show/pattern_generator.py
# Author: Miguel
# Version: 1.3.0
# Date: 2026-06-08
# Purpose: Pixel frame generation for the Trenta cascade show.
#          Sits between ShowController (timing) and E131Transmitter (networking).
#          Produces RGBW (4-byte) frames for WS2814 strips. Each universe gets a
#          single solid color - the demo color from config.SHOW_COLOR_RGBW.
#          No per-pixel addressing. No fade-in — flash-and-dark ripple only.
#
#          Intended usage:
#            generator = PatternGenerator()
#            frames = generator.render(
#                active_universes=[9, 1],
#                brightness=200,
#                phase=0.15,
#                stage_index=0,
#            )
#
#          Non-intended usage:
#            PatternGenerator owns neither timing nor network I/O. Do not call
#            time.sleep() or any sacn method from within render().

import logging

import config

logger = logging.getLogger(__name__)

# DMX universe payload length (fixed by the E1.31 standard).
DMX_PAYLOAD_BYTES: int = 512

# RGBW is 4 bytes per pixel. 4 x 128 = 512 bytes, exactly one full universe.
BYTES_PER_PIXEL: int = 4
PIXELS_PER_UNIVERSE: int = DMX_PAYLOAD_BYTES // BYTES_PER_PIXEL  # 128


class PatternGenerator:
    """Generates RGBW DMX pixel frames for the active cascade stage."""

    def render(
        self,
        active_universes: list[int],
        brightness: int,
        phase: float,
        stage_index: int,
    ) -> dict[int, bytes]:
        """
        Produce a {universe: dmx_bytes} frame dict for one tick.

        Active universes receive a solid RGBW frame scaled by brightness.
        All other universes receive a blackout frame so rings that just
        finished their slot extinguish cleanly.

        Args:
            active_universes: Universe numbers that should be lit this tick.
                              Empty list means all universes are dark (off half
                              of a stage's slot).
            brightness:       Global brightness scalar, 0-255.
            phase:            Elapsed fraction of the current cycle [0.0, 1.0).
            stage_index:      Index of the active stage (reserved for future
                              per-stage color effects without an API change).

        Returns:
            Dict mapping universe int -> 512-byte DMX payload. Every universe
            in config.ALL_UNIVERSES is always present in the returned dict.
        """
        lit_frame  = self._solid_frame(brightness=brightness)
        dark_frame = bytes(DMX_PAYLOAD_BYTES)

        return {
            u: lit_frame if u in active_universes else dark_frame
            for u in config.ALL_UNIVERSES
        }

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _solid_frame(self, brightness: int) -> bytes:
        """
        Build one 512-byte RGBW frame of the demo color, scaled by brightness.

        The color comes from config.SHOW_COLOR_RGBW. Each channel is scaled by
        (brightness / 255). No fade-in — on/off is handled by the controller.

        Args:
            brightness: Global brightness scalar, 0-255.

        Returns:
            A 512-byte payload: [R, G, B, W] repeated PIXELS_PER_UNIVERSE times.
        """
        base_r, base_g, base_b, base_w = config.SHOW_COLOR_RGBW
        scale = brightness / 255.0

        r = int(base_r * scale)
        g = int(base_g * scale)
        b = int(base_b * scale)
        w = int(base_w * scale)

        return bytes([r, g, b, w] * PIXELS_PER_UNIVERSE)
