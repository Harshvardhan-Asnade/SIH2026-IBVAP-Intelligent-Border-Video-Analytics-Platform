# IBVAP — Product Requirements Document

**Document Version:** 1.0
**Problem Statement ID:** 26187
**Last Updated:** 2026-08-30

---

## 1. Product Overview

### Product Name

**IBVAP — Intelligent Border Video Analytics Platform**

### Problem Statement ID

**26187**

### Product Vision

Transform passive CCTV surveillance infrastructure along India's borders into an intelligent, automated video analytics platform that detects, tracks, classifies, and alerts on security-relevant events in real time — without requiring replacement of existing camera hardware.

### Product Mission

Deliver a software-defined AI analytics layer that sits on top of existing IP-based CCTV infrastructure, enabling border security forces to detect threats faster, reduce operator fatigue, generate actionable alerts, and maintain a searchable evidence trail — all deployable on standard computing hardware at edge locations.

### Target Users

- Border security personnel operating surveillance systems at Border Outposts (BOPs)
- Command center operators monitoring multiple border sectors
- Investigators reviewing recorded events and evidence
- System administrators managing camera infrastructure and platform configuration

### Core Value Proposition

IBVAP converts existing CCTV camera feeds into intelligent surveillance streams by applying AI-powered detection, tracking, and behavioral analytics — delivering automated alerts, risk scoring, and evidence capture without requiring specialized surveillance hardware or continuous human monitoring of every feed.

---

## 2. Problem Statement

### Limitations of Conventional CCTV Surveillance

Current border surveillance using conventional CCTV systems suffers from fundamental limitations:

1. **Continuous Human Monitoring Required:** Every camera feed requires a human operator watching it continuously. A single operator cannot effectively monitor more than 4–6 feeds simultaneously.

2. **Operator Fatigue:** Studies show vigilance drops significantly after 20–30 minutes of continuous monitoring. Critical events are frequently missed due to human attention limits.

3. **Multiple Simultaneous Feeds:** Border installations may have dozens to hundreds of cameras. There are never enough operators to watch every feed at every moment.

4. **Lack of Automated Intelligence:** Conventional DVR/NVR systems only record — they do not understand what they are recording. There is no automated detection, classification, or alerting.

5. **Expensive Specialized Hardware:** Purpose-built "smart" surveillance systems require proprietary cameras, appliances, and licenses that are prohibitively expensive at scale.

6. **Remote-Location Connectivity Constraints:** Border outposts often have limited or intermittent network connectivity. Cloud-dependent solutions are unreliable in these environments.

7. **Difficulty Searching Recorded Video:** Reviewing hours of recorded footage to find a specific event is extremely time-consuming. There is no metadata, tagging, or search capability.

8. **No Risk Assessment:** Conventional systems treat all motion equally. There is no mechanism to score risk, prioritize events, or correlate multiple signals.

---

## 3. Solution

### IBVAP as a Software-Defined AI Analytics Layer

IBVAP is a **software-defined AI video analytics platform** that overlays existing IP-based CCTV infrastructure. It does not require camera replacement. Any camera that outputs an RTSP stream can be connected.

### Core Processing Pipeline

```
CCTV Camera
    ↓
RTSP Stream Ingestion
    ↓
Video Frame Processing
    ↓
AI Detection (Person / Vehicle / Face / Plate)
    ↓
Multi-Object Tracking
    ↓
Analytics Engine (Behavior / Zone / Night)
    ↓
Event & Risk Engine
    ↓
Alert Service
    ↓
Evidence Capture (Snapshot + Clip)
    ↓
Dashboard & Notification
```

Each stage is modular and independently replaceable. Detection models can be swapped. Business rules are configurable. The platform operates locally at the edge when network connectivity is unavailable.

---

## 4. Product Goals

| # | Goal | Measure |
|---|------|---------|
| G-1 | Automate threat detection across all connected camera feeds | ≥ 85% detection rate for persons and vehicles in test scenarios |
| G-2 | Reduce operator workload | Operator monitors alerts instead of raw feeds; feed-to-operator ratio ≥ 16:1 |
| G-3 | Deliver alerts within seconds of event occurrence | End-to-end latency from frame capture to alert ≤ 5 seconds |
| G-4 | Provide searchable event history with evidence | Every alert has associated snapshot, clip, and metadata |
| G-5 | Operate on existing CCTV infrastructure | Support any RTSP-compatible IP camera without hardware modification |
| G-6 | Support edge deployment | Platform must operate fully offline at a BOP with no cloud dependency |
| G-7 | Minimize false alerts | Configurable confidence thresholds; risk scoring to prioritize genuine threats |

---

## 5. Non-Goals (MVP Exclusions)

The following are explicitly **out of scope** for the MVP:

- **Cloud-hosted SaaS deployment** — MVP targets edge/local deployment only
- **PTZ camera control** — no pan-tilt-zoom automation
- **Audio analytics** — no gunshot detection, voice recognition, or audio processing
- **Drone or aerial feed integration** — standard fixed IP cameras only
- **Thermal/IR camera-specific processing** — standard visible-spectrum cameras only
- **Cross-camera person re-identification** — tracking is per-camera in MVP
- **Automated weapon detection** — not reliable enough for production claims
- **Predictive crime analytics** — no predictive policing or crime forecasting
- **Social media or external data integration** — platform operates on video feeds only
- **Multi-site federation** — single-site deployment in MVP
- **Mobile application** — web dashboard only in MVP

---

## 6. User Personas

### Persona 1: Surveillance Operator

| Attribute | Detail |
|-----------|--------|
| **Role** | Surveillance Operator |
| **Location** | Border Outpost (BOP) monitoring room |
| **Responsibility** | Monitor camera feeds, respond to alerts, escalate threats |
| **Pain Points** | Fatigue from watching multiple feeds; missing events during shift; no automated assistance |
| **Needs** | Automated detection and alerts; easy-to-use alert dashboard; clear evidence for each event |
| **Technical Skill** | Basic — can operate a web browser and follow procedures |

### Persona 2: BOP Operator

| Attribute | Detail |
|-----------|--------|
| **Role** | BOP Shift Commander |
| **Location** | Border Outpost |
| **Responsibility** | Oversee surveillance operations, make response decisions, report to command center |
| **Pain Points** | Relies on operators to verbally report events; no consolidated threat picture; delayed awareness |
| **Needs** | Real-time threat overview; risk-prioritized alerts; event history for shift handover |
| **Technical Skill** | Basic to moderate |

### Persona 3: Command Center Operator

| Attribute | Detail |
|-----------|--------|
| **Role** | Command Center Operator |
| **Location** | Sector/regional command center |
| **Responsibility** | Monitor multiple BOPs, coordinate responses, analyze trends |
| **Pain Points** | No aggregated view across BOPs; manual reporting; no analytics |
| **Needs** | Consolidated dashboard; analytics and trends; alert correlation across cameras |
| **Technical Skill** | Moderate |

### Persona 4: Administrator

| Attribute | Detail |
|-----------|--------|
| **Role** | System Administrator |
| **Location** | Command center or IT facility |
| **Responsibility** | Configure cameras, manage users, maintain platform, configure zones and rules |
| **Pain Points** | Manual configuration across multiple systems; no unified management interface |
| **Needs** | Centralized camera management; user/role management; system health monitoring; configuration UI |
| **Technical Skill** | High — IT professional |

### Persona 5: Investigator

| Attribute | Detail |
|-----------|--------|
| **Role** | Investigation Officer |
| **Location** | Command center or headquarters |
| **Responsibility** | Review past events, gather evidence, build incident reports |
| **Pain Points** | Hours spent scrubbing through raw video; no metadata or search; evidence scattered across DVRs |
| **Needs** | Searchable event history; timestamped evidence with metadata; face/plate search; export capability |
| **Technical Skill** | Moderate |

---

## 7. Functional Requirements

### 7.1 Camera Management

#### CAM-001: Add Camera

| Field | Value |
|-------|-------|
| **ID** | CAM-001 |
| **Name** | Add Camera |
| **Description** | Administrator can add a new camera to the platform by providing camera name, RTSP URL, location (lat/lng/description), camera type, and optional grouping. The system validates the RTSP URL is reachable before saving. |
| **Priority** | MUST HAVE |
| **Acceptance Criteria** | 1. Admin can submit camera details via UI form. 2. System validates RTSP URL connectivity. 3. Camera is saved to database with status INACTIVE. 4. Camera appears in camera list. 5. Validation errors are displayed clearly. |

#### CAM-002: Edit Camera

| Field | Value |
|-------|-------|
| **ID** | CAM-002 |
| **Name** | Edit Camera |
| **Description** | Administrator can edit existing camera properties including name, RTSP URL, location, type, and group assignment. Editing RTSP URL triggers re-validation. |
| **Priority** | MUST HAVE |
| **Acceptance Criteria** | 1. Admin can modify camera fields. 2. RTSP URL change triggers re-validation. 3. Changes are persisted. 4. Active streams are notified of configuration changes. |

#### CAM-003: Delete / Deactivate Camera

| Field | Value |
|-------|-------|
| **ID** | CAM-003 |
| **Name** | Delete / Deactivate Camera |
| **Description** | Administrator can deactivate a camera (soft delete) to stop processing, or permanently delete a camera and its configuration. Deactivation stops the stream but preserves historical data. Deletion removes the camera but retains associated events/evidence. |
| **Priority** | MUST HAVE |
| **Acceptance Criteria** | 1. Admin can deactivate a camera — stream stops, status becomes DEACTIVATED. 2. Admin can delete a camera — camera removed from list. 3. Historical events and evidence for deleted cameras are retained. 4. Active stream is terminated on deactivation/deletion. |

#### CAM-004: Camera RTSP URL Configuration

| Field | Value |
|-------|-------|
| **ID** | CAM-004 |
| **Name** | Camera RTSP URL Configuration |
| **Description** | Each camera stores an RTSP URL used for stream ingestion. The system supports standard RTSP URLs with optional authentication credentials (username/password in URL or separate fields). Credentials must be stored securely. |
| **Priority** | MUST HAVE |
| **Acceptance Criteria** | 1. RTSP URL is stored per camera. 2. URL supports embedded credentials (rtsp://user:pass@host/path). 3. Credentials are encrypted at rest. 4. URL format is validated. |

#### CAM-005: Camera Status

| Field | Value |
|-------|-------|
| **ID** | CAM-005 |
| **Name** | Camera Status |
| **Description** | Each camera has a real-time status: ACTIVE (streaming and processing), INACTIVE (configured but not streaming), ERROR (stream failed), DEACTIVATED (manually disabled). Status is updated automatically based on stream health. |
| **Priority** | MUST HAVE |
| **Acceptance Criteria** | 1. Camera status is visible in camera list and detail view. 2. Status transitions are automatic based on stream state. 3. Status changes are logged. 4. Dashboard shows camera status summary. |

#### CAM-006: Camera Location

| Field | Value |
|-------|-------|
| **ID** | CAM-006 |
| **Name** | Camera Location |
| **Description** | Each camera has an associated location stored as latitude, longitude, and a human-readable description. Location is used for map display and event context. |
| **Priority** | SHOULD HAVE |
| **Acceptance Criteria** | 1. Location fields are captured during camera creation/editing. 2. Cameras with location data appear on a map view. 3. Events reference camera location. |

#### CAM-007: Camera Grouping

| Field | Value |
|-------|-------|
| **ID** | CAM-007 |
| **Name** | Camera Grouping |
| **Description** | Cameras can be assigned to groups (e.g., "BOP Alpha North Sector", "Gate 3"). Groups support filtering, bulk operations, and organized display. |
| **Priority** | SHOULD HAVE |
| **Acceptance Criteria** | 1. Admin can create, rename, and delete groups. 2. Cameras can be assigned to one or more groups. 3. Camera list can be filtered by group. 4. Dashboard supports group-level view. |

#### CAM-008: Camera Health Monitoring

| Field | Value |
|-------|-------|
| **ID** | CAM-008 |
| **Name** | Camera Health Monitoring |
| **Description** | The system monitors camera health including: stream connectivity, frame rate, frame quality (blur/darkness detection), and uptime. Health metrics are stored and displayed. Alerts are generated for camera health issues. |
| **Priority** | SHOULD HAVE |
| **Acceptance Criteria** | 1. System periodically checks camera connectivity. 2. Frame rate and quality metrics are tracked. 3. Camera uptime is calculated. 4. Health alerts are generated for connectivity loss, low frame rate, or degraded quality. 5. Health history is viewable per camera. |

---

### 7.2 Stream Ingestion

#### STR-001: RTSP Stream Connection

| Field | Value |
|-------|-------|
| **ID** | STR-001 |
| **Name** | RTSP Stream Connection |
| **Description** | The system connects to camera RTSP streams using the configured URL. Connection supports TCP and UDP transport. Failed connections are retried with exponential backoff. |
| **Priority** | MUST HAVE |
| **Acceptance Criteria** | 1. System connects to RTSP URL and receives video frames. 2. Failed connections retry automatically. 3. Retry uses exponential backoff (configurable). 4. Stream status is reported to camera status. |

#### STR-002: Frame Extraction

| Field | Value |
|-------|-------|
| **ID** | STR-002 |
| **Name** | Frame Extraction |
| **Description** | The system extracts video frames from the RTSP stream at a configurable rate (e.g., 5 FPS for analysis, independent of source FPS). Frames are decoded and passed to the AI pipeline. |
| **Priority** | MUST HAVE |
| **Acceptance Criteria** | 1. Frames are extracted at configurable FPS. 2. Frame rate is independent of source stream FPS. 3. Frames are decoded to a format suitable for AI inference (e.g., numpy array / OpenCV Mat). |

#### STR-003: Stream Lifecycle Management

| Field | Value |
|-------|-------|
| **ID** | STR-003 |
| **Name** | Stream Lifecycle Management |
| **Description** | Streams can be started, stopped, and restarted. Starting a stream for a camera begins frame extraction and AI processing. Stopping a stream terminates all processing for that camera. |
| **Priority** | MUST HAVE |
| **Acceptance Criteria** | 1. Streams can be started/stopped via API and UI. 2. Starting a stream begins the full processing pipeline. 3. Stopping a stream cleanly terminates all associated processing. 4. Resource cleanup occurs on stream stop. |

#### STR-004: Multi-Stream Support

| Field | Value |
|-------|-------|
| **ID** | STR-004 |
| **Name** | Multi-Stream Support |
| **Description** | The system supports processing multiple camera streams concurrently. The number of concurrent streams is limited by available hardware resources (CPU/GPU/memory). |
| **Priority** | MUST HAVE |
| **Acceptance Criteria** | 1. Multiple streams run concurrently. 2. System reports resource usage per stream. 3. System prevents oversubscription with configurable stream limit. |

---

### 7.3 AI Detection

#### AI-001: Person Detection

| Field | Value |
|-------|-------|
| **ID** | AI-001 |
| **Name** | Person Detection |
| **Description** | The system detects persons in video frames using an AI object detection model. Each detection includes a bounding box, confidence score, and timestamp. |
| **Priority** | MUST HAVE |
| **Acceptance Criteria** | 1. Persons are detected in video frames. 2. Each detection includes bounding box coordinates [x1, y1, x2, y2]. 3. Each detection includes a confidence score (0.0–1.0). 4. Confidence threshold is configurable. 5. Detections below threshold are discarded. |

#### AI-002: Vehicle Detection

| Field | Value |
|-------|-------|
| **ID** | AI-002 |
| **Name** | Vehicle Detection |
| **Description** | The system detects vehicles in video frames. Each detection includes bounding box, confidence, and timestamp. |
| **Priority** | MUST HAVE |
| **Acceptance Criteria** | 1. Vehicles are detected in video frames. 2. Each detection includes bounding box and confidence. 3. Confidence threshold is configurable. |

#### AI-003: Vehicle Classification

| Field | Value |
|-------|-------|
| **ID** | AI-003 |
| **Name** | Vehicle Classification |
| **Description** | Detected vehicles are classified by type: car, truck, bus, motorcycle, bicycle, auto-rickshaw, unknown. Classification is included in the detection output. |
| **Priority** | SHOULD HAVE |
| **Acceptance Criteria** | 1. Each vehicle detection includes a type classification. 2. Classification confidence is provided. 3. Unrecognized vehicles are classified as "unknown". |

#### AI-004: Detection Confidence Scores

| Field | Value |
|-------|-------|
| **ID** | AI-004 |
| **Name** | Detection Confidence Scores |
| **Description** | Every AI detection output includes a confidence score between 0.0 and 1.0 representing the model's certainty. Minimum confidence thresholds are configurable per object type. |
| **Priority** | MUST HAVE |
| **Acceptance Criteria** | 1. All detections include confidence scores. 2. Thresholds are configurable per object type. 3. Below-threshold detections are filtered. |

#### AI-005: Bounding Box Output

| Field | Value |
|-------|-------|
| **ID** | AI-005 |
| **Name** | Bounding Box Output |
| **Description** | Every detection includes pixel-coordinate bounding box in [x1, y1, x2, y2] format (top-left and bottom-right corners). Bounding boxes are used for visualization, tracking, and evidence capture. |
| **Priority** | MUST HAVE |
| **Acceptance Criteria** | 1. Bounding boxes are in [x1, y1, x2, y2] pixel format. 2. Coordinates are valid (within frame dimensions). 3. Bounding boxes are available for overlay rendering. |

#### AI-006: Detection Timestamps

| Field | Value |
|-------|-------|
| **ID** | AI-006 |
| **Name** | Detection Timestamps |
| **Description** | Every detection includes an ISO 8601 timestamp indicating when the detection occurred (frame capture time). |
| **Priority** | MUST HAVE |
| **Acceptance Criteria** | 1. Timestamps are in ISO 8601 format. 2. Timestamps reflect frame capture time, not processing time. 3. Timestamps are stored with timezone information. |

---

### 7.4 Object Tracking

#### TRK-001: Persistent Track IDs

| Field | Value |
|-------|-------|
| **ID** | TRK-001 |
| **Name** | Persistent Track IDs |
| **Description** | Each detected object is assigned a persistent track ID that remains consistent across frames while the object is visible. Track IDs are unique per camera stream. |
| **Priority** | MUST HAVE |
| **Acceptance Criteria** | 1. Same object receives the same track ID across consecutive frames. 2. Track IDs are unique within a camera stream session. 3. Track IDs are integers, incrementing per stream. |

#### TRK-002: Object Trajectory

| Field | Value |
|-------|-------|
| **ID** | TRK-002 |
| **Name** | Object Trajectory |
| **Description** | The system maintains a trajectory (sequence of positions over time) for each tracked object. Trajectories are used for behavioral analysis and visualization. |
| **Priority** | SHOULD HAVE |
| **Acceptance Criteria** | 1. Trajectory stores a sequence of (timestamp, centroid_x, centroid_y) for each track. 2. Trajectory length is configurable (max points). 3. Trajectories are available for analytics engine consumption. |

#### TRK-003: Object Entry / Exit Detection

| Field | Value |
|-------|-------|
| **ID** | TRK-003 |
| **Name** | Object Entry / Exit Detection |
| **Description** | The system detects when a tracked object enters or exits the camera's field of view. Entry and exit events are generated with timestamp, track ID, and approximate entry/exit location. |
| **Priority** | SHOULD HAVE |
| **Acceptance Criteria** | 1. Entry event is generated when a new track appears. 2. Exit event is generated when a track is lost. 3. Events include track ID, object type, and timestamp. |

#### TRK-004: Tracking Timeout

| Field | Value |
|-------|-------|
| **ID** | TRK-004 |
| **Name** | Tracking Timeout |
| **Description** | If a tracked object is not detected for a configurable number of consecutive frames (timeout), the track is terminated. A new detection in the same area after timeout creates a new track ID. |
| **Priority** | MUST HAVE |
| **Acceptance Criteria** | 1. Timeout is configurable (default: 30 frames / ~6 seconds at 5 FPS). 2. Timed-out tracks are marked as ended. 3. Exit event is generated on timeout. |

---

### 7.5 Virtual Fence / Zone Management

#### ZONE-001: Create Zone

| Field | Value |
|-------|-------|
| **ID** | ZONE-001 |
| **Name** | Create Zone |
| **Description** | Administrator can create a virtual zone on a camera's field of view. Zones are defined as polygons (sequence of vertices) or lines (two-point segments). Each zone has a name, type, and associated rules. |
| **Priority** | MUST HAVE |
| **Acceptance Criteria** | 1. Zones can be created via UI by drawing on a camera frame. 2. Polygon zones require ≥ 3 vertices. 3. Line zones require exactly 2 points. 4. Zone is saved with camera association. |

#### ZONE-002: Edit Zone

| Field | Value |
|-------|-------|
| **ID** | ZONE-002 |
| **Name** | Edit Zone |
| **Description** | Administrator can edit an existing zone's vertices, name, type, and rules. |
| **Priority** | MUST HAVE |
| **Acceptance Criteria** | 1. Zone vertices can be modified visually. 2. Zone properties can be updated. 3. Changes take effect immediately on the processing pipeline. |

#### ZONE-003: Delete Zone

| Field | Value |
|-------|-------|
| **ID** | ZONE-003 |
| **Name** | Delete Zone |
| **Description** | Administrator can delete a zone. Deletion removes zone from active processing. Historical events referencing the zone retain zone context. |
| **Priority** | MUST HAVE |
| **Acceptance Criteria** | 1. Zone can be deleted. 2. Processing pipeline stops evaluating deleted zone. 3. Historical events retain zone reference. |

#### ZONE-004: Polygon Zones

| Field | Value |
|-------|-------|
| **ID** | ZONE-004 |
| **Name** | Polygon Zone |
| **Description** | A polygon zone defines a closed area on the camera frame. Used for restricted area monitoring. Triggers events when objects enter, exit, or remain within the polygon. |
| **Priority** | MUST HAVE |
| **Acceptance Criteria** | 1. Polygon is defined by ≥ 3 vertices in pixel coordinates. 2. Point-in-polygon test determines object presence. 3. Object centroid or bounding box overlap is configurable for zone evaluation. |

#### ZONE-005: Line-Crossing Zones

| Field | Value |
|-------|-------|
| **ID** | ZONE-005 |
| **Name** | Line-Crossing Zone |
| **Description** | A line-crossing zone defines a virtual tripwire. Triggers an event when an object's trajectory crosses the line. |
| **Priority** | SHOULD HAVE |
| **Acceptance Criteria** | 1. Line is defined by two points. 2. Crossing is detected by trajectory analysis (centroid crossing the line between consecutive frames). 3. Crossing event includes direction. |

#### ZONE-006: Direction Rules

| Field | Value |
|-------|-------|
| **ID** | ZONE-006 |
| **Name** | Direction Rules |
| **Description** | Line-crossing zones can have direction rules: trigger on A→B crossing only, B→A crossing only, or both directions. Direction is defined relative to the line's normal vector. |
| **Priority** | SHOULD HAVE |
| **Acceptance Criteria** | 1. Direction rule is configurable per line zone. 2. Crossing events include detected direction. 3. Events are suppressed for non-matching direction. |

#### ZONE-007: Zone Entry Detection

| Field | Value |
|-------|-------|
| **ID** | ZONE-007 |
| **Name** | Zone Entry Detection |
| **Description** | When a tracked object enters a polygon zone, a ZONE_ENTRY event is generated including track ID, object type, zone name, and timestamp. |
| **Priority** | MUST HAVE |
| **Acceptance Criteria** | 1. Entry event fires when object centroid moves from outside to inside the polygon. 2. Event includes all required metadata. 3. Entry is detected within 1 frame of actual crossing. |

#### ZONE-008: Zone Exit Detection

| Field | Value |
|-------|-------|
| **ID** | ZONE-008 |
| **Name** | Zone Exit Detection |
| **Description** | When a tracked object exits a polygon zone, a ZONE_EXIT event is generated. |
| **Priority** | MUST HAVE |
| **Acceptance Criteria** | 1. Exit event fires when object centroid moves from inside to outside the polygon. 2. Event includes all required metadata. 3. Dwell time within zone is calculated. |

---

### 7.6 Night Analytics

#### NIGHT-001: Configurable Night Period

| Field | Value |
|-------|-------|
| **ID** | NIGHT-001 |
| **Name** | Configurable Night Period |
| **Description** | Administrators can configure the night-time period (start time, end time) per camera or globally. During night periods, the analytics engine applies night-specific detection rules and heightened sensitivity. |
| **Priority** | SHOULD HAVE |
| **Acceptance Criteria** | 1. Night period is configurable (start/end time). 2. Configuration is per-camera with global default. 3. System automatically transitions between day and night modes. |

#### NIGHT-002: Low-Light Handling

| Field | Value |
|-------|-------|
| **ID** | NIGHT-002 |
| **Name** | Low-Light Frame Enhancement |
| **Description** | During night periods or when low-light conditions are detected, the system applies frame pre-processing (histogram equalization, contrast enhancement) to improve detection accuracy. |
| **Priority** | NICE TO HAVE |
| **Acceptance Criteria** | 1. Low-light detection is automatic (based on frame brightness histogram). 2. Enhancement is applied before AI inference. 3. Enhancement can be disabled per camera. |

#### NIGHT-003: Night Person Movement Detection

| Field | Value |
|-------|-------|
| **ID** | NIGHT-003 |
| **Name** | Night Person Movement Detection |
| **Description** | Any person detected during the night period generates a NIGHT_PERSON_MOVEMENT event. This is a heightened-alert event since person movement at night in border areas is inherently suspicious. |
| **Priority** | SHOULD HAVE |
| **Acceptance Criteria** | 1. Person detections during night period generate NIGHT_PERSON_MOVEMENT events. 2. Events include all standard detection metadata. 3. Default risk score for night person movement is higher than daytime. |

#### NIGHT-004: Night Vehicle Movement Detection

| Field | Value |
|-------|-------|
| **ID** | NIGHT-004 |
| **Name** | Night Vehicle Movement Detection |
| **Description** | Any vehicle detected during the night period generates a NIGHT_VEHICLE_MOVEMENT event. |
| **Priority** | SHOULD HAVE |
| **Acceptance Criteria** | 1. Vehicle detections during night period generate NIGHT_VEHICLE_MOVEMENT events. 2. Events include vehicle type and all standard detection metadata. |

---

### 7.7 Automatic Number Plate Recognition (ANPR)

#### ANPR-001: Vehicle Detection for ANPR

| Field | Value |
|-------|-------|
| **ID** | ANPR-001 |
| **Name** | Vehicle Detection for ANPR |
| **Description** | ANPR pipeline begins with vehicle detection. Detected vehicles are cropped and passed to the plate detection stage. ANPR can be enabled/disabled per camera. |
| **Priority** | SHOULD HAVE |
| **Acceptance Criteria** | 1. ANPR is triggered on vehicle detections. 2. Vehicle crop is extracted for plate detection. 3. ANPR can be toggled per camera. |

#### ANPR-002: License Plate Detection

| Field | Value |
|-------|-------|
| **ID** | ANPR-002 |
| **Name** | License Plate Detection |
| **Description** | Within a detected vehicle crop, the system detects the license plate region. The plate region is extracted for OCR. |
| **Priority** | SHOULD HAVE |
| **Acceptance Criteria** | 1. License plate region is detected within vehicle crop. 2. Plate bounding box is provided. 3. Plate confidence score is provided. |

#### ANPR-003: License Plate OCR

| Field | Value |
|-------|-------|
| **ID** | ANPR-003 |
| **Name** | License Plate OCR |
| **Description** | The detected plate region is processed through OCR to extract the plate text. OCR supports Indian license plate formats. |
| **Priority** | SHOULD HAVE |
| **Acceptance Criteria** | 1. Plate text is extracted from plate region. 2. OCR confidence is provided. 3. Indian plate format patterns are recognized (e.g., XX-00-XX-0000). |

#### ANPR-004: Plate Confidence

| Field | Value |
|-------|-------|
| **ID** | ANPR-004 |
| **Name** | Plate Read Confidence |
| **Description** | Each ANPR read includes a confidence score. Low-confidence reads are flagged for manual review. Minimum confidence threshold is configurable. |
| **Priority** | SHOULD HAVE |
| **Acceptance Criteria** | 1. Confidence score is provided per plate read. 2. Threshold is configurable. 3. Below-threshold reads are flagged but not discarded. |

#### ANPR-005: Watchlist Matching

| Field | Value |
|-------|-------|
| **ID** | ANPR-005 |
| **Name** | Plate Watchlist Matching |
| **Description** | Recognized plate numbers are matched against a configurable watchlist. Matches generate high-priority alerts. |
| **Priority** | SHOULD HAVE |
| **Acceptance Criteria** | 1. Plates are checked against watchlist on every read. 2. Exact match generates WATCHLIST_MATCH event. 3. Partial/fuzzy match can be optionally enabled. 4. Watchlist is manageable via API/UI. |

---

### 7.8 Face Detection & Recognition

#### FACE-001: Face Detection

| Field | Value |
|-------|-------|
| **ID** | FACE-001 |
| **Name** | Face Detection |
| **Description** | The system detects faces in video frames. Each face detection includes bounding box, confidence, and quality score. Face detection can be enabled/disabled per camera. |
| **Priority** | SHOULD HAVE |
| **Acceptance Criteria** | 1. Faces are detected in video frames. 2. Each detection includes bounding box and confidence. 3. Face quality score indicates suitability for recognition (size, angle, blur). |

#### FACE-002: Enrolled Person Database

| Field | Value |
|-------|-------|
| **ID** | FACE-002 |
| **Name** | Enrolled Person Database |
| **Description** | Administrators can enroll persons of interest by uploading one or more reference photos. Each enrolled person has a name, ID, category (e.g., watchlist, VIP, known), and associated face embeddings. |
| **Priority** | SHOULD HAVE |
| **Acceptance Criteria** | 1. Person can be enrolled with name, ID, category, and reference photo(s). 2. System generates face embedding(s) from reference photos. 3. Enrolled persons are stored in the database. 4. Enrolled persons can be edited, deactivated, or deleted. |

#### FACE-003: Face Embedding Generation

| Field | Value |
|-------|-------|
| **ID** | FACE-003 |
| **Name** | Face Embedding Generation |
| **Description** | For each detected face of sufficient quality, the system generates a face embedding vector. Embeddings are used for comparison against enrolled persons. |
| **Priority** | SHOULD HAVE |
| **Acceptance Criteria** | 1. Embeddings are generated for faces meeting quality threshold. 2. Embedding model is configurable/replaceable. 3. Embedding generation does not block the detection pipeline. |

#### FACE-004: Face Matching

| Field | Value |
|-------|-------|
| **ID** | FACE-004 |
| **Name** | Face Matching |
| **Description** | Detected face embeddings are compared against enrolled person embeddings using cosine similarity. Matches above the configurable similarity threshold are reported as potential matches. |
| **Priority** | SHOULD HAVE |
| **Acceptance Criteria** | 1. Cosine similarity is computed against enrolled faces. 2. Similarity threshold is configurable. 3. Top-N matches are returned with similarity scores. 4. Results are ranked by similarity. |

#### FACE-005: Match Confidence / Similarity

| Field | Value |
|-------|-------|
| **ID** | FACE-005 |
| **Name** | Match Confidence / Similarity |
| **Description** | Each face match includes a similarity score (0.0–1.0). The system clearly communicates that face matches are **assistive** — they are potential matches that require human verification. Face recognition results are never presented as definitive identifications. |
| **Priority** | SHOULD HAVE |
| **Acceptance Criteria** | 1. Similarity score is provided for each match. 2. UI displays results as "Potential Match" — never "Identified" or "Confirmed". 3. Operator must explicitly confirm or dismiss a match. |

#### FACE-006: Unknown Face Handling

| Field | Value |
|-------|-------|
| **ID** | FACE-006 |
| **Name** | Unknown Face Handling |
| **Description** | Faces that do not match any enrolled person are logged as unknown faces. Unknown face events include the face crop, embedding, and metadata for potential future enrollment or investigation. |
| **Priority** | NICE TO HAVE |
| **Acceptance Criteria** | 1. Unknown faces are logged with face crop and metadata. 2. Unknown faces can be reviewed in the UI. 3. Unknown faces can be enrolled as new persons from the review interface. |

> **⚠️ IMPORTANT:** Face recognition in IBVAP is **assistive only**. All face matches require human verification. The system never makes autonomous identification decisions. UI and API must clearly communicate match results as "potential" or "suggested" matches.

---

### 7.9 Behavioral Analytics

#### BEH-001: Loitering Detection

| Field | Value |
|-------|-------|
| **ID** | BEH-001 |
| **Name** | Loitering Detection |
| **Description** | A person or vehicle that remains within a defined zone for longer than a configurable duration is flagged as loitering. Detection is based on track duration within zone, not on subjective behavioral interpretation. |
| **Priority** | SHOULD HAVE |
| **Acceptance Criteria** | 1. Loitering threshold (duration in seconds) is configurable per zone. 2. Loitering event is generated when threshold is exceeded. 3. Event includes track ID, zone, duration, and object type. |

#### BEH-002: Restricted Zone Presence

| Field | Value |
|-------|-------|
| **ID** | BEH-002 |
| **Name** | Restricted Zone Presence |
| **Description** | Any object detected within a zone marked as "restricted" generates an immediate alert. No time threshold is applied — presence alone triggers the event. |
| **Priority** | SHOULD HAVE |
| **Acceptance Criteria** | 1. Zones can be marked as "restricted". 2. Any detection within a restricted zone generates an event immediately. 3. Event priority is HIGH or CRITICAL. |

#### BEH-003: Wrong-Direction Movement

| Field | Value |
|-------|-------|
| **ID** | BEH-003 |
| **Name** | Wrong-Direction Movement |
| **Description** | For line-crossing zones with direction rules, an object crossing in the prohibited direction generates a wrong-direction event. |
| **Priority** | NICE TO HAVE |
| **Acceptance Criteria** | 1. Wrong-direction is determined from line zone direction rules. 2. Event includes detected direction and expected direction. 3. Works for both persons and vehicles. |

#### BEH-004: Unusual Vehicle Stop

| Field | Value |
|-------|-------|
| **ID** | BEH-004 |
| **Name** | Unusual Vehicle Stop |
| **Description** | A vehicle that becomes stationary (near-zero movement) within a zone for longer than a configurable duration is flagged. Detection is based on trajectory analysis — the vehicle's centroid displacement over time falls below threshold. |
| **Priority** | NICE TO HAVE |
| **Acceptance Criteria** | 1. Stationary threshold (max displacement in pixels over N seconds) is configurable. 2. Duration threshold is configurable. 3. Event includes vehicle type, location, and stop duration. |

#### BEH-005: Group Detection

| Field | Value |
|-------|-------|
| **ID** | BEH-005 |
| **Name** | Group Detection |
| **Description** | When more than a configurable number of persons are detected in proximity (within a radius or within the same zone), a group detection event is generated. |
| **Priority** | NICE TO HAVE |
| **Acceptance Criteria** | 1. Group size threshold is configurable (default: ≥ 3 persons). 2. Proximity is determined by centroid distance or zone co-location. 3. Event includes count, location, and track IDs. |

#### BEH-006: Night Movement (Behavioral)

| Field | Value |
|-------|-------|
| **ID** | BEH-006 |
| **Name** | Night Movement Behavioral Flag |
| **Description** | Any movement (person or vehicle) detected during the configured night period in a zone flagged for night monitoring generates a behavioral alert. This extends NIGHT-003/NIGHT-004 with zone-specific context. |
| **Priority** | SHOULD HAVE |
| **Acceptance Criteria** | 1. Zones can be flagged for night monitoring. 2. Movement during night period in flagged zones generates behavioral event. 3. Event combines night context with zone context. |

> **⚠️ IMPORTANT:** Behavioral analytics in IBVAP are based on **explicit, measurable signals** (duration, distance, count, time, zone). The system does not claim to detect "criminal behavior," "suspicious intent," or any subjective human state. Every behavioral rule is explainable by its configuration parameters.

---

### 7.10 Risk Engine

#### RISK-001: Configurable Risk Scoring

| Field | Value |
|-------|-------|
| **ID** | RISK-001 |
| **Name** | Configurable Risk Scoring |
| **Description** | Every event is assigned a risk score (0–100) calculated from configurable weighted factors. Factors include: event type, location/zone, time of day, object type, watchlist match status, behavior type, and detection confidence. |
| **Priority** | SHOULD HAVE |
| **Acceptance Criteria** | 1. Risk score is calculated for every event. 2. Factor weights are configurable by administrator. 3. Score range is 0–100. 4. Risk calculation logic is transparent and auditable. |

#### RISK-002: Risk Factor — Event Type

| Field | Value |
|-------|-------|
| **ID** | RISK-002 |
| **Name** | Risk Factor — Event Type |
| **Description** | Different event types carry different base risk weights. Example: WATCHLIST_MATCH > RESTRICTED_ZONE > LOITERING > ZONE_ENTRY. |
| **Priority** | SHOULD HAVE |
| **Acceptance Criteria** | 1. Each event type has a configurable base weight. 2. Default weights are provided. |

#### RISK-003: Risk Factor — Time of Day

| Field | Value |
|-------|-------|
| **ID** | RISK-003 |
| **Name** | Risk Factor — Time of Day |
| **Description** | Events during night periods receive a configurable risk multiplier. |
| **Priority** | SHOULD HAVE |
| **Acceptance Criteria** | 1. Night-time multiplier is configurable. 2. Night period definition is aligned with NIGHT-001. |

#### RISK-004: Risk Factor — Watchlist Match

| Field | Value |
|-------|-------|
| **ID** | RISK-004 |
| **Name** | Risk Factor — Watchlist Match |
| **Description** | Events involving a watchlist match (plate or face) receive the highest risk boost. |
| **Priority** | SHOULD HAVE |
| **Acceptance Criteria** | 1. Watchlist match applies a configurable high-weight risk factor. 2. Different watchlist categories can have different weights. |

---

### 7.11 Alerts

#### ALT-001: Alert Severity Levels

| Field | Value |
|-------|-------|
| **ID** | ALT-001 |
| **Name** | Alert Severity Levels |
| **Description** | Alerts have four severity levels: CRITICAL, HIGH, MEDIUM, LOW. Severity is determined by the risk score and configurable thresholds. |
| **Priority** | MUST HAVE |
| **Acceptance Criteria** | 1. Four severity levels are supported. 2. Risk-score-to-severity mapping is configurable. 3. Default thresholds: CRITICAL ≥ 90, HIGH ≥ 70, MEDIUM ≥ 40, LOW < 40. |

#### ALT-002: Alert Generation

| Field | Value |
|-------|-------|
| **ID** | ALT-002 |
| **Name** | Alert Generation |
| **Description** | When an event's risk score meets the alert threshold, an alert is generated and pushed to the dashboard via WebSocket. Alerts include event reference, severity, camera, zone, description, evidence, and timestamp. |
| **Priority** | MUST HAVE |
| **Acceptance Criteria** | 1. Alerts are generated from qualifying events. 2. Alerts are pushed to connected dashboards in real time. 3. Alert includes all relevant event context. |

#### ALT-003: Alert Acknowledgement

| Field | Value |
|-------|-------|
| **ID** | ALT-003 |
| **Name** | Alert Acknowledgement |
| **Description** | An operator can acknowledge an alert, indicating they have seen and are aware of it. Acknowledgement records the operator and timestamp. |
| **Priority** | MUST HAVE |
| **Acceptance Criteria** | 1. Operator can acknowledge an alert via UI. 2. Acknowledgement records operator ID and timestamp. 3. Acknowledged alerts are visually distinguished. |

#### ALT-004: Alert Resolution

| Field | Value |
|-------|-------|
| **ID** | ALT-004 |
| **Name** | Alert Resolution |
| **Description** | An operator can resolve an alert with a resolution status (false alarm, no threat, action taken, escalated) and optional notes. |
| **Priority** | MUST HAVE |
| **Acceptance Criteria** | 1. Operator can resolve an alert with status and notes. 2. Resolution is recorded with operator ID and timestamp. 3. Resolved alerts are archived but accessible. |

---

### 7.12 Events

#### EVT-001: Event Structure

| Field | Value |
|-------|-------|
| **ID** | EVT-001 |
| **Name** | Event Data Structure |
| **Description** | Every event includes: event ID, event type, camera ID, timestamp, object type, track ID, confidence, zone (if applicable), risk score, bounding box, and metadata. |
| **Priority** | MUST HAVE |
| **Acceptance Criteria** | 1. All fields are present in event records. 2. Event types are enumerated. 3. Events are persisted to the database. |

#### EVT-002: Event Lifecycle

| Field | Value |
|-------|-------|
| **ID** | EVT-002 |
| **Name** | Event Lifecycle |
| **Description** | Events progress through a lifecycle: DETECTED → ALERTED → ACKNOWLEDGED → INVESTIGATING → RESOLVED. Not all events generate alerts — only those meeting the alert threshold. |
| **Priority** | MUST HAVE |
| **Acceptance Criteria** | 1. Event status transitions follow the defined lifecycle. 2. Non-alerting events remain at DETECTED status. 3. Status transitions are logged with timestamps and operator IDs. |

#### EVT-003: Event History & Search

| Field | Value |
|-------|-------|
| **ID** | EVT-003 |
| **Name** | Event History & Search |
| **Description** | All events are stored and searchable by: time range, camera, event type, object type, zone, risk score, status, and plate/face match. |
| **Priority** | MUST HAVE |
| **Acceptance Criteria** | 1. Event history is searchable via UI and API. 2. All filter fields are supported. 3. Results are paginated. 4. Results are ordered by timestamp (newest first by default). |

---

### 7.13 Evidence

#### EVD-001: Snapshot Capture

| Field | Value |
|-------|-------|
| **ID** | EVD-001 |
| **Name** | Event Snapshot Capture |
| **Description** | When an alert-worthy event occurs, the system captures a snapshot (JPEG) of the frame with bounding box overlay. The snapshot is stored and linked to the event. |
| **Priority** | MUST HAVE |
| **Acceptance Criteria** | 1. Snapshot is captured at event time. 2. Bounding box overlay is drawn on the snapshot. 3. Snapshot is stored as JPEG. 4. Snapshot is linked to the event record. |

#### EVD-002: Short Video Clip

| Field | Value |
|-------|-------|
| **ID** | EVD-002 |
| **Name** | Event Video Clip |
| **Description** | For alert-worthy events, the system captures a short video clip (configurable duration, default 10 seconds: 5 seconds before + 5 seconds after the event). The clip is stored and linked to the event. |
| **Priority** | SHOULD HAVE |
| **Acceptance Criteria** | 1. Video clip is captured around event time. 2. Pre/post duration is configurable. 3. Clip is stored in a standard format (MP4/H.264). 4. Clip is linked to the event record. |

#### EVD-003: Evidence Metadata

| Field | Value |
|-------|-------|
| **ID** | EVD-003 |
| **Name** | Evidence Metadata |
| **Description** | All evidence includes metadata: timestamp, camera ID, camera name, camera location, event ID, event type, object type, track ID, confidence, bounding box, zone (if applicable), and file path. |
| **Priority** | MUST HAVE |
| **Acceptance Criteria** | 1. All metadata fields are present. 2. Metadata is stored alongside evidence files. 3. Metadata is searchable. |

---

### 7.14 Users & Security

#### USR-001: Authentication

| Field | Value |
|-------|-------|
| **ID** | USR-001 |
| **Name** | User Authentication |
| **Description** | Users authenticate with username and password. Sessions are managed via JWT tokens. Passwords are hashed using bcrypt. |
| **Priority** | MUST HAVE |
| **Acceptance Criteria** | 1. Users log in with username/password. 2. JWT token is issued on successful login. 3. Tokens expire after configurable duration. 4. Passwords are bcrypt-hashed. |

#### USR-002: Role-Based Access Control (RBAC)

| Field | Value |
|-------|-------|
| **ID** | USR-002 |
| **Name** | Role-Based Access Control |
| **Description** | Four roles are defined: ADMIN (full access), OPERATOR (monitor, acknowledge, resolve alerts), INVESTIGATOR (search events, view evidence, export), VIEWER (read-only dashboard access). |
| **Priority** | MUST HAVE |
| **Acceptance Criteria** | 1. Four roles are supported. 2. Permissions are enforced at API level. 3. UI elements are hidden/disabled based on role. |

#### USR-003: User Management

| Field | Value |
|-------|-------|
| **ID** | USR-003 |
| **Name** | User Management |
| **Description** | Administrators can create, edit, deactivate, and delete users. Each user has a username, role, email, and active status. |
| **Priority** | MUST HAVE |
| **Acceptance Criteria** | 1. Admin can CRUD users. 2. Users can be deactivated without deletion. 3. Role assignment is per-user. |

#### USR-004: Audit Logs

| Field | Value |
|-------|-------|
| **ID** | USR-004 |
| **Name** | Audit Logs |
| **Description** | Security-relevant actions are logged: login, logout, configuration changes, alert actions, user management actions. Audit logs include timestamp, user, action, and details. |
| **Priority** | SHOULD HAVE |
| **Acceptance Criteria** | 1. All specified actions are logged. 2. Logs are immutable (append-only). 3. Logs are searchable by time range, user, and action type. |

---

### 7.15 Administration

#### ADM-001: System Configuration

| Field | Value |
|-------|-------|
| **ID** | ADM-001 |
| **Name** | System Configuration |
| **Description** | Administrators can configure global system settings: detection thresholds, night period, risk weights, alert thresholds, retention periods, and processing parameters. |
| **Priority** | MUST HAVE |
| **Acceptance Criteria** | 1. Configuration is accessible via UI. 2. Changes take effect without system restart. 3. Configuration changes are audit-logged. |

---

### 7.16 Dashboard

#### DASH-001: Overview Dashboard

| Field | Value |
|-------|-------|
| **ID** | DASH-001 |
| **Name** | Overview Dashboard |
| **Description** | The main dashboard displays: total cameras (by status), active alerts (by severity), recent events, system health summary, and key metrics (detections/hour, alerts/hour). |
| **Priority** | MUST HAVE |
| **Acceptance Criteria** | 1. Dashboard loads within 3 seconds. 2. Displays real-time camera status counts. 3. Displays active alert counts by severity. 4. Shows recent events list. |

#### DASH-002: Live Monitoring View

| Field | Value |
|-------|-------|
| **ID** | DASH-002 |
| **Name** | Live Monitoring View |
| **Description** | Operators can view live camera feeds with AI detection overlays (bounding boxes, track IDs, zone boundaries). Supports configurable grid layout (1×1, 2×2, 3×3, 4×4). |
| **Priority** | MUST HAVE |
| **Acceptance Criteria** | 1. Live video feeds are displayed. 2. Detection overlays are rendered in real time. 3. Grid layout is selectable. 4. Individual camera can be expanded to full view. |

#### DASH-003: Camera List View

| Field | Value |
|-------|-------|
| **ID** | DASH-003 |
| **Name** | Camera List View |
| **Description** | Displays all cameras in a list/grid with status indicators, thumbnail preview, and quick actions (start/stop stream, view live, configure). Supports filtering by group and status. |
| **Priority** | MUST HAVE |
| **Acceptance Criteria** | 1. All cameras are listed with status. 2. Filtering by group and status is supported. 3. Quick actions are accessible. |

#### DASH-004: Alert Center

| Field | Value |
|-------|-------|
| **ID** | DASH-004 |
| **Name** | Alert Center |
| **Description** | Displays all active and recent alerts with severity indicators, event details, evidence preview, and action buttons (acknowledge, resolve). Supports filtering and sorting. Real-time updates via WebSocket. |
| **Priority** | MUST HAVE |
| **Acceptance Criteria** | 1. Alerts are displayed in real time. 2. Severity is visually indicated (color, icon). 3. Evidence preview is accessible. 4. Acknowledge/resolve actions are available. |

#### DASH-005: Event History

| Field | Value |
|-------|-------|
| **ID** | DASH-005 |
| **Name** | Event History View |
| **Description** | Displays historical events with search and filter capabilities. Supports timeline view and list view. |
| **Priority** | MUST HAVE |
| **Acceptance Criteria** | 1. Events are searchable by all defined filter fields. 2. Pagination is supported. 3. Event detail view is accessible. |

#### DASH-006: Event Detail View

| Field | Value |
|-------|-------|
| **ID** | DASH-006 |
| **Name** | Event Detail View |
| **Description** | Displays full event details including: all event metadata, evidence (snapshot, video clip), related events from same track, timeline, and action history. |
| **Priority** | MUST HAVE |
| **Acceptance Criteria** | 1. All event metadata is displayed. 2. Evidence is viewable inline. 3. Related events are linked. |

#### DASH-007: Analytics View

| Field | Value |
|-------|-------|
| **ID** | DASH-007 |
| **Name** | Analytics View |
| **Description** | Displays aggregated analytics: detections over time, alerts by severity over time, events by type, events by camera, peak activity hours. |
| **Priority** | NICE TO HAVE |
| **Acceptance Criteria** | 1. Charts display aggregated data over configurable time ranges. 2. Data can be filtered by camera and event type. |

#### DASH-008: Map View

| Field | Value |
|-------|-------|
| **ID** | DASH-008 |
| **Name** | Map View |
| **Description** | Displays cameras and events on a geographic map. Camera icons show status. Event markers show recent/active events. Clicking a camera opens its detail/live view. |
| **Priority** | NICE TO HAVE |
| **Acceptance Criteria** | 1. Cameras with location data appear on map. 2. Camera status is indicated by icon color. 3. Recent events are shown as markers. 4. Map supports zoom and pan. |

#### DASH-009: System Health View

| Field | Value |
|-------|-------|
| **ID** | DASH-009 |
| **Name** | System Health View |
| **Description** | Displays system health: CPU/GPU/memory usage, active streams, AI inference throughput, database size, storage usage, service status. |
| **Priority** | SHOULD HAVE |
| **Acceptance Criteria** | 1. Key metrics are displayed with update interval ≤ 30 seconds. 2. Unhealthy metrics are highlighted. 3. Historical trends are viewable. |

---

### 7.17 System & Integration

#### SYS-001: Database Persistence

| Field | Value |
|-------|-------|
| **ID** | SYS-001 |
| **Name** | Database Persistence |
| **Description** | All configuration, events, alerts, evidence metadata, users, and audit logs are persisted in a relational database (PostgreSQL). |
| **Priority** | MUST HAVE |
| **Acceptance Criteria** | 1. All data is persisted. 2. Data survives service restart. 3. Schema migrations are version-controlled. |

#### SYS-002: Evidence File Storage

| Field | Value |
|-------|-------|
| **ID** | SYS-002 |
| **Name** | Evidence File Storage |
| **Description** | Snapshot images and video clips are stored on the local filesystem with configurable storage path and retention policy. |
| **Priority** | MUST HAVE |
| **Acceptance Criteria** | 1. Evidence files are stored at configurable path. 2. Retention policy auto-deletes files older than configurable days. 3. Storage usage is monitored. |

#### INT-001: REST API

| Field | Value |
|-------|-------|
| **ID** | INT-001 |
| **Name** | REST API |
| **Description** | All platform functionality is accessible via a documented REST API. API supports JSON request/response. API requires authentication (JWT). |
| **Priority** | MUST HAVE |
| **Acceptance Criteria** | 1. API endpoints exist for all major features. 2. API is documented. 3. Authentication is enforced. 4. Error responses use standard format. |

#### INT-002: WebSocket Real-Time Updates

| Field | Value |
|-------|-------|
| **ID** | INT-002 |
| **Name** | WebSocket Real-Time Updates |
| **Description** | The platform provides WebSocket channels for real-time data: live alerts, live events, camera status changes, and live detection metadata. |
| **Priority** | MUST HAVE |
| **Acceptance Criteria** | 1. WebSocket connection requires authentication. 2. Channels deliver data in real time. 3. Reconnection is handled gracefully. |

---

## 8. Non-Functional Requirements

### 8.1 Performance

| Requirement | Target |
|-------------|--------|
| End-to-end detection latency (frame to event) | ≤ 2 seconds (GPU), ≤ 5 seconds (CPU) |
| Alert delivery latency (event to dashboard) | ≤ 1 second |
| Dashboard page load | ≤ 3 seconds |
| API response time (non-analytics) | ≤ 500ms (p95) |
| AI inference throughput (GPU) | ≥ 10 FPS per stream |
| AI inference throughput (CPU) | ≥ 2 FPS per stream |

### 8.2 Scalability

| Requirement | Target |
|-------------|--------|
| Concurrent camera streams (single GPU node) | ≥ 16 |
| Concurrent camera streams (CPU-only node) | ≥ 4 |
| Concurrent dashboard users | ≥ 20 |
| Event storage | ≥ 1 million events |

### 8.3 Reliability

| Requirement | Target |
|-------------|--------|
| Stream auto-reconnect | Automatic with exponential backoff |
| AI inference failure isolation | Failure in one stream does not affect others |
| Data persistence | All events survive service restart |
| Graceful degradation | System operates with reduced functionality on resource pressure |

### 8.4 Security

| Requirement | Target |
|-------------|--------|
| Authentication | JWT-based with configurable expiry |
| Password storage | bcrypt hash |
| API access | Authenticated and role-authorized |
| RTSP credentials | Encrypted at rest |
| Audit trail | Immutable audit log for security actions |

### 8.5 Maintainability

| Requirement | Target |
|-------------|--------|
| Code modularity | Each component independently replaceable |
| AI model swap | Model change requires only configuration update |
| Configuration | Centralized, no hardcoded values |
| Database schema | Version-controlled migrations |

### 8.6 Observability

| Requirement | Target |
|-------------|--------|
| Logging | Structured logging (JSON) with configurable levels |
| Metrics | Key metrics exposed for monitoring |
| Health checks | API endpoint for health status |

### 8.7 Offline Capability

| Requirement | Target |
|-------------|--------|
| Network dependency | None — full operation with no internet |
| Edge deployment | Single-machine deployment supported |
| Data sync | Future: event sync when connectivity is restored |

---

## 9. MVP Scope

### MUST HAVE (MVP Core)

| ID | Feature |
|----|---------|
| CAM-001 to CAM-005 | Camera CRUD and status |
| STR-001 to STR-004 | Stream ingestion and management |
| AI-001 to AI-006 | Person and vehicle detection with confidence/bbox |
| TRK-001, TRK-004 | Persistent tracking with timeout |
| ZONE-001 to ZONE-004, ZONE-007, ZONE-008 | Polygon zone CRUD with entry/exit detection |
| ALT-001 to ALT-004 | Alert generation, acknowledgement, resolution |
| EVT-001 to EVT-003 | Event lifecycle and history |
| EVD-001, EVD-003 | Snapshot capture with metadata |
| USR-001 to USR-003 | Authentication and RBAC |
| ADM-001 | System configuration |
| DASH-001 to DASH-006 | Core dashboard views |
| SYS-001, SYS-002 | Database and file storage |
| INT-001, INT-002 | REST API and WebSocket |

### SHOULD HAVE

| ID | Feature |
|----|---------|
| CAM-006 to CAM-008 | Camera location, grouping, health |
| AI-003 | Vehicle classification |
| TRK-002, TRK-003 | Trajectory and entry/exit |
| ZONE-005, ZONE-006 | Line-crossing and direction rules |
| NIGHT-001, NIGHT-003, NIGHT-004 | Night period and night movement |
| ANPR-001 to ANPR-005 | Number plate recognition |
| FACE-001 to FACE-005 | Face detection and recognition |
| BEH-001, BEH-002, BEH-006 | Loitering, restricted zone, night behavior |
| RISK-001 to RISK-004 | Risk scoring |
| EVD-002 | Video clip capture |
| USR-004 | Audit logs |
| DASH-009 | System health view |

### NICE TO HAVE

| ID | Feature |
|----|---------|
| NIGHT-002 | Low-light frame enhancement |
| FACE-006 | Unknown face handling |
| BEH-003, BEH-004, BEH-005 | Wrong direction, vehicle stop, group detection |
| DASH-007, DASH-008 | Analytics and map views |

### FUTURE

- Cross-camera person re-identification
- PTZ camera control
- Multi-site federation
- Mobile application
- Audio analytics
- Thermal/IR camera support
- Predictive analytics
- Cloud deployment option

---

## 10. Success Metrics

### Technical Metrics

| Metric | Target |
|--------|--------|
| Person detection accuracy (test set) | ≥ 85% mAP@0.5 |
| Vehicle detection accuracy (test set) | ≥ 85% mAP@0.5 |
| False positive rate (alerts) | ≤ 20% |
| End-to-end latency | ≤ 5 seconds |
| System uptime (during demo) | 100% |
| Concurrent streams supported | ≥ 4 (CPU), ≥ 16 (GPU) |

### Product Metrics

| Metric | Target |
|--------|--------|
| Alert response time improvement | ≥ 50% faster than manual monitoring |
| Feed-to-operator ratio improvement | ≥ 4× compared to manual monitoring |
| Event search time | ≤ 30 seconds to find any event from past 24 hours |
| Evidence availability | 100% of alerts have associated evidence |

---

## 11. Demo Acceptance Criteria

The MVP demo must successfully demonstrate the following end-to-end scenario:

### Scenario: Border Surveillance Demo

**Pre-conditions:**
1. At least 2 cameras are configured and streaming (can use pre-recorded RTSP streams for demo)
2. At least 1 virtual fence zone is configured on each camera
3. System is running on a single machine (edge deployment)
4. At least 2 user accounts exist (Admin, Operator)

**Demo Flow:**

1. **Login:** Operator logs into the dashboard
2. **Overview:** Dashboard shows camera status, no active alerts
3. **Live View:** Operator opens live monitoring view — sees 2 camera feeds with AI overlays
4. **Detection:** A person enters the camera field of view → system detects and tracks with bounding box and track ID
5. **Zone Intrusion:** Person crosses into the virtual fence zone → ZONE_ENTRY event is generated
6. **Alert:** Alert appears on the dashboard in real time with severity indicator
7. **Evidence:** Alert includes a snapshot of the event with bounding box overlay
8. **Acknowledge:** Operator acknowledges the alert
9. **Event History:** Operator navigates to event history → searches for the event → finds it with all metadata
10. **Resolve:** Operator resolves the alert with status and notes
11. **Vehicle Detection:** A vehicle appears in the second camera → detected and classified
12. **System Health:** Admin views system health — all services green
13. **Configuration:** Admin modifies detection confidence threshold — change takes effect

**Success:** All 13 steps complete without error. Events, alerts, and evidence are persisted and searchable.

---

*End of Product Requirements Document*
