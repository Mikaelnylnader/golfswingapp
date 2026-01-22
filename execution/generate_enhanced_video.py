#!/usr/bin/env python3
"""
Script: generate_enhanced_video.py
Purpose: Generate enhanced video with proper skeleton overlay, PGA comparison, and slow motion

Uses MediaPipe Tasks API with proper anatomical skeleton connections.

Usage:
    python generate_enhanced_video.py --video path/to/swing.mp4 --output .tmp/report/enhanced_swing.mp4
"""

import argparse
import os
import json
import math
import urllib.request
from pathlib import Path

import cv2
import numpy as np
import mediapipe as mp
from mediapipe.tasks import python
from mediapipe.tasks.python import vision

# Visibility threshold for drawing (lowered from 0.5 to show more landmarks)
VISIBILITY_THRESHOLD = 0.2

# Color palette (BGR)
COLORS = {
    'panel_bg': (30, 30, 35),
    'panel_border': (80, 80, 90),
    'white': (255, 255, 255),
    'text_muted': (150, 150, 160),
    'black': (0, 0, 0),
    'excellent': (100, 255, 150),
    'good': (100, 220, 255),
    'warning': (50, 180, 255),
    'bad': (80, 80, 255),
    # Skeleton colors
    'skeleton': (255, 255, 0),      # Cyan
    'skeleton_low': (180, 180, 0),  # Dimmer cyan for low confidence
    'joints': (255, 0, 255),        # Magenta
    'joints_low': (180, 0, 180),    # Dimmer magenta for low confidence
}

# PGA Tour averages by phase
PGA_AVERAGES = {
    'address': {'spine': 35, 'shoulders': 0, 'hips': 0, 'knee_flex': 25},
    'takeaway': {'spine': 35, 'shoulders': 30, 'hips': 15, 'knee_flex': 25},
    'top': {'spine': 35, 'shoulders': 90, 'hips': 45, 'knee_flex': 25},
    'downswing': {'spine': 35, 'shoulders': 60, 'hips': 25, 'knee_flex': 30},
    'impact': {'spine': 30, 'shoulders': 30, 'hips': 40, 'knee_flex': 20},
    'follow_through': {'spine': 25, 'shoulders': 60, 'hips': 60, 'knee_flex': 15},
    'finish': {'spine': 15, 'shoulders': 100, 'hips': 90, 'knee_flex': 10},
}

# MediaPipe Pose landmark indices (same as BlazePose 33 landmarks)
LANDMARKS = {
    'nose': 0,
    'left_eye_inner': 1,
    'left_eye': 2,
    'left_eye_outer': 3,
    'right_eye_inner': 4,
    'right_eye': 5,
    'right_eye_outer': 6,
    'left_ear': 7,
    'right_ear': 8,
    'mouth_left': 9,
    'mouth_right': 10,
    'left_shoulder': 11,
    'right_shoulder': 12,
    'left_elbow': 13,
    'right_elbow': 14,
    'left_wrist': 15,
    'right_wrist': 16,
    'left_pinky': 17,
    'right_pinky': 18,
    'left_index': 19,
    'right_index': 20,
    'left_thumb': 21,
    'right_thumb': 22,
    'left_hip': 23,
    'right_hip': 24,
    'left_knee': 25,
    'right_knee': 26,
    'left_ankle': 27,
    'right_ankle': 28,
    'left_heel': 29,
    'right_heel': 30,
    'left_foot_index': 31,
    'right_foot_index': 32,
}

# Proper anatomical connections (same as MediaPipe POSE_CONNECTIONS)
POSE_CONNECTIONS = [
    # Face
    (0, 1), (1, 2), (2, 3), (3, 7),  # Left eye to ear
    (0, 4), (4, 5), (5, 6), (6, 8),  # Right eye to ear
    (9, 10),  # Mouth

    # Torso
    (11, 12),  # Shoulders
    (11, 23), (12, 24),  # Shoulder to hip
    (23, 24),  # Hips

    # Left arm
    (11, 13), (13, 15),  # Shoulder -> elbow -> wrist
    (15, 17), (15, 19), (15, 21),  # Wrist to fingers
    (17, 19),  # Pinky to index

    # Right arm
    (12, 14), (14, 16),  # Shoulder -> elbow -> wrist
    (16, 18), (16, 20), (16, 22),  # Wrist to fingers
    (18, 20),  # Pinky to index

    # Left leg
    (23, 25), (25, 27),  # Hip -> knee -> ankle
    (27, 29), (27, 31), (29, 31),  # Ankle to foot

    # Right leg
    (24, 26), (26, 28),  # Hip -> knee -> ankle
    (28, 30), (28, 32), (30, 32),  # Ankle to foot
]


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


def draw_skeleton(frame, landmarks, width, height):
    """Draw proper anatomical skeleton connections with visibility-based intensity."""
    # Draw all connections
    for start_idx, end_idx in POSE_CONNECTIONS:
        start = get_point(landmarks, start_idx, width, height)
        end = get_point(landmarks, end_idx, width, height)

        # Check if landmarks are visible
        lm_start = landmarks[start_idx]
        lm_end = landmarks[end_idx]
        min_vis = min(lm_start.visibility, lm_end.visibility)

        # Draw if above threshold - use dimmer color for low confidence
        if min_vis > VISIBILITY_THRESHOLD:
            if min_vis > 0.5:
                # High confidence - full color, thick line
                color = COLORS['skeleton']
                thickness = 3
            else:
                # Low confidence - dimmer color, thinner line
                color = COLORS['skeleton_low']
                thickness = 2
            cv2.line(frame, start, end, color, thickness, cv2.LINE_AA)

    # Draw joint markers on key points
    key_joints = [
        LANDMARKS['nose'],
        LANDMARKS['left_shoulder'], LANDMARKS['right_shoulder'],
        LANDMARKS['left_elbow'], LANDMARKS['right_elbow'],
        LANDMARKS['left_wrist'], LANDMARKS['right_wrist'],
        LANDMARKS['left_hip'], LANDMARKS['right_hip'],
        LANDMARKS['left_knee'], LANDMARKS['right_knee'],
        LANDMARKS['left_ankle'], LANDMARKS['right_ankle'],
    ]

    for idx in key_joints:
        lm = landmarks[idx]
        # Draw if above threshold
        if lm.visibility > VISIBILITY_THRESHOLD:
            point = get_point(landmarks, idx, width, height)
            if lm.visibility > 0.5:
                # High confidence - larger, brighter
                cv2.circle(frame, point, 8, COLORS['joints'], -1, cv2.LINE_AA)
                cv2.circle(frame, point, 8, COLORS['skeleton'], 2, cv2.LINE_AA)
            else:
                # Low confidence - smaller, dimmer
                cv2.circle(frame, point, 5, COLORS['joints_low'], -1, cv2.LINE_AA)
                cv2.circle(frame, point, 5, COLORS['skeleton_low'], 2, cv2.LINE_AA)


def calculate_angle(p1, p2, p3):
    """Calculate angle at p2 between p1-p2-p3."""
    v1 = np.array([p1[0] - p2[0], p1[1] - p2[1]])
    v2 = np.array([p3[0] - p2[0], p3[1] - p2[1]])

    norm1, norm2 = np.linalg.norm(v1), np.linalg.norm(v2)
    if norm1 < 1e-6 or norm2 < 1e-6:
        return 0

    cos_angle = np.dot(v1, v2) / (norm1 * norm2)
    cos_angle = np.clip(cos_angle, -1, 1)
    return np.degrees(np.arccos(cos_angle))


def calculate_angle_to_vertical(p1, p2):
    """Calculate angle of line relative to vertical."""
    dx = p2[0] - p1[0]
    dy = p2[1] - p1[1]
    angle = math.degrees(math.atan2(dx, -dy))
    return abs(angle)


def calculate_metrics(landmarks, width, height):
    """Calculate golf swing metrics from pose landmarks."""
    # Get key points
    left_shoulder = get_point(landmarks, LANDMARKS['left_shoulder'], width, height)
    right_shoulder = get_point(landmarks, LANDMARKS['right_shoulder'], width, height)
    left_hip = get_point(landmarks, LANDMARKS['left_hip'], width, height)
    right_hip = get_point(landmarks, LANDMARKS['right_hip'], width, height)
    left_knee = get_point(landmarks, LANDMARKS['left_knee'], width, height)
    left_ankle = get_point(landmarks, LANDMARKS['left_ankle'], width, height)

    # Midpoints
    mid_shoulder = ((left_shoulder[0] + right_shoulder[0]) // 2,
                    (left_shoulder[1] + right_shoulder[1]) // 2)
    mid_hip = ((left_hip[0] + right_hip[0]) // 2,
               (left_hip[1] + right_hip[1]) // 2)

    # Spine angle
    spine_angle = calculate_angle_to_vertical(mid_hip, mid_shoulder)

    # Knee flex
    knee_angle = calculate_angle(left_hip, left_knee, left_ankle)
    knee_flex = 180 - knee_angle

    # Shoulder rotation (estimated from width)
    shoulder_width = abs(right_shoulder[0] - left_shoulder[0])
    max_sw = width * 0.22
    shoulder_rotation = max(0, min(90, 90 * (1 - shoulder_width / max_sw)))

    # Hip rotation
    hip_width = abs(right_hip[0] - left_hip[0])
    max_hw = width * 0.15
    hip_rotation = max(0, min(90, 90 * (1 - hip_width / max_hw)))

    return {
        'spine_angle': spine_angle,
        'shoulder_rotation': shoulder_rotation,
        'hip_rotation': hip_rotation,
        'knee_flex': knee_flex,
    }


def get_swing_phase(frame_num, total_frames):
    """Determine swing phase based on frame position."""
    progress = frame_num / total_frames

    if progress < 0.12:
        return 'address'
    elif progress < 0.25:
        return 'takeaway'
    elif progress < 0.42:
        return 'top'
    elif progress < 0.52:
        return 'downswing'
    elif progress < 0.60:
        return 'impact'
    elif progress < 0.78:
        return 'follow_through'
    else:
        return 'finish'


def draw_rounded_rect(frame, x1, y1, x2, y2, color, radius=10):
    """Draw a filled rounded rectangle."""
    cv2.rectangle(frame, (x1 + radius, y1), (x2 - radius, y2), color, -1)
    cv2.rectangle(frame, (x1, y1 + radius), (x2, y2 - radius), color, -1)
    cv2.circle(frame, (x1 + radius, y1 + radius), radius, color, -1)
    cv2.circle(frame, (x2 - radius, y1 + radius), radius, color, -1)
    cv2.circle(frame, (x1 + radius, y2 - radius), radius, color, -1)
    cv2.circle(frame, (x2 - radius, y2 - radius), radius, color, -1)


def draw_phase_bar(frame, phase, width):
    """Draw phase indicator bar at top."""
    phases = ['address', 'takeaway', 'top', 'downswing', 'impact', 'follow_through', 'finish']
    phase_names = ['SETUP', 'TAKEAWAY', 'TOP', 'DOWN', 'IMPACT', 'FOLLOW', 'FINISH']

    bar_h = 45
    phase_w = width // len(phases)

    # Background
    overlay = frame.copy()
    cv2.rectangle(overlay, (0, 0), (width, bar_h), COLORS['panel_bg'], -1)
    cv2.addWeighted(overlay, 0.85, frame, 0.15, 0, frame)

    for i, (p, name) in enumerate(zip(phases, phase_names)):
        x1 = i * phase_w
        x2 = (i + 1) * phase_w
        x_center = (x1 + x2) // 2

        if p == phase:
            cv2.rectangle(frame, (x1 + 2, 4), (x2 - 2, bar_h - 4), COLORS['excellent'], -1)
            text_color = COLORS['black']
            font_weight = 2
        else:
            text_color = COLORS['text_muted']
            font_weight = 1

        text_size = cv2.getTextSize(name, cv2.FONT_HERSHEY_SIMPLEX, 0.4, font_weight)[0]
        text_x = x_center - text_size[0] // 2
        cv2.putText(frame, name, (text_x, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.4,
                    text_color, font_weight, cv2.LINE_AA)


def draw_metrics_overlay(frame, metrics, phase, pga, width):
    """Draw PGA comparison panel."""
    panel_w = 200
    panel_h = 200
    panel_x = width - panel_w - 15
    panel_y = 55

    # Background
    overlay = frame.copy()
    draw_rounded_rect(overlay, panel_x, panel_y, panel_x + panel_w, panel_y + panel_h, COLORS['panel_bg'])
    cv2.addWeighted(overlay, 0.9, frame, 0.1, 0, frame)

    # Title
    title = f"vs PGA - {phase.replace('_', ' ').upper()}"
    cv2.putText(frame, title, (panel_x + 12, panel_y + 24),
                cv2.FONT_HERSHEY_SIMPLEX, 0.45, COLORS['white'], 1, cv2.LINE_AA)

    # Divider
    cv2.line(frame, (panel_x + 10, panel_y + 35), (panel_x + panel_w - 10, panel_y + 35),
             COLORS['panel_border'], 1)

    # Metrics
    comparisons = [
        ('Spine', metrics.get('spine_angle', 0), pga.get('spine', 35)),
        ('Shoulders', metrics.get('shoulder_rotation', 0), pga.get('shoulders', 0)),
        ('Hips', metrics.get('hip_rotation', 0), pga.get('hips', 0)),
        ('Knees', metrics.get('knee_flex', 0), pga.get('knee_flex', 25)),
    ]

    y = panel_y + 55
    for name, user_val, pga_val in comparisons:
        diff = user_val - pga_val
        abs_diff = abs(diff)

        if abs_diff <= 5:
            color = COLORS['excellent']
        elif abs_diff <= 10:
            color = COLORS['good']
        elif abs_diff <= 15:
            color = COLORS['warning']
        else:
            color = COLORS['bad']

        cv2.putText(frame, name, (panel_x + 12, y),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.4, COLORS['text_muted'], 1, cv2.LINE_AA)
        cv2.putText(frame, f"{user_val:.0f}", (panel_x + 90, y),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.45, color, 1, cv2.LINE_AA)

        sign = "+" if diff > 0 else ""
        cv2.putText(frame, f"({sign}{diff:.0f})", (panel_x + 130, y),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.35, color, 1, cv2.LINE_AA)

        # Progress bar
        bar_x = panel_x + 12
        bar_y = y + 8
        bar_w = panel_w - 24
        bar_h = 4

        cv2.rectangle(frame, (bar_x, bar_y), (bar_x + bar_w, bar_y + bar_h), (50, 50, 55), -1)
        accuracy = max(0, 1 - abs_diff / 30)
        cv2.rectangle(frame, (bar_x, bar_y), (bar_x + int(bar_w * accuracy), bar_y + bar_h), color, -1)

        y += 38

    cv2.putText(frame, "PGA Tour reference", (panel_x + 12, panel_y + panel_h - 10),
                cv2.FONT_HERSHEY_SIMPLEX, 0.3, COLORS['text_muted'], 1, cv2.LINE_AA)


def draw_legend(frame, height):
    """Draw tracking legend."""
    legend_x = 15
    legend_y = height - 120
    legend_w = 120
    legend_h = 105

    overlay = frame.copy()
    draw_rounded_rect(overlay, legend_x, legend_y, legend_x + legend_w, legend_y + legend_h, COLORS['panel_bg'])
    cv2.addWeighted(overlay, 0.85, frame, 0.15, 0, frame)

    cv2.putText(frame, "TRACKING", (legend_x + 12, legend_y + 22),
                cv2.FONT_HERSHEY_SIMPLEX, 0.4, COLORS['white'], 1, cv2.LINE_AA)

    items = [
        ("Body", COLORS['skeleton']),
        ("Joints", COLORS['joints']),
    ]

    y = legend_y + 50
    for name, color in items:
        cv2.line(frame, (legend_x + 12, y), (legend_x + 35, y), color, 3, cv2.LINE_AA)
        cv2.putText(frame, name, (legend_x + 45, y + 4), cv2.FONT_HERSHEY_SIMPLEX,
                    0.35, COLORS['white'], 1, cv2.LINE_AA)
        y += 25


def draw_slowmo_badge(frame, width, height):
    """Draw slow motion indicator."""
    badge_w = 140
    badge_h = 30
    badge_x = (width - badge_w) // 2
    badge_y = height - 50

    overlay = frame.copy()
    draw_rounded_rect(overlay, badge_x, badge_y, badge_x + badge_w, badge_y + badge_h, (0, 50, 100))
    cv2.addWeighted(overlay, 0.9, frame, 0.1, 0, frame)

    cv2.putText(frame, "SLOW MOTION", (badge_x + 15, badge_y + 21),
                cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 200, 255), 1, cv2.LINE_AA)


def main(video_path: str, output_path: str):
    """Generate enhanced annotated video with proper skeleton drawing."""

    model_path = download_model()

    base_options = python.BaseOptions(model_asset_path=model_path)
    options = vision.PoseLandmarkerOptions(
        base_options=base_options,
        running_mode=vision.RunningMode.VIDEO,
        num_poses=1,
        min_pose_detection_confidence=0.3,  # Lowered from 0.5 to detect more poses
        min_tracking_confidence=0.3         # Lowered from 0.5 for better tracking
    )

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

    # Key frames for slow motion
    key_frame_ranges = [
        (int(total_frames * 0.08), int(total_frames * 0.14)),   # Address
        (int(total_frames * 0.38), int(total_frames * 0.46)),   # Top
        (int(total_frames * 0.50), int(total_frames * 0.56)),   # Impact
        (int(total_frames * 0.80), int(total_frames * 0.88)),   # Finish
    ]

    with vision.PoseLandmarker.create_from_options(options) as landmarker:
        frame_num = 0

        while True:
            ret, frame = cap.read()
            if not ret:
                break

            frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=frame_rgb)

            timestamp_ms = int(frame_num * 1000 / fps)
            result = landmarker.detect_for_video(mp_image, timestamp_ms)

            metrics = {'spine_angle': 0, 'shoulder_rotation': 0, 'hip_rotation': 0, 'knee_flex': 0}
            phase = get_swing_phase(frame_num, total_frames)

            if result.pose_landmarks and len(result.pose_landmarks) > 0:
                landmarks = result.pose_landmarks[0]

                # Draw skeleton with proper connections
                draw_skeleton(frame, landmarks, width, height)

                # Calculate metrics for overlay
                metrics = calculate_metrics(landmarks, width, height)

            # Draw UI elements
            draw_phase_bar(frame, phase, width)
            pga = PGA_AVERAGES.get(phase, PGA_AVERAGES['address'])
            draw_metrics_overlay(frame, metrics, phase, pga, width)
            draw_legend(frame, height)

            # Check for slow motion
            is_slowmo = any(start <= frame_num <= end for start, end in key_frame_ranges)

            if is_slowmo:
                draw_slowmo_badge(frame, width, height)
                for _ in range(3):
                    out.write(frame)
            else:
                out.write(frame)

            frame_num += 1

            if frame_num % 30 == 0:
                print(f"Processing frame {frame_num}/{total_frames}")

    cap.release()
    out.release()

    print(f"\nEnhanced video saved to: {output_path}")
    return {"output_path": output_path, "frames_processed": frame_num}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Generate enhanced swing analysis video")
    parser.add_argument("--video", "-v", required=True, help="Path to video file")
    parser.add_argument("--output", "-o", default=".tmp/report/enhanced_swing.mp4", help="Output video path")
    args = parser.parse_args()

    result = main(args.video, args.output)
    print(json.dumps(result, indent=2))
