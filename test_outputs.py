# test_outputs.py — lights one universe at a time, 2 seconds each
# Run with: python3 test_outputs.py
# Stop with: Ctrl+C

import time
import sacn
import config

sender = sacn.sACNsender()
sender.start()

for board, universes in config.UNIVERSE_MAP.items():
    ip = config.BRAINBOARD_IPS[board]
    for u in universes:
        sender.activate_output(u)
        sender[u].multicast   = False
        sender[u].destination = ip

COLOR = bytes(list(config.SHOW_COLOR_RGBW) * 128)

try:
    for board, universes in config.UNIVERSE_MAP.items():
        for u in universes:
            print(f"Universe {u}  ({board})")
            sender[u].dmx_data = COLOR
            time.sleep(2)
            sender[u].dmx_data = bytes(512)
            time.sleep(0.3)
finally:
    sender.stop()