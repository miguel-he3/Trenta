import logging
import threading
import time

import config
from lighting.e131_transmitter import E131Transmitter
from show.pattern_generator import PatternGenerator

logger = logging.getLogger(__name__)


def _sorted_stages() -> list[tuple[int, dict]]:
    return sorted(enumerate(config.CASCADE_STAGES),
                  key=lambda x: x[1]["interval_fraction"])


def _resolve_stage(phase: float) -> tuple[int, dict]:
    """Return (original_index, stage) for the active stage at this phase."""
    ss = _sorted_stages()
    for i, stage in reversed(ss):
        if phase >= stage["interval_fraction"]:
            return i, stage
    return ss[0]


def _slot_width(stage_index: int) -> float:
    """Width of a stage's slot = gap to the next stage start, else to 1.0."""
    ss = _sorted_stages()
    starts = [s["interval_fraction"] for _, s in ss]
    this_start = config.CASCADE_STAGES[stage_index]["interval_fraction"]
    pos = starts.index(this_start)
    if pos + 1 < len(starts):
        return starts[pos + 1] - this_start
    return 1.0 - this_start


def _stage_progress(phase: float, stage_index: int) -> float:
    """Position within the stage's slot, 0..1."""
    start = config.CASCADE_STAGES[stage_index]["interval_fraction"]
    width = _slot_width(stage_index)
    if width <= 0:
        return 0.0
    return (phase - start) / width


def _stage_on(phase: float, stage_index: int) -> bool:
    """True if this stage's output is active at this phase."""
    on_fraction = config.CASCADE_STAGES[stage_index].get(
        "on_fraction", config.STAGE_ON_FRACTION)
    return _stage_progress(phase, stage_index) < on_fraction


def _stage_envelope(phase: float, stage_index: int) -> float:
    """
    Brightness scalar 0..1 for this stage at this phase.
    No 'fade' key -> flat 1.0 (ring flash). 'fade' dict -> trapezoid across
    the slot: ramp up over 'in', hold over 'hold', ramp down over 'out'.
    """
    fade = config.CASCADE_STAGES[stage_index].get("fade")
    if not fade:
        return 1.0
    p = _stage_progress(phase, stage_index)
    fin = fade["in"]
    hold_end = fade["in"] + fade["hold"]
    if p < 0.0:
        return 0.0
    if p < fin:
        return p / fin if fin > 0 else 1.0
    if p < hold_end:
        return 1.0
    out = fade["out"]
    if out <= 0:
        return 1.0
    return max(0.0, 1.0 - (p - hold_end) / out)


class ShowController:
    """Controls the Trenta cascade show loop in a background thread."""

    def __init__(self, transmitter: E131Transmitter,
                 generator: PatternGenerator) -> None:
        self._transmitter = transmitter
        self._generator = generator
        self._speed_ms: int = config.DEFAULT_SPEED_MS
        self._brightness: int = config.DEFAULT_BRIGHTNESS
        self._is_running: bool = False
        self._lock = threading.Lock()
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None
        logger.info("ShowController initialized (speed=%dms, brightness=%d)",
                    self._speed_ms, self._brightness)

    def start(self, speed_ms: int, loop: bool) -> bool:
        with self._lock:
            if self._is_running:
                logger.warning("start() called while already running — rejected")
                return False
            if self._thread is not None and not self._thread.is_alive():
                self._thread.join()
                self._thread = None
            self._speed_ms = max(config.MINIMUM_SPEED_MS, speed_ms)
            self._is_running = True
        self._stop_event.clear()
        self._thread = threading.Thread(
            target=self._run_cascade, args=(loop,), daemon=True,
            name="cascade-loop")
        self._thread.start()
        logger.info("Cascade started (speed=%dms, loop=%s)", self._speed_ms, loop)
        return True

    def stop(self) -> None:
        self._stop_event.set()
        t = self._thread
        if t is not None:
            t.join()
            logger.info("Cascade thread joined")
        with self._lock:
            self._is_running = False
            self._thread = None

    def set_speed(self, speed_ms: int) -> None:
        with self._lock:
            self._speed_ms = max(config.MINIMUM_SPEED_MS, speed_ms)
        logger.debug("Speed updated to %dms", self._speed_ms)

    def set_brightness(self, brightness: int) -> None:
        with self._lock:
            self._brightness = max(0, min(255, brightness))
        logger.debug("Brightness updated to %d", self._brightness)

    def get_status(self) -> dict:
        with self._lock:
            return {"is_running": self._is_running,
                    "speed_ms": self._speed_ms,
                    "brightness": self._brightness}

    def _run_cascade(self, loop: bool) -> None:
        cycle_start = time.monotonic()
        while not self._stop_event.is_set():
            with self._lock:
                speed_ms = self._speed_ms
                brightness = self._brightness
            cycle_duration = speed_ms / 1000
            while not self._stop_event.is_set():
                tick_start = time.monotonic()
                phase = (tick_start - cycle_start) / cycle_duration
                if phase >= 1.0:
                    cycle_start += cycle_duration
                    if time.monotonic() - cycle_start > cycle_duration:
                        logger.warning("Cascade stalled >1 cycle — resyncing")
                        cycle_start = time.monotonic()
                    break
                stage_index, active_stage = _resolve_stage(phase)
                lit = _stage_on(phase, stage_index)
                env = _stage_envelope(phase, stage_index) if lit else 0.0
                eff_brightness = int(brightness * env)
                frames = self._generator.render(
                    active_universes=active_stage["universes"] if lit else [],
                    brightness=eff_brightness,
                    phase=phase,
                    stage_index=stage_index,
                )
                self._transmitter.set_frames(frames)
                sleep_for = config.TICK_INTERVAL - (time.monotonic() - tick_start)
                if sleep_for > 0:
                    self._stop_event.wait(timeout=sleep_for)
            if not loop:
                break
        self._transmitter.blackout_all()
        with self._lock:
            self._is_running = False
        logger.info("Cascade loop exited cleanly")
