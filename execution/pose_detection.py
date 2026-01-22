#!/usr/bin/env python3
"""
Script: pose_detection.py
Purpose: Detect body pose using MediaPipe and calculate golf swing angles

Usage:
    python pose_detection.py --video path/to/swing.mp4 --output .tmp/pose_analysis.json
"""

import argparse
import os
import json
import math
from datetime import datetime

import cv2
import numpy as np
import mediapipe as mp


# MediaPipe Pose landmarks
mp_pose = mp.solutions.pose
mp_drawing = mp.solutions.drawing_utils
mp_drawing_styles = mp.solutions.drawing_styles

# Key landmark indices
LANDMARKS = {
    'nose': 0,
    'left_eye': 2,
    'right_eye': 5,
    'left_ear': 7,
    'right_ear': 8,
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


def calculate_angle(p1, p2, p3):
    """
    Calculate angle at p2 between lines p1-p2 and p2-p3.
    Returns angle in degrees.
    """
    v1 = np.array([p1[0] - p2[0], p1[1] - p2[1]])
    v2 = np.array([p3[0] - p2[0], p3[1] - p2[1]])

    cos_angle = np.dot(v1, v2) / (np.linalg.norm(v1) * np.linalg.norm(v2) + 1e-6)
    cos_angle = np.clip(cos_angle, -1, 1)
    angle = np.degrees(np.arccos(cos_angle))

    return angle


def calculate_angle_to_vertical(p1, p2):
    """
    Calculate angle of line p1-p2 relative to vertical.
    Returns angle in degrees (0 = vertical, positive = leaning right).
    """
    dx = p2[0] - p1[0]
    dy = p2[1] - p1[1]

    # Angle from vertical (y-axis pointing down in image coordinates)
    angle = math.degrees(math.atan2(dx, -dy))

    return angle


def get_landmark_point(landmarks, idx, width, height):
    """Get pixel coordinates for a landmark."""
    lm = landmarks.landmark[idx]
    return (int(lm.x * width), int(lm.y * height), lm.visibility)


def analyze_pose(landmarks, width, height):
    """
    Analyze pose landmarks and calculate golf swing metrics.
    """
    # Get key points
    points = {}
    for name, idx in LANDMARKS.items():
        x, y, vis = get_landmark_point(landmarks, idx, width, height)
        points[name] = {'x': x, 'y': y, 'visibility': vis}

    # Calculate midpoints
    mid_shoulder = {
        'x': (points['left_shoulder']['x'] + points['right_shoulder']['x']) // 2,
        'y': (points['left_shoulder']['y'] + points['right_shoulder']['y']) // 2
    }
    mid_hip = {
        'x': (points['left_hip']['x'] + points['right_hip']['x']) // 2,
        'y': (points['left_hip']['y'] + points['right_hip']['y']) // 2
    }

    # === SPINE ANGLE ===
    # Angle of line from mid-hip to mid-shoulder relative to vertical
    spine_angle = abs(calculate_angle_to_vertical(
        (mid_hip['x'], mid_hip['y']),
        (mid_shoulder['x'], mid_shoulder['y'])
    ))

    # === HIP ROTATION ===
    # Estimate based on hip width ratio (face-on view)
    hip_width = abs(points['right_hip']['x'] - points['left_hip']['x'])
    # In a face-on view, max hip width is at 0 rotation
    # Assume max width is ~0.15 of frame width
    max_hip_width = width * 0.15
    hip_rotation = max(0, min(90, 90 * (1 - hip_width / max_hip_width)))

    # === SHOULDER ROTATION ===
    # Similar approach for shoulders
    shoulder_width = abs(points['right_shoulder']['x'] - points['left_shoulder']['x'])
    max_shoulder_width = width * 0.20
    shoulder_rotation = max(0, min(90, 90 * (1 - shoulder_width / max_shoulder_width)))

    # === KNEE FLEX ===
    # Angle at left knee
    left_knee_angle = calculate_angle(
        (points['left_hip']['x'], points['left_hip']['y']),
        (points['left_knee']['x'], points['left_knee']['y']),
        (points['left_ankle']['x'], points['left_ankle']['y'])
    )
    knee_flex = 180 - left_knee_angle

    # === ARM ANGLES ===
    # Left arm angle (shoulder-elbow-wrist)
    left_arm_angle = calculate_angle(
        (points['left_shoulder']['x'], points['left_shoulder']['y']),
        (points['left_elbow']['x'], points['left_elbow']['y']),
        (points['left_wrist']['x'], points['left_wrist']['y'])
    )

    return {
        'spine_angle': round(spine_angle, 1),
        'hip_rotation': round(hip_rotation, 1),
        'shoulder_rotation': round(shoulder_rotation, 1),
        'knee_flex': round(knee_flex, 1),
        'left_arm_angle': round(left_arm_angle, 1),
        'points': points,
        'mid_shoulder': mid_shoulder,
        'mid_hip': mid_hip,
    }


def process_video(video_path: str, output_path: str = None):
    """
    Process video and extract pose data for each frame.
    """
    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        raise ValueError(f"Could not open video: {video_path}")

    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    fps = cap.get(cv2.CAP_PROP_FPS)
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))

    print(f"Video: {width}x{height} @ {fps:.1f} FPS, {total_frames} frames")

    results = {
        'video_path': video_path,
        'width': width,
        'height': height,
        'fps': fps,
        'total_frames': total_frames,
        'analyzed_at': datetime.now().isoformat(),
        'frames': []
    }

    with mp_pose.Pose(
        static_image_mode=False,
        model_complexity=2,
        enable_segmentation=False,
        min_detection_confidence=0.5,
        min_tracking_confidence=0.5
    ) as pose:

        frame_num = 0
        while True:
            ret, frame = cap.read()
            if not ret:
                break

            # Convert to RGB for MediaPipe
            frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            pose_results = pose.process(frame_rgb)

            frame_data = {
                'frame_num': frame_num,
                'pose_detected': False,
                'measurements': None,
                'landmarks': None
            }

            if pose_results.pose_landmarks:
                frame_data['pose_detected'] = True
                analysis = analyze_pose(pose_results.pose_landmarks, width, height)
                frame_data['measurements'] = {
                    'spine_angle': analysis['spine_angle'],
                    'hip_rotation': analysis['hip_rotation'],
                    'shoulder_rotation': analysis['shoulder_rotation'],
                    'knee_flex': analysis['knee_flex'],
                    'left_arm_angle': analysis['left_arm_angle'],
                }
                frame_data['landmarks'] = {
                    'points': {k: {'x': v['x'], 'y': v['y']} for k, v in analysis['points'].items()},
                    'mid_shoulder': analysis['mid_shoulder'],
                    'mid_hip': analysis['mid_hip'],
                }

            results['frames'].append(frame_data)
            frame_num += 1

            if frame_num % 30 == 0:
                print(f"Processed frame {frame_num}/{total_frames}")

    cap.release()

    # Save results
    if output_path:
        os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
        with open(output_path, 'w') as f:
            json.dump(results, f, indent=2)
        print(f"Pose analysis saved to: {output_path}")

    return results


def main(video_path: str, output_path: str):
    """Main function."""
    return process_video(video_path, output_path)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Detect pose in golf swing video")
    parser.add_argument("--video", "-v", required=True, help="Path to video file")
    parser.add_argument("--output", "-o", default=".tmp/pose_analysis.json", help="Output JSON path")
    args = parser.parse_args()

    result = main(args.video, args.output)
    print(f"Processed {len(result['frames'])} frames")
