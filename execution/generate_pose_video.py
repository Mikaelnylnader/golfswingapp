#!/usr/bin/env python3
"""
Script: generate_pose_video.py
Purpose: Generate annotated video with real pose detection lines using MediaPipe Tasks API

Usage:
    python generate_pose_video.py --video path/to/swing.mp4 --output .tmp/report/pose_swing.mp4
"""

import argparse
import os
import json
import urllib.request
from pathlib import Path

import cv2
import numpy as np
import mediapipe as mp
from mediapipe.tasks import python
from mediapipe.tasks.python import vision


# Colors (BGR)
COLORS = {
    'spine': (0, 255, 255),       # Yellow
    'shoulders': (255, 100, 100),  # Light blue
    'hips': (0, 255, 0),           # Green
    'arms': (255, 0, 255),         # Magenta
    'legs': (255, 165, 0),         # Orange
    'white': (255, 255, 255),
    'black': (0, 0, 0),
    'panel_bg': (30, 30, 30),
}

# Landmark indices (MediaPipe Pose)
LANDMARKS = {
    'nose': 0,
    'left_shoulder': 11,
    'right_shoulder': 12,
    'left_elbow': 13,
    'right_elbow': 14,
    'left_wrist': 15,
    'right_wrist': 16,
    'left_hip': 23,
    'right_hip': 24,
    'left_knee': 25,
    'right_knee': 26,
    'left_ankle': 27,
    'right_ankle': 28,
}


def download_model():
    """Download the pose landmarker model if not present."""
    model_path = Path(__file__).parent / "pose_landmarker.task"

    if not model_path.exists():
        print("Downloading pose landmarker model...")
        url = "https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_heavy/float16/1/pose_landmarker_heavy.task"
        urllib.request.urlretrieve(url, model_path)
        print(f"Model downloaded to: {model_path}")

    return str(model_path)


def get_point(landmarks, idx, width, height):
    """Get pixel coordinates for a landmark."""
    lm = landmarks[idx]
    return (int(lm.x * width), int(lm.y * height))


def calculate_angle_to_vertical(p1, p2):
    """Calculate angle of line relative to vertical."""
    import math
    dx = p2[0] - p1[0]
    dy = p2[1] - p1[1]
    angle = math.degrees(math.atan2(dx, -dy))
    return abs(angle)


def calculate_angle(p1, p2, p3):
    """Calculate angle at p2."""
    v1 = np.array([p1[0] - p2[0], p1[1] - p2[1]])
    v2 = np.array([p3[0] - p2[0], p3[1] - p2[1]])
    cos_angle = np.dot(v1, v2) / (np.linalg.norm(v1) * np.linalg.norm(v2) + 1e-6)
    cos_angle = np.clip(cos_angle, -1, 1)
    return np.degrees(np.arccos(cos_angle))


def draw_line_with_label(frame, p1, p2, color, label, thickness=3):
    """Draw a line with a label."""
    cv2.line(frame, p1, p2, color, thickness, cv2.LINE_AA)

    # Label at midpoint
    mid_x = (p1[0] + p2[0]) // 2
    mid_y = (p1[1] + p2[1]) // 2

    # Draw label background
    (text_w, text_h), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 1)
    cv2.rectangle(frame, (mid_x - 2, mid_y - text_h - 2), (mid_x + text_w + 2, mid_y + 2), (0, 0, 0), -1)
    cv2.putText(frame, label, (mid_x, mid_y), cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 1, cv2.LINE_AA)


def draw_pose_overlay(frame, landmarks, width, height):
    """Draw pose lines on frame using actual detected landmarks."""

    # Get key points
    left_shoulder = get_point(landmarks, LANDMARKS['left_shoulder'], width, height)
    right_shoulder = get_point(landmarks, LANDMARKS['right_shoulder'], width, height)
    left_hip = get_point(landmarks, LANDMARKS['left_hip'], width, height)
    right_hip = get_point(landmarks, LANDMARKS['right_hip'], width, height)
    left_elbow = get_point(landmarks, LANDMARKS['left_elbow'], width, height)
    right_elbow = get_point(landmarks, LANDMARKS['right_elbow'], width, height)
    left_wrist = get_point(landmarks, LANDMARKS['left_wrist'], width, height)
    right_wrist = get_point(landmarks, LANDMARKS['right_wrist'], width, height)
    left_knee = get_point(landmarks, LANDMARKS['left_knee'], width, height)
    right_knee = get_point(landmarks, LANDMARKS['right_knee'], width, height)
    left_ankle = get_point(landmarks, LANDMARKS['left_ankle'], width, height)
    right_ankle = get_point(landmarks, LANDMARKS['right_ankle'], width, height)
    nose = get_point(landmarks, LANDMARKS['nose'], width, height)

    # Calculate midpoints
    mid_shoulder = ((left_shoulder[0] + right_shoulder[0]) // 2, (left_shoulder[1] + right_shoulder[1]) // 2)
    mid_hip = ((left_hip[0] + right_hip[0]) // 2, (left_hip[1] + right_hip[1]) // 2)

    # === CALCULATE ANGLES ===
    spine_angle = calculate_angle_to_vertical(mid_hip, mid_shoulder)

    # Knee flex
    left_knee_angle = calculate_angle(left_hip, left_knee, left_ankle)
    knee_flex = 180 - left_knee_angle

    # Shoulder rotation (based on width compression)
    shoulder_width = abs(right_shoulder[0] - left_shoulder[0])
    max_shoulder_width = width * 0.22
    shoulder_rotation = max(0, min(90, 90 * (1 - shoulder_width / max_shoulder_width)))

    # Hip rotation
    hip_width = abs(right_hip[0] - left_hip[0])
    max_hip_width = width * 0.15
    hip_rotation = max(0, min(90, 90 * (1 - hip_width / max_hip_width)))

    # === DRAW BODY LINES ===

    # SPINE (yellow) - from mid hip to mid shoulder
    draw_line_with_label(frame, mid_hip, mid_shoulder, COLORS['spine'], f"Spine: {spine_angle:.0f}", 4)

    # Draw spine to head
    cv2.line(frame, mid_shoulder, nose, COLORS['spine'], 2, cv2.LINE_AA)

    # SHOULDERS (light blue)
    draw_line_with_label(frame, left_shoulder, right_shoulder, COLORS['shoulders'], f"Shoulders: {shoulder_rotation:.0f}", 4)

    # HIPS (green)
    draw_line_with_label(frame, left_hip, right_hip, COLORS['hips'], f"Hips: {hip_rotation:.0f}", 4)

    # ARMS (magenta)
    cv2.line(frame, left_shoulder, left_elbow, COLORS['arms'], 3, cv2.LINE_AA)
    cv2.line(frame, left_elbow, left_wrist, COLORS['arms'], 3, cv2.LINE_AA)
    cv2.line(frame, right_shoulder, right_elbow, COLORS['arms'], 3, cv2.LINE_AA)
    cv2.line(frame, right_elbow, right_wrist, COLORS['arms'], 3, cv2.LINE_AA)

    # LEGS (orange)
    cv2.line(frame, left_hip, left_knee, COLORS['legs'], 3, cv2.LINE_AA)
    cv2.line(frame, left_knee, left_ankle, COLORS['legs'], 3, cv2.LINE_AA)
    cv2.line(frame, right_hip, right_knee, COLORS['legs'], 3, cv2.LINE_AA)
    cv2.line(frame, right_knee, right_ankle, COLORS['legs'], 3, cv2.LINE_AA)

    # Knee angle label
    cv2.putText(frame, f"Knee: {knee_flex:.0f}", (left_knee[0] - 50, left_knee[1] + 30),
                cv2.FONT_HERSHEY_SIMPLEX, 0.5, COLORS['legs'], 1, cv2.LINE_AA)

    # Draw joint circles
    joints = [left_shoulder, right_shoulder, left_hip, right_hip,
              left_elbow, right_elbow, left_wrist, right_wrist,
              left_knee, right_knee, left_ankle, right_ankle, nose]
    for joint in joints:
        cv2.circle(frame, joint, 5, COLORS['white'], -1)
        cv2.circle(frame, joint, 5, COLORS['black'], 1)

    return {
        'spine_angle': spine_angle,
        'shoulder_rotation': shoulder_rotation,
        'hip_rotation': hip_rotation,
        'knee_flex': knee_flex,
    }


def draw_metrics_panel(frame, metrics, height, width):
    """Draw real-time metrics panel."""
    panel_width = 180
    panel_height = 130
    panel_x = width - panel_width - 10
    panel_y = 10

    overlay = frame.copy()
    cv2.rectangle(overlay, (panel_x, panel_y), (panel_x + panel_width, panel_y + panel_height),
                  COLORS['panel_bg'], -1)
    cv2.addWeighted(overlay, 0.8, frame, 0.2, 0, frame)
    cv2.rectangle(frame, (panel_x, panel_y), (panel_x + panel_width, panel_y + panel_height),
                  COLORS['white'], 1)

    cv2.putText(frame, "LIVE METRICS", (panel_x + 10, panel_y + 20),
                cv2.FONT_HERSHEY_SIMPLEX, 0.5, COLORS['white'], 1)

    y = panel_y + 42
    items = [
        ("Spine", metrics.get('spine_angle', 0), COLORS['spine']),
        ("Shoulders", metrics.get('shoulder_rotation', 0), COLORS['shoulders']),
        ("Hips", metrics.get('hip_rotation', 0), COLORS['hips']),
        ("Knees", metrics.get('knee_flex', 0), COLORS['legs']),
    ]

    for name, value, color in items:
        cv2.putText(frame, f"{name}:", (panel_x + 10, y), cv2.FONT_HERSHEY_SIMPLEX, 0.4, COLORS['white'], 1)
        cv2.putText(frame, f"{value:.0f}", (panel_x + 110, y), cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2)
        y += 22


def draw_legend(frame, height):
    """Draw legend."""
    legend_x = 10
    legend_y = height - 120

    overlay = frame.copy()
    cv2.rectangle(overlay, (legend_x, legend_y), (legend_x + 130, legend_y + 110), COLORS['panel_bg'], -1)
    cv2.addWeighted(overlay, 0.7, frame, 0.3, 0, frame)

    cv2.putText(frame, "BODY LINES", (legend_x + 8, legend_y + 16),
                cv2.FONT_HERSHEY_SIMPLEX, 0.4, COLORS['white'], 1)

    items = [
        ("Spine", COLORS['spine']),
        ("Shoulders", COLORS['shoulders']),
        ("Hips", COLORS['hips']),
        ("Arms", COLORS['arms']),
        ("Legs", COLORS['legs']),
    ]

    y = legend_y + 34
    for name, color in items:
        cv2.line(frame, (legend_x + 8, y), (legend_x + 25, y), color, 3)
        cv2.putText(frame, name, (legend_x + 32, y + 4), cv2.FONT_HERSHEY_SIMPLEX, 0.35, COLORS['white'], 1)
        y += 16


def main(video_path: str, output_path: str):
    """Generate annotated video with real pose detection."""

    # Download model if needed
    model_path = download_model()

    # Create pose landmarker
    base_options = python.BaseOptions(model_asset_path=model_path)
    options = vision.PoseLandmarkerOptions(
        base_options=base_options,
        running_mode=vision.RunningMode.VIDEO,
        num_poses=1,
        min_pose_detection_confidence=0.5,
        min_tracking_confidence=0.5
    )

    # Open video
    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        raise ValueError(f"Could not open video: {video_path}")

    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    fps = cap.get(cv2.CAP_PROP_FPS)
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))

    print(f"Video: {width}x{height} @ {fps:.1f} FPS, {total_frames} frames")

    os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)

    fourcc = cv2.VideoWriter_fourcc(*'mp4v')
    out = cv2.VideoWriter(output_path, fourcc, fps, (width, height))

    with vision.PoseLandmarker.create_from_options(options) as landmarker:
        frame_num = 0
        while True:
            ret, frame = cap.read()
            if not ret:
                break

            # Convert to RGB
            frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=frame_rgb)

            # Detect pose
            timestamp_ms = int(frame_num * 1000 / fps)
            result = landmarker.detect_for_video(mp_image, timestamp_ms)

            metrics = {}

            if result.pose_landmarks and len(result.pose_landmarks) > 0:
                landmarks = result.pose_landmarks[0]
                metrics = draw_pose_overlay(frame, landmarks, width, height)

            draw_metrics_panel(frame, metrics, height, width)
            draw_legend(frame, height)

            cv2.putText(frame, f"Frame: {frame_num}", (10, 25),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, COLORS['white'], 1)

            out.write(frame)
            frame_num += 1

            if frame_num % 30 == 0:
                print(f"Processing frame {frame_num}/{total_frames}")

    cap.release()
    out.release()

    print(f"\nPose video saved to: {output_path}")
    return {"output_path": output_path, "frames_processed": frame_num}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Generate video with pose detection overlay")
    parser.add_argument("--video", "-v", required=True, help="Path to video file")
    parser.add_argument("--output", "-o", default=".tmp/report/pose_swing.mp4", help="Output video path")
    args = parser.parse_args()

    result = main(args.video, args.output)
    print(json.dumps(result, indent=2))
