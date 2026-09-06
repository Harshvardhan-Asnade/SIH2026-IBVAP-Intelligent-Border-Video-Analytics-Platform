#!/bin/bash
# ==============================================================================
# IBVAP — Stop Mac Webcam RTSP Publisher
# ==============================================================================

echo "Stopping any running webcam publisher processes..."
pkill -f "ffmpeg.*avfoundation.*webcam01" 2>/dev/null || true
pkill -f "start_webcam.sh" 2>/dev/null || true
echo "Webcam publisher stopped."
