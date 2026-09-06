# IBVAP — Technical Architecture

**Document Version:** 1.0
**Last Updated:** 2026-08-30

---

## 1. Architecture Overview

IBVAP follows a **modular monolith** architecture for the MVP. All backend services run within a single deployable unit, but are internally organized as independent modules with clean interfaces. This approach avoids the operational complexity of microservices while maintaining the ability to extract services later if needed.

### High-Level Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│                        IBVAP Platform                               │
│                                                                     │
│  ┌──────────────┐    ┌──────────────────────────────────────────┐   │
│  │   Frontend    │    │              Backend                     │   │
│  │   (React)     │◄──►│                                          │   │
│  │               │    │  ┌────────────┐  ┌───────────────────┐  │   │
│  │  Dashboard    │    │  │  REST API   │  │  WebSocket Server │  │   │
│  │  Live View    │    │  │  (FastAPI)  │  │                   │  │   │
│  │  Alert Center │    │  └─────┬──────┘  └────────┬──────────┘  │   │
│  │  Event History│    │        │                   │              │   │
│  │  Config UI    │    │  ┌─────▼───────────────────▼──────────┐  │   │
│  └──────────────┘    │  │         Core Services                │  │   │
│                      │  │                                      │  │   │
│                      │  │  Camera Manager  │  Stream Manager   │  │   │
│                      │  │  Zone Manager    │  User Service     │  │   │
│                      │  │  Alert Service   │  Event Service    │  │   │
│                      │  │  Evidence Service │  Config Service  │  │   │
│                      │  │  Risk Engine     │  Health Monitor   │  │   │
│                      │  └─────────┬────────────────────────────┘  │   │
│                      │            │                                │   │
│                      │  ┌─────────▼────────────────────────────┐  │   │
│                      │  │         AI Pipeline                   │  │   │
│                      │  │                                       │  │   │
│                      │  │  Frame Processor → Detector           │  │   │
│                      │  │  → Tracker → Analytics Engine         │  │   │
│                      │  │  → ANPR Module → Face Module          │  │   │
│                      │  └─────────┬─────────────────────────────┘  │   │
│                      │            │                                │   │
│                      │  ┌─────────▼────────────────────────────┐  │   │
│                      │  │         Data Layer                    │  │   │
│                      │  │                                       │  │   │
│                      │  │  PostgreSQL │ File Storage (Evidence) │  │   │
│                      │  └──────────────────────────────────────┘  │   │
│                      └──────────────────────────────────────────────┘   │
│                                                                     │
│  ┌──────────────────────────────────────────────────────────────┐   │
│  │                    External                                   │   │
│  │  CCTV Cameras (RTSP) ──► Stream Manager                      │   │
│  └──────────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────────┘
```

### Data Flow Pipeline

```
CCTV Camera
    │
    ▼ RTSP Stream
Stream Manager
    │
    ▼ Raw Frames (configurable FPS)
Frame Processor
    │
    ▼ Preprocessed Frames
AI Detector (YOLOv8/v9)
    │
    ▼ Detections [{bbox, class, confidence}]
Object Tracker (ByteTrack/SORT)
    │
    ▼ Tracked Objects [{bbox, class, confidence, track_id, trajectory}]
Analytics Engine
    │
    ├──► Zone Evaluator ──► Zone Events
    ├──► Night Analyzer ──► Night Events
    ├──► Behavior Analyzer ──► Behavior Events
    ├──► ANPR Module ──► Plate Events
    └──► Face Module ──► Face Events
    │
    ▼ Events
Event Service
    │
    ▼ Events with Risk Scores
Risk Engine
    │
    ▼ Scored Events
Alert Service
    │
    ├──► Evidence Service (snapshot/clip capture)
    ├──► WebSocket (real-time push to dashboard)
    └──► Database (persistence)
```

---

## 2. Technology Stack

### Frontend

| Component | Technology | Rationale |
|-----------|-----------|-----------|
| Framework | **React 18+** with **Vite** | Fast development, rich ecosystem, component model |
| Language | **TypeScript** | Type safety, better developer experience |
| State Management | **Zustand** or **React Context** | Lightweight, avoids Redux complexity for MVP |
| UI Components | **Shadcn/ui** + custom components | Modern, accessible, customizable |
| Styling | **Tailwind CSS** | Rapid UI development, consistent design |
| Charts | **Recharts** or **Chart.js** | Simple, React-native charting |
| Maps | **Leaflet** + **React-Leaflet** | Open-source, no API key required, offline-capable |
| WebSocket Client | **Native WebSocket API** | No dependency needed |
| Video Display | **JSMpeg** or **HLS.js** | Browser-compatible video stream playback |
| HTTP Client | **Axios** or **fetch** | API communication |

### Backend

| Component | Technology | Rationale |
|-----------|-----------|-----------|
| Framework | **FastAPI** (Python) | Async support, auto-documentation, WebSocket support, Python AI ecosystem |
| Language | **Python 3.11+** | AI/ML ecosystem (OpenCV, PyTorch, ultralytics) |
| ASGI Server | **Uvicorn** | High-performance async server |
| ORM | **SQLAlchemy 2.0** (async) | Mature, type-safe, migration support |
| Migrations | **Alembic** | Version-controlled schema migrations |
| Authentication | **python-jose** (JWT) + **passlib** (bcrypt) | Standard JWT auth |
| Validation | **Pydantic v2** | Request/response validation (built into FastAPI) |
| Task Queue | **In-process asyncio** (MVP) | Avoid external dependencies; upgrade to Celery later if needed |
| WebSocket | **FastAPI WebSocket** | Built-in, no extra dependency |

### AI / Computer Vision

| Component | Technology | Rationale |
|-----------|-----------|-----------|
| Video Capture | **OpenCV** (cv2) | Industry standard, RTSP support |
| Object Detection | **Ultralytics YOLOv8** | State-of-art, easy to use, supports CPU and GPU |
| Object Tracking | **ByteTrack** or **Bot-SORT** (via ultralytics) | Included with ultralytics, strong multi-object tracking |
| Face Detection | **InsightFace** or **MediaPipe** | Open-source, good accuracy |
| Face Recognition | **InsightFace** (ArcFace embeddings) | Open-source, strong accuracy, embedding-based |
| ANPR - Plate Detection | **YOLOv8** (custom/fine-tuned) | Consistent with detection pipeline |
| ANPR - OCR | **EasyOCR** or **PaddleOCR** | Open-source, supports multiple languages |
| GPU Acceleration | **CUDA** (optional) | NVIDIA GPU support via PyTorch |
| CPU Fallback | **OpenCV DNN** / **ONNX Runtime** | CPU inference when GPU unavailable |

### Database

| Component | Technology | Rationale |
|-----------|-----------|-----------|
| Primary Database | **PostgreSQL 15+** | Robust, supports JSON, full-text search, spatial queries |
| Connection Pool | **asyncpg** (via SQLAlchemy async) | High-performance async PostgreSQL driver |

### Storage

| Component | Technology | Rationale |
|-----------|-----------|-----------|
| Evidence Storage | **Local filesystem** | Simple, no external dependency, edge-compatible |
| Storage Format | JPEG (snapshots), MP4 (clips) | Standard, widely supported |

### Infrastructure

| Component | Technology | Rationale |
|-----------|-----------|-----------|
| Containerization | **Docker** + **Docker Compose** | Reproducible deployment, easy edge deployment |
| Reverse Proxy | **Nginx** (optional, for production) | Static file serving, SSL termination |

---

## 3. Module Responsibilities

### 3.1 Frontend (React Application)

**Responsibility:** User interface for monitoring, configuration, investigation, and administration.

**Key Components:**
- **Dashboard Layout** — Main application shell with navigation
- **Overview Page** — Summary statistics, active alerts, recent events
- **Live Monitoring** — Camera grid with real-time detection overlays
- **Camera Management** — CRUD interface for cameras
- **Zone Editor** — Visual zone creation/editing on camera frames
- **Alert Center** — Real-time alert feed with acknowledge/resolve actions
- **Event History** — Searchable, filterable event list with detail view
- **Evidence Viewer** — Snapshot and video clip viewing
- **User Management** — Admin interface for user CRUD
- **System Configuration** — Settings management
- **System Health** — Resource and service status monitoring

**Communication:**
- REST API for CRUD operations and data retrieval
- WebSocket for real-time updates (alerts, events, camera status)

---

### 3.2 REST API Layer (FastAPI)

**Responsibility:** HTTP API serving all frontend and external integration needs. Handles authentication, authorization, request validation, and response formatting.

**Key Responsibilities:**
- Route requests to appropriate service modules
- Enforce JWT authentication on all protected endpoints
- Enforce RBAC permissions per endpoint
- Validate requests via Pydantic models
- Return standardized JSON responses and error formats
- Serve OpenAPI documentation

---

### 3.3 WebSocket Server

**Responsibility:** Real-time bidirectional communication with connected dashboard clients.

**Channels:**
| Channel | Data | Direction |
|---------|------|-----------|
| `alerts` | New alerts, alert status changes | Server → Client |
| `events` | New events (filtered by subscription) | Server → Client |
| `camera_status` | Camera status changes | Server → Client |
| `detections` | Live detection metadata for selected camera | Server → Client |

**Key Responsibilities:**
- Manage client connections and subscriptions
- Authenticate WebSocket connections via token
- Broadcast events to subscribed clients
- Handle reconnection gracefully

---

### 3.4 Camera Manager

**Responsibility:** CRUD operations for camera configuration. Manages camera lifecycle and metadata.

**Key Responsibilities:**
- Create, read, update, delete cameras
- Validate RTSP URL connectivity
- Manage camera groups
- Store camera location data
- Track camera status transitions
- Notify Stream Manager of configuration changes

---

### 3.5 Stream Manager

**Responsibility:** Manages RTSP stream connections and frame extraction. Controls the lifecycle of video processing pipelines.

**Key Responsibilities:**
- Connect to RTSP streams using OpenCV
- Extract frames at configurable FPS
- Manage stream lifecycle (start, stop, restart)
- Handle reconnection with exponential backoff
- Report stream status to Camera Manager
- Feed frames to the AI Pipeline
- Track resource usage per stream
- Enforce concurrent stream limits

**Design:**
- Each stream runs as an async task / thread
- Frame buffer to decouple capture from processing
- Configurable frame skip to manage processing load

---

### 3.6 AI Pipeline

**Responsibility:** Processes video frames through detection, tracking, and specialized AI modules.

**Sub-modules:**

#### Frame Processor
- Receives raw frames from Stream Manager
- Applies pre-processing (resize, normalize, night enhancement)
- Passes processed frames to Detector

#### Detector
- Runs object detection model (YOLOv8)
- Returns detections: [{class, bbox, confidence}]
- Supports configurable confidence thresholds per class
- Model is loaded once and shared across streams (with batching if GPU available)

#### Tracker
- Assigns persistent track IDs to detections
- Maintains trajectories
- Detects track entry/exit
- Handles track timeout

#### Analytics Engine
- **Zone Evaluator:** Tests tracked objects against configured zones. Generates zone entry/exit events.
- **Night Analyzer:** Checks time-of-day rules. Generates night movement events.
- **Behavior Analyzer:** Evaluates behavioral rules (loitering duration, restricted presence, wrong direction). Generates behavior events.
- **ANPR Module:** Crops vehicles, detects plates, runs OCR, matches watchlist.
- **Face Module:** Detects faces, generates embeddings, matches against enrolled persons.

**Design Principles:**
- Detector is model-agnostic — swappable via configuration
- Tracker is algorithm-agnostic — swappable via configuration
- Each analytics sub-module is independently enable/disable per camera
- AI failures are caught and logged — never crash the pipeline
- All AI outputs include confidence scores

---

### 3.7 Event Service

**Responsibility:** Creates, stores, and manages event lifecycle.

**Key Responsibilities:**
- Receive events from Analytics Engine
- Assign event IDs and timestamps
- Persist events to database
- Manage event lifecycle (DETECTED → ALERTED → ACKNOWLEDGED → INVESTIGATING → RESOLVED)
- Provide event search and filtering
- Notify Risk Engine for scoring
- Notify Alert Service for qualifying events

---

### 3.8 Risk Engine

**Responsibility:** Calculates risk scores for events based on configurable weighted factors.

**Key Responsibilities:**
- Score events on a 0–100 scale
- Apply configurable weights for: event type, time of day, zone, object type, watchlist match, behavior type, confidence
- Support administrator-configurable weight profiles
- Provide transparent score breakdown

---

### 3.9 Alert Service

**Responsibility:** Generates, manages, and distributes alerts.

**Key Responsibilities:**
- Generate alerts from events that meet threshold
- Assign severity (CRITICAL, HIGH, MEDIUM, LOW)
- Push alerts to WebSocket for real-time delivery
- Manage alert lifecycle (acknowledge, resolve)
- Trigger evidence capture on alert generation
- Store alerts in database

---

### 3.10 Evidence Service

**Responsibility:** Captures and stores event evidence.

**Key Responsibilities:**
- Capture snapshot (JPEG with bounding box overlay)
- Capture short video clip (pre/post event buffer)
- Store files to configurable filesystem path
- Link evidence to events
- Manage storage retention policy
- Provide evidence retrieval API

**Design:**
- Frame buffer maintained per stream for clip capture (N seconds circular buffer)
- Snapshots are rendered from the detection frame with overlay
- Files stored in structured directory: `evidence/{camera_id}/{date}/{event_id}/`

---

### 3.11 User Service

**Responsibility:** Authentication, authorization, and user management.

**Key Responsibilities:**
- User CRUD (admin only)
- Login / JWT token generation
- Password hashing (bcrypt)
- Role management (ADMIN, OPERATOR, INVESTIGATOR, VIEWER)
- Session management
- Audit logging for security actions

---

### 3.12 Configuration Service

**Responsibility:** Centralized management of system configuration.

**Key Responsibilities:**
- Store/retrieve global and per-camera configuration
- Detection thresholds, night periods, risk weights, alert thresholds
- Configuration change notifications to affected services
- Configuration validation
- Audit logging for changes

---

### 3.13 Health Monitor

**Responsibility:** Monitor system health and camera health.

**Key Responsibilities:**
- Track CPU, GPU, memory, disk usage
- Monitor camera stream health (connectivity, frame rate, quality)
- Monitor AI inference throughput
- Track database and storage metrics
- Expose health API endpoint
- Generate health alerts

---

## 4. Data Architecture

### 4.1 Database Schema (Conceptual)

```
┌──────────────┐     ┌──────────────┐     ┌──────────────┐
│   cameras    │     │    zones     │     │    users     │
├──────────────┤     ├──────────────┤     ├──────────────┤
│ id           │     │ id           │     │ id           │
│ name         │     │ camera_id    │──┐  │ username     │
│ rtsp_url     │──┐  │ name         │  │  │ password_hash│
│ location_lat │  │  │ type         │  │  │ role         │
│ location_lng │  │  │ vertices     │  │  │ active       │
│ location_desc│  │  │ rules        │  │  └──────────────┘
│ group_id     │  │  │ active       │  │
│ status       │  │  └──────────────┘  │
│ config       │  │                    │
│ active       │  │  ┌──────────────┐  │
└──────────────┘  │  │   events     │  │
                  │  ├──────────────┤  │
┌──────────────┐  ├──│ camera_id    │  │
│ camera_groups│  │  │ zone_id      │──┘
├──────────────┤  │  │ event_type   │
│ id           │  │  │ object_type  │
│ name         │  │  │ track_id     │
└──────────────┘  │  │ confidence   │
                  │  │ bbox         │
                  │  │ risk_score   │
                  │  │ status       │
                  │  │ timestamp    │
                  │  │ metadata     │
                  │  └──────┬───────┘
                  │         │
                  │  ┌──────▼───────┐     ┌──────────────┐
                  │  │   alerts     │     │  evidence     │
                  │  ├──────────────┤     ├──────────────┤
                  │  │ event_id     │     │ event_id     │
                  │  │ severity     │     │ type         │
                  │  │ status       │     │ file_path    │
                  │  │ acknowledged │     │ metadata     │
                  │  │ resolved_by  │     │ timestamp    │
                  │  │ resolution   │     └──────────────┘
                  │  └──────────────┘
                  │
                  │  ┌──────────────┐     ┌──────────────┐
                  │  │  watchlist    │     │enrolled_faces│
                  │  │  _plates     │     ├──────────────┤
                  │  ├──────────────┤     │ id           │
                  │  │ plate_number │     │ person_name  │
                  │  │ category     │     │ category     │
                  │  │ description  │     │ embedding    │
                  │  └──────────────┘     │ reference_img│
                  │                       └──────────────┘
                  │
                  │  ┌──────────────┐
                  └──│  audit_logs  │
                     ├──────────────┤
                     │ user_id      │
                     │ action       │
                     │ details      │
                     │ timestamp    │
                     └──────────────┘
```

### 4.2 Key Data Flows

#### Detection to Alert Flow
1. Frame captured → Detector produces detections
2. Detections → Tracker assigns track IDs
3. Tracked objects → Analytics Engine evaluates rules
4. Rule violations → Event Service creates events
5. Events → Risk Engine scores events
6. Scored events → Alert Service generates alerts (if threshold met)
7. Alerts → Evidence Service captures snapshot/clip
8. Alerts → WebSocket pushes to dashboard
9. All data → Database persists

#### Configuration Change Flow
1. Admin changes configuration via API
2. API validates and persists configuration
3. Configuration Service notifies affected modules
4. Modules reload configuration without restart
5. Change is audit-logged

---

## 5. Deployment Architecture

### 5.1 Docker Compose (MVP)

```yaml
# Conceptual — actual docker-compose.yml will be created in Phase 0
services:
  frontend:
    # React app served by Nginx
    # Ports: 80 (HTTP)

  backend:
    # FastAPI application
    # Ports: 8000 (API + WebSocket)
    # Volumes: evidence storage, model files

  database:
    # PostgreSQL
    # Ports: 5432 (internal only)
    # Volumes: data persistence

  # Optional for development:
  # pgadmin for database management
```

### 5.2 Edge Deployment

For edge deployment at a BOP:

```
┌────────────────────────────────────┐
│         Edge Server (BOP)          │
│                                    │
│  Docker Compose                    │
│  ├── Frontend (Nginx)       :80    │
│  ├── Backend (FastAPI)      :8000  │
│  └── PostgreSQL             :5432  │
│                                    │
│  Local Network                     │
│  ├── Camera 1 (RTSP)              │
│  ├── Camera 2 (RTSP)              │
│  ├── Camera N (RTSP)              │
│  └── Operator Workstation          │
│                                    │
│  Storage                           │
│  └── /data/evidence/               │
│                                    │
│  GPU (optional)                    │
│  └── NVIDIA GPU for inference      │
└────────────────────────────────────┘
```

**Requirements:**
- Single machine with Docker and Docker Compose
- No internet connectivity required
- GPU optional (NVIDIA with CUDA for better performance)
- Minimum: 8 CPU cores, 16 GB RAM, 500 GB storage
- Recommended: 16 CPU cores, 32 GB RAM, NVIDIA GPU (RTX 3060+), 1 TB SSD

### 5.3 Network Architecture

```
┌─────────────────────────────────────────────┐
│                Local Network                 │
│                                              │
│  ┌──────┐  ┌──────┐  ┌──────┐              │
│  │Cam 1 │  │Cam 2 │  │Cam N │   RTSP       │
│  └──┬───┘  └──┬───┘  └──┬───┘              │
│     │         │         │                    │
│     └─────────┼─────────┘                    │
│               │                              │
│        ┌──────▼──────┐                       │
│        │ Edge Server │                       │
│        │ (IBVAP)     │                       │
│        └──────┬──────┘                       │
│               │ HTTP/WS                      │
│        ┌──────▼──────┐                       │
│        │ Operator    │                       │
│        │ Workstation │                       │
│        └─────────────┘                       │
└─────────────────────────────────────────────┘
```

---

## 6. API Architecture

### 6.1 REST API Design

- **Base URL:** `/api/v1/`
- **Authentication:** JWT Bearer token in Authorization header
- **Content Type:** `application/json`
- **Error Format:** Standardized error response with code, message, and details

```json
{
  "error": {
    "code": "CAMERA_NOT_FOUND",
    "message": "Camera with ID 'cam-123' not found",
    "details": {}
  }
}
```

### 6.2 WebSocket Architecture

- **Endpoint:** `/ws`
- **Authentication:** Token passed as query parameter or first message
- **Protocol:** JSON messages with type-based routing

```json
{
  "type": "alert",
  "data": {
    "alert_id": "...",
    "severity": "CRITICAL",
    "event": { ... },
    "evidence": { ... }
  }
}
```

---

## 7. Security Architecture

### 7.1 Authentication Flow

```
Client                          Server
  │                               │
  │  POST /api/v1/auth/login      │
  │  {username, password}         │
  │──────────────────────────────►│
  │                               │  Validate credentials
  │                               │  Generate JWT
  │  200 {access_token, role}     │
  │◄──────────────────────────────│
  │                               │
  │  GET /api/v1/cameras          │
  │  Authorization: Bearer <jwt>  │
  │──────────────────────────────►│
  │                               │  Validate JWT
  │                               │  Check role permissions
  │  200 {cameras: [...]}         │
  │◄──────────────────────────────│
```

### 7.2 Authorization Matrix

| Resource | ADMIN | OPERATOR | INVESTIGATOR | VIEWER |
|----------|-------|----------|--------------|--------|
| Camera CRUD | ✅ | ❌ | ❌ | ❌ |
| Stream Control | ✅ | ✅ | ❌ | ❌ |
| Zone CRUD | ✅ | ❌ | ❌ | ❌ |
| View Live Feed | ✅ | ✅ | ✅ | ✅ |
| View Alerts | ✅ | ✅ | ✅ | ✅ |
| Acknowledge Alerts | ✅ | ✅ | ❌ | ❌ |
| Resolve Alerts | ✅ | ✅ | ❌ | ❌ |
| Search Events | ✅ | ✅ | ✅ | ✅ |
| View Evidence | ✅ | ✅ | ✅ | ✅ |
| Export Evidence | ✅ | ❌ | ✅ | ❌ |
| User Management | ✅ | ❌ | ❌ | ❌ |
| System Config | ✅ | ❌ | ❌ | ❌ |
| Watchlist Management | ✅ | ❌ | ✅ | ❌ |
| Face Enrollment | ✅ | ❌ | ✅ | ❌ |
| View Audit Logs | ✅ | ❌ | ❌ | ❌ |

---

## 8. Module Communication

### Internal Communication Pattern

All modules communicate through **direct function calls** within the monolith (no message queues in MVP). Modules expose service classes with well-defined interfaces.

```python
# Conceptual interface pattern
class DetectionService:
    def detect(self, frame: np.ndarray) -> List[Detection]: ...

class TrackerService:
    def update(self, detections: List[Detection]) -> List[TrackedObject]: ...

class EventService:
    def create_event(self, event: EventCreate) -> Event: ...

class AlertService:
    def evaluate_and_alert(self, event: Event) -> Optional[Alert]: ...
```

### Event-Driven Internal Bus (Future)

For future scalability, an internal event bus can be introduced to decouple modules:

```
Producer (Analytics Engine)
    │
    ▼
Internal Event Bus (in-process pub/sub)
    │
    ├──► Event Service (subscriber)
    ├──► Alert Service (subscriber)
    └──► Evidence Service (subscriber)
```

This is not needed for MVP but the interface design should accommodate it.

---

## 9. Directory Structure (Planned)

```
ibvap/
├── docker-compose.yml
├── .env.example
├── README.md
├── PRD.md
├── ARCHITECTURE.md
├── DEVELOPMENT_PLAN.md
├── AI_RULES.md
├── API_SPEC.md
│
├── backend/
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── alembic.ini
│   ├── alembic/
│   │   └── versions/
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py                  # FastAPI application entry point
│   │   ├── config.py                # Configuration management
│   │   ├── database.py              # Database connection and session
│   │   │
│   │   ├── api/                     # API routes
│   │   │   ├── __init__.py
│   │   │   ├── deps.py              # Common dependencies (auth, db session)
│   │   │   ├── v1/
│   │   │   │   ├── __init__.py
│   │   │   │   ├── router.py        # V1 API router aggregation
│   │   │   │   ├── cameras.py
│   │   │   │   ├── streams.py
│   │   │   │   ├── zones.py
│   │   │   │   ├── events.py
│   │   │   │   ├── alerts.py
│   │   │   │   ├── evidence.py
│   │   │   │   ├── users.py
│   │   │   │   ├── auth.py
│   │   │   │   ├── watchlists.py
│   │   │   │   ├── persons.py
│   │   │   │   ├── analytics.py
│   │   │   │   ├── config.py
│   │   │   │   └── health.py
│   │   │   └── websocket.py         # WebSocket handler
│   │   │
│   │   ├── models/                  # SQLAlchemy ORM models
│   │   │   ├── __init__.py
│   │   │   ├── camera.py
│   │   │   ├── zone.py
│   │   │   ├── event.py
│   │   │   ├── alert.py
│   │   │   ├── evidence.py
│   │   │   ├── user.py
│   │   │   ├── watchlist.py
│   │   │   ├── enrolled_face.py
│   │   │   └── audit_log.py
│   │   │
│   │   ├── schemas/                 # Pydantic schemas
│   │   │   ├── __init__.py
│   │   │   ├── camera.py
│   │   │   ├── zone.py
│   │   │   ├── event.py
│   │   │   ├── alert.py
│   │   │   ├── evidence.py
│   │   │   ├── user.py
│   │   │   ├── detection.py
│   │   │   └── common.py
│   │   │
│   │   ├── services/                # Business logic services
│   │   │   ├── __init__.py
│   │   │   ├── camera_service.py
│   │   │   ├── stream_service.py
│   │   │   ├── zone_service.py
│   │   │   ├── event_service.py
│   │   │   ├── alert_service.py
│   │   │   ├── evidence_service.py
│   │   │   ├── user_service.py
│   │   │   ├── risk_engine.py
│   │   │   ├── config_service.py
│   │   │   └── health_service.py
│   │   │
│   │   └── ai/                      # AI pipeline
│   │       ├── __init__.py
│   │       ├── pipeline.py          # Main AI pipeline orchestrator
│   │       ├── frame_processor.py   # Frame pre-processing
│   │       ├── detector.py          # Object detection (model-agnostic interface)
│   │       ├── tracker.py           # Object tracking (algorithm-agnostic interface)
│   │       ├── analytics_engine.py  # Analytics orchestrator
│   │       ├── zone_evaluator.py    # Zone entry/exit evaluation
│   │       ├── night_analyzer.py    # Night-time analysis
│   │       ├── behavior_analyzer.py # Behavioral analytics
│   │       ├── anpr/
│   │       │   ├── __init__.py
│   │       │   ├── plate_detector.py
│   │       │   └── plate_ocr.py
│   │       ├── face/
│   │       │   ├── __init__.py
│   │       │   ├── face_detector.py
│   │       │   └── face_recognizer.py
│   │       └── models/              # Model weights and configs
│   │           └── .gitkeep
│   │
│   └── tests/
│       ├── __init__.py
│       ├── conftest.py
│       ├── test_cameras.py
│       ├── test_streams.py
│       ├── test_detection.py
│       ├── test_tracking.py
│       ├── test_zones.py
│       ├── test_events.py
│       ├── test_alerts.py
│       └── test_auth.py
│
├── frontend/
│   ├── Dockerfile
│   ├── package.json
│   ├── tsconfig.json
│   ├── vite.config.ts
│   ├── index.html
│   ├── public/
│   └── src/
│       ├── main.tsx
│       ├── App.tsx
│       ├── api/                     # API client
│       ├── components/              # Reusable components
│       ├── pages/                   # Page components
│       ├── hooks/                   # Custom hooks
│       ├── stores/                  # State management
│       ├── types/                   # TypeScript types
│       ├── utils/                   # Utility functions
│       └── styles/                  # CSS/Tailwind
│
└── data/                            # Runtime data (gitignored)
    ├── evidence/
    ├── models/
    └── db/
```

---

## 10. Key Design Decisions

### Decision 1: Modular Monolith over Microservices

**Choice:** Single deployable backend with modular internal structure.
**Rationale:** Edge deployment at BOPs requires minimal operational complexity. A single Docker Compose stack is far easier to deploy, monitor, and debug than distributed microservices. The modular internal structure allows future extraction if needed.

### Decision 2: Python Backend over Go/Node.js

**Choice:** Python with FastAPI.
**Rationale:** The AI/ML ecosystem (PyTorch, OpenCV, ultralytics, InsightFace) is overwhelmingly Python-native. Using Python for the entire backend avoids cross-language communication overhead and simplifies the development workflow.

### Decision 3: PostgreSQL over MongoDB/SQLite

**Choice:** PostgreSQL.
**Rationale:** Relational data model suits the structured event/alert/evidence relationships. PostgreSQL supports JSONB for flexible metadata, PostGIS for spatial queries (map view), and has excellent performance characteristics. SQLite is insufficient for concurrent writes from multiple streams.

### Decision 4: Filesystem Evidence Storage over Object Storage

**Choice:** Local filesystem with structured directories.
**Rationale:** Edge deployment has no access to S3 or similar services. Local filesystem is simple, fast, and requires no additional infrastructure. Structured directory naming (`evidence/{camera_id}/{date}/{event_id}/`) provides natural organization.

### Decision 5: In-Process Async over Message Queues

**Choice:** Python asyncio and threading for concurrency.
**Rationale:** Avoiding RabbitMQ/Redis/Kafka reduces operational complexity for edge deployment. Python's asyncio with thread pools handles the MVP's concurrency needs. This can be upgraded to a message queue if scale demands it.

---

*End of Architecture Document*
