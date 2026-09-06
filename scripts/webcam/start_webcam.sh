#!/bin/bash
# ==============================================================================
# IBVAP — Live Mac Webcam RTSP Publisher
#
# Captures video from the Mac laptop webcam via AVFoundation and publishes an
# H.264 stream over RTSP to MediaMTX at rtsp://127.0.0.1:8554/webcam01.
# ==============================================================================

set -e

# Configuration (with defaults)
WEBCAM_DEVICE_INDEX="${WEBCAM_DEVICE_INDEX:-0}"
WEBCAM_WIDTH="${WEBCAM_WIDTH:-1280}"
WEBCAM_HEIGHT="${WEBCAM_HEIGHT:-720}"
WEBCAM_FPS="${WEBCAM_FPS:-30}"
WEBCAM_RTSP_HOST="${WEBCAM_RTSP_HOST:-127.0.0.1}"
WEBCAM_RTSP_PORT="${WEBCAM_RTSP_PORT:-8554}"
WEBCAM_RTSP_PATH="${WEBCAM_RTSP_PATH:-webcam01}"

RTSP_URL="rtsp://${WEBCAM_RTSP_HOST}:${WEBCAM_RTSP_PORT}/${WEBCAM_RTSP_PATH}"

echo "========================================================"
echo "  IBVAP — Mac Webcam RTSP Publisher"
echo "========================================================"
echo "  Webcam Device Index : ${WEBCAM_DEVICE_INDEX}"
echo "  Capture Resolution  : ${WEBCAM_WIDTH}x${WEBCAM_HEIGHT}"
echo "  Target Framerate    : ${WEBCAM_FPS} FPS"
echo "  Target RTSP URL     : ${RTSP_URL}"
echo "========================================================"
echo ""

# Verify FFmpeg is installed
if ! command -v ffmpeg &> /dev/null; then
    echo "ERROR: ffmpeg is not installed or not in PATH."
    echo "Please install ffmpeg via Homebrew: brew install ffmpeg"
    exit 1
fi

# Function to clean up on exit
cleanup() {
    echo ""
    echo "[webcam-publisher] Stopping webcam publisher..."
    kill $(jobs -p) 2>/dev/null || true
    echo "[webcam-publisher] Publisher stopped cleanly."
    exit 0
}

trap cleanup SIGINT SIGTERM EXIT

# Check if MediaMTX RTSP server is reachable
echo "[webcam-publisher] Checking MediaMTX RTSP server at ${WEBCAM_RTSP_HOST}:${WEBCAM_RTSP_PORT}..."
until nc -z -w 2 "$WEBCAM_RTSP_HOST" "$WEBCAM_RTSP_PORT" 2>/dev/null; do
    echo "[webcam-publisher] MediaMTX not reachable yet. Retrying in 2 seconds..."
    sleep 2
done
echo "[webcam-publisher] MediaMTX is reachable. Starting RTSP stream..."

# Stream publisher loop
while true; do
    echo "[webcam-publisher] Publishing live webcam to ${RTSP_URL}..."
    echo "[webcam-publisher] Press Ctrl+C to stop publishing."

    ffmpeg -f avfoundation \
        -framerate "$WEBCAM_FPS" \
        -video_size "${WEBCAM_WIDTH}x${WEBCAM_HEIGHT}" \
        -i "${WEBCAM_DEVICE_INDEX}" \
        -c:v libx264 \
        -preset ultrafast \
        -tune zerolatency \
        -pix_fmt yuv420p \
        -g 30 \
        -f rtsp \
        -rtsp_transport tcp \
        "$RTSP_URL" 2>&1 || {
            echo ""
            echo "[webcam-publisher] ⚠️  Webcam access error."
            echo "[webcam-publisher] If permissions were denied, enable Camera access in macOS:"
            echo "[webcam-publisher] 👉 System Settings -> Privacy & Security -> Camera -> Enable Terminal / IDE"
        }

    echo "[webcam-publisher] Reconnecting in 3 seconds..."
    sleep 3
done
