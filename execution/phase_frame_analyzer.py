#!/usr/bin/env python3
"""
Script: phase_frame_analyzer.py
Purpose: Generate annotated still frames for each swing phase with Sportsbox AI-style visual indicators

Features:
- Extracts key frames for each of the 7 swing phases
- Draws skeleton overlay with pose detection
- Shows angle measurements on the body
- Color-coded indicators (GREEN/YELLOW/RED) based on PGA Tour comparison
- Returns metrics and frame paths for display in the app

Usage:
    python phase_frame_analyzer.py --video path/to/swing.mp4 --output .tmp/phase_frames/
"""

import argparse
import os
import json
import math
import urllib.request
from pathlib import Path
from typing import Dict, Tuple, Any

import cv2
import numpy as np
import mediapipe as mp
from mediapipe.tasks import python
from mediapipe.tasks.python import vision

# Visibility threshold
VISIBILITY_THRESHOLD = 0.2

# Color definitions (BGR for OpenCV)
RATING_COLORS = {
    'excellent': (100, 255, 100),    # GREEN - within 5 degrees of PGA
    'good': (100, 230, 255),         # YELLOW - within 10 degrees
    'needs_work': (50, 180, 255),    # ORANGE - within 15 degrees
    'bad': (80, 80, 255),            # RED - more than 15 degrees off
}

# Skeleton colors
SKELETON_COLOR = (255, 255, 0)      # Cyan
JOINT_COLOR = (255, 0, 255)         # Magenta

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

PHASE_DISPLAY_NAMES = {
    'address': 'SETUP',
    'takeaway': 'TAKEAWAY',
    'top': 'TOP OF BACKSWING',
    'downswing': 'DOWNSWING',
    'impact': 'IMPACT',
    'follow_through': 'FOLLOW THROUGH',
    'finish': 'FINISH',
}

# Fallback frame positions (percentage of video) - used only if pose detection fails
FALLBACK_PHASE_POSITIONS = {
    'address': 0.10,
    'takeaway': 0.22,
    'top': 0.40,
    'downswing': 0.50,
    'impact': 0.55,
    'follow_through': 0.70,
    'finish': 0.85,
}

# MediaPipe landmarks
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

# Anatomical connections
POSE_CONNECTIONS = [
    (11, 12),  # Shoulders
    (11, 23), (12, 24),  # Shoulder to hip
    (23, 24),  # Hips
    (11, 13), (13, 15),  # Left arm
    (12, 14), (14, 16),  # Right arm
    (23, 25), (25, 27),  # Left leg
    (24, 26), (26, 28),  # Right leg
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


def detect_swing_phases(video_path: str, sample_interval: int = 3) -> Dict[str, int]:
    """
    Detect actual swing phase frames using pose-based wrist tracking.

    Algorithm:
    1. Track wrist Y positions across video (every Nth frame for speed)
    2. Find "Top" = frame where wrist Y is minimum (hands at highest point)
    3. Find "Impact" = frame with maximum downward wrist velocity
    4. Calculate other phases relative to these anchor points

    Returns dict mapping phase names to frame numbers.
    """
    model_path = download_model()

    base_options = python.BaseOptions(model_asset_path=model_path)
    options = vision.PoseLandmarkerOptions(
        base_options=base_options,
        running_mode=vision.RunningMode.VIDEO,
        num_poses=1,
        min_pose_detection_confidence=0.3,
        min_tracking_confidence=0.3
    )

    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        print(f"Warning: Could not open video for phase detection: {video_path}")
        return None

    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    fps = cap.get(cv2.CAP_PROP_FPS)
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

    if total_frames < 30:
        cap.release()
        print("Warning: Video too short for phase detection")
        return None

    # Track wrist positions across frames
    wrist_data = []  # [(frame_num, avg_wrist_y, left_wrist_y, right_wrist_y)]

    print("Analyzing swing motion...")

    with vision.PoseLandmarker.create_from_options(options) as landmarker:
        frame_num = 0
        while True:
            ret, frame = cap.read()
            if not ret:
                break

            # Sample every Nth frame for speed
            if frame_num % sample_interval == 0:
                frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=frame_rgb)
                timestamp_ms = int(frame_num * 1000 / fps) if fps > 0 else frame_num * 33

                result = landmarker.detect_for_video(mp_image, timestamp_ms)

                if result.pose_landmarks and len(result.pose_landmarks) > 0:
                    landmarks = result.pose_landmarks[0]

                    # Get wrist positions (Y coordinate - lower Y means higher in image)
                    left_wrist = landmarks[LANDMARKS['left_wrist']]
                    right_wrist = landmarks[LANDMARKS['right_wrist']]

                    # Only use if visibility is acceptable
                    if left_wrist.visibility > 0.3 or right_wrist.visibility > 0.3:
                        left_y = left_wrist.y * height if left_wrist.visibility > 0.3 else None
                        right_y = right_wrist.y * height if right_wrist.visibility > 0.3 else None

                        # Use average of visible wrists
                        if left_y and right_y:
                            avg_y = (left_y + right_y) / 2
                        elif left_y:
                            avg_y = left_y
                        else:
                            avg_y = right_y

                        wrist_data.append((frame_num, avg_y, left_y, right_y))

            frame_num += 1

    cap.release()

    if len(wrist_data) < 10:
        print("Warning: Not enough pose data for phase detection")
        return None

    # Find key frames using wrist motion analysis
    frames = [d[0] for d in wrist_data]
    wrist_y = [d[1] for d in wrist_data]

    # Smooth the data to reduce noise
    smoothed_y = []
    window = 3
    for i in range(len(wrist_y)):
        start = max(0, i - window)
        end = min(len(wrist_y), i + window + 1)
        smoothed_y.append(sum(wrist_y[start:end]) / (end - start))

    # Calculate velocity (rate of change)
    velocity = []
    for i in range(1, len(smoothed_y)):
        v = smoothed_y[i] - smoothed_y[i-1]  # positive = moving down, negative = moving up
        velocity.append(v)
    velocity.insert(0, 0)  # First frame has no velocity

    # Find TOP: minimum Y (hands at highest point in the backswing)
    # Look in the first 60% of the video for the top
    search_end = int(len(wrist_data) * 0.65)
    search_start = int(len(wrist_data) * 0.15)  # Skip first 15% (address)

    top_idx = search_start
    min_y = smoothed_y[search_start]
    for i in range(search_start, search_end):
        if smoothed_y[i] < min_y:
            min_y = smoothed_y[i]
            top_idx = i

    top_frame = frames[top_idx]

    # Find IMPACT: maximum downward velocity after top
    # Impact has the fastest downward motion (largest positive velocity)
    impact_search_start = top_idx
    impact_search_end = min(len(velocity), top_idx + int(len(wrist_data) * 0.3))

    impact_idx = impact_search_start
    max_velocity = 0
    for i in range(impact_search_start, impact_search_end):
        if velocity[i] > max_velocity:
            max_velocity = velocity[i]
            impact_idx = i

    impact_frame = frames[impact_idx]

    # Find ADDRESS: stable position before significant motion starts
    # Look for first 10% or where velocity starts increasing
    address_idx = 0
    motion_threshold = max(abs(v) for v in velocity[:search_start]) * 0.3 if search_start > 0 else 0.5
    for i in range(min(search_start, len(velocity))):
        if abs(velocity[i]) > motion_threshold:
            address_idx = max(0, i - 2)
            break

    address_frame = frames[address_idx]

    # Find FINISH: stable position at end
    # Look in last 20% for where motion settles
    finish_search_start = int(len(wrist_data) * 0.75)
    finish_idx = len(wrist_data) - 1

    # Find where velocity settles down
    for i in range(finish_search_start, len(velocity)):
        if abs(velocity[i]) < motion_threshold:
            finish_idx = i
            break

    finish_frame = frames[min(finish_idx, len(frames) - 1)]

    # Calculate intermediate phases relative to anchors
    # TAKEAWAY: ~40% of the way from address to top
    takeaway_frame = address_frame + int((top_frame - address_frame) * 0.4)

    # DOWNSWING: ~40% of the way from top to impact
    downswing_frame = top_frame + int((impact_frame - top_frame) * 0.4)

    # FOLLOW_THROUGH: ~40% of the way from impact to finish
    follow_through_frame = impact_frame + int((finish_frame - impact_frame) * 0.4)

    phase_frames = {
        'address': address_frame,
        'takeaway': takeaway_frame,
        'top': top_frame,
        'downswing': downswing_frame,
        'impact': impact_frame,
        'follow_through': follow_through_frame,
        'finish': finish_frame,
    }

    print(f"Detected phases: Address={address_frame}, Takeaway={takeaway_frame}, "
          f"Top={top_frame}, Downswing={downswing_frame}, Impact={impact_frame}, "
          f"Follow-through={follow_through_frame}, Finish={finish_frame}")

    return phase_frames


def get_rating_and_color(user_value: float, pga_value: float) -> Tuple[str, Tuple[int, int, int], str]:
    """Get rating, color, and indicator text based on deviation from PGA average."""
    diff = abs(user_value - pga_value)
    if diff <= 5:
        return 'excellent', RATING_COLORS['excellent'], 'GREEN'
    elif diff <= 10:
        return 'good', RATING_COLORS['good'], 'YELLOW'
    elif diff <= 15:
        return 'needs_work', RATING_COLORS['needs_work'], 'ORANGE'
    else:
        return 'bad', RATING_COLORS['bad'], 'RED'


def get_point(landmarks, idx: int, width: int, height: int) -> Tuple[int, int]:
    """Get pixel coordinates for a landmark."""
    lm = landmarks[idx]
    return (int(lm.x * width), int(lm.y * height))


def calculate_angle(p1: Tuple[int, int], p2: Tuple[int, int], p3: Tuple[int, int]) -> float:
    """Calculate angle at p2 between p1-p2-p3."""
    v1 = np.array([p1[0] - p2[0], p1[1] - p2[1]])
    v2 = np.array([p3[0] - p2[0], p3[1] - p2[1]])

    norm1, norm2 = np.linalg.norm(v1), np.linalg.norm(v2)
    if norm1 < 1e-6 or norm2 < 1e-6:
        return 0

    cos_angle = np.dot(v1, v2) / (norm1 * norm2)
    cos_angle = np.clip(cos_angle, -1, 1)
    return np.degrees(np.arccos(cos_angle))


def calculate_angle_to_vertical(p1: Tuple[int, int], p2: Tuple[int, int]) -> float:
    """Calculate angle of line relative to vertical."""
    dx = p2[0] - p1[0]
    dy = p2[1] - p1[1]
    angle = math.degrees(math.atan2(dx, -dy))
    return abs(angle)


def calculate_metrics(landmarks, width: int, height: int) -> Dict[str, float]:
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


def draw_skeleton(frame, landmarks, width: int, height: int):
    """Draw skeleton with visibility-based intensity."""
    # Draw connections
    for start_idx, end_idx in POSE_CONNECTIONS:
        lm_start = landmarks[start_idx]
        lm_end = landmarks[end_idx]
        min_vis = min(lm_start.visibility, lm_end.visibility)

        if min_vis > VISIBILITY_THRESHOLD:
            start = get_point(landmarks, start_idx, width, height)
            end = get_point(landmarks, end_idx, width, height)
            thickness = 4 if min_vis > 0.5 else 2
            cv2.line(frame, start, end, SKELETON_COLOR, thickness, cv2.LINE_AA)

    # Draw joints
    key_joints = [
        LANDMARKS['left_shoulder'], LANDMARKS['right_shoulder'],
        LANDMARKS['left_elbow'], LANDMARKS['right_elbow'],
        LANDMARKS['left_wrist'], LANDMARKS['right_wrist'],
        LANDMARKS['left_hip'], LANDMARKS['right_hip'],
        LANDMARKS['left_knee'], LANDMARKS['right_knee'],
        LANDMARKS['left_ankle'], LANDMARKS['right_ankle'],
    ]

    for idx in key_joints:
        lm = landmarks[idx]
        if lm.visibility > VISIBILITY_THRESHOLD:
            point = get_point(landmarks, idx, width, height)
            size = 10 if lm.visibility > 0.5 else 6
            cv2.circle(frame, point, size, JOINT_COLOR, -1, cv2.LINE_AA)
            cv2.circle(frame, point, size, SKELETON_COLOR, 2, cv2.LINE_AA)


def draw_angle_annotation(frame, position: Tuple[int, int], metric_name: str,
                          user_value: float, pga_value: float, offset: Tuple[int, int] = (0, 0)):
    """
    Draw angle measurement with color-coded indicator on the frame.

    Layout:
    ┌──────────────┐
    │ Spine Angle  │
    │   42°        │  <- Large colored text
    │ PGA: 35°     │  <- Small gray text
    │ [●] +7°      │  <- Colored indicator + deviation
    └──────────────┘
    """
    rating, color, indicator_text = get_rating_and_color(user_value, pga_value)
    diff = user_value - pga_value
    sign = '+' if diff > 0 else ''

    # Panel dimensions
    panel_w, panel_h = 130, 75
    x = position[0] + offset[0]
    y = position[1] + offset[1]

    # Ensure panel is within frame bounds
    frame_h, frame_w = frame.shape[:2]
    x = max(5, min(x, frame_w - panel_w - 5))
    y = max(5, min(y, frame_h - panel_h - 5))

    # Semi-transparent background
    overlay = frame.copy()
    cv2.rectangle(overlay, (x, y), (x + panel_w, y + panel_h), (20, 20, 25), -1)
    cv2.rectangle(overlay, (x, y), (x + panel_w, y + panel_h), color, 2)
    cv2.addWeighted(overlay, 0.85, frame, 0.15, 0, frame)

    # Metric name (small, white)
    cv2.putText(frame, metric_name, (x + 8, y + 16),
                cv2.FONT_HERSHEY_SIMPLEX, 0.4, (200, 200, 200), 1, cv2.LINE_AA)

    # User value (large, colored)
    cv2.putText(frame, f"{user_value:.0f}", (x + 8, y + 42),
                cv2.FONT_HERSHEY_SIMPLEX, 0.9, color, 2, cv2.LINE_AA)
    cv2.putText(frame, f"", (x + 55, y + 42),
                cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 1, cv2.LINE_AA)

    # PGA reference (small, gray)
    cv2.putText(frame, f"PGA: {pga_value}", (x + 65, y + 42),
                cv2.FONT_HERSHEY_SIMPLEX, 0.35, (140, 140, 150), 1, cv2.LINE_AA)

    # Indicator circle and deviation
    cv2.circle(frame, (x + 18, y + 62), 8, color, -1, cv2.LINE_AA)
    cv2.putText(frame, f"{sign}{diff:.0f}", (x + 32, y + 67),
                cv2.FONT_HERSHEY_SIMPLEX, 0.45, color, 1, cv2.LINE_AA)

    # Rating text
    cv2.putText(frame, indicator_text, (x + 70, y + 67),
                cv2.FONT_HERSHEY_SIMPLEX, 0.35, color, 1, cv2.LINE_AA)


def draw_phase_header(frame, phase_name: str, width: int):
    """Draw phase name header at top of frame."""
    header_h = 50

    # Background
    overlay = frame.copy()
    cv2.rectangle(overlay, (0, 0), (width, header_h), (20, 25, 30), -1)
    cv2.addWeighted(overlay, 0.9, frame, 0.1, 0, frame)

    # Phase name
    text = phase_name
    text_size = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, 0.8, 2)[0]
    text_x = (width - text_size[0]) // 2
    cv2.putText(frame, text, (text_x, 35),
                cv2.FONT_HERSHEY_SIMPLEX, 0.8, (100, 255, 218), 2, cv2.LINE_AA)


def draw_overall_rating(frame, metrics: Dict[str, float], pga: Dict[str, float],
                        width: int, height: int):
    """Draw overall rating summary at bottom of frame."""
    ratings = {'excellent': 0, 'good': 0, 'needs_work': 0, 'bad': 0}

    metric_pairs = [
        (metrics.get('spine_angle', 0), pga.get('spine', 35)),
        (metrics.get('shoulder_rotation', 0), pga.get('shoulders', 0)),
        (metrics.get('hip_rotation', 0), pga.get('hips', 0)),
        (metrics.get('knee_flex', 0), pga.get('knee_flex', 25)),
    ]

    for user_val, pga_val in metric_pairs:
        rating, _, _ = get_rating_and_color(user_val, pga_val)
        ratings[rating] += 1

    # Calculate score (0-100)
    score = (ratings['excellent'] * 25 + ratings['good'] * 18 +
             ratings['needs_work'] * 10 + ratings['bad'] * 0)

    # Draw summary bar at bottom
    bar_h = 45
    bar_y = height - bar_h

    overlay = frame.copy()
    cv2.rectangle(overlay, (0, bar_y), (width, height), (20, 25, 30), -1)
    cv2.addWeighted(overlay, 0.9, frame, 0.1, 0, frame)

    # Score
    cv2.putText(frame, f"SCORE: {score}/100", (15, bar_y + 30),
                cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2, cv2.LINE_AA)

    # Rating counts with colored circles
    x = width - 280
    for rating_name, count, color in [
        ('', ratings['excellent'], RATING_COLORS['excellent']),
        ('', ratings['good'], RATING_COLORS['good']),
        ('', ratings['needs_work'], RATING_COLORS['needs_work']),
        ('', ratings['bad'], RATING_COLORS['bad']),
    ]:
        cv2.circle(frame, (x, bar_y + 22), 10, color, -1, cv2.LINE_AA)
        cv2.putText(frame, str(count), (x + 18, bar_y + 28),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1, cv2.LINE_AA)
        x += 55

    return score


def create_phase_frame(video_path: str, frame_number: int, phase_name: str,
                       output_path: str, landmarker) -> Dict[str, Any]:
    """
    Create a single annotated phase frame.

    Returns dict with frame metadata and measurements.
    """
    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        return {'error': f"Could not open video: {video_path}"}

    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    fps = cap.get(cv2.CAP_PROP_FPS)

    # Seek to frame
    cap.set(cv2.CAP_PROP_POS_FRAMES, frame_number)
    ret, frame = cap.read()
    cap.release()

    if not ret:
        return {'error': f"Could not read frame {frame_number}"}

    # Run pose detection
    frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=frame_rgb)
    timestamp_ms = int(frame_number * 1000 / fps)

    result = landmarker.detect_for_video(mp_image, timestamp_ms)

    metrics = {'spine_angle': 0, 'shoulder_rotation': 0, 'hip_rotation': 0, 'knee_flex': 0}
    pga = PGA_AVERAGES.get(phase_name, PGA_AVERAGES['address'])

    if result.pose_landmarks and len(result.pose_landmarks) > 0:
        landmarks = result.pose_landmarks[0]

        # Draw skeleton
        draw_skeleton(frame, landmarks, width, height)

        # Calculate metrics
        metrics = calculate_metrics(landmarks, width, height)

        # Get key landmark positions for annotation placement
        left_shoulder = get_point(landmarks, LANDMARKS['left_shoulder'], width, height)
        right_shoulder = get_point(landmarks, LANDMARKS['right_shoulder'], width, height)
        left_hip = get_point(landmarks, LANDMARKS['left_hip'], width, height)
        right_hip = get_point(landmarks, LANDMARKS['right_hip'], width, height)
        left_knee = get_point(landmarks, LANDMARKS['left_knee'], width, height)

        mid_shoulder = ((left_shoulder[0] + right_shoulder[0]) // 2,
                        (left_shoulder[1] + right_shoulder[1]) // 2)
        mid_hip = ((left_hip[0] + right_hip[0]) // 2,
                   (left_hip[1] + right_hip[1]) // 2)

        # Draw angle annotations near relevant body parts
        # Spine - near torso center
        spine_pos = ((mid_shoulder[0] + mid_hip[0]) // 2,
                     (mid_shoulder[1] + mid_hip[1]) // 2)
        draw_angle_annotation(frame, spine_pos, "Spine Angle",
                              metrics['spine_angle'], pga['spine'],
                              offset=(80, -30))

        # Shoulders - near shoulder
        draw_angle_annotation(frame, right_shoulder, "Shoulders",
                              metrics['shoulder_rotation'], pga['shoulders'],
                              offset=(20, -60))

        # Hips - near hip
        draw_angle_annotation(frame, right_hip, "Hips",
                              metrics['hip_rotation'], pga['hips'],
                              offset=(30, 20))

        # Knee - near knee
        draw_angle_annotation(frame, left_knee, "Knee Flex",
                              metrics['knee_flex'], pga['knee_flex'],
                              offset=(-150, -20))

    # Draw phase header
    draw_phase_header(frame, PHASE_DISPLAY_NAMES.get(phase_name, phase_name.upper()), width)

    # Draw overall rating
    score = draw_overall_rating(frame, metrics, pga, width, height)

    # Save annotated frame
    os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
    cv2.imwrite(output_path, frame)

    # Determine overall rating
    ratings_count = {'excellent': 0, 'good': 0, 'needs_work': 0, 'bad': 0}
    for metric_key, pga_key in [('spine_angle', 'spine'), ('shoulder_rotation', 'shoulders'),
                                 ('hip_rotation', 'hips'), ('knee_flex', 'knee_flex')]:
        rating, _, _ = get_rating_and_color(metrics.get(metric_key, 0), pga.get(pga_key, 0))
        ratings_count[rating] += 1

    # Overall rating based on most common
    overall = max(ratings_count, key=ratings_count.get)

    return {
        'phase': phase_name,
        'frame_number': frame_number,
        'frame_path': output_path,
        'metrics': metrics,
        'pga_reference': pga,
        'score': score,
        'overall_rating': overall,
        'rating_counts': ratings_count,
    }


def generate_all_phase_frames(video_path: str, output_dir: str) -> Dict[str, Any]:
    """
    Generate annotated frames for all 7 swing phases.

    Uses pose-based wrist tracking to detect actual swing phases,
    falling back to fixed percentages if detection fails.

    Returns dict with all phase data and file paths.
    """
    # First, detect actual swing phases using pose tracking
    print("Detecting swing phases...")
    phase_frames = detect_swing_phases(video_path)

    # Fallback to percentage-based if detection fails
    if phase_frames is None:
        print("Using fallback percentage-based phase detection")
        cap = cv2.VideoCapture(video_path)
        if not cap.isOpened():
            return {'error': f"Could not open video: {video_path}"}
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        cap.release()

        phase_frames = {
            phase: int(total_frames * pct)
            for phase, pct in FALLBACK_PHASE_POSITIONS.items()
        }

    # Download model if needed
    model_path = download_model()

    # Setup pose landmarker
    base_options = python.BaseOptions(model_asset_path=model_path)
    options = vision.PoseLandmarkerOptions(
        base_options=base_options,
        running_mode=vision.RunningMode.VIDEO,
        num_poses=1,
        min_pose_detection_confidence=0.3,
        min_tracking_confidence=0.3
    )

    os.makedirs(output_dir, exist_ok=True)

    results = {}

    # Process phases in order
    phase_order = ['address', 'takeaway', 'top', 'downswing', 'impact', 'follow_through', 'finish']

    with vision.PoseLandmarker.create_from_options(options) as landmarker:
        for phase_name in phase_order:
            frame_num = phase_frames.get(phase_name, 0)
            output_path = os.path.join(output_dir, f"{phase_name}_annotated.jpg")

            print(f"Processing {phase_name} (frame {frame_num})...")

            result = create_phase_frame(
                video_path, frame_num, phase_name,
                output_path, landmarker
            )

            results[phase_name] = result

    # Calculate overall summary
    total_score = sum(r.get('score', 0) for r in results.values() if 'score' in r)
    avg_score = total_score / len(results) if results else 0

    results['summary'] = {
        'total_phases': len(phase_order),
        'average_score': avg_score,
        'video_path': video_path,
        'output_dir': output_dir,
        'detection_method': 'pose-based' if phase_frames else 'fallback',
    }

    print(f"\nAnalysis complete! Average score: {avg_score:.0f}/100")

    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Generate annotated phase frames for golf swing analysis")
    parser.add_argument("--video", "-v", required=True, help="Path to video file")
    parser.add_argument("--output", "-o", default=".tmp/phase_frames", help="Output directory for frames")
    args = parser.parse_args()

    results = generate_all_phase_frames(args.video, args.output)

    # Print results as JSON
    print("\n" + "="*50)
    print(json.dumps(results, indent=2, default=str))
