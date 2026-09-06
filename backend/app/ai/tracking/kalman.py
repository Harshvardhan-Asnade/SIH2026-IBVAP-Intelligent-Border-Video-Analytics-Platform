"""Kalman Filter for Bounding Box Motion Estimation.

Models 2D bounding box kinematics in image space:
State: [cx, cy, a, h, vx, vy, va, vh]
Measurement: [cx, cy, a, h]
where (cx, cy) is box center, a is aspect ratio (w/h), h is height,
and velocities represent inter-frame motion.
"""

import numpy as np
from typing import Tuple, List


def xyxy_to_z(bbox: Tuple[int, int, int, int]) -> np.ndarray:
    """Convert [x1, y1, x2, y2] to measurement [cx, cy, a, h]."""
    x1, y1, x2, y2 = bbox
    w = max(1.0, float(x2 - x1))
    h = max(1.0, float(y2 - y1))
    cx = float(x1) + w / 2.0
    cy = float(y1) + h / 2.0
    a = w / h
    return np.array([cx, cy, a, h], dtype=np.float32)


def z_to_xyxy(state_vec: np.ndarray) -> Tuple[int, int, int, int]:
    """Convert state vector [cx, cy, a, h, ...] to [x1, y1, x2, y2]."""
    cx = float(state_vec[0])
    cy = float(state_vec[1])
    a = float(state_vec[2])
    h = float(state_vec[3])

    w = max(1.0, a * h)
    h = max(1.0, h)

    x1 = int(round(cx - w / 2.0))
    y1 = int(round(cy - h / 2.0))
    x2 = int(round(cx + w / 2.0))
    y2 = int(round(cy + h / 2.0))

    return (x1, y1, x2, y2)


class KalmanBoxTracker:
    """Standard Kalman filter tracker for a single bounding box."""

    def __init__(self, bbox: Tuple[int, int, int, int]):
        # State transition matrix F (8x8)
        self.F = np.eye(8, dtype=np.float32)
        for i in range(4):
            self.F[i, i + 4] = 1.0

        # Measurement matrix H (4x8)
        self.H = np.zeros((4, 8), dtype=np.float32)
        for i in range(4):
            self.H[i, i] = 1.0

        # State covariance P
        self.P = np.diag([10.0, 10.0, 10.0, 10.0, 1000.0, 1000.0, 1000.0, 1000.0]).astype(np.float32)

        # Process noise covariance Q
        self.Q = np.diag([1.0, 1.0, 1.0, 1.0, 0.01, 0.01, 0.0001, 0.01]).astype(np.float32)

        # Measurement noise covariance R
        self.R = np.diag([1.0, 1.0, 10.0, 10.0]).astype(np.float32)

        # Initial state x
        z = xyxy_to_z(bbox)
        self.x = np.zeros((8, 1), dtype=np.float32)
        self.x[:4, 0] = z

    def predict(self) -> Tuple[int, int, int, int]:
        """Predict state forward one step and return predicted bounding box."""
        # Check for invalid aspect ratio or height
        if self.x[2, 0] <= 0:
            self.x[2, 0] = 0.5
        if self.x[3, 0] <= 0:
            self.x[3, 0] = 10.0

        self.x = np.dot(self.F, self.x)
        self.P = np.dot(np.dot(self.F, self.P), self.F.T) + self.Q

        return z_to_xyxy(self.x.flatten())

    def update(self, bbox: Tuple[int, int, int, int]) -> Tuple[int, int, int, int]:
        """Update Kalman state with newly matched bounding box observation."""
        z = xyxy_to_z(bbox).reshape((4, 1))

        # Innovation
        y = z - np.dot(self.H, self.x)

        # Innovation covariance
        S = np.dot(np.dot(self.H, self.P), self.H.T) + self.R

        # Kalman gain
        K = np.dot(np.dot(self.P, self.H.T), np.linalg.inv(S))

        # State and covariance update
        self.x = self.x + np.dot(K, y)
        I = np.eye(8, dtype=np.float32)
        self.P = np.dot(I - np.dot(K, self.H), self.P)

        return z_to_xyxy(self.x.flatten())

    @property
    def current_bbox(self) -> Tuple[int, int, int, int]:
        """Current estimated bounding box."""
        return z_to_xyxy(self.x.flatten())
