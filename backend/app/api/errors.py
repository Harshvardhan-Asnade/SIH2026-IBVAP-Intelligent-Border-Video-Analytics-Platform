from typing import Any, Dict, Optional
from fastapi import HTTPException, status


class APIError(HTTPException):
    def __init__(
        self,
        status_code: int,
        code: str,
        message: str,
        details: Optional[Dict[str, Any]] = None,
    ):
        self.code = code
        self.message = message
        self.details = details or {}
        super().__init__(
            status_code=status_code,
            detail={
                "error": {
                    "code": self.code,
                    "message": self.message,
                    "details": self.details,
                }
            },
        )


def camera_not_found(camera_id: str) -> APIError:
    return APIError(
        status_code=status.HTTP_404_NOT_FOUND,
        code="CAMERA_NOT_FOUND",
        message=f"Camera with ID '{camera_id}' not found",
    )


def invalid_camera_data(message: str, details: Optional[Dict[str, Any]] = None) -> APIError:
    return APIError(
        status_code=status.HTTP_400_BAD_REQUEST,
        code="INVALID_CAMERA_DATA",
        message=message,
        details=details,
    )


def camera_already_deactivated(camera_id: str) -> APIError:
    return APIError(
        status_code=status.HTTP_400_BAD_REQUEST,
        code="CAMERA_ALREADY_DEACTIVATED",
        message=f"Camera with ID '{camera_id}' is already deactivated",
    )


def stream_not_found(camera_id: str) -> APIError:
    return APIError(
        status_code=status.HTTP_404_NOT_FOUND,
        code="STREAM_NOT_FOUND",
        message=f"No active stream found for camera '{camera_id}'",
    )


def stream_already_running(camera_id: str) -> APIError:
    return APIError(
        status_code=status.HTTP_400_BAD_REQUEST,
        code="STREAM_ALREADY_RUNNING",
        message=f"Stream for camera '{camera_id}' is already running",
    )


def stream_frame_not_available(camera_id: str) -> APIError:
    return APIError(
        status_code=status.HTTP_404_NOT_FOUND,
        code="FRAME_NOT_AVAILABLE",
        message=f"No video frame currently available for camera '{camera_id}'",
    )


def ai_already_running(camera_id: str) -> APIError:
    return APIError(
        status_code=status.HTTP_400_BAD_REQUEST,
        code="AI_ALREADY_RUNNING",
        message=f"AI detection for camera '{camera_id}' is already running",
    )


def ai_not_running(camera_id: str) -> APIError:
    return APIError(
        status_code=status.HTTP_404_NOT_FOUND,
        code="AI_NOT_RUNNING",
        message=f"No active AI worker found for camera '{camera_id}'",
    )


def ai_detector_not_ready(details: Optional[Dict[str, Any]] = None) -> APIError:
    return APIError(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        code="AI_NOT_READY",
        message="AI detection model is not loaded or ready",
        details=details,
    )


def zone_not_found(zone_id: str) -> APIError:
    return APIError(
        status_code=status.HTTP_404_NOT_FOUND,
        code="ZONE_NOT_FOUND",
        message=f"Zone with ID '{zone_id}' not found",
    )


def invalid_zone_data(message: str, details: Optional[Dict[str, Any]] = None) -> APIError:
    return APIError(
        status_code=status.HTTP_400_BAD_REQUEST,
        code="INVALID_ZONE_DATA",
        message=message,
        details=details,
    )


def event_not_found(event_id: str) -> APIError:
    return APIError(
        status_code=status.HTTP_404_NOT_FOUND,
        code="EVENT_NOT_FOUND",
        message=f"Event with ID '{event_id}' not found",
    )


def alert_not_found(alert_id: str) -> APIError:
    return APIError(
        status_code=status.HTTP_404_NOT_FOUND,
        code="ALERT_NOT_FOUND",
        message=f"Alert with ID '{alert_id}' not found",
    )


def invalid_status_transition(message: str, details: Optional[Dict[str, Any]] = None) -> APIError:
    return APIError(
        status_code=status.HTTP_400_BAD_REQUEST,
        code="INVALID_STATUS_TRANSITION",
        message=message,
        details=details,
    )

