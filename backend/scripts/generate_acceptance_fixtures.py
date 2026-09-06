"""
Generate controlled acceptance test fixtures for Phase 13 AI Hardening Verification.
Creates:
- data/acceptance_test/01_person_zone.mp4
- data/acceptance_test/02_multiple_people.mp4
- data/acceptance_test/03_vehicle_anpr.mp4
- data/acceptance_test/04_behavior.mp4
- data/acceptance_test/faces/person_01/{enroll.jpg, test_front.jpg, test_side.jpg}
"""

import os
from pathlib import Path
import cv2
import numpy as np


def ensure_dir(path: Path):
    path.mkdir(parents=True, exist_ok=True)


def create_blank_video(path: Path, frames: int = 60, width: int = 640, height: int = 480, fps: float = 30.0):
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    out = cv2.VideoWriter(str(path), fourcc, fps, (width, height))
    return out


def generate_01_person_zone(out_path: Path):
    """Person walking across the scene."""
    width, height = 640, 480
    fps = 30.0
    num_frames = 60
    out = create_blank_video(out_path, frames=num_frames, width=width, height=height, fps=fps)

    for i in range(num_frames):
        frame = np.full((height, width, 3), 40, dtype=np.uint8)
        # Background grid
        cv2.line(frame, (0, 240), (640, 240), (60, 60, 60), 1)
        # Zone boundary line
        cv2.line(frame, (320, 0), (320, 480), (0, 0, 255), 2)
        cv2.putText(frame, "SECURITY ZONE", (330, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 1)

        # Person box moving from x=100 to x=500
        x = int(100 + (400 * i / num_frames))
        y = 200
        # Draw simulated person (head + torso)
        cv2.circle(frame, (x + 25, y + 20), 15, (200, 200, 200), -1)
        cv2.rectangle(frame, (x + 10, y + 35), (x + 40, y + 100), (180, 150, 100), -1)
        cv2.putText(frame, f"T={i/fps:.2f}s", (20, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1)
        out.write(frame)

    out.release()
    print(f"Generated: {out_path}")


def generate_02_multiple_people(out_path: Path):
    """Two people crossing paths."""
    width, height = 640, 480
    fps = 30.0
    num_frames = 60
    out = create_blank_video(out_path, frames=num_frames, width=width, height=height, fps=fps)

    for i in range(num_frames):
        frame = np.full((height, width, 3), 35, dtype=np.uint8)
        # Person 1 left to right
        x1 = int(80 + (450 * i / num_frames))
        cv2.circle(frame, (x1 + 20, 180), 12, (220, 220, 220), -1)
        cv2.rectangle(frame, (x1 + 8, 192), (x1 + 32, 260), (100, 200, 100), -1)

        # Person 2 right to left
        x2 = int(520 - (420 * i / num_frames))
        cv2.circle(frame, (x2 + 20, 280), 12, (220, 220, 220), -1)
        cv2.rectangle(frame, (x2 + 8, 292), (x2 + 32, 360), (200, 100, 100), -1)

        cv2.putText(frame, f"T={i/fps:.2f}s", (20, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1)
        out.write(frame)

    out.release()
    print(f"Generated: {out_path}")


def generate_03_vehicle_anpr(out_path: Path, plate_number: str = "AB12CD3456"):
    """Vehicle driving across screen with a clearly readable license plate on bumper."""
    width, height = 800, 600
    fps = 30.0
    num_frames = 60
    out = create_blank_video(out_path, frames=num_frames, width=width, height=height, fps=fps)

    for i in range(num_frames):
        frame = np.full((height, width, 3), 50, dtype=np.uint8)
        # Road
        cv2.rectangle(frame, (0, 350), (800, 600), (30, 30, 30), -1)
        cv2.line(frame, (0, 480), (800, 480), (255, 255, 255), 2)

        # Vehicle position moving left to right
        vx = int(50 + (500 * i / num_frames))
        vy = 300
        vw, vh = 240, 140

        # Vehicle body (car outline)
        cv2.rectangle(frame, (vx, vy + 40), (vx + vw, vy + vh), (120, 80, 50), -1)  # lower body
        cv2.rectangle(frame, (vx + 40, vy), (vx + vw - 40, vy + 40), (140, 100, 70), -1)  # cabin/roof
        # Wheels
        cv2.circle(frame, (vx + 45, vy + vh), 22, (20, 20, 20), -1)
        cv2.circle(frame, (vx + vw - 45, vy + vh), 22, (20, 20, 20), -1)

        # High-contrast, sharp license plate on vehicle bumper (e.g. 170x44 px)
        pw, ph = 170, 44
        px = vx + (vw - pw) // 2
        py = vy + vh - 52

        # Plate border & white background
        cv2.rectangle(frame, (px, py), (px + pw, py + ph), (255, 255, 255), -1)
        cv2.rectangle(frame, (px, py), (px + pw, py + ph), (0, 0, 0), 2)
        # Blue IND stripe
        cv2.rectangle(frame, (px + 2, py + 2), (px + 20, py + ph - 2), (200, 100, 0), -1)
        # Black sharp plate text, centered with ample margin
        (tw, th), _ = cv2.getTextSize(plate_number, cv2.FONT_HERSHEY_SIMPLEX, 0.62, 2)
        tx = px + 24 + max(0, (pw - 26 - tw) // 2)
        ty = py + (ph + th) // 2
        cv2.putText(frame, plate_number, (tx, ty), cv2.FONT_HERSHEY_SIMPLEX, 0.62, (0, 0, 0), 2, cv2.LINE_AA)

        cv2.putText(frame, f"TEST VEHICLE ANPR: {plate_number}", (20, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (200, 200, 200), 2)
        out.write(frame)

    out.release()
    print(f"Generated: {out_path} with plate {plate_number}")


def generate_04_behavior(out_path: Path):
    """Person loitering in a restricted zone."""
    width, height = 640, 480
    fps = 30.0
    num_frames = 90  # 3 seconds
    out = create_blank_video(out_path, frames=num_frames, width=width, height=height, fps=fps)

    # Restricted zone in center
    zx1, zy1, zx2, zy2 = 200, 150, 440, 350

    for i in range(num_frames):
        frame = np.full((height, width, 3), 40, dtype=np.uint8)
        # Zone box
        cv2.rectangle(frame, (zx1, zy1), (zx2, zy2), (0, 0, 180), 2)
        cv2.putText(frame, "RESTRICTED LOITER ZONE", (zx1 + 10, zy1 - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 255), 1)

        # Person stays mostly within zone, pacing small delta
        px = int(290 + 20 * np.sin(i * 0.1))
        py = 220
        cv2.circle(frame, (px + 20, py), 14, (200, 200, 200), -1)
        cv2.rectangle(frame, (px + 6, py + 14), (px + 34, py + 75), (150, 120, 50), -1)

        cv2.putText(frame, f"T={i/fps:.2f}s Frame {i}", (20, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1)
        out.write(frame)

    out.release()
    print(f"Generated: {out_path}")


def generate_face_fixtures(faces_dir: Path):
    ensure_dir(faces_dir / "person_01")
    # Generate 3 images of person_01
    for name in ["enroll.jpg", "test_front.jpg", "test_side.jpg"]:
        img = np.full((200, 200, 3), 220, dtype=np.uint8)
        # Draw face oval
        cv2.ellipse(img, (100, 100), (60, 80), 0, 0, 360, (180, 160, 140), -1)
        # Eyes
        cv2.circle(img, (78, 85), 6, (50, 50, 50), -1)
        cv2.circle(img, (122, 85), 6, (50, 50, 50), -1)
        # Mouth
        cv2.ellipse(img, (100, 135), (20, 8), 0, 0, 180, (50, 50, 50), 2)
        cv2.putText(img, name.split(".")[0], (10, 25), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (50, 50, 50), 1)
        file_path = faces_dir / "person_01" / name
        cv2.imwrite(str(file_path), img)
        print(f"Generated: {file_path}")


def main():
    base_dir = Path(__file__).resolve().parent.parent / "data" / "acceptance_test"
    ensure_dir(base_dir)

    generate_01_person_zone(base_dir / "01_person_zone.mp4")
    generate_02_multiple_people(base_dir / "02_multiple_people.mp4")
    generate_03_vehicle_anpr(base_dir / "03_vehicle_anpr.mp4", "AB12CD3456")
    generate_04_behavior(base_dir / "04_behavior.mp4")
    generate_face_fixtures(base_dir / "faces")
    print("All acceptance fixtures generated successfully!")


if __name__ == "__main__":
    main()
