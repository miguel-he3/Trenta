# server/api.py
# Author: Miguel
# Version: 1.2.0
# Date: 2026-06-08
# Purpose: Flask HTTP API for the Trenta LED system.
#          Thin translation layer between iPad HTTP requests and ShowController
#          method calls. No business logic lives here — validate input, call
#          the controller, return structured JSON.
#
#          Endpoints:
#            GET  /            → serves index.html to iPad browser
#            POST /start       → start cascade loop
#            POST /stop        → stop cascade loop
#            POST /speed       → update cycle duration mid-show
#            POST /brightness  → update brightness mid-show
#            GET  /status      → current controller state
#
#          Intended usage:
#            app = create_app(controller)
#            app.run(host="0.0.0.0", port=5000)
#
#          Non-intended usage:
#            Do not import ShowController directly from this module —
#            the controller is injected via create_app() to keep the
#            Flask app testable without hardware.

import logging
import os

from flask import Flask, jsonify, request, send_from_directory

import config
from show.controller import ShowController

logger = logging.getLogger(__name__)

# Absolute path to the static/ directory relative to this file.
STATIC_DIR = os.path.join(os.path.dirname(__file__), "..", "static")


def create_app(controller: ShowController) -> Flask:
    """
    Construct and configure the Flask application.

    Args:
        controller: Initialized ShowController instance.

    Returns:
        Configured Flask app, ready to run.
    """
    app = Flask(__name__, static_folder=STATIC_DIR)

    # ------------------------------------------------------------------
    # UI
    # ------------------------------------------------------------------

    @app.route("/")
    def index():
        """Serve the iPad control UI."""
        return send_from_directory(STATIC_DIR, "index.html")

    # ------------------------------------------------------------------
    # Show control
    # ------------------------------------------------------------------

    @app.route("/start", methods=["POST"])
    def start():
        """
        Start the cascade loop.

        Request JSON:
            speed_ms (int, optional): Cycle duration in ms. Default from config.
            loop     (bool, optional): Loop indefinitely. Default False.

        Returns:
            200 {"status": "started"}
            409 {"error": "already running"}
            400 {"error": "<validation message>"}
        """
        body     = request.get_json(silent=True) or {}
        speed_ms = body.get("speed_ms", config.DEFAULT_SPEED_MS)
        loop     = body.get("loop", False)

        if not isinstance(speed_ms, (int, float)) or speed_ms < 0:
            return jsonify({"error": "speed_ms must be a non-negative number"}), 400
        if not isinstance(loop, bool):
            return jsonify({"error": "loop must be a boolean"}), 400

        started = controller.start(speed_ms=int(speed_ms), loop=loop)
        if not started:
            return jsonify({"error": "already running"}), 409

        return jsonify({"status": "started"}), 200

    @app.route("/stop", methods=["POST"])
    def stop():
        """
        Stop the cascade loop and blackout all LEDs.

        Returns:
            200 {"status": "stopped"}
        """
        controller.stop()
        return jsonify({"status": "stopped"}), 200

    # ------------------------------------------------------------------
    # Runtime parameter updates
    # ------------------------------------------------------------------

    @app.route("/speed", methods=["POST"])
    def set_speed():
        """
        Update cascade cycle duration while running.

        Change takes effect at the start of the next cycle.

        Request JSON:
            speed_ms (int|float): New cycle duration in ms.

        Returns:
            200 {"status": "ok", "speed_ms": <effective value>}
            400 {"error": "<validation message>"}
        """
        body     = request.get_json(silent=True) or {}
        speed_ms = body.get("speed_ms")

        if not isinstance(speed_ms, (int, float)) or speed_ms < 0:
            return jsonify({"error": "speed_ms must be a non-negative number"}), 400

        controller.set_speed(int(speed_ms))
        # Return the effective value so the iPad can reflect the clamped result.
        return jsonify({"status": "ok", "speed_ms": controller.get_status()["speed_ms"]}), 200

    @app.route("/brightness", methods=["POST"])
    def set_brightness():
        """
        Update LED brightness while running.

        Change takes effect at the start of the next cycle.

        Request JSON:
            brightness (int|float): Brightness value, 0–255.

        Returns:
            200 {"status": "ok", "brightness": <effective value>}
            400 {"error": "<validation message>"}
        """
        body       = request.get_json(silent=True) or {}
        brightness = body.get("brightness")

        if not isinstance(brightness, (int, float)) or not (0 <= brightness <= 255):
            return jsonify({"error": "brightness must be 0–255"}), 400

        controller.set_brightness(int(brightness))
        return jsonify({"status": "ok", "brightness": controller.get_status()["brightness"]}), 200

    # ------------------------------------------------------------------
    # Status
    # ------------------------------------------------------------------

    @app.route("/status", methods=["GET"])
    def status():
        """
        Return current controller state.

        Returns:
            200 {"is_running": bool, "speed_ms": int, "brightness": int}
        """
        return jsonify(controller.get_status()), 200

    return app
