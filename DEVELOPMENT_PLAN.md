# IBVAP — Development Plan

**Document Version:** 1.0
**Last Updated:** 2026-08-30

---

## Overview

IBVAP is developed in **17 sequential phases** (Phase 0 through Phase 16). Each phase builds on the previous phases. **No phase may be started before its dependencies are complete and tested.**

### Phase Status Key

| Symbol | Status |
|--------|--------|
| ⬜ | Not Started |
| 🔄 | In Progress |
| ✅ | Complete |
| ❌ | Blocked |

---

## PHASE 0 — Foundation

**Status:** ⬜ Not Started

### Objective
Set up project structure, development environment, Docker configuration, database, and basic API skeleton with authentication.

### Features
- Project directory structure (backend + frontend)
- Docker Compose configuration (backend, database, frontend)
- PostgreSQL database setup with initial schema
- FastAPI application skeleton with health endpoint
- Alembic migration setup
- User model and authentication (JWT login)
- RBAC middleware
- React frontend skeleton with Vite
- Basic layout shell (navigation, placeholder pages)
- Environment configuration (.env)
- Development tooling (linting, formatting)

### Requirements Implemented
- USR-001 (Authentication)
- USR-002 (RBAC)
- USR-003 (User Management)
- SYS-001 (Database Persistence)
- INT-001 (REST API — skeleton)

### Files / Modules Expected
```
docker-compose.yml
.env.example
backend/
  Dockerfile
  requirements.txt
  alembic.ini
  alembic/versions/
  app/
    __init__.py
    main.py
    config.py
    database.py
    api/
      deps.py
      v1/
        router.py
        auth.py
        users.py
        health.py
    models/
      user.py
    schemas/
      user.py
      common.py
    services/
      user_service.py
  tests/
    conftest.py
    test_auth.py

frontend/
  Dockerfile
  package.json
  vite.config.ts
  src/
    main.tsx
    App.tsx
    api/client.ts
    pages/LoginPage.tsx
    pages/DashboardLayout.tsx
```

### Dependencies
None — this is the foundation.

### Tests
- [ ] Backend starts and `/api/v1/health` returns 200
- [ ] PostgreSQL connection is established
- [ ] Alembic migrations run successfully
- [ ] User can be created via seed script
- [ ] Login returns valid JWT
- [ ] Protected endpoints reject unauthenticated requests
- [ ] RBAC restricts endpoints by role
- [ ] Frontend builds and loads
- [ ] Frontend login page authenticates against backend
- [ ] Docker Compose brings up all services

### Acceptance Criteria
1. `docker-compose up` starts all services (backend, frontend, database).
2. Backend API documentation is accessible at `/docs`.
3. Health endpoint returns `{"status": "healthy"}`.
4. Admin user can log in and receive a JWT token.
5. Protected endpoints return 401 without a token.
6. Frontend displays login page and navigates to dashboard shell after login.

### Definition of Done
All tests pass. All services start via Docker Compose. Authentication works end-to-end from frontend to backend.

---

## PHASE 1 — Camera Management

**Status:** ⬜ Not Started

### Objective
Implement camera CRUD API and UI for managing camera configuration.

### Features
- Camera database model and migration
- Camera CRUD API endpoints
- RTSP URL validation (connectivity check)
- Camera status management
- Camera group model and API
- Camera list UI page
- Camera create/edit form UI
- Camera detail view UI

### Requirements Implemented
- CAM-001 (Add Camera)
- CAM-002 (Edit Camera)
- CAM-003 (Delete / Deactivate Camera)
- CAM-004 (RTSP URL Configuration)
- CAM-005 (Camera Status)
- CAM-006 (Camera Location)
- CAM-007 (Camera Grouping)

### Files / Modules Expected
```
backend/app/
  models/camera.py
  schemas/camera.py
  services/camera_service.py
  api/v1/cameras.py

frontend/src/
  pages/CameraListPage.tsx
  pages/CameraDetailPage.tsx
  components/CameraForm.tsx
  components/CameraCard.tsx
  api/cameras.ts
```

### Dependencies
- Phase 0 (Foundation) ✅

### Tests
- [ ] Camera CRUD API tests (create, read, update, delete)
- [ ] RTSP URL validation test (mock)
- [ ] Camera status transitions test
- [ ] Camera group CRUD tests
- [ ] Camera deactivation stops associated stream (future integration)
- [ ] Frontend camera list displays cameras
- [ ] Frontend camera form submits successfully

### Acceptance Criteria
1. Admin can create a camera with name, RTSP URL, location, and group.
2. System validates RTSP URL format (connectivity check can be mocked for development).
3. Camera appears in list with correct status.
4. Camera can be edited and changes persist.
5. Camera can be deactivated (status changes to DEACTIVATED).
6. Camera can be deleted (removed from list, historical data preserved).
7. Camera groups can be created and cameras assigned to groups.

### Definition of Done
All CRUD operations work via API and UI. Camera status is displayed correctly. Tests pass.

---

## PHASE 2 — Stream Ingestion

**Status:** ⬜ Not Started

### Objective
Implement RTSP stream connection, frame extraction, and stream lifecycle management.

### Features
- Stream Manager service
- RTSP connection using OpenCV
- Frame extraction at configurable FPS
- Stream start/stop/restart API
- Automatic reconnection with exponential backoff
- Multi-stream support with concurrency limits
- Stream status reporting to camera status
- Stream status API endpoint

### Requirements Implemented
- STR-001 (RTSP Stream Connection)
- STR-002 (Frame Extraction)
- STR-003 (Stream Lifecycle Management)
- STR-004 (Multi-Stream Support)

### Files / Modules Expected
```
backend/app/
  services/stream_service.py
  api/v1/streams.py

backend/tests/
  test_streams.py
```

### Dependencies
- Phase 0 (Foundation) ✅
- Phase 1 (Camera Management) ✅

### Tests
- [ ] Stream connects to RTSP URL (use test video file as RTSP source)
- [ ] Frames are extracted at configured FPS
- [ ] Stream can be started and stopped via API
- [ ] Stream reconnects on disconnection
- [ ] Multiple streams run concurrently
- [ ] Stream status is reflected in camera status
- [ ] Resource limits prevent oversubscription

### Acceptance Criteria
1. Starting a stream for a camera begins frame extraction.
2. Frames are extracted at the configured FPS (verified by log/counter).
3. Stopping a stream cleanly terminates frame extraction.
4. A disconnected stream retries with exponential backoff.
5. Multiple cameras can stream concurrently.
6. Camera status reflects stream state (ACTIVE when streaming, INACTIVE when stopped, ERROR on failure).

### Definition of Done
Streams connect to RTSP sources, extract frames, and report status. Reconnection works. Multi-stream concurrency works. Tests pass.

---

## PHASE 3 — AI Detection

**Status:** ⬜ Not Started

### Objective
Implement the AI detection pipeline — object detection on video frames using YOLOv8.

### Features
- Detector module with model-agnostic interface
- YOLOv8 implementation of detector interface
- Frame pre-processing module
- Configurable confidence thresholds per object type
- Detection output in standard format (see AI_RULES.md)
- Person detection
- Vehicle detection and classification
- GPU and CPU support
- Model configuration via config file
- Detection result logging

### Requirements Implemented
- AI-001 (Person Detection)
- AI-002 (Vehicle Detection)
- AI-003 (Vehicle Classification)
- AI-004 (Detection Confidence Scores)
- AI-005 (Bounding Box Output)
- AI-006 (Detection Timestamps)

### Files / Modules Expected
```
backend/app/
  ai/
    __init__.py
    pipeline.py
    frame_processor.py
    detector.py          # Interface + YOLOv8 implementation
    models/.gitkeep

backend/tests/
  test_detection.py
```

### Dependencies
- Phase 0 (Foundation) ✅
- Phase 2 (Stream Ingestion) ✅

### Tests
- [ ] Detector loads model from configuration
- [ ] Detector produces detections in standard format
- [ ] Person class is detected in test image
- [ ] Vehicle class is detected in test image
- [ ] Confidence filtering works
- [ ] Bounding boxes are in correct format [x1, y1, x2, y2]
- [ ] Timestamps are ISO 8601 with timezone
- [ ] Detector handles invalid frames gracefully (no crash)
- [ ] CPU inference works
- [ ] GPU inference works (if GPU available)

### Acceptance Criteria
1. AI pipeline processes frames from Stream Manager.
2. Persons and vehicles are detected with bounding boxes and confidence scores.
3. Detection output follows the standard format defined in AI_RULES.md.
4. Confidence thresholds are configurable and enforced.
5. The detector runs on both CPU and GPU.
6. A failed inference does not crash the pipeline.

### Definition of Done
Detection pipeline processes video frames and produces correctly formatted detection output. Works on CPU. Tests pass with sample images/video.

---

## PHASE 4 — Tracking

**Status:** ⬜ Not Started

### Objective
Implement multi-object tracking to assign persistent track IDs to detections across frames.

### Features
- Tracker module with algorithm-agnostic interface
- ByteTrack implementation
- Persistent track IDs per stream session
- Object trajectory recording
- Track entry/exit detection
- Configurable tracking timeout

### Requirements Implemented
- TRK-001 (Persistent Track IDs)
- TRK-002 (Object Trajectory)
- TRK-003 (Object Entry / Exit Detection)
- TRK-004 (Tracking Timeout)

### Files / Modules Expected
```
backend/app/
  ai/
    tracker.py           # Interface + ByteTrack implementation

backend/tests/
  test_tracking.py
```

### Dependencies
- Phase 3 (AI Detection) ✅

### Tests
- [ ] Same object receives same track ID across frames
- [ ] New objects get new track IDs
- [ ] Track IDs are unique within a stream session
- [ ] Trajectory stores position history
- [ ] Entry event is generated for new tracks
- [ ] Exit event is generated for lost tracks
- [ ] Timed-out tracks are terminated

### Acceptance Criteria
1. Detections from consecutive frames are linked with consistent track IDs.
2. Object trajectories are maintained (sequence of positions).
3. Track entry and exit are detected and reported.
4. Tracks time out after the configured number of frames without detection.

### Definition of Done
Tracker assigns stable track IDs to detections across frames. Entry/exit events are generated. Trajectory recording works. Tests pass.

---

## PHASE 5 — Virtual Fence

**Status:** ⬜ Not Started

### Objective
Implement zone (virtual fence) management and zone-based event generation.

### Features
- Zone database model and migration
- Zone CRUD API
- Polygon zone support
- Line-crossing zone support
- Zone evaluator module (point-in-polygon, line crossing)
- Zone entry/exit event generation
- Direction rules for line zones
- Zone editor UI component (draw zones on camera frame)

### Requirements Implemented
- ZONE-001 (Create Zone)
- ZONE-002 (Edit Zone)
- ZONE-003 (Delete Zone)
- ZONE-004 (Polygon Zones)
- ZONE-005 (Line-Crossing Zones)
- ZONE-006 (Direction Rules)
- ZONE-007 (Zone Entry Detection)
- ZONE-008 (Zone Exit Detection)

### Files / Modules Expected
```
backend/app/
  models/zone.py
  schemas/zone.py
  services/zone_service.py
  api/v1/zones.py
  ai/zone_evaluator.py

frontend/src/
  pages/ZoneEditorPage.tsx
  components/ZoneCanvas.tsx
  api/zones.ts

backend/tests/
  test_zones.py
```

### Dependencies
- Phase 1 (Camera Management) ✅
- Phase 4 (Tracking) ✅

### Tests
- [ ] Zone CRUD API tests
- [ ] Point-in-polygon algorithm test (various cases)
- [ ] Line-crossing detection test
- [ ] Direction detection test
- [ ] Zone entry event is generated when object enters polygon
- [ ] Zone exit event is generated when object exits polygon
- [ ] Line crossing event is generated on crossing
- [ ] UI zone editor allows drawing polygons

### Acceptance Criteria
1. Admin can create polygon and line zones on a camera frame via UI.
2. Zones can be edited and deleted.
3. When a tracked object enters a polygon zone, a ZONE_ENTRY event is generated.
4. When a tracked object exits a polygon zone, a ZONE_EXIT event is generated.
5. Line-crossing detection works with direction rules.

### Definition of Done
Zones can be created/managed via API and UI. Zone evaluator detects entry, exit, and line crossing. Events are generated correctly. Tests pass.

---

## PHASE 6 — Alerts

**Status:** ⬜ Not Started

### Objective
Implement the alert service — alert generation, severity levels, real-time delivery, acknowledgement, and resolution.

### Features
- Alert database model and migration
- Alert generation from qualifying events
- Severity level assignment (CRITICAL, HIGH, MEDIUM, LOW)
- Configurable risk-score-to-severity thresholds
- Alert API (list, detail, acknowledge, resolve)
- WebSocket alert push to dashboard
- Alert summary API

### Requirements Implemented
- ALT-001 (Alert Severity Levels)
- ALT-002 (Alert Generation)
- ALT-003 (Alert Acknowledgement)
- ALT-004 (Alert Resolution)
- INT-002 (WebSocket — alerts channel)

### Files / Modules Expected
```
backend/app/
  models/alert.py
  schemas/alert.py
  services/alert_service.py
  api/v1/alerts.py
  api/websocket.py

backend/tests/
  test_alerts.py
```

### Dependencies
- Phase 5 (Virtual Fence) ✅ — generates events that become alerts

### Tests
- [ ] Alert is generated from qualifying event
- [ ] Severity is assigned based on thresholds
- [ ] Alert can be acknowledged (records operator and timestamp)
- [ ] Alert can be resolved (with status and notes)
- [ ] Alert is pushed via WebSocket
- [ ] Alert summary returns correct counts
- [ ] Non-qualifying events do not generate alerts

### Acceptance Criteria
1. Events that meet the alert threshold generate alerts.
2. Alerts have correct severity levels.
3. Alerts are delivered to connected clients via WebSocket in real time.
4. Operators can acknowledge and resolve alerts.
5. Alert history is searchable.

### Definition of Done
Alerts are generated, delivered, acknowledged, and resolved. WebSocket push works. Tests pass.

---

## PHASE 7 — Events & Evidence

**Status:** ⬜ Not Started

### Objective
Implement comprehensive event management with lifecycle, search, and evidence capture.

### Features
- Event database model and migration (if not done in earlier phases)
- Event lifecycle management (DETECTED → ALERTED → ACKNOWLEDGED → INVESTIGATING → RESOLVED)
- Event search and filtering API
- Event detail API with related events
- Evidence capture — snapshot (JPEG with bounding box overlay)
- Evidence capture — video clip (circular buffer + clip extraction)
- Evidence storage on filesystem
- Evidence metadata storage
- Evidence retrieval API
- Event history UI page
- Event detail UI page
- Evidence viewer UI component

### Requirements Implemented
- EVT-001 (Event Structure)
- EVT-002 (Event Lifecycle)
- EVT-003 (Event History & Search)
- EVD-001 (Snapshot Capture)
- EVD-002 (Video Clip)
- EVD-003 (Evidence Metadata)
- SYS-002 (Evidence File Storage)

### Files / Modules Expected
```
backend/app/
  models/event.py
  models/evidence.py
  schemas/event.py
  schemas/evidence.py
  services/event_service.py
  services/evidence_service.py
  api/v1/events.py
  api/v1/evidence.py

frontend/src/
  pages/EventHistoryPage.tsx
  pages/EventDetailPage.tsx
  components/EventList.tsx
  components/EvidenceViewer.tsx
  api/events.ts
  api/evidence.ts

backend/tests/
  test_events.py
```

### Dependencies
- Phase 6 (Alerts) ✅

### Tests
- [ ] Event is persisted with all required fields
- [ ] Event status transitions follow lifecycle
- [ ] Event search by all filter fields works
- [ ] Pagination works
- [ ] Snapshot is captured with bounding box overlay
- [ ] Video clip is captured (if frame buffer available)
- [ ] Evidence metadata is stored and linked to event
- [ ] Evidence files are retrievable via API
- [ ] UI event history displays events with filters
- [ ] UI event detail shows full event with evidence

### Acceptance Criteria
1. All events are persisted with full metadata.
2. Event lifecycle transitions are enforced and logged.
3. Events are searchable by time, camera, type, zone, status, and risk score.
4. Alert-worthy events have snapshot evidence captured automatically.
5. Evidence snapshots include bounding box overlays.
6. Evidence is viewable via UI and API.

### Definition of Done
Events and evidence are fully managed. Search works. Snapshots are captured. UI displays events and evidence. Tests pass.

---

## PHASE 8 — Dashboard

**Status:** ⬜ Not Started

### Objective
Build the command-center dashboard with overview, live monitoring, alert center, and camera views.

### Features
- Overview dashboard page (stats, recent events, active alerts)
- Live monitoring view (camera grid with detection overlays)
- Video stream display in browser (via HLS or MJPEG)
- Real-time detection overlay rendering (bounding boxes, track IDs, zones)
- Alert center page (real-time, acknowledge/resolve actions)
- Camera list page (status indicators, quick actions)
- Camera detail page (health, configuration)
- WebSocket integration for real-time updates
- Responsive layout

### Requirements Implemented
- DASH-001 (Overview Dashboard)
- DASH-002 (Live Monitoring View)
- DASH-003 (Camera List View)
- DASH-004 (Alert Center)
- DASH-005 (Event History) — if not done in Phase 7
- DASH-006 (Event Detail View) — if not done in Phase 7

### Files / Modules Expected
```
frontend/src/
  pages/
    OverviewPage.tsx
    LiveMonitoringPage.tsx
    AlertCenterPage.tsx
  components/
    StatsCard.tsx
    AlertList.tsx
    CameraGrid.tsx
    VideoPlayer.tsx
    DetectionOverlay.tsx
    ZoneOverlay.tsx
  hooks/
    useWebSocket.ts
    useAlerts.ts
  stores/
    alertStore.ts
    cameraStore.ts
```

### Dependencies
- Phase 7 (Events & Evidence) ✅

### Tests
- [ ] Overview page loads with correct stats
- [ ] Live monitoring displays video feed (test with sample video)
- [ ] Detection overlays render correctly
- [ ] Alert center updates in real time via WebSocket
- [ ] Acknowledge/resolve actions work from alert center
- [ ] Camera list displays all cameras with correct status
- [ ] Responsive layout works on common screen sizes

### Acceptance Criteria
1. Dashboard overview shows camera counts by status, active alerts by severity, and recent events.
2. Live monitoring displays camera feeds in configurable grid (1×1 to 4×4).
3. Detection bounding boxes and track IDs are rendered as overlays on live feed.
4. Zone boundaries are rendered on live feed.
5. Alert center shows real-time alerts with acknowledge/resolve actions.
6. Dashboard updates in real time without page refresh.

### Definition of Done
Dashboard is functional with overview, live monitoring, alert center, and camera views. Real-time updates work via WebSocket. The demo scenario can be visually demonstrated. Tests pass.

---

## PHASE 9 — Night Analytics

**Status:** ⬜ Not Started

### Objective
Implement night-time detection analytics with configurable night periods and heightened alerting.

### Features
- Night period configuration (per-camera and global)
- Night mode detection (time-based)
- Night person movement event generation
- Night vehicle movement event generation
- Low-light frame enhancement (optional)
- Night-specific risk multiplier integration

### Requirements Implemented
- NIGHT-001 (Configurable Night Period)
- NIGHT-002 (Low-Light Handling) — optional
- NIGHT-003 (Night Person Movement Detection)
- NIGHT-004 (Night Vehicle Movement Detection)

### Files / Modules Expected
```
backend/app/
  ai/night_analyzer.py
  
backend/tests/
  test_night_analytics.py
```

### Dependencies
- Phase 3 (AI Detection) ✅
- Phase 4 (Tracking) ✅
- Phase 6 (Alerts) ✅

### Tests
- [ ] Night period configuration works
- [ ] Detections during night period generate NIGHT_PERSON_MOVEMENT events
- [ ] Detections during night period generate NIGHT_VEHICLE_MOVEMENT events
- [ ] Detections during day period do NOT generate night events
- [ ] Night risk multiplier applies to night events

### Acceptance Criteria
1. Night period is configurable per camera and globally.
2. Person detections during night period generate NIGHT_PERSON_MOVEMENT events.
3. Vehicle detections during night period generate NIGHT_VEHICLE_MOVEMENT events.
4. Night events carry elevated risk scores.

### Definition of Done
Night analyzer correctly identifies night periods and generates appropriate events. Tests pass.

---

## PHASE 10 — ANPR

**Status:** ⬜ Not Started

### Objective
Implement Automatic Number Plate Recognition — plate detection, OCR, and watchlist matching.

### Features
- ANPR pipeline (vehicle crop → plate detection → OCR)
- Plate detection model (YOLOv8 fine-tuned or separate model)
- OCR module (EasyOCR or PaddleOCR)
- Indian plate format support
- Plate confidence scoring
- Plate watchlist database and API
- Watchlist matching on each plate read
- PLATE_READ and WATCHLIST_PLATE_MATCH events

### Requirements Implemented
- ANPR-001 (Vehicle Detection for ANPR)
- ANPR-002 (License Plate Detection)
- ANPR-003 (License Plate OCR)
- ANPR-004 (Plate Confidence)
- ANPR-005 (Watchlist Matching)

### Files / Modules Expected
```
backend/app/
  ai/anpr/
    __init__.py
    plate_detector.py
    plate_ocr.py
  models/watchlist.py
  schemas/watchlist.py
  services/watchlist_service.py
  api/v1/watchlists.py

backend/tests/
  test_anpr.py
```

### Dependencies
- Phase 3 (AI Detection) ✅
- Phase 7 (Events & Evidence) ✅

### Tests
- [ ] Plate region is detected in vehicle crop
- [ ] OCR extracts plate text
- [ ] Indian plate format is recognized
- [ ] Plate confidence is provided
- [ ] Watchlist CRUD works
- [ ] Watchlist match generates event
- [ ] Non-matching plates generate PLATE_READ events only
- [ ] Low-confidence reads are flagged

### Acceptance Criteria
1. License plates are detected in vehicle crops.
2. OCR extracts plate text with confidence score.
3. Plates are checked against the watchlist.
4. Watchlist matches generate high-priority events.
5. ANPR can be enabled/disabled per camera.

### Definition of Done
ANPR pipeline detects plates, reads text, and matches against watchlist. Tests pass with sample plate images.

---

## PHASE 11 — Face Detection & Recognition

**Status:** ⬜ Not Started

### Objective
Implement face detection, embedding generation, person enrollment, and assistive face matching.

### Features
- Face detection module
- Face embedding generation
- Enrolled person database and API
- Face matching (cosine similarity against enrolled faces)
- Match confidence/similarity scoring
- Human verification workflow (UI for confirm/dismiss)
- Unknown face logging
- FACE_DETECTED and FACE_MATCH events

### Requirements Implemented
- FACE-001 (Face Detection)
- FACE-002 (Enrolled Person Database)
- FACE-003 (Face Embedding Generation)
- FACE-004 (Face Matching)
- FACE-005 (Match Confidence / Similarity)
- FACE-006 (Unknown Face Handling)

### Files / Modules Expected
```
backend/app/
  ai/face/
    __init__.py
    face_detector.py
    face_recognizer.py
  models/enrolled_face.py
  schemas/person.py
  services/person_service.py
  api/v1/persons.py

frontend/src/
  pages/PersonEnrollmentPage.tsx
  components/FaceMatchReview.tsx

backend/tests/
  test_face.py
```

### Dependencies
- Phase 3 (AI Detection) ✅
- Phase 7 (Events & Evidence) ✅

### Tests
- [ ] Faces are detected in test images
- [ ] Face embeddings are generated
- [ ] Person can be enrolled with reference photos
- [ ] Face matching returns top-N matches with similarity
- [ ] Matches above threshold generate FACE_MATCH events
- [ ] UI displays "Potential Match" — never "Identified"
- [ ] Operator can confirm or dismiss match
- [ ] Unknown faces are logged

### Acceptance Criteria
1. Faces are detected in video frames with confidence scores.
2. Persons can be enrolled with reference photos.
3. Detected faces are compared against enrolled persons.
4. Matches are presented as "Potential Match" with similarity score.
5. Operator must explicitly verify each match.
6. Face recognition is clearly communicated as assistive, not definitive.

### Definition of Done
Face pipeline detects, embeds, matches, and requires verification. All UI labels use "Potential Match." Tests pass.

---

## PHASE 12 — Behavioral Analytics

**Status:** ⬜ Not Started

### Objective
Implement rule-based behavioral detection — loitering, restricted zone, wrong direction, unusual stop, group detection.

### Features
- Behavior analyzer module
- Loitering detection (duration in zone)
- Restricted zone presence detection
- Wrong-direction movement detection
- Unusual vehicle stop detection
- Group detection (N persons in proximity)
- Night movement behavioral events (zone-specific)
- Explainable behavior descriptions

### Requirements Implemented
- BEH-001 (Loitering Detection)
- BEH-002 (Restricted Zone Presence)
- BEH-003 (Wrong-Direction Movement)
- BEH-004 (Unusual Vehicle Stop)
- BEH-005 (Group Detection)
- BEH-006 (Night Movement Behavioral Flag)

### Files / Modules Expected
```
backend/app/
  ai/behavior_analyzer.py

backend/tests/
  test_behavior.py
```

### Dependencies
- Phase 4 (Tracking) ✅ — trajectory data required
- Phase 5 (Virtual Fence) ✅ — zone data required
- Phase 9 (Night Analytics) ✅ — night period data required

### Tests
- [ ] Loitering detected when dwell time exceeds threshold
- [ ] Restricted zone generates immediate event
- [ ] Wrong direction detected on line crossing
- [ ] Unusual vehicle stop detected
- [ ] Group detection fires when threshold exceeded
- [ ] Behavior descriptions are explainable (include rule parameters)
- [ ] No subjective/vague behavior descriptions

### Acceptance Criteria
1. Loitering is detected based on configurable duration thresholds.
2. Restricted zone presence triggers immediate events.
3. All behavior events include explainable descriptions with specific measurements.
4. No behavioral event uses subjective language (per AI_RULES.md).

### Definition of Done
All specified behaviors are detected with explainable descriptions. Tests pass.

---

## PHASE 13 — Risk Engine

**Status:** ⬜ Not Started

### Objective
Implement configurable risk scoring for all events.

### Features
- Risk scoring module
- Configurable factor weights (event type, time, zone, object type, watchlist, behavior, confidence)
- Score calculation (0–100)
- Risk score persistence on events
- Risk-to-severity mapping for alerts
- Admin UI for weight configuration

### Requirements Implemented
- RISK-001 (Configurable Risk Scoring)
- RISK-002 (Risk Factor — Event Type)
- RISK-003 (Risk Factor — Time of Day)
- RISK-004 (Risk Factor — Watchlist Match)

### Files / Modules Expected
```
backend/app/
  services/risk_engine.py

frontend/src/
  pages/RiskConfigPage.tsx

backend/tests/
  test_risk_engine.py
```

### Dependencies
- Phase 6 (Alerts) ✅
- Phase 7 (Events & Evidence) ✅

### Tests
- [ ] Risk score is calculated for every event
- [ ] Factor weights are configurable
- [ ] Watchlist match events receive highest scores
- [ ] Night-time events receive multiplied scores
- [ ] Score range is 0–100
- [ ] Risk score determines alert severity correctly

### Acceptance Criteria
1. Every event receives a risk score (0–100).
2. Factor weights are configurable by the administrator.
3. Risk scores drive alert severity assignment.
4. Score calculation is transparent and auditable.

### Definition of Done
Risk engine scores all events. Weights are configurable. Scoring drives alert severity. Tests pass.

---

## PHASE 14 — Camera Health Monitoring

**Status:** ⬜ Not Started

### Objective
Implement camera health monitoring — connectivity, frame rate, quality, and health alerts.

### Features
- Camera health metrics collection
- Stream connectivity monitoring
- Frame rate monitoring
- Frame quality assessment (optional: blur/darkness detection)
- Camera uptime tracking
- Health alerts (CAMERA_OFFLINE, CAMERA_DEGRADED)
- System health dashboard view
- Health API endpoint

### Requirements Implemented
- CAM-008 (Camera Health Monitoring)
- DASH-009 (System Health View)

### Files / Modules Expected
```
backend/app/
  services/health_service.py
  api/v1/health.py (extended)

frontend/src/
  pages/SystemHealthPage.tsx
  components/HealthMetrics.tsx

backend/tests/
  test_health.py
```

### Dependencies
- Phase 2 (Stream Ingestion) ✅
- Phase 6 (Alerts) ✅

### Tests
- [ ] Camera connectivity is monitored
- [ ] Frame rate metrics are collected
- [ ] Camera uptime is tracked
- [ ] CAMERA_OFFLINE event is generated on stream loss
- [ ] Health API returns correct metrics
- [ ] System health page displays metrics

### Acceptance Criteria
1. Camera health metrics (connectivity, FPS, uptime) are tracked.
2. Camera offline events are generated when stream connection is lost.
3. System health dashboard displays CPU, memory, GPU, storage, and stream metrics.
4. Health alerts are generated for degraded conditions.

### Definition of Done
Health monitoring collects and displays metrics. Health alerts are generated. System health dashboard works. Tests pass.

---

## PHASE 15 — Edge Deployment

**Status:** ⬜ Not Started

### Objective
Optimize for edge deployment — single-machine deployment, offline operation, resource management.

### Features
- Docker Compose production configuration
- Nginx reverse proxy configuration
- SSL/TLS support (self-signed for edge)
- Environment-based configuration
- Resource limit configuration
- Storage retention management
- Startup scripts and systemd service (optional)
- Deployment documentation
- Offline operation verification

### Requirements Implemented
- SYS-002 (Evidence File Storage — retention)
- Edge deployment requirements from PRD

### Files / Modules Expected
```
docker-compose.prod.yml
nginx/
  nginx.conf
  ssl/
scripts/
  setup.sh
  start.sh
  backup.sh
DEPLOYMENT.md
```

### Dependencies
- Phase 14 (Camera Health) ✅ — all core features complete

### Tests
- [ ] Production Docker Compose starts all services
- [ ] Nginx serves frontend and proxies API
- [ ] Platform operates without internet connectivity
- [ ] Storage retention deletes old evidence
- [ ] Resource limits are enforced
- [ ] Platform restarts cleanly after power cycle

### Acceptance Criteria
1. `docker-compose -f docker-compose.prod.yml up` deploys the full platform.
2. Platform operates fully offline.
3. Evidence retention automatically manages storage.
4. Deployment is documented step-by-step.

### Definition of Done
Platform deploys on a single edge machine via Docker Compose. Operates offline. Deployment documented. Tests pass.

---

## PHASE 16 — Final Integration & Demo

**Status:** ⬜ Not Started

### Objective
End-to-end integration testing, performance optimization, and demo preparation.

### Features
- End-to-end integration test (full pipeline)
- Performance optimization (inference throughput, API response time)
- Demo scenario setup (pre-recorded RTSP streams)
- Demo script documentation
- Bug fixes from integration testing
- Analytics view (DASH-007) and map view (DASH-008) — if time permits
- Audit log implementation (USR-004) — if not done earlier
- Final documentation updates
- Configuration UI (ADM-001) — consolidated

### Requirements Implemented
- DASH-007 (Analytics View) — if time permits
- DASH-008 (Map View) — if time permits
- USR-004 (Audit Logs)
- ADM-001 (System Configuration) — consolidated

### Files / Modules Expected
```
backend/tests/
  test_integration.py   # End-to-end test

docs/
  DEMO_SCRIPT.md

frontend/src/
  pages/AnalyticsPage.tsx      # Optional
  pages/MapViewPage.tsx        # Optional
  pages/ConfigurationPage.tsx
```

### Dependencies
- All previous phases (0–15) ✅

### Tests
- [ ] Full demo scenario passes end-to-end (see PRD Demo Acceptance Criteria)
- [ ] All 13 demo steps complete without error
- [ ] Performance targets are met (latency, FPS)
- [ ] No critical bugs remaining
- [ ] API documentation is complete and accurate

### Acceptance Criteria
1. The demo scenario defined in PRD.md Section 11 passes completely.
2. All events, alerts, and evidence are persisted and searchable.
3. End-to-end latency is ≤ 5 seconds.
4. Platform handles ≥ 4 concurrent streams on CPU.
5. No critical or high-severity bugs.

### Definition of Done
Demo scenario runs successfully. Performance targets met. Documentation complete. Platform is demo-ready.

---

## Phase Dependencies Graph

```
Phase 0: Foundation
    │
    ├── Phase 1: Camera Management
    │       │
    │       ├── Phase 2: Stream Ingestion
    │       │       │
    │       │       ├── Phase 3: AI Detection
    │       │       │       │
    │       │       │       ├── Phase 4: Tracking
    │       │       │       │       │
    │       │       │       │       ├── Phase 5: Virtual Fence ──────────┐
    │       │       │       │       │       │                            │
    │       │       │       │       │       ├── Phase 6: Alerts          │
    │       │       │       │       │       │       │                    │
    │       │       │       │       │       │       ├── Phase 7: Events  │
    │       │       │       │       │       │       │       │            │
    │       │       │       │       │       │       │       └── Phase 8: Dashboard
    │       │       │       │       │       │       │
    │       │       │       │       │       │       ├── Phase 13: Risk Engine
    │       │       │       │       │       │       │
    │       │       │       │       │       │       └── Phase 14: Camera Health
    │       │       │       │       │       │
    │       │       │       │       │       └── Phase 12: Behavior ◄─────┘
    │       │       │       │       │
    │       │       │       │       └── Phase 9: Night Analytics
    │       │       │       │
    │       │       │       ├── Phase 10: ANPR
    │       │       │       │
    │       │       │       └── Phase 11: Face
    │       │       │
    │       │       └── Phase 14: Camera Health
    │       │
    │       └── Phase 5: Virtual Fence
    │
    └── Phase 15: Edge Deployment (after all core phases)
            │
            └── Phase 16: Final Integration (after all phases)
```

---

## Development Rules (Recap)

1. **Documentation is the source of truth.** Follow PRD.md.
2. **Implement one phase at a time.** Sequential progress.
3. **Never rewrite working modules unnecessarily.**
4. **Avoid premature microservices.** Modular monolith.
5. **Avoid unnecessary dependencies.**
6. **Keep interfaces stable.**
7. **Test every milestone.**
8. **Never implement unspecified features.**
9. **Preserve existing functionality when adding features.**
10. **Prefer simple, explainable implementations.**
11. **Every feature must have acceptance criteria.**
12. **Every completed phase must be testable independently.**

---

*End of Development Plan*
