# show/controller.py
# Author: Miguel
# Version: 1.2.0
# Date: 2026-06-08
# Purpose: Show controller for the Trenta cascade LED system.
#          Owns the cascade timing loop, thread lifecycle, and mutable show
#          state (speed, brightness). Delegates pixel generation to
#          PatternGenerator and transmission to E131Transmitter.
#
#          Intended usage:
#            controller = ShowController(transmitter, generator)
#            controller.start(speed_ms=600, loop=True)
#            controller.set_speed(400)
#            controller.set_brightness(180)
#            controller.stop()
#
#          Non-intended usage:
#            Do not call _run_cascade() directly — it is the thread target.
#            Do not modify _speed_ms or _brightness without going through
#            set_speed() / set_brightness() — they enforce constraints and
#            hold the lock correctly.

import logging
import threading
import time

import config
from lighting.e131_transmitter import E131Transmitter
from show.pattern_generator import PatternGenerator

logger = logging.getLogger(__name__)


def _resolve_stage(phase: float) -> tuple[int, dict]:
    """
    Return (original_index, stage_dict) for the active cascade stage.

    Sorts CASCADE_STAGES by interval_fraction at call time so config
    insertion order cannot silently produce incorrect stage resolution.
    Reverse iteration returns the highest fraction that fits, clamping
    naturally to the final stage for floating-point values approaching 1.0.

    Args:
        phase: Elapsed cycle fraction in [0.0, 1.0).

    Returns:
        Tuple of (index into CASCADE_STAGES, matching stage dict).
    """
    sorted_stages = sorted(
        enumerate(config.CASCADE_STAGES),
        key=lambda x: x[1]["interval_fraction"],
    )
    for i, stage in reversed(sorted_stages):
        if phase >= stage["interval_fraction"]:
            return i, stage
    return sorted_stages[0]


def _stage_on(phase: float, stage_index: int) -> bool:
    """
    Return True if the active stage's ring should currently be lit.

    Each stage owns 1/STAGE_COUNT of the cycle. The ring is lit for the
    first STAGE_ON_FRACTION of that slot, then dark for the remainder,
    creating a clean flash-and-go-dark ripple effect.

    Args:
        phase:       Elapsed cycle fraction in [0.0, 1.0).
        stage_index: Index of the active stage in CASCADE_STAGES.

    Returns:
        True if the ring should be lit this tick.
    """
    stage_start = config.CASCADE_STAGES[stage_index]["interval_fraction"]
    slot_width  = 1.0 / config.STAGE_COUNT
    phase_within_slot = (phase - stage_start) / slot_width
    return phase_within_slot < config.STAGE_ON_FRACTION


class ShowController:
    """Controls the Trenta cascade show loop in a background thread."""

    def __init__(
        self,
        transmitter: E131Transmitter,
        generator: PatternGenerator,
    ) -> None:
        """
        Args:
            transmitter: Initialized E131Transmitter instance.
            generator:   PatternGenerator instance for pixel frame production.
        """
        self._transmitter = transmitter
        self._generator   = generator

        self._speed_ms:   int  = config.DEFAULT_SPEED_MS
        self._brightness: int  = config.DEFAULT_BRIGHTNESS
        self._is_running: bool = False

        self._lock        = threading.Lock()
        self._stop_event  = threading.Event()
        self._thread: threading.Thread | None = None

        logger.info("ShowController initialized (speed=%dms, brightness=%d)",
                    self._speed_ms, self._brightness)

    # ------------------------------------------------------------------
    # Public API — called from api.py (Flask thread)
    # ------------------------------------------------------------------

    def start(self, speed_ms: int, loop: bool) -> bool:
        """
        Start the cascade loop in a background thread.

        Atomic guard prevents duplicate thread spawning on double-tap or
        concurrent /start requests. Reaps a dead thread from a completed
        single-shot run before spawning a new one.

        Args:
            speed_ms: Total cascade cycle duration in milliseconds.
            loop:     If True, loop indefinitely until stop() is called.

        Returns:
            True if the loop was started; False if already running.
        """
        with self._lock:
            if self._is_running:
                logger.warning("start() called while already running — rejected")
                return False

            # Reap dead thread from a completed single-shot run.
            if self._thread is not None and not self._thread.is_alive():
                self._thread.join()
                self._thread = None
                logger.debug("Reaped dead single-shot thread")

            # Apply speed before the thread reads it.
            self._speed_ms = max(config.MINIMUM_SPEED_MS, speed_ms)
            self._is_running = True

        self._stop_event.clear()
        self._thread = threading.Thread(
            target=self._run_cascade,
            args=(loop,),
            daemon=True,
            name="cascade-loop",
        )
        self._thread.start()
        logger.info("Cascade started (speed=%dms, loop=%s)", self._speed_ms, loop)
        return True

    def stop(self) -> None:
        """
        Signal the cascade loop to stop and block until it exits.

        Captures the thread reference locally before joining to avoid a
        race condition where _run_cascade could clear self._thread between
        the None check and the join() call.
        """
        self._stop_event.set()

        thread_to_join = self._thread
        if thread_to_join is not None:
            thread_to_join.join()
            logger.info("Cascade thread joined")

        with self._lock:
            self._is_running = False
            self._thread     = None

    def set_speed(self, speed_ms: int) -> None:
        """
        Update the cascade cycle duration at runtime.

        Change is picked up at the start of the next cycle — the current
        cycle runs to completion with its snapshotted value. Enforces
        MINIMUM_SPEED_MS to prevent division-by-zero in phase calculation.

        Args:
            speed_ms: Requested cycle duration in milliseconds.
        """
        with self._lock:
            self._speed_ms = max(config.MINIMUM_SPEED_MS, speed_ms)
        logger.debug("Speed updated to %dms", self._speed_ms)

    def set_brightness(self, brightness: int) -> None:
        """
        Update LED brightness at runtime.

        Change is picked up at the start of the next cycle.

        Args:
            brightness: Brightness value, clamped to [0, 255].
        """
        with self._lock:
            self._brightness = max(0, min(255, brightness))
        logger.debug("Brightness updated to %d", self._brightness)

    def get_status(self) -> dict:
        """
        Return a snapshot of current controller state.

        Returns:
            Dict with keys: is_running, speed_ms, brightness.
        """
        with self._lock:
            return {
                "is_running": self._is_running,
                "speed_ms":   self._speed_ms,
                "brightness": self._brightness,
            }

    # ------------------------------------------------------------------
    # Private — cascade thread
    # ------------------------------------------------------------------

    def _run_cascade(self, loop: bool) -> None:
        """
        Tick-based cascade loop. Runs in a dedicated background thread.

        On each tick (TICK_RATE_HZ):
          1. Compute elapsed phase within the current cycle.
          2. Resolve which CASCADE_STAGE is active for that phase.
          3. Render pixel frames via PatternGenerator.
          4. Push frames to E131Transmitter.
          5. Sleep for the remainder of the tick interval.

        State snapshot (speed_ms, brightness) is taken once per cycle so
        mid-cycle iPad updates take effect cleanly on the next loop.

        Cycle alignment: cycle_start is incremented by the exact cycle
        duration rather than reset to time.monotonic(), preserving strict
        tempo alignment across loops. A catch-up guard resyncs to wall
        clock if the thread stalls for longer than one full cycle (e.g.,
        OS scheduler preemption).

        Args:
            loop: If True, repeat until stop() sets _stop_event.
        """
        cycle_start = time.monotonic()

        while not self._stop_event.is_set():
            # Atomic snapshot — held only long enough to copy scalars.
            with self._lock:
                speed_ms   = self._speed_ms
                brightness = self._brightness

            cycle_duration = speed_ms / 1000  # MINIMUM_SPEED_MS > 0 guaranteed

            # Inner tick loop — one iteration per frame.
            while not self._stop_event.is_set():
                tick_start = time.monotonic()
                elapsed    = tick_start - cycle_start
                phase      = elapsed / cycle_duration

                if phase >= 1.0:
                    # Advance by exact duration to absorb minor overrun.
                    cycle_start += cycle_duration
                    # Catch-up guard: if we're still a full cycle behind
                    # (scheduler stall), resync rather than spin-catching up.
                    if time.monotonic() - cycle_start > cycle_duration:
                        logger.warning(
                            "Cascade thread stalled >1 cycle — resyncing clock"
                        )
                        cycle_start = time.monotonic()
                    break

                stage_index, active_stage = _resolve_stage(phase)
                lit = _stage_on(phase, stage_index)

                frames = self._generator.render(
                    active_universes=active_stage["universes"] if lit else [],
                    brightness=brightness,
                    phase=phase,
                    stage_index=stage_index,
                )
                self._transmitter.set_frames(frames)

                # Sleep for the remainder of this tick.
                # Using stop_event.wait() instead of time.sleep() so a stop()
                # call wakes the thread immediately.
                sleep_for = config.TICK_INTERVAL - (time.monotonic() - tick_start)
                if sleep_for > 0:
                    self._stop_event.wait(timeout=sleep_for)

            if not loop:
                break

        # Teardown — blackout hardware regardless of how we exited.
        self._transmitter.blackout_all()
        with self._lock:
            self._is_running = False
            # _thread is intentionally NOT cleared here.
            # stop() owns that cleanup to avoid a join() race condition.
        logger.info("Cascade loop exited cleanly")
