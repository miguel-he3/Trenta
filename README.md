# Trenta

LED show controller for a distributed E1.31/sACN lighting rig. A Raspberry Pi
runs a Flask server that drives five QuinLED "brainboards" (WLED) over the
network, producing a timed cascade ("ripple") of RGBW light across the rig. An
iPad-friendly web UI controls start/stop, speed, and brightness.

## Hardware

| Board | IP            | Universes        | Notes                         |
|-------|---------------|------------------|-------------------------------|
| bb1   | 192.168.8.147 | 1–8              |                               |
| bb2   | 192.168.8.137 | 9–11             | WLED 0.15.4, Dig-Octa ESP32-8L|
| bb3   | 192.168.8.182 | 23               | Different LED type than the others — driven with its own color value |
| bb4   | 192.168.8.189 | 12–14            |                               |
| bb5   | 192.168.8.133 | 15–22            | WLED 16.0.0, Dig-Octa ESP32-8L|

- LEDs are **WS2814 (RGBW)**, 4 bytes/pixel, 128 pixels per universe = 512 bytes
  (one full E1.31 universe).
- Each universe is sent **unicast** to its board's static IP (multicast is
  disabled to avoid flooding the demo network).

## Architecture

```
iPad / browser ──HTTP──> Flask API ──> ShowController ──> PatternGenerator
                         (server/api)   (show/controller)   (show/pattern_generator)
                                              │                      │
                                              └──────> E131Transmitter <──── frames
                                                       (lighting/e131_transmitter) ──sACN──> boards
```

- **`main.py`** — entry point. Wires the components together, installs
  SIGTERM/SIGINT + atexit teardown (blackout + sender shutdown), starts Flask.
- **`server/api.py`** — thin HTTP layer. Validates input, calls the controller.
- **`show/controller.py`** — owns the cascade timing loop in a background thread,
  plus mutable show state (speed, brightness). Resolves which stage is active for
  the current cycle phase and applies the on/off + fade envelope.
- **`show/pattern_generator.py`** — builds the `{universe: 512-byte RGBW frame}`
  dict for each tick. Solid color per universe, scaled by brightness.
- **`lighting/e131_transmitter.py`** — wraps the `sacn` library; one activated
  output per universe, routed to its board's IP.
- **`config.py`** — all rig configuration (IPs, universe map, colors, cascade
  stages, timing). The single source of truth.
- **`static/index.html`** — the control UI.

## Color configuration

Colors are RGBW tuples in `config.py`:

- `SHOW_COLOR_RGBW` — the default color sent to every universe.
- `UNIVERSE_COLORS_RGBW` — per-universe overrides. When a universe has an entry
  here, it **takes precedence** over `SHOW_COLOR_RGBW`. Universe 23 (bb3) uses a
  different value because its LEDs are a different type; the on-wire RGBW values
  differ so the rig reads as one consistent color to the eye.

> Note: because `UNIVERSE_COLORS_RGBW` currently has an entry for every universe,
> it fully controls the show color. `set_color.sh` only rewrites
> `SHOW_COLOR_RGBW`, so it will not change the live show while those overrides are
> present — edit `UNIVERSE_COLORS_RGBW` to recolor the rig.

## Cascade / timing

`CASCADE_STAGES` defines the ripple: 11 ring stages spread across phase 0–0.75
(evenly spaced), then bb3 (universe 23) occupies 0.75–1.0 with a trapezoidal
fade (in/hold/out). `STAGE_ON_FRACTION` controls the flash-and-dark duty cycle of
the ring stages. The loop ticks at `TICK_RATE_HZ` (30 Hz).

Defaults: `DEFAULT_SPEED_MS=10000`, `MINIMUM_SPEED_MS=5000`,
`DEFAULT_BRIGHTNESS=200`. Speed is clamped to the minimum; brightness to 0–255.

## Setup & run

Requires Python 3.10+ (uses `X | None` type syntax).

```bash
pip install -r requirements.txt   # flask, sacn
python main.py                    # serves on 0.0.0.0:5000
```

On the Pi this runs as the `trenta` systemd service:

```bash
sudo systemctl restart trenta
```

Open `http://<pi-ip>:5000/` on the iPad.

## HTTP API

| Method | Path          | Body                              | Response |
|--------|---------------|-----------------------------------|----------|
| GET    | `/`           | —                                 | `index.html` |
| POST   | `/start`      | `{speed_ms?: int, loop?: bool}`   | `200 {"status":"started"}` / `409 already running` |
| POST   | `/stop`       | —                                 | `200 {"status":"stopped"}` (blacks out) |
| POST   | `/speed`      | `{speed_ms: int}`                 | `200 {"status":"ok","speed_ms": <clamped>}` |
| POST   | `/brightness` | `{brightness: 0–255}`             | `200 {"status":"ok","brightness": <clamped>}` |
| GET    | `/status`     | —                                 | `200 {"is_running","speed_ms","brightness"}` |

Speed/brightness changes take effect at the start of the next cycle.

## Diagnostic tools

- **`sniff.py`** — raw-socket sniffer; prints the universe and first RGBW pixel
  of outgoing sACN packets (UDP 5568). Run on the Pi (needs root for raw
  sockets) to verify what's actually on the wire.
- **`sniff2.py`** — logs all outgoing UDP src/dst.
- **`test_outputs.py`** — lights each universe one at a time (2s each) using the
  configured show color. Useful for verifying wiring/addressing.
- **`set_color.sh`** — rewrites `SHOW_COLOR_RGBW` from a hex value and restarts
  the service (see the override note above).
- **`bb*_info.json` / `bb*_state.json`** — captured WLED device dumps for
  reference.

## Tests

```bash
pip install -r requirements.txt   # includes pytest
python -m pytest
```

`tests/` covers the pattern generator (frame structure, blackout, brightness
scaling, per-universe color resolution), the controller (stage resolution and
start/stop/state lifecycle, with the transmitter and generator mocked so no
hardware is needed), and the Flask API (routing, validation, response shapes).
`test_controller.py` and `test_api.py` import the `sacn` package transitively,
so it must be installed for the suite to collect.

`test_outputs.py` is a manual diagnostic, not a unit test — its body is guarded
by `__main__`, so pytest imports it harmlessly during collection and only the
explicit `python3 test_outputs.py` invocation drives the LEDs.

## Housekeeping notes

Superseded/duplicate files have been moved to [`archive/`](archive/) and are
**not** used by the running app (`main.py` imports the `show/` package). See
[`archive/README.md`](archive/README.md) for what's there. Edit the modules
under `show/`, `lighting/`, `server/`, and the root `config.py` — not the
archived copies.
