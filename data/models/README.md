# IBVAP AI Models Directory

This directory stores deep learning model weights used by the IBVAP AI Perception Pipeline.

## Default Model

By default, IBVAP uses **YOLO26 Nano** (`yolo26n.pt`) for real-time person and vehicle detection on both CPU and GPU.

| Model File | Description | Recommended Device |
|---|---|---|
| `yolo26n.pt` | YOLO26 Nano (lightweight, high FPS) | CPU / Low-power Edge |
| `yolo26s.pt` | YOLO26 Small (balanced speed & accuracy) | CPU / Entry GPU |
| `yolo26m.pt` | YOLO26 Medium (high accuracy) | NVIDIA CUDA GPU |

## Setup Instructions

1. **Automatic Download (Default)**:
   When running in development, if no model file is found at `AI_MODEL_PATH`, IBVAP can automatically download `yolo26n.pt` on first startup.

2. **Manual Placement**:
   You can place your pre-downloaded `.pt` or `.onnx` model file directly in this directory:
   ```bash
   # Example:
   cp /path/to/yolo26n.pt data/models/
   ```

3. **Configuration**:
   Update your `.env` file or environment variables:
   ```env
   AI_MODEL_PATH=data/models/yolo26n.pt
   AI_DEVICE=cpu
   AI_CONFIDENCE_THRESHOLD=0.40
   ```
