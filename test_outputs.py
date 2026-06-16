# test_outputs.py — lights one universe at a time, 2 seconds each.
# Diagnostic tool, not a unit test: run with `python3 test_outputs.py`,
# stop with Ctrl+C. The body is guarded by __main__ so pytest can import this
# file during collection without opening a real sACN sender or driving the LEDs.

import time

import sacn

import config


def main() -> None:
    sender = sacn.sACNsender()
    sender.start()

    for board, universes in config.UNIVERSE_MAP.items():
        ip = config.BRAINBOARD_IPS[board]
        for u in universes:
            sender.activate_output(u)
            sender[u].multicast   = False
            sender[u].destination = ip

    color = bytes(list(config.SHOW_COLOR_RGBW) * 128)

    try:
        for board, universes in config.UNIVERSE_MAP.items():
            for u in universes:
                print(f"Universe {u}  ({board})")
                sender[u].dmx_data = color
                time.sleep(2)
                sender[u].dmx_data = bytes(512)
                time.sleep(0.3)
    finally:
        sender.stop()


if __name__ == "__main__":
    main()
