# IBVAP — AI Development Rules

**Document Version:** 1.0
**Last Updated:** 2026-08-30

---

## Purpose

This document defines the mandatory rules, constraints, and conventions for all AI/ML implementation within IBVAP. Every developer (human or AI-assisted) must follow these rules when implementing, modifying, or extending AI functionality.

---

## 1. Model Replaceability

### Rule: AI models MUST be replaceable without code changes.

- Detection models (YOLOv8, YOLOv9, etc.) must be loadable via configuration.
- Model path, type, and parameters must be defined in configuration files or environment variables.
- The codebase must use an **abstraction layer** (interface/protocol) that any compatible model can implement.
- Swapping a model must require only:
  1. Placing the new model file in the models directory
  2. Updating the configuration
  3. Restarting the service (or hot-reloading if supported)

```python
# CORRECT: Model-agnostic interface
class ObjectDetector(Protocol):
    def detect(self, frame: np.ndarray) -> List[Detection]: ...

# CORRECT: Configuration-driven model loading
detector = load_detector(config.detection.model_path, config.detection.model_type)

# WRONG: Hardcoded model
from ultralytics import YOLO
model = YOLO("yolov8n.pt")  # Never hardcode model path
```

---

## 2. Modular Inference Code

### Rule: Inference code MUST be modular and self-contained.

- Each AI capability (detection, tracking, ANPR, face, behavior) must be in its own module.
- Modules must not have circular dependencies.
- Each module must be independently testable.
- Each module must be independently enable/disable per camera via configuration.

```
ai/
├── detector.py          # Object detection — standalone module
├── tracker.py           # Object tracking — standalone module
├── anpr/                # ANPR — standalone module
├── face/                # Face detection/recognition — standalone module
├── behavior_analyzer.py # Behavioral analytics — standalone module
├── night_analyzer.py    # Night analytics — standalone module
└── zone_evaluator.py    # Zone evaluation — standalone module
```

---

## 3. No Hardcoded Model Configuration

### Rule: Model configuration MUST NOT be hardcoded in source code.

All of the following must be configurable:

| Parameter | Example |
|-----------|---------|
| Model file path | `/models/yolov8n.pt` |
| Model type | `yolov8`, `yolov9`, `onnx` |
| Input size | `640x640` |
| Confidence threshold | `0.5` |
| NMS threshold | `0.45` |
| Device | `cuda:0`, `cpu` |
| Batch size | `1` |
| FPS for inference | `5` |
| Class filter | `[0, 2, 5, 7]` (COCO class IDs) |

Configuration must be loaded from:
1. Environment variables (highest priority)
2. Configuration file (YAML/JSON)
3. Database (admin-configurable settings)
4. Defaults (lowest priority, defined in code as fallback only)

---

## 4. Configurable Confidence Thresholds

### Rule: Confidence thresholds MUST be configurable per object type.

- Different object types may require different thresholds.
- Thresholds must be adjustable at runtime via the admin API.
- Default thresholds must be reasonable but clearly documented as defaults.

```yaml
# Example configuration
detection:
  thresholds:
    person: 0.5
    vehicle: 0.5
    car: 0.45
    truck: 0.45
    motorcycle: 0.4
    face: 0.6
    license_plate: 0.5
```

---

## 5. Mandatory Confidence in All Outputs

### Rule: Every AI output MUST include a confidence score.

- Detection results: confidence per detection
- Tracking: inherited detection confidence
- ANPR: plate detection confidence + OCR confidence
- Face: detection confidence + match similarity score
- Behavior: rule-trigger confidence (based on rule clarity, e.g., loitering duration vs. threshold)

No AI output may be presented without its associated confidence. This applies to API responses, database records, UI displays, and logs.

---

## 6. Separation of Detection and Business Rules

### Rule: AI detection and business logic MUST remain separate.

The AI pipeline produces **detections** (what is in the frame).
The business logic interprets detections (what the detections mean for security).

```
AI Detection Layer:
  Input: Video frame
  Output: [{object_type, bbox, confidence, track_id}]
  
  ↓ (clean boundary)
  
Business Logic Layer:
  Input: Detections + Zones + Rules + Configuration
  Output: Events (zone_entry, loitering, watchlist_match, etc.)
```

**Never** embed zone logic, alert logic, risk scoring, or business rules inside the detection or tracking code.

---

## 7. Tracking Separated from Detection

### Rule: Object tracking MUST be a separate module from object detection.

- The detector produces per-frame detections.
- The tracker consumes detections and produces tracked objects with persistent IDs.
- Tracker algorithm must be swappable (ByteTrack, SORT, DeepSORT, etc.).
- The tracker must not depend on any specific detector implementation.

```python
# CORRECT: Clean separation
detections = detector.detect(frame)        # Detector
tracked_objects = tracker.update(detections) # Tracker — separate module

# WRONG: Coupled detection and tracking
results = model.track(frame)  # Ultralytics built-in tracking — too coupled
```

Note: Using ultralytics' built-in tracking as an implementation detail inside the tracker module is acceptable, as long as the module exposes the standard `Tracker` interface.

---

## 8. AI Failure Isolation

### Rule: AI inference failures MUST NOT crash the backend.

- All AI inference calls must be wrapped in try/except.
- A failed inference for one frame must not affect subsequent frames.
- A failed inference for one camera must not affect other cameras.
- Failures must be logged with sufficient context (camera_id, frame_number, error type).
- After N consecutive failures, the AI module should enter a degraded state and alert the health monitor.

```python
# CORRECT: Isolated failure handling
try:
    detections = detector.detect(frame)
except Exception as e:
    logger.error(f"Detection failed for camera {camera_id}: {e}")
    detections = []  # Continue with empty detections
    health_monitor.report_ai_failure(camera_id, "detection", str(e))
```

---

## 9. CPU Fallback

### Rule: CPU fallback SHOULD be supported where practical.

- The platform must be functional on CPU-only hardware (with reduced performance).
- GPU acceleration must be **optional**, not required.
- Model selection should consider CPU-friendly alternatives (smaller models, ONNX runtime).
- Configuration must support explicit device selection: `cuda:0`, `cuda:1`, `cpu`.

```yaml
# CPU-optimized configuration
detection:
  model_path: "models/yolov8n.onnx"  # Nano model, ONNX format
  device: "cpu"
  inference_fps: 2  # Reduced FPS for CPU

# GPU-optimized configuration
detection:
  model_path: "models/yolov8m.pt"  # Medium model, PyTorch format
  device: "cuda:0"
  inference_fps: 10  # Higher FPS with GPU
```

---

## 10. No Claims of Perfect Accuracy

### Rule: Never claim or imply perfect detection accuracy.

- Documentation, UI, and logs must not use terms like "identified," "confirmed," or "certain."
- Use terms like "detected," "potential match," "suggested," "confidence: X%."
- All detections are probabilistic — this must be communicated to end users.
- Face recognition results are **potential matches**, not identifications.
- ANPR results are **reads** with confidence, not guaranteed accuracy.

**UI Label Guidelines:**

| WRONG | CORRECT |
|-------|---------|
| "Person Identified" | "Person Detected (87% confidence)" |
| "Face Matched: John Doe" | "Potential Match: John Doe (92% similarity) — Requires Verification" |
| "License Plate: MH-12-AB-1234" | "Plate Read: MH-12-AB-1234 (78% confidence)" |
| "Suspicious Person Detected" | "Loitering Detected: Person in Zone A for 5m 23s" |

---

## 11. Face Recognition: Human Verification Required

### Rule: Face recognition MUST support and require human verification.

- Face matches must be presented as suggestions, not confirmations.
- The UI must require an operator to explicitly confirm or dismiss each match.
- Unconfirmed matches must not be treated as positive identifications in any downstream logic.
- The system must log who confirmed/dismissed each match and when.

```
Face Match Flow:
  1. Face detected in frame
  2. Embedding generated
  3. Similarity search against enrolled faces
  4. Top matches returned with similarity scores
  5. UI displays "Potential Match" with photos side-by-side
  6. Operator clicks "Confirm Match" or "Dismiss"
  7. Decision is logged with operator ID and timestamp
```

---

## 12. Explainable Behavioral Analytics

### Rule: Behavioral detections MUST be explainable through explicit, measurable signals.

Every behavioral alert must reference the specific rule and measurements that triggered it. The system must not make subjective claims about intent, suspicion, or criminality.

**Allowed behavioral signals:**

| Behavior | Explanation Format |
|----------|--------------------|
| Loitering | "Person (Track #17) in Zone 'Gate 3' for 7m 12s (threshold: 5m)" |
| Restricted Zone | "Vehicle (Track #5) detected in restricted Zone 'No Entry'" |
| Wrong Direction | "Person (Track #22) crossed Line 'Checkpoint' in direction B→A (expected: A→B)" |
| Unusual Stop | "Vehicle (Track #8) stationary in Zone 'Highway' for 12m (threshold: 5m)" |
| Group | "5 persons detected within Zone 'Perimeter' (threshold: ≥3)" |
| Night Movement | "Person (Track #31) detected during night period (22:00–05:00) in Zone 'Border Fence'" |

**Forbidden behavioral claims:**
- "Suspicious person detected"
- "Criminal activity detected"
- "Threat detected" (unless explicitly defined by a measurable rule)
- "Abnormal behavior detected" (without explaining what is abnormal and why)

---

## 13. No UI Logic in AI Inference

### Rule: AI inference code MUST NOT contain UI logic.

- No image rendering, HTML generation, or frontend-specific formatting in AI modules.
- AI modules produce data structures (Python objects, dicts, JSON-serializable outputs).
- Bounding box drawing on frames is the **only** exception, and only in the Evidence Service (for snapshot generation), not in the AI module itself.
- Detection overlay rendering for live view is handled by the frontend, not the AI pipeline.

---

## 14. Common Detection Output Format

### Rule: All AI modules MUST output detections in the standard format.

```json
{
  "camera_id": "cam-001",
  "frame_number": 12847,
  "timestamp": "2026-08-30T14:23:17.456+05:30",
  "detections": [
    {
      "object_type": "person",
      "confidence": 0.94,
      "bbox": [120, 80, 340, 520],
      "track_id": 17,
      "metadata": {}
    },
    {
      "object_type": "car",
      "confidence": 0.87,
      "bbox": [450, 200, 780, 450],
      "track_id": 5,
      "metadata": {
        "vehicle_subtype": "sedan"
      }
    }
  ]
}
```

### Field Definitions

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `camera_id` | string | Yes | Camera identifier |
| `frame_number` | integer | Yes | Sequential frame number in the stream |
| `timestamp` | string (ISO 8601) | Yes | Frame capture timestamp with timezone |
| `detections` | array | Yes | List of detections (may be empty) |
| `detections[].object_type` | string | Yes | Detected object class (see below) |
| `detections[].confidence` | float (0.0–1.0) | Yes | Detection confidence score |
| `detections[].bbox` | array [x1, y1, x2, y2] | Yes | Bounding box in pixel coordinates |
| `detections[].track_id` | integer | Yes* | Persistent track ID (*null if tracking not yet applied) |
| `detections[].metadata` | object | No | Additional type-specific metadata |

### Standard Object Types

| Object Type | Description |
|-------------|-------------|
| `person` | Detected person |
| `vehicle` | Generic vehicle (if classification unavailable) |
| `car` | Classified as car/sedan |
| `truck` | Classified as truck |
| `bus` | Classified as bus |
| `motorcycle` | Classified as motorcycle |
| `bicycle` | Classified as bicycle |
| `auto_rickshaw` | Classified as auto-rickshaw |
| `face` | Detected face |
| `license_plate` | Detected license plate |

### Extended Metadata by Type

**ANPR Detection Metadata:**
```json
{
  "metadata": {
    "plate_text": "MH-12-AB-1234",
    "plate_confidence": 0.78,
    "plate_bbox": [460, 320, 580, 360],
    "watchlist_match": true,
    "watchlist_category": "stolen"
  }
}
```

**Face Detection Metadata:**
```json
{
  "metadata": {
    "face_quality": 0.85,
    "match_results": [
      {
        "person_id": "enrolled-042",
        "person_name": "...",
        "similarity": 0.92,
        "category": "watchlist",
        "verified": false
      }
    ]
  }
}
```

---

## 15. Performance Guidelines

| Guideline | Requirement |
|-----------|-------------|
| Model loading | Load once at startup, not per frame |
| Frame preprocessing | Minimize copies; use in-place operations where possible |
| Batch inference | Batch frames from multiple streams when GPU is available |
| Memory management | Release frame references after processing; avoid accumulating frames in memory |
| Inference timeout | Each inference call should have a timeout (default: 5 seconds); timeout = skip frame |
| Model warm-up | Run a dummy inference on startup to warm up the model |

---

## 16. Testing Requirements

| Test Type | Requirement |
|-----------|-------------|
| Unit tests | Each AI module must have unit tests with mock inputs |
| Integration tests | AI pipeline must have end-to-end test with sample video |
| Accuracy benchmarks | Detection accuracy must be measured on a standard test set |
| Performance benchmarks | Inference FPS must be measured and documented |
| Failure tests | Test behavior when model file is missing, corrupt, or incompatible |
| Configuration tests | Test behavior with various configuration values (edge cases, invalid values) |

---

## 17. Logging Requirements

All AI modules must log:

| Event | Log Level | Information |
|-------|-----------|-------------|
| Model loaded | INFO | Model path, type, device, input size |
| Inference success | DEBUG | Camera ID, frame number, detection count, inference time (ms) |
| Inference failure | ERROR | Camera ID, frame number, error type, stack trace |
| Threshold filter | DEBUG | Camera ID, detections before/after threshold filter |
| Model reload | INFO | Old model, new model, trigger |
| Performance degradation | WARNING | Camera ID, inference time exceeding target, current FPS |
| Consecutive failures | WARNING | Camera ID, failure count, last error |

---

*End of AI Rules Document*
