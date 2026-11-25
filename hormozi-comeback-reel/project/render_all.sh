#!/bin/bash
# Render the picture in 4 parallel chunks and join them. Usage: ./render_all.sh [--clean]
set -e
cd "$(dirname "$0")"
TAG=final; [ "$1" == "--clean" ] && TAG=clean
for i in 0 1 2 3; do python3 render.py --chunk $i/4 $1 > ../build/log_${TAG}_$i.txt 2>&1 & done
wait
printf "file '%s'\n" ../build/${TAG}_00.mp4 ../build/${TAG}_01.mp4 ../build/${TAG}_02.mp4 ../build/${TAG}_03.mp4 > ../build/${TAG}_list.txt
ffmpeg -v error -y -f concat -safe 0 -i ../build/${TAG}_list.txt -c copy ../build/${TAG}_video.mp4
ffprobe -v error -show_entries format=duration -of csv=p=0 ../build/${TAG}_video.mp4
