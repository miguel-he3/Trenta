# main.py
# Author: Miguel
# Version: 1.3.0
# Date: 2026-06-08
# Purpose: Entry point for the Trenta LED show controller.
#          Constructs all components, installs graceful-teardown handling, and
#          starts the Flask server.
#
#          Teardown order (idempotent, runs at most once via a guard):
#            1. controller.stop()      - signals cascade thread, joins it, blacks out
#            2. transmitter.shutdown() - stops sacn.sACNsender, releases socket
#
#          Signal handling rationale:
#            The Werkzeug development server does NOT reliably trigger atexit
#            when killed by SIGTERM (systemd stop) or SIGINT (Ctrl+C). Relying on
#            atexit alone leaves the LEDs frozen on their last frame. We therefore
#            install explicit SIGTERM/SIGINT handlers that run teardown and then
#            call sys.exit(), which unwinds cleanly (no zombie process). atexit is
#            also registered to cover normal interpreter exit and any code path
#            that bypasses the signal handlers. A one-shot guard makes running
#            teardown twice harmless.

import atexit
import logging
import signal
import sys
import threading

import config
from lighting.e131_transmitter import E131Transmitter
from server.api import create_app
from show.controller import ShowController
from show.pattern_generator import PatternGenerator

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(name)s  %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger(__name__)

# One-shot guard so teardown runs at most once even if both a signal handler
# and atexit fire. Protected by a lock for thread safety.
_shutdown_lock = threading.Lock()
_shutdown_done = False


def _shutdown(controller: ShowController, transmitter: E131Transmitter) -> None:
    """
    Graceful teardown. Runs at most once regardless of how many times called.

    Stops the cascade (which blacks out all universes), then stops the sACN
    sender. Both underlying calls are independently idempotent; the guard here
    additionally avoids duplicate log noise and redundant joins.

    Args:
        controller:  ShowController instance to stop.
        transmitter: E131Transmitter instance to shut down.
    """
    global _shutdown_done
    with _shutdown_lock:
        if _shutdown_done:
            return
        _shutdown_done = True

    logger.info("Shutdown initiated")
    controller.stop()
    transmitter.shutdown()
    logger.info("Shutdown complete")


def main() -> None:
    """Construct components, install teardown handling, start the server."""
    transmitter = E131Transmitter()
    generator   = PatternGenerator()
    controller  = ShowController(transmitter, generator)
    app         = create_app(controller)

    # Normal-exit safety net.
    atexit.register(_shutdown, controller, transmitter)

    # Signal handlers: run teardown, then exit cleanly. sys.exit() raises
    # SystemExit, which unwinds the stack normally and prevents a zombie.
    def _handle_signal(signum, _frame):
        logger.info("Received signal %d", signum)
        _shutdown(controller, transmitter)
        sys.exit(0)

    signal.signal(signal.SIGTERM, _handle_signal)
    signal.signal(signal.SIGINT, _handle_signal)

    logger.info("Starting Trenta server on %s:%d", config.SERVER_HOST, config.SERVER_PORT)
    # use_reloader=False: the reloader spawns a child process whose signal
    # handling and atexit do not propagate as expected, which would defeat the
    # teardown guarantee above.
    app.run(
        host=config.SERVER_HOST,
        port=config.SERVER_PORT,
        use_reloader=False,
    )


if __name__ == "__main__":
    main()
