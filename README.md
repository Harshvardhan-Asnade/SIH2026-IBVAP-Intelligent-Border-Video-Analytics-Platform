# IBVAP — Intelligent Border Video Analytics Platform

**Problem Statement ID:** 26187

> A software-defined AI video analytics platform that transforms existing IP-based CCTV infrastructure into an intelligent border surveillance system.

---

## Overview

IBVAP is an AI-powered video analytics platform that overlays existing CCTV camera infrastructure to provide automated threat detection, object tracking, behavioral analysis, and real-time alerting — without requiring replacement of existing cameras or specialized hardware.

### What IBVAP Does

- **Ingests** RTSP video streams from existing IP cameras
- **Detects** persons, vehicles, faces, and license plates using AI models
- **Tracks** objects across frames with persistent track IDs
- **Analyzes** behavior — loitering, restricted zone intrusion, wrong-direction movement, night movement
- **Scores** risk using configurable weighted factors
- **Alerts** operators in real time with evidence (snapshots, video clips)
- **Logs** all events with full metadata for investigation and search
- **Monitors** camera health and system performance
- **Deploys** at the edge — fully operational without internet connectivity

---

## Architecture Overview

IBVAP uses a **modular monolith** architecture optimized for edge deployment.

```
CCTV (RTSP) → Stream Manager → AI Detection → Tracking → Analytics → Events → Risk → Alerts → Dashboard
```

| Layer | Technology |
|-------|-----------|
| Frontend | React + TypeScript + Vite |
| Backend | Python + FastAPI |
| AI Pipeline | YOLOv8 + ByteTrack + OpenCV |
| Database | PostgreSQL |
| Deployment | Docker + Docker Compose |

See [ARCHITECTURE.md](ARCHITECTURE.md) for full technical details.

---

## Repository Structure

```
ibvap/
├── PRD.md                 # Product Requirements Document
├── ARCHITECTURE.md        # Technical Architecture
├── DEVELOPMENT_PLAN.md    # Phased Development Plan
├── AI_RULES.md            # AI Implementation Rules
├── API_SPEC.md            # API Specification
├── README.md              # This file
│
├── backend/               # FastAPI backend (Python)
│   ├── app/
│   │   ├── api/           # REST API routes
│   │   ├── models/        # SQLAlchemy ORM models
│   │   ├── schemas/       # Pydantic schemas
│   │   ├── services/      # Business logic
│   │   └── ai/            # AI pipeline modules
│   └── tests/             # Backend tests
│
├── frontend/              # React frontend (TypeScript)
│   └── src/
│       ├── components/    # Reusable components
│       ├── pages/         # Page components
│       ├── api/           # API client
│       └── stores/        # State management
│
├── docker-compose.yml     # Container orchestration
└── data/                  # Runtime data (gitignored)
    ├── evidence/          # Snapshots and video clips
    ├── models/            # AI model weights
    └── db/                # Database files
```

---

## Documentation

| Document | Purpose |
|----------|---------|
| [PRD.md](PRD.md) | Complete product requirements with unique IDs and acceptance criteria |
| [ARCHITECTURE.md](ARCHITECTURE.md) | System architecture, tech stack, module responsibilities, data flow |
| [DEVELOPMENT_PLAN.md](DEVELOPMENT_PLAN.md) | 17-phase sequential implementation plan with dependencies |
| [AI_RULES.md](AI_RULES.md) | Mandatory rules for AI implementation (modularity, accuracy claims, formats) |
| [API_SPEC.md](API_SPEC.md) | REST API endpoints and WebSocket channels with request/response schemas |

---

## Technology Stack

### Backend
- **Python 3.11+** — Core language
- **FastAPI** — Web framework (async, WebSocket, auto-docs)
- **SQLAlchemy 2.0** — ORM (async)
- **Alembic** — Database migrations
- **PostgreSQL 15+** — Primary database
- **Pydantic v2** — Validation

### AI / Computer Vision
- **OpenCV** — Video capture and image processing
- **Ultralytics YOLOv8** — Object detection
- **ByteTrack** — Multi-object tracking
- **InsightFace** — Face detection and recognition (planned)
- **EasyOCR** — License plate OCR (planned)
- **CUDA** — Optional GPU acceleration

### Frontend
- **React 18+** — UI framework
- **TypeScript** — Type safety
- **Vite** — Build tool
- **Zustand** — State management

### Infrastructure
- **Docker** + **Docker Compose** — Containerized deployment
- **Nginx** — Reverse proxy (production)

---

## Development Philosophy

IBVAP is being developed using AI-assisted/vibe coding. The following principles are strictly enforced:

1. **Documentation is the source of truth.** All features are specified in PRD.md before implementation.
2. **Implement one feature at a time.** Sequential, tested progress.
3. **Never rewrite working modules unnecessarily.** Stability over perfection.
4. **Avoid premature microservices.** Modular monolith for MVP.
5. **Avoid unnecessary dependencies.** Every dependency must justify its inclusion.
6. **Keep interfaces stable.** API contracts and module interfaces should rarely change.
7. **Test every milestone.** No phase is complete without passing tests.
8. **Never implement unspecified features.** If it's not in the PRD, it doesn't get built.
9. **Preserve existing functionality when adding features.** Regressions are unacceptable.
10. **Prefer simple, explainable implementations.** Clarity over cleverness.
11. **Every feature must have acceptance criteria.** Defined in the PRD.
12. **Every completed phase must be testable independently.** No hidden dependencies.

---

## Current Project Status

**Status:** 📋 Planning & Documentation Complete

IBVAP is being developed incrementally. Each development phase must be completed and tested before proceeding to the next phase.

### Development Phases

| Phase | Name | Status |
|-------|------|--------|
| 0 | Foundation | ⬜ Not Started |
| 1 | Camera Management | ⬜ Not Started |
| 2 | Stream Ingestion | ⬜ Not Started |
| 3 | AI Detection | ⬜ Not Started |
| 4 | Tracking | ⬜ Not Started |
| 5 | Virtual Fence | ⬜ Not Started |
| 6 | Alerts | ⬜ Not Started |
| 7 | Events & Evidence | ⬜ Not Started |
| 8 | Dashboard | ⬜ Not Started |
| 9 | Night Analytics | ⬜ Not Started |
| 10 | ANPR | ⬜ Not Started |
| 11 | Face | ⬜ Not Started |
| 12 | Behavior | ⬜ Not Started |
| 13 | Risk Engine | ⬜ Not Started |
| 14 | Camera Health | ⬜ Not Started |
| 15 | Edge Deployment | ⬜ Not Started |
| 16 | Final Integration | ⬜ Not Started |

See [DEVELOPMENT_PLAN.md](DEVELOPMENT_PLAN.md) for detailed phase definitions.

---

## MVP Definition

The MVP must demonstrate:

1. Camera management (add, configure, activate cameras)
2. RTSP stream ingestion and processing
3. AI-powered person and vehicle detection
4. Multi-object tracking with persistent IDs
5. Virtual fence zone creation and intrusion detection
6. Real-time alert generation with severity levels
7. Event lifecycle management
8. Evidence capture (snapshots with metadata)
9. Searchable event history
10. Command-center dashboard with live monitoring
11. User authentication and role-based access
12. Single-machine deployment via Docker Compose

---

## How Development Will Proceed

1. **Phase 0 (Foundation)** sets up the project structure, Docker environment, database, and basic API skeleton.
2. Each subsequent phase adds one capability, building on previous phases.
3. Every phase has explicit acceptance criteria and tests.
4. No phase is started until its dependencies are complete.
5. AI models are treated as pluggable components — the pipeline is model-agnostic.

**Next step:** Begin Phase 0 — Foundation.

---

## License

*To be determined.*

---

*IBVAP — Intelligent Border Video Analytics Platform*
*Problem Statement ID: 26187*
