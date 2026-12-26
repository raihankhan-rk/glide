#!/bin/bash
# mont.sh prefix : top-half montage of three trial screenshots
cd "${BENCH:-$(cd "$(dirname "$0")" && pwd)}"; ffmpeg -loglevel error -y -i shots/$1-1.png -i shots/$1-2.png -i shots/$1-3.png -filter_complex "[0]crop=1600:${2:-420}:0:0[a];[1]crop=1600:${2:-420}:0:0[b];[2]crop=1600:${2:-420}:0:0[c];[a][b][c]vstack=3" out/m-$1.png
