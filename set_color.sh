#!/bin/bash
# set_color.sh
# Usage: paste  into terminal on the PI to update the show color
# Replace the hex value below before running

HEX="ff0021" #67   45

# cd2683

R=$((16#${HEX:0:2}))
G=$((16#${HEX:2:2}))
B=$((16#${HEX:4:2}))

CONFIG="/home/lvee/TRENTA/config.py"

sed -i "s/SHOW_COLOR_RGBW: tuple\[int, int, int, int\] = ([0-9]*, [0-9]*, [0-9]*, [0-9]*)/SHOW_COLOR_RGBW: tuple[int, int, int, int] = ($R, $G, $B, 0)/" "$CONFIG"

echo "Color set to #$HEX -> R=$R, G=$G, B=$B"
echo "Restarting trenta..."
sudo systemctl restart trenta

