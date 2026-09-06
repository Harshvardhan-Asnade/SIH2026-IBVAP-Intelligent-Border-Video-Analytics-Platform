#!/bin/sh
# IBVAP RTSP Publisher — publishes sample videos to MediaMTX as RTSP streams.
# Falls back to synthetic test pattern if no video files exist.

set -e

MEDIAMTX_HOST="${MEDIAMTX_HOST:-mediamtx}"
MEDIAMTX_PORT="${MEDIAMTX_PORT:-8554}"
VIDEO_DIR="/videos"

# Wait for MediaMTX to be ready
echo "[publisher] Waiting for MediaMTX at ${MEDIAMTX_HOST}:${MEDIAMTX_PORT}..."
until nc -z "$MEDIAMTX_HOST" "$MEDIAMTX_PORT" 2>/dev/null; do
  sleep 1
done
echo "[publisher] MediaMTX is ready."

# Determine video sources
VIDEO1=""
VIDEO2=""

if [ -f "$VIDEO_DIR/border_day.mp4" ]; then
  VIDEO1="$VIDEO_DIR/border_day.mp4"
elif [ -f "$VIDEO_DIR/vehicle.mp4" ]; then
  VIDEO1="$VIDEO_DIR/vehicle.mp4"
fi

if [ -f "$VIDEO_DIR/border_night.mp4" ]; then
  VIDEO2="$VIDEO_DIR/border_night.mp4"
elif [ -f "$VIDEO_DIR/vehicle.mp4" ] && [ "$VIDEO1" != "$VIDEO_DIR/vehicle.mp4" ]; then
  VIDEO2="$VIDEO_DIR/vehicle.mp4"
fi

publish_file() {
  local file="$1"
  local path="$2"
  local url="rtsp://${MEDIAMTX_HOST}:${MEDIAMTX_PORT}/${path}"
  echo "[publisher] Publishing ${file} -> ${url}"
  while true; do
    ffmpeg -re -stream_loop -1 -i "$file" \
      -c copy -f rtsp \
      -rtsp_transport tcp \
      "$url" 2>/dev/null || true
    echo "[publisher] Stream ${path} ended, restarting in 2s..."
    sleep 2
  done
}

publish_testsrc() {
  local path="$1"
  local label="$2"
  local url="rtsp://${MEDIAMTX_HOST}:${MEDIAMTX_PORT}/${path}"
  echo "[publisher] No video file for ${path}, using test pattern (${label})"
  while true; do
    ffmpeg -re -f lavfi \
      -i "testsrc=size=1280x720:rate=15,drawtext=text='IBVAP ${label}':fontsize=36:fontcolor=white:x=20:y=20:shadowx=2:shadowy=2,drawtext=text='%{localtime}':fontsize=28:fontcolor=yellow:x=20:y=680:shadowx=2:shadowy=2" \
      -c:v libx264 -preset ultrafast -tune zerolatency -pix_fmt yuv420p \
      -f rtsp -rtsp_transport tcp \
      "$url" 2>/dev/null || true
    echo "[publisher] Stream ${path} ended, restarting in 2s..."
    sleep 2
  done
}

# Launch streams in background
if [ -n "$VIDEO1" ]; then
  publish_file "$VIDEO1" "bop01" &
else
  publish_testsrc "bop01" "BOP-01 SIMULATED" &
fi

if [ -n "$VIDEO2" ]; then
  publish_file "$VIDEO2" "bop02" &
else
  publish_testsrc "bop02" "BOP-02 SIMULATED" &
fi

echo "[publisher] All streams launched. Waiting..."
wait
