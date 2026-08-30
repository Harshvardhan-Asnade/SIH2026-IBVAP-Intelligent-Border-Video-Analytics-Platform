# IBVAP — API Specification

**Document Version:** 1.0
**Last Updated:** 2026-08-30
**Base URL:** `/api/v1`

---

## Overview

All API endpoints require JWT authentication unless otherwise noted. Requests and responses use `application/json` content type.

### Authentication Header

```
Authorization: Bearer <jwt_token>
```

### Standard Error Response

All error responses follow this format:

```json
{
  "error": {
    "code": "ERROR_CODE",
    "message": "Human-readable error description",
    "details": {}
  }
}
```

### Standard HTTP Status Codes

| Code | Meaning |
|------|---------|
| 200 | Success |
| 201 | Created |
| 204 | No Content (successful deletion) |
| 400 | Bad Request (validation error) |
| 401 | Unauthorized (missing/invalid token) |
| 403 | Forbidden (insufficient role) |
| 404 | Not Found |
| 409 | Conflict (duplicate resource) |
| 422 | Unprocessable Entity |
| 500 | Internal Server Error |

### Pagination

List endpoints support pagination:

```
GET /api/v1/events?page=1&page_size=50
```

Paginated responses:

```json
{
  "items": [...],
  "total": 1234,
  "page": 1,
  "page_size": 50,
  "total_pages": 25
}
```

---

## 1. Authentication

### POST `/auth/login`

**Purpose:** Authenticate user and obtain JWT token.
**Auth Required:** No

**Request:**
```json
{
  "username": "operator1",
  "password": "securepassword"
}
```

**Response (200):**
```json
{
  "access_token": "eyJhbGciOi...",
  "token_type": "bearer",
  "expires_in": 28800,
  "user": {
    "id": "usr-001",
    "username": "operator1",
    "role": "OPERATOR",
    "email": "operator1@bop.gov.in"
  }
}
```

**Error (401):**
```json
{
  "error": {
    "code": "INVALID_CREDENTIALS",
    "message": "Invalid username or password"
  }
}
```

---

### POST `/auth/refresh`

**Purpose:** Refresh an expiring JWT token.
**Auth Required:** Yes

**Response (200):**
```json
{
  "access_token": "eyJhbGciOi...",
  "token_type": "bearer",
  "expires_in": 28800
}
```

---

### POST `/auth/logout`

**Purpose:** Invalidate the current token.
**Auth Required:** Yes

**Response (204):** No content.

---

## 2. Cameras

### GET `/cameras`

**Purpose:** List all cameras.
**Auth Required:** Yes (all roles)
**Query Parameters:**

| Param | Type | Description |
|-------|------|-------------|
| `status` | string | Filter by status: ACTIVE, INACTIVE, ERROR, DEACTIVATED |
| `group_id` | string | Filter by camera group |
| `page` | int | Page number (default: 1) |
| `page_size` | int | Items per page (default: 50) |

**Response (200):**
```json
{
  "items": [
    {
      "id": "cam-001",
      "name": "BOP Alpha Gate 1",
      "rtsp_url": "rtsp://***@192.168.1.100:554/stream1",
      "status": "ACTIVE",
      "location": {
        "latitude": 26.8467,
        "longitude": 80.9462,
        "description": "Main gate, north-facing"
      },
      "group": {
        "id": "grp-001",
        "name": "BOP Alpha North"
      },
      "config": {
        "inference_fps": 5,
        "detection_enabled": true,
        "anpr_enabled": false,
        "face_enabled": false
      },
      "created_at": "2026-08-30T10:00:00+05:30",
      "updated_at": "2026-08-30T10:00:00+05:30"
    }
  ],
  "total": 12,
  "page": 1,
  "page_size": 50,
  "total_pages": 1
}
```

---

### GET `/cameras/{camera_id}`

**Purpose:** Get camera details.
**Auth Required:** Yes (all roles)

**Response (200):**
```json
{
  "id": "cam-001",
  "name": "BOP Alpha Gate 1",
  "rtsp_url": "rtsp://***@192.168.1.100:554/stream1",
  "status": "ACTIVE",
  "location": {
    "latitude": 26.8467,
    "longitude": 80.9462,
    "description": "Main gate, north-facing"
  },
  "group": {
    "id": "grp-001",
    "name": "BOP Alpha North"
  },
  "config": {
    "inference_fps": 5,
    "detection_enabled": true,
    "anpr_enabled": false,
    "face_enabled": false,
    "night_start": "22:00",
    "night_end": "05:00"
  },
  "health": {
    "stream_fps": 25.0,
    "inference_fps": 4.8,
    "last_frame_at": "2026-08-30T14:23:17+05:30",
    "uptime_seconds": 86400
  },
  "created_at": "2026-08-30T10:00:00+05:30",
  "updated_at": "2026-08-30T10:00:00+05:30"
}
```

---

### POST `/cameras`

**Purpose:** Create a new camera.
**Auth Required:** Yes (ADMIN only)

**Request:**
```json
{
  "name": "BOP Alpha Gate 1",
  "rtsp_url": "rtsp://admin:password@192.168.1.100:554/stream1",
  "location": {
    "latitude": 26.8467,
    "longitude": 80.9462,
    "description": "Main gate, north-facing"
  },
  "group_id": "grp-001",
  "config": {
    "inference_fps": 5,
    "detection_enabled": true,
    "anpr_enabled": false,
    "face_enabled": false
  }
}
```

**Response (201):**
```json
{
  "id": "cam-001",
  "name": "BOP Alpha Gate 1",
  "status": "INACTIVE",
  "message": "Camera created successfully. RTSP URL validated."
}
```

**Error (400):**
```json
{
  "error": {
    "code": "RTSP_UNREACHABLE",
    "message": "Cannot connect to RTSP URL: connection timed out"
  }
}
```

---

### PUT `/cameras/{camera_id}`

**Purpose:** Update camera details.
**Auth Required:** Yes (ADMIN only)

**Request:** Same fields as POST (all optional).

**Response (200):** Updated camera object.

---

### DELETE `/cameras/{camera_id}`

**Purpose:** Delete a camera permanently.
**Auth Required:** Yes (ADMIN only)

**Response (204):** No content.

---

### PATCH `/cameras/{camera_id}/status`

**Purpose:** Activate or deactivate a camera.
**Auth Required:** Yes (ADMIN only)

**Request:**
```json
{
  "status": "DEACTIVATED"
}
```

**Response (200):**
```json
{
  "id": "cam-001",
  "status": "DEACTIVATED",
  "message": "Camera deactivated. Stream stopped."
}
```

---

## 3. Camera Groups

### GET `/cameras/groups`

**Purpose:** List all camera groups.
**Auth Required:** Yes (all roles)

**Response (200):**
```json
{
  "items": [
    {
      "id": "grp-001",
      "name": "BOP Alpha North",
      "camera_count": 4
    }
  ]
}
```

---

### POST `/cameras/groups`

**Purpose:** Create a camera group.
**Auth Required:** Yes (ADMIN only)

**Request:**
```json
{
  "name": "BOP Alpha North"
}
```

**Response (201):**
```json
{
  "id": "grp-001",
  "name": "BOP Alpha North",
  "camera_count": 0
}
```

---

### PUT `/cameras/groups/{group_id}`

**Purpose:** Update a camera group.
**Auth Required:** Yes (ADMIN only)

---

### DELETE `/cameras/groups/{group_id}`

**Purpose:** Delete a camera group.
**Auth Required:** Yes (ADMIN only)

**Response (204):** No content.

---

## 4. Streams

### POST `/streams/{camera_id}/start`

**Purpose:** Start streaming and processing for a camera.
**Auth Required:** Yes (ADMIN, OPERATOR)

**Response (200):**
```json
{
  "camera_id": "cam-001",
  "status": "ACTIVE",
  "message": "Stream started successfully"
}
```

---

### POST `/streams/{camera_id}/stop`

**Purpose:** Stop streaming and processing for a camera.
**Auth Required:** Yes (ADMIN, OPERATOR)

**Response (200):**
```json
{
  "camera_id": "cam-001",
  "status": "INACTIVE",
  "message": "Stream stopped successfully"
}
```

---

### GET `/streams/status`

**Purpose:** Get status of all active streams.
**Auth Required:** Yes (all roles)

**Response (200):**
```json
{
  "active_streams": 4,
  "max_streams": 16,
  "streams": [
    {
      "camera_id": "cam-001",
      "camera_name": "BOP Alpha Gate 1",
      "status": "ACTIVE",
      "uptime_seconds": 3600,
      "current_fps": 4.8,
      "frames_processed": 17280,
      "detections_count": 542,
      "last_detection_at": "2026-08-30T14:23:17+05:30"
    }
  ]
}
```

---

## 5. Zones

### GET `/zones`

**Purpose:** List all zones, optionally filtered by camera.
**Auth Required:** Yes (all roles)
**Query Parameters:**

| Param | Type | Description |
|-------|------|-------------|
| `camera_id` | string | Filter by camera |
| `type` | string | Filter by zone type: POLYGON, LINE |
| `active` | boolean | Filter by active status |

**Response (200):**
```json
{
  "items": [
    {
      "id": "zone-001",
      "camera_id": "cam-001",
      "name": "Restricted Area A",
      "type": "POLYGON",
      "vertices": [[100, 100], [400, 100], [400, 400], [100, 400]],
      "rules": {
        "restricted": true,
        "loitering_threshold_seconds": 300,
        "night_monitoring": true,
        "direction": null
      },
      "active": true,
      "created_at": "2026-08-30T10:00:00+05:30"
    }
  ]
}
```

---

### GET `/zones/{zone_id}`

**Purpose:** Get zone details.
**Auth Required:** Yes (all roles)

---

### POST `/zones`

**Purpose:** Create a new zone.
**Auth Required:** Yes (ADMIN only)

**Request:**
```json
{
  "camera_id": "cam-001",
  "name": "Restricted Area A",
  "type": "POLYGON",
  "vertices": [[100, 100], [400, 100], [400, 400], [100, 400]],
  "rules": {
    "restricted": true,
    "loitering_threshold_seconds": 300,
    "night_monitoring": true
  }
}
```

**Response (201):** Created zone object.

---

### PUT `/zones/{zone_id}`

**Purpose:** Update a zone.
**Auth Required:** Yes (ADMIN only)

---

### DELETE `/zones/{zone_id}`

**Purpose:** Delete a zone.
**Auth Required:** Yes (ADMIN only)

**Response (204):** No content.

---

## 6. Events

### GET `/events`

**Purpose:** Search and list events.
**Auth Required:** Yes (all roles)
**Query Parameters:**

| Param | Type | Description |
|-------|------|-------------|
| `camera_id` | string | Filter by camera |
| `event_type` | string | Filter by event type |
| `object_type` | string | Filter by object type |
| `zone_id` | string | Filter by zone |
| `status` | string | Filter by status |
| `min_risk_score` | float | Minimum risk score |
| `start_time` | string (ISO 8601) | Start of time range |
| `end_time` | string (ISO 8601) | End of time range |
| `page` | int | Page number |
| `page_size` | int | Items per page |
| `sort` | string | Sort field (default: `-timestamp`) |

**Response (200):**
```json
{
  "items": [
    {
      "id": "evt-0001",
      "event_type": "ZONE_ENTRY",
      "camera_id": "cam-001",
      "camera_name": "BOP Alpha Gate 1",
      "zone_id": "zone-001",
      "zone_name": "Restricted Area A",
      "object_type": "person",
      "track_id": 17,
      "confidence": 0.94,
      "bbox": [120, 80, 340, 520],
      "risk_score": 82,
      "status": "ALERTED",
      "timestamp": "2026-08-30T14:23:17.456+05:30",
      "metadata": {},
      "evidence": {
        "snapshot_url": "/api/v1/evidence/evt-0001/snapshot",
        "clip_url": "/api/v1/evidence/evt-0001/clip"
      }
    }
  ],
  "total": 1234,
  "page": 1,
  "page_size": 50,
  "total_pages": 25
}
```

---

### GET `/events/{event_id}`

**Purpose:** Get event details.
**Auth Required:** Yes (all roles)

**Response (200):**
```json
{
  "id": "evt-0001",
  "event_type": "ZONE_ENTRY",
  "camera_id": "cam-001",
  "camera_name": "BOP Alpha Gate 1",
  "zone_id": "zone-001",
  "zone_name": "Restricted Area A",
  "object_type": "person",
  "track_id": 17,
  "confidence": 0.94,
  "bbox": [120, 80, 340, 520],
  "risk_score": 82,
  "status": "ACKNOWLEDGED",
  "timestamp": "2026-08-30T14:23:17.456+05:30",
  "metadata": {
    "dwell_time_seconds": null,
    "trajectory": [[230, 300], [225, 310], [220, 315]]
  },
  "evidence": {
    "snapshot_url": "/api/v1/evidence/evt-0001/snapshot",
    "clip_url": "/api/v1/evidence/evt-0001/clip"
  },
  "alert": {
    "id": "alt-0001",
    "severity": "HIGH",
    "acknowledged_by": "operator1",
    "acknowledged_at": "2026-08-30T14:24:02+05:30"
  },
  "related_events": [
    {
      "id": "evt-0002",
      "event_type": "ZONE_EXIT",
      "timestamp": "2026-08-30T14:25:45+05:30"
    }
  ],
  "created_at": "2026-08-30T14:23:17+05:30"
}
```

---

### PATCH `/events/{event_id}/status`

**Purpose:** Update event status (lifecycle transition).
**Auth Required:** Yes (ADMIN, OPERATOR)

**Request:**
```json
{
  "status": "INVESTIGATING",
  "notes": "Dispatching patrol to Gate 1"
}
```

**Response (200):** Updated event object.

---

### Event Types

| Event Type | Description |
|------------|-------------|
| `PERSON_DETECTED` | Person detected in frame |
| `VEHICLE_DETECTED` | Vehicle detected in frame |
| `ZONE_ENTRY` | Object entered a polygon zone |
| `ZONE_EXIT` | Object exited a polygon zone |
| `LINE_CROSSING` | Object crossed a line zone |
| `LOITERING` | Object exceeded loitering threshold |
| `RESTRICTED_ZONE` | Object entered a restricted zone |
| `WRONG_DIRECTION` | Object crossed line in wrong direction |
| `UNUSUAL_STOP` | Vehicle stationary beyond threshold |
| `GROUP_DETECTED` | Group of persons detected |
| `NIGHT_PERSON_MOVEMENT` | Person detected during night period |
| `NIGHT_VEHICLE_MOVEMENT` | Vehicle detected during night period |
| `PLATE_READ` | License plate successfully read |
| `WATCHLIST_PLATE_MATCH` | Plate matches watchlist entry |
| `FACE_DETECTED` | Face detected |
| `FACE_MATCH` | Face matches enrolled person (unverified) |
| `CAMERA_OFFLINE` | Camera stream lost |
| `CAMERA_ONLINE` | Camera stream restored |
| `CAMERA_DEGRADED` | Camera quality degraded |

---

## 7. Alerts

### GET `/alerts`

**Purpose:** List alerts.
**Auth Required:** Yes (all roles)
**Query Parameters:**

| Param | Type | Description |
|-------|------|-------------|
| `severity` | string | CRITICAL, HIGH, MEDIUM, LOW |
| `status` | string | ACTIVE, ACKNOWLEDGED, RESOLVED |
| `camera_id` | string | Filter by camera |
| `start_time` | string | Start of time range |
| `end_time` | string | End of time range |
| `page` | int | Page number |
| `page_size` | int | Items per page |

**Response (200):**
```json
{
  "items": [
    {
      "id": "alt-0001",
      "event_id": "evt-0001",
      "severity": "HIGH",
      "status": "ACTIVE",
      "event_type": "ZONE_ENTRY",
      "camera_id": "cam-001",
      "camera_name": "BOP Alpha Gate 1",
      "zone_name": "Restricted Area A",
      "object_type": "person",
      "description": "Person entered restricted Zone 'Restricted Area A'",
      "risk_score": 82,
      "timestamp": "2026-08-30T14:23:17+05:30",
      "evidence": {
        "snapshot_url": "/api/v1/evidence/evt-0001/snapshot"
      },
      "acknowledged_by": null,
      "acknowledged_at": null,
      "resolved_by": null,
      "resolved_at": null,
      "resolution": null
    }
  ],
  "total": 15,
  "page": 1,
  "page_size": 50,
  "total_pages": 1
}
```

---

### GET `/alerts/{alert_id}`

**Purpose:** Get alert details.
**Auth Required:** Yes (all roles)

---

### PATCH `/alerts/{alert_id}/acknowledge`

**Purpose:** Acknowledge an alert.
**Auth Required:** Yes (ADMIN, OPERATOR)

**Response (200):**
```json
{
  "id": "alt-0001",
  "status": "ACKNOWLEDGED",
  "acknowledged_by": "operator1",
  "acknowledged_at": "2026-08-30T14:24:02+05:30"
}
```

---

### PATCH `/alerts/{alert_id}/resolve`

**Purpose:** Resolve an alert.
**Auth Required:** Yes (ADMIN, OPERATOR)

**Request:**
```json
{
  "resolution": "FALSE_ALARM",
  "notes": "Animal movement, not a person"
}
```

**Resolution Types:** `FALSE_ALARM`, `NO_THREAT`, `ACTION_TAKEN`, `ESCALATED`

**Response (200):**
```json
{
  "id": "alt-0001",
  "status": "RESOLVED",
  "resolved_by": "operator1",
  "resolved_at": "2026-08-30T14:30:15+05:30",
  "resolution": "FALSE_ALARM",
  "resolution_notes": "Animal movement, not a person"
}
```

---

### GET `/alerts/summary`

**Purpose:** Get active alert summary counts.
**Auth Required:** Yes (all roles)

**Response (200):**
```json
{
  "total_active": 15,
  "by_severity": {
    "CRITICAL": 1,
    "HIGH": 4,
    "MEDIUM": 7,
    "LOW": 3
  },
  "unacknowledged": 5
}
```

---

## 8. Evidence

### GET `/evidence/{event_id}/snapshot`

**Purpose:** Get event snapshot image.
**Auth Required:** Yes (all roles)
**Response:** JPEG image (Content-Type: image/jpeg)

---

### GET `/evidence/{event_id}/clip`

**Purpose:** Get event video clip.
**Auth Required:** Yes (all roles)
**Response:** MP4 video (Content-Type: video/mp4)

---

### GET `/evidence/{event_id}/metadata`

**Purpose:** Get evidence metadata.
**Auth Required:** Yes (all roles)

**Response (200):**
```json
{
  "event_id": "evt-0001",
  "snapshot": {
    "file_path": "/evidence/cam-001/2026-08-30/evt-0001/snapshot.jpg",
    "file_size_bytes": 245760,
    "width": 1920,
    "height": 1080,
    "captured_at": "2026-08-30T14:23:17+05:30"
  },
  "clip": {
    "file_path": "/evidence/cam-001/2026-08-30/evt-0001/clip.mp4",
    "file_size_bytes": 5242880,
    "duration_seconds": 10,
    "captured_at": "2026-08-30T14:23:12+05:30"
  },
  "camera_id": "cam-001",
  "camera_name": "BOP Alpha Gate 1",
  "camera_location": {
    "latitude": 26.8467,
    "longitude": 80.9462,
    "description": "Main gate, north-facing"
  },
  "event_type": "ZONE_ENTRY",
  "object_type": "person",
  "track_id": 17,
  "confidence": 0.94,
  "bbox": [120, 80, 340, 520]
}
```

---

## 9. Watchlists

### GET `/watchlists/plates`

**Purpose:** List all plate watchlist entries.
**Auth Required:** Yes (ADMIN, INVESTIGATOR)

**Response (200):**
```json
{
  "items": [
    {
      "id": "wp-001",
      "plate_number": "MH-12-AB-1234",
      "category": "STOLEN",
      "description": "Reported stolen on 2026-08-15",
      "added_by": "admin",
      "created_at": "2026-08-20T10:00:00+05:30",
      "active": true
    }
  ]
}
```

---

### POST `/watchlists/plates`

**Purpose:** Add a plate to the watchlist.
**Auth Required:** Yes (ADMIN, INVESTIGATOR)

**Request:**
```json
{
  "plate_number": "MH-12-AB-1234",
  "category": "STOLEN",
  "description": "Reported stolen on 2026-08-15"
}
```

**Response (201):** Created watchlist entry.

---

### DELETE `/watchlists/plates/{plate_id}`

**Purpose:** Remove a plate from the watchlist.
**Auth Required:** Yes (ADMIN, INVESTIGATOR)

**Response (204):** No content.

---

## 10. Enrolled Persons (Face Recognition)

### GET `/persons`

**Purpose:** List enrolled persons.
**Auth Required:** Yes (ADMIN, INVESTIGATOR)

**Response (200):**
```json
{
  "items": [
    {
      "id": "per-001",
      "name": "John Doe",
      "category": "WATCHLIST",
      "reference_images_count": 3,
      "active": true,
      "created_at": "2026-08-20T10:00:00+05:30"
    }
  ]
}
```

---

### POST `/persons`

**Purpose:** Enroll a new person.
**Auth Required:** Yes (ADMIN, INVESTIGATOR)
**Content-Type:** `multipart/form-data`

**Request Fields:**

| Field | Type | Description |
|-------|------|-------------|
| `name` | string | Person name |
| `category` | string | WATCHLIST, VIP, KNOWN |
| `description` | string | Optional description |
| `images` | file[] | One or more reference photos |

**Response (201):**
```json
{
  "id": "per-001",
  "name": "John Doe",
  "category": "WATCHLIST",
  "embeddings_generated": 3,
  "message": "Person enrolled successfully"
}
```

---

### GET `/persons/{person_id}`

**Purpose:** Get enrolled person details.
**Auth Required:** Yes (ADMIN, INVESTIGATOR)

---

### PUT `/persons/{person_id}`

**Purpose:** Update enrolled person.
**Auth Required:** Yes (ADMIN, INVESTIGATOR)

---

### DELETE `/persons/{person_id}`

**Purpose:** Remove enrolled person.
**Auth Required:** Yes (ADMIN, INVESTIGATOR)

**Response (204):** No content.

---

### POST `/persons/{person_id}/images`

**Purpose:** Add reference images to an enrolled person.
**Auth Required:** Yes (ADMIN, INVESTIGATOR)
**Content-Type:** `multipart/form-data`

---

## 11. Analytics

### GET `/analytics/summary`

**Purpose:** Get analytics summary for a time range.
**Auth Required:** Yes (all roles)
**Query Parameters:**

| Param | Type | Description |
|-------|------|-------------|
| `start_time` | string | Start of period |
| `end_time` | string | End of period |
| `camera_id` | string | Optional camera filter |

**Response (200):**
```json
{
  "period": {
    "start": "2026-08-30T00:00:00+05:30",
    "end": "2026-08-30T23:59:59+05:30"
  },
  "totals": {
    "events": 1523,
    "alerts": 47,
    "detections_person": 3456,
    "detections_vehicle": 1234
  },
  "alerts_by_severity": {
    "CRITICAL": 2,
    "HIGH": 12,
    "MEDIUM": 18,
    "LOW": 15
  },
  "events_by_type": {
    "ZONE_ENTRY": 234,
    "PERSON_DETECTED": 890,
    "VEHICLE_DETECTED": 567
  },
  "peak_hour": 14,
  "busiest_camera": {
    "camera_id": "cam-001",
    "camera_name": "BOP Alpha Gate 1",
    "event_count": 423
  }
}
```

---

### GET `/analytics/timeline`

**Purpose:** Get event counts over time (for charting).
**Auth Required:** Yes (all roles)
**Query Parameters:**

| Param | Type | Description |
|-------|------|-------------|
| `start_time` | string | Start of period |
| `end_time` | string | End of period |
| `interval` | string | Bucket size: `hour`, `day`, `week` |
| `event_type` | string | Optional event type filter |
| `camera_id` | string | Optional camera filter |

**Response (200):**
```json
{
  "interval": "hour",
  "data": [
    {"timestamp": "2026-08-30T00:00:00+05:30", "count": 12},
    {"timestamp": "2026-08-30T01:00:00+05:30", "count": 8},
    {"timestamp": "2026-08-30T02:00:00+05:30", "count": 3}
  ]
}
```

---

## 12. Users

### GET `/users`

**Purpose:** List all users.
**Auth Required:** Yes (ADMIN only)

**Response (200):**
```json
{
  "items": [
    {
      "id": "usr-001",
      "username": "admin",
      "email": "admin@bop.gov.in",
      "role": "ADMIN",
      "active": true,
      "last_login_at": "2026-08-30T10:00:00+05:30",
      "created_at": "2026-08-01T00:00:00+05:30"
    }
  ]
}
```

---

### POST `/users`

**Purpose:** Create a new user.
**Auth Required:** Yes (ADMIN only)

**Request:**
```json
{
  "username": "operator1",
  "email": "operator1@bop.gov.in",
  "password": "securepassword",
  "role": "OPERATOR"
}
```

**Response (201):** Created user object (without password).

---

### GET `/users/{user_id}`

**Purpose:** Get user details.
**Auth Required:** Yes (ADMIN only, or own profile)

---

### PUT `/users/{user_id}`

**Purpose:** Update user details.
**Auth Required:** Yes (ADMIN only)

---

### DELETE `/users/{user_id}`

**Purpose:** Delete a user.
**Auth Required:** Yes (ADMIN only)

**Response (204):** No content.

---

### PATCH `/users/{user_id}/password`

**Purpose:** Change user password.
**Auth Required:** Yes (ADMIN, or own account)

**Request:**
```json
{
  "current_password": "oldpassword",
  "new_password": "newsecurepassword"
}
```

**Response (200):**
```json
{
  "message": "Password updated successfully"
}
```

---

## 13. System Configuration

### GET `/config`

**Purpose:** Get current system configuration.
**Auth Required:** Yes (ADMIN only)

**Response (200):**
```json
{
  "detection": {
    "model_path": "models/yolov8n.pt",
    "model_type": "yolov8",
    "device": "cuda:0",
    "thresholds": {
      "person": 0.5,
      "vehicle": 0.5,
      "face": 0.6,
      "license_plate": 0.5
    }
  },
  "tracking": {
    "algorithm": "bytetrack",
    "timeout_frames": 30,
    "max_trajectory_points": 100
  },
  "night": {
    "default_start": "22:00",
    "default_end": "05:00"
  },
  "risk": {
    "weights": {
      "event_type": 0.3,
      "time_of_day": 0.15,
      "zone": 0.2,
      "watchlist": 0.25,
      "confidence": 0.1
    },
    "night_multiplier": 1.5
  },
  "alerts": {
    "thresholds": {
      "CRITICAL": 90,
      "HIGH": 70,
      "MEDIUM": 40,
      "LOW": 0
    }
  },
  "evidence": {
    "storage_path": "/data/evidence",
    "retention_days": 90,
    "clip_pre_seconds": 5,
    "clip_post_seconds": 5
  },
  "system": {
    "max_concurrent_streams": 16,
    "log_level": "INFO"
  }
}
```

---

### PUT `/config`

**Purpose:** Update system configuration.
**Auth Required:** Yes (ADMIN only)

**Request:** Partial update — only include fields to change.

**Response (200):** Updated configuration.

---

## 14. System Health

### GET `/health`

**Purpose:** Basic health check.
**Auth Required:** No

**Response (200):**
```json
{
  "status": "healthy",
  "version": "1.0.0",
  "uptime_seconds": 86400,
  "timestamp": "2026-08-30T14:23:17+05:30"
}
```

---

### GET `/health/detailed`

**Purpose:** Detailed system health metrics.
**Auth Required:** Yes (ADMIN only)

**Response (200):**
```json
{
  "status": "healthy",
  "version": "1.0.0",
  "uptime_seconds": 86400,
  "system": {
    "cpu_percent": 45.2,
    "memory_percent": 62.1,
    "memory_used_gb": 9.9,
    "memory_total_gb": 16.0,
    "disk_percent": 34.5,
    "disk_used_gb": 172.5,
    "disk_total_gb": 500.0,
    "gpu": {
      "available": true,
      "name": "NVIDIA RTX 3060",
      "memory_used_mb": 2048,
      "memory_total_mb": 12288,
      "utilization_percent": 55.0
    }
  },
  "services": {
    "database": "healthy",
    "ai_pipeline": "healthy",
    "stream_manager": "healthy"
  },
  "streams": {
    "active": 4,
    "max": 16,
    "total_fps": 19.2
  },
  "database": {
    "events_count": 125000,
    "alerts_count": 3200,
    "db_size_mb": 512
  },
  "evidence": {
    "storage_used_gb": 45.2,
    "storage_total_gb": 500.0,
    "files_count": 12500
  }
}
```

---

## 15. Audit Logs

### GET `/audit-logs`

**Purpose:** Search audit logs.
**Auth Required:** Yes (ADMIN only)
**Query Parameters:**

| Param | Type | Description |
|-------|------|-------------|
| `user_id` | string | Filter by user |
| `action` | string | Filter by action type |
| `start_time` | string | Start of time range |
| `end_time` | string | End of time range |
| `page` | int | Page number |
| `page_size` | int | Items per page |

**Response (200):**
```json
{
  "items": [
    {
      "id": "log-0001",
      "user_id": "usr-001",
      "username": "admin",
      "action": "CAMERA_CREATED",
      "details": {
        "camera_id": "cam-001",
        "camera_name": "BOP Alpha Gate 1"
      },
      "ip_address": "192.168.1.50",
      "timestamp": "2026-08-30T10:00:00+05:30"
    }
  ],
  "total": 500,
  "page": 1,
  "page_size": 50,
  "total_pages": 10
}
```

---

## 16. WebSocket Channels

### Connection

**Endpoint:** `ws://host:port/ws?token=<jwt_token>`

After connection, the client sends a subscription message:

```json
{
  "type": "subscribe",
  "channels": ["alerts", "events", "camera_status"],
  "filters": {
    "camera_id": "cam-001"
  }
}
```

### Channel: `alerts`

**Direction:** Server → Client
**Trigger:** New alert generated or alert status changed.

```json
{
  "type": "alert",
  "action": "new",
  "data": {
    "id": "alt-0001",
    "severity": "HIGH",
    "event_type": "ZONE_ENTRY",
    "camera_id": "cam-001",
    "camera_name": "BOP Alpha Gate 1",
    "zone_name": "Restricted Area A",
    "object_type": "person",
    "description": "Person entered restricted Zone 'Restricted Area A'",
    "risk_score": 82,
    "timestamp": "2026-08-30T14:23:17+05:30",
    "snapshot_url": "/api/v1/evidence/evt-0001/snapshot"
  }
}
```

Alert status change:
```json
{
  "type": "alert",
  "action": "acknowledged",
  "data": {
    "id": "alt-0001",
    "acknowledged_by": "operator1",
    "acknowledged_at": "2026-08-30T14:24:02+05:30"
  }
}
```

### Channel: `events`

**Direction:** Server → Client
**Trigger:** New event created.

```json
{
  "type": "event",
  "action": "new",
  "data": {
    "id": "evt-0001",
    "event_type": "ZONE_ENTRY",
    "camera_id": "cam-001",
    "object_type": "person",
    "track_id": 17,
    "confidence": 0.94,
    "risk_score": 82,
    "timestamp": "2026-08-30T14:23:17+05:30"
  }
}
```

### Channel: `camera_status`

**Direction:** Server → Client
**Trigger:** Camera status changed (ACTIVE, INACTIVE, ERROR, etc.).

```json
{
  "type": "camera_status",
  "data": {
    "camera_id": "cam-001",
    "camera_name": "BOP Alpha Gate 1",
    "previous_status": "ACTIVE",
    "current_status": "ERROR",
    "reason": "RTSP connection lost",
    "timestamp": "2026-08-30T14:23:17+05:30"
  }
}
```

### Channel: `detections`

**Direction:** Server → Client
**Trigger:** Real-time detection data for a specific camera (used for live view overlay).

**Note:** This channel is high-frequency. Client subscribes per camera. Only one camera's detections are streamed at a time to manage bandwidth.

```json
{
  "type": "detections",
  "data": {
    "camera_id": "cam-001",
    "frame_number": 12847,
    "timestamp": "2026-08-30T14:23:17.456+05:30",
    "detections": [
      {
        "object_type": "person",
        "confidence": 0.94,
        "bbox": [120, 80, 340, 520],
        "track_id": 17
      }
    ],
    "zones": [
      {
        "zone_id": "zone-001",
        "name": "Restricted Area A",
        "vertices": [[100, 100], [400, 100], [400, 400], [100, 400]]
      }
    ]
  }
}
```

### Channel: `system_health`

**Direction:** Server → Client
**Trigger:** Periodic health update (every 30 seconds) or health status change.

```json
{
  "type": "system_health",
  "data": {
    "cpu_percent": 45.2,
    "memory_percent": 62.1,
    "gpu_utilization_percent": 55.0,
    "active_streams": 4,
    "timestamp": "2026-08-30T14:23:17+05:30"
  }
}
```

---

*End of API Specification*
