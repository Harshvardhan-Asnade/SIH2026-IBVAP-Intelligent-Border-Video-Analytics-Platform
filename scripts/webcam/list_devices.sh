#!/bin/bash
# ==============================================================================
# IBVAP — List macOS AVFoundation Camera & Microphone Devices
# ==============================================================================

set -e

echo "========================================================"
echo "  IBVAP — macOS AVFoundation Device Discovery"
echo "========================================================"
echo ""

if ! command -v ffmpeg &> /dev/null; then
    echo "ERROR: ffmpeg is not installed or not in PATH."
    echo "Please install ffmpeg via Homebrew: brew install ffmpeg"
    exit 1
fi

echo "Querying connected camera and audio devices..."
echo "NOTE: macOS may prompt for Camera and Microphone permissions if not granted."
echo ""

# FFmpeg returns exit code 1/251 when listing devices because no output file is given
ffmpeg -f avfoundation -list_devices true -i "" 2>&1 | grep -E "(AVFoundation video devices|AVFoundation audio devices|\[[0-9]+\])" || true

echo ""
echo "========================================================"
echo "How to use the device index:"
echo "  1. Identify your webcam index under 'AVFoundation video devices' (e.g. [0] MacBook Air Camera)"
echo "  2. Run the webcam publisher: WEBCAM_DEVICE_INDEX=0 ./scripts/webcam/start_webcam.sh"
echo "========================================================"
