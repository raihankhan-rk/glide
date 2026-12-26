#!/bin/bash
# mkclips.sh : three 5 s 1280x720 30 fps H.264 testsrc clips with different hues in ~/Movies/glide-test
# (clips/ holds the ones used for the reported runs; copy those instead for identical inputs)
D=${CLIP_DIR:-$HOME/Movies/glide-test}; mkdir -p "$D"; h=0
for i in 1 2 3; do ffmpeg -loglevel error -y -f lavfi -i "testsrc=duration=5:size=1280x720:rate=30" -vf "hue=h=$h" -c:v libx264 -pix_fmt yuv420p "$D/clip$i.mp4"; h=$((h+120)); done; ls -la "$D"
