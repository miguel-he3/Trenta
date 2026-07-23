# It was mostly guesswork, but we got a result we're pretty happy with. If you want to go back to
# how things were, /home/lvee/config.py.backup should be before we touched anything. -Andrew and Julian

BRAINBOARD_IPS: dict[str, str] = {
    "bb1": "169.254.119.50",
    "bb2": "192.168.8.137",
    "bb3": "192.168.8.182",
    "bb4": "192.168.8.189",
    "bb5": "192.168.8.133",
}

UNIVERSE_MAP: dict[str, list[int]] = {
    "bb1": [1,  2,  3,  4,  5,  6,  7,  8],
    "bb2": [9,  10, 11],
    "bb3": [23],
    "bb4": [12, 13, 14],
    "bb5": [15, 16, 17, 18, 19, 20, 21, 22],
}

ALL_UNIVERSES: list[int] = [u for universes in UNIVERSE_MAP.values() for u in universes]

SHOW_COLOR_RGBW: tuple[int, int, int, int] = (255, 0, 33, 0)
UNIVERSE_COLORS_RGBW: dict[int, tuple[int, int, int, int]] =  {
	1: (255, 0, 33, 0),
	2: (255, 0, 33, 0),
	3: (255, 0, 33, 0),
	4: (255, 0, 33, 0),
	5: (255, 0, 33, 0),
	6: (255, 0, 33, 0),
	7: (255, 0, 33, 0),
	8: (255, 0, 33, 0),
	9: (255, 0, 33, 0),
	10: (255, 0, 33, 0),
	11: (255, 0, 33, 0),
	12: (255, 0, 33, 0),
	13: (255, 0, 33, 0),
	14: (255, 0, 33, 0),
	15: (255, 0, 33, 0),
	16: (255, 0, 33, 0),
	17: (255, 0, 33, 0),
	18: (255, 0, 33, 0),
	19: (255, 0, 33, 0),
	20: (255, 0, 33, 0),
	21: (255, 0, 33, 0),
	22: (255, 0, 33, 0),
	23: (255, 0, 230, 0),
}


# Default fraction of a stage's slot that a ring stays lit (flash-and-dark).
STAGE_ON_FRACTION: float = 0.85

# Cascade stages. Each stage:
#   universes:         universes lit during this stage.
#   interval_fraction: cycle phase [0,1) at which the stage's slot begins.
#   on_fraction:       fraction of the stage's slot the output is active.
#   fade:              None -> flat (instant on/off, ring flash).
#                      dict -> {"in": f, "hold": f, "out": f} fractions of the
#                              slot for fade-in / hold / fade-out (must sum 1.0).
#
# Ring stages occupy phase 0..0.75, evenly spaced (k * 0.75/11).
# bb3 occupies the final quarter, 0.75..1.0, with a trapezoid envelope.
_RING_SPAN: float = 0.75
_RING_COUNT: int = 11

CASCADE_STAGES: list[dict] = [
    {"universes": [15, 1],  "interval_fraction": 0  * _RING_SPAN / _RING_COUNT},
    {"universes": [16, 2],  "interval_fraction": 1  * _RING_SPAN / _RING_COUNT},
    {"universes": [17, 3],  "interval_fraction": 2  * _RING_SPAN / _RING_COUNT},
    {"universes": [18, 4],  "interval_fraction": 3  * _RING_SPAN / _RING_COUNT},
    {"universes": [19, 5],  "interval_fraction": 4  * _RING_SPAN / _RING_COUNT},
    {"universes": [20, 6],  "interval_fraction": 5  * _RING_SPAN / _RING_COUNT},
    {"universes": [21, 7],  "interval_fraction": 6  * _RING_SPAN / _RING_COUNT},
    {"universes": [22, 8],  "interval_fraction": 7  * _RING_SPAN / _RING_COUNT},
    {"universes": [12, 9],  "interval_fraction": 8  * _RING_SPAN / _RING_COUNT},
    {"universes": [13, 10], "interval_fraction": 9  * _RING_SPAN / _RING_COUNT},
    {"universes": [14, 11], "interval_fraction": 10 * _RING_SPAN / _RING_COUNT},
    {"universes": [23],     "interval_fraction": 0.75,
     "on_fraction": 1.0, "fade": {"in": 0.25, "hold": 0.65, "out": 0.10}},
]

DEFAULT_SPEED_MS: int = 10000
DEFAULT_BRIGHTNESS: int = 200
MINIMUM_SPEED_MS: int = 5000

TICK_RATE_HZ: int = 30
TICK_INTERVAL: float = 1.0 / TICK_RATE_HZ

SERVER_HOST: str = "0.0.0.0"
SERVER_PORT: int = 5000
