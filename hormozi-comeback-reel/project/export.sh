#!/bin/bash
# Final delivery encodes. Run after render_all.sh (and render_all.sh --clean) and audio.py.
set -e
cd "$(dirname "$0")/.."
X264="-c:v libx264 -profile:v high -level 4.2 -preset slow -pix_fmt yuv420p -r 30 -g 60 -color_primaries bt709 -color_trc bt709 -colorspace bt709"

# 1) FINAL — captions burned in. H.264 ~20 Mbps (2-pass), AAC 48 kHz, fast-start for Reels/Shorts upload.
ffmpeg -v error -y -i build/final_video.mp4 $X264 -b:v 20M -maxrate 25M -bufsize 40M -pass 1 -passlogfile build/x264 -an -f null /dev/null
ffmpeg -v error -y -i build/final_video.mp4 -i exports/stems/mix.wav -map 0:v -map 1:a $X264 -b:v 20M -maxrate 25M -bufsize 40M \
  -pass 2 -passlogfile build/x264 -c:a aac -b:a 320k -ar 48000 -movflags +faststart -shortest \
  exports/Hormozi_Comeback_60s_FINAL_1080x1920.mp4

# 2) CLEAN MASTER — identical edit without captions (for re-captioning / other languages). Higher bitrate.
ffmpeg -v error -y -i build/clean_video.mp4 -i exports/stems/mix.wav -map 0:v -map 1:a $X264 -crf 12 -maxrate 50M -bufsize 80M \
  -c:a aac -b:a 320k -ar 48000 -movflags +faststart -shortest exports/Hormozi_Comeback_60s_CLEAN_MASTER.mp4

for f in exports/*.mp4; do
  echo "== $f"; ffprobe -v error -show_entries stream=codec_name,width,height,r_frame_rate,bit_rate,sample_rate:format=duration,bit_rate -of compact "$f"
done
