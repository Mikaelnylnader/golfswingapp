#!/usr/bin/env python3
"""
Script: generate_video_report.py
Purpose: Generate an annotated video with swing analysis overlay and angle lines

Usage:
    python generate_video_report.py --video path/to/swing.mp4 --comparison .tmp/comparison.json --output .tmp/report/annotated_swing.mp4
"""

import argparse
import os
import json
from pathlib import Path

import cv2
import numpy as np


# Colors (BGR format for OpenCV)
COLORS = {
    "excellent": (0, 200, 0),       # Green
    "good": (0, 200, 100),          # Light green
    "needs_work": (0, 165, 255),    # Orange
    "significant_deviation": (0, 0, 255),  # Red
    "unknown": (128, 128, 128),     # Gray
    "white": (255, 255, 255),
    "black": (0, 0, 0),
    "panel_bg": (40, 40, 40),
    "spine_line": (0, 255, 255),    # Yellow - spine
    "arm_line": (255, 0, 255),      # Magenta - arms
    "club_line": (255, 165, 0),     # Blue-ish - club
    "hip_line": (0, 255, 0),        # Green - hips
    "shoulder_line": (255, 100, 100), # Light blue - shoulders
    "vertical_ref": (100, 100, 100),  # Gray - reference lines
}

PHASE_NAMES = {
    "address": "Address",
    "takeaway": "Takeaway",
    "top": "Top of Backswing",
    "downswing": "Downswing",
    "impact": "Impact",
    "follow_through": "Follow Through",
    "finish": "Finish"
}

PHASE_ORDER = ["address", "takeaway", "top", "downswing", "impact", "follow_through", "finish"]


def get_phase_for_frame(frame_num: int, frame_mapping: dict) -> tuple:
    """
    Determine which phase a frame belongs to.
    Returns (phase_name, is_key_frame)
    """
    phases_sorted = sorted(frame_mapping.items(), key=lambda x: x[1])

    current_phase = phases_sorted[0][0]
    is_key_frame = False

    for i, (phase, key_frame) in enumerate(phases_sorted):
        if frame_num == key_frame:
            return phase, True
        elif frame_num < key_frame:
            if i > 0:
                current_phase = phases_sorted[i-1][0]
            break
        current_phase = phase

    return current_phase, False


def draw_angle_line(frame, center, angle_deg, length, color, thickness=3, label=None):
    """Draw a line from center point at given angle."""
    angle_rad = np.radians(angle_deg)
    end_x = int(center[0] + length * np.sin(angle_rad))
    end_y = int(center[1] - length * np.cos(angle_rad))

    cv2.line(frame, center, (end_x, end_y), color, thickness)

    # Draw small circle at pivot point
    cv2.circle(frame, center, 5, color, -1)

    if label:
        label_x = end_x + 10
        label_y = end_y
        cv2.putText(frame, label, (label_x, label_y), cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2)

    return (end_x, end_y)


def draw_angle_arc(frame, center, angle1, angle2, radius, color, thickness=2):
    """Draw an arc showing the angle between two lines."""
    start_angle = 90 - angle1  # Convert to OpenCV angle system
    end_angle = 90 - angle2

    if start_angle > end_angle:
        start_angle, end_angle = end_angle, start_angle

    cv2.ellipse(frame, center, (radius, radius), 0, start_angle, end_angle, color, thickness)


def draw_body_lines(frame, phase: str, phase_data: dict, height: int, width: int):
    """
    Draw body position lines on the frame based on phase measurements.
    Estimates body positions based on typical golfer proportions.
    """
    measurements = phase_data.get("measurements", {})
    if not measurements:
        return

    # Estimate body center based on frame dimensions
    # For a face-on view, golfer is typically centered
    body_center_x = width // 2
    body_center_y = int(height * 0.45)  # Upper body center

    hip_center = (body_center_x, int(height * 0.55))
    shoulder_center = (body_center_x, int(height * 0.35))
    head_pos = (body_center_x, int(height * 0.22))

    # Line lengths based on frame size
    spine_length = int(height * 0.25)
    shoulder_width = int(width * 0.15)
    hip_width = int(width * 0.10)
    club_length = int(height * 0.35)

    # Get measurements
    spine_angle = measurements.get("spine_angle", 0)
    spine_tilt = measurements.get("spine_tilt", 0)
    hip_rotation = measurements.get("hip_rotation", 0)
    shoulder_rotation = measurements.get("shoulder_rotation", 0)

    # Draw vertical reference line (dashed effect)
    for y in range(int(height * 0.2), int(height * 0.7), 20):
        cv2.line(frame, (body_center_x, y), (body_center_x, min(y + 10, int(height * 0.7))),
                 COLORS["vertical_ref"], 1)

    # Draw ground reference line
    ground_y = int(height * 0.85)
    cv2.line(frame, (int(width * 0.2), ground_y), (int(width * 0.8), ground_y),
             COLORS["vertical_ref"], 1)

    # Draw spine line (from hip to shoulder area)
    spine_end = draw_angle_line(
        frame,
        hip_center,
        spine_angle + spine_tilt,  # Combined angle
        spine_length,
        COLORS["spine_line"],
        thickness=4,
        label=f"Spine {spine_angle}°"
    )

    # Draw hip rotation indicator
    hip_left = (hip_center[0] - int(hip_width * np.cos(np.radians(hip_rotation))),
                hip_center[1] - int(hip_width * 0.2 * np.sin(np.radians(hip_rotation))))
    hip_right = (hip_center[0] + int(hip_width * np.cos(np.radians(hip_rotation))),
                 hip_center[1] + int(hip_width * 0.2 * np.sin(np.radians(hip_rotation))))
    cv2.line(frame, hip_left, hip_right, COLORS["hip_line"], 3)
    cv2.putText(frame, f"Hips {hip_rotation}°", (hip_right[0] + 10, hip_right[1]),
                cv2.FONT_HERSHEY_SIMPLEX, 0.5, COLORS["hip_line"], 2)

    # Draw shoulder rotation indicator
    shoulder_left = (shoulder_center[0] - int(shoulder_width * np.cos(np.radians(shoulder_rotation))),
                     shoulder_center[1] - int(shoulder_width * 0.3 * np.sin(np.radians(shoulder_rotation))))
    shoulder_right = (shoulder_center[0] + int(shoulder_width * np.cos(np.radians(shoulder_rotation))),
                      shoulder_center[1] + int(shoulder_width * 0.3 * np.sin(np.radians(shoulder_rotation))))
    cv2.line(frame, shoulder_left, shoulder_right, COLORS["shoulder_line"], 3)
    cv2.putText(frame, f"Shoulders {shoulder_rotation}°", (shoulder_right[0] + 10, shoulder_right[1]),
                cv2.FONT_HERSHEY_SIMPLEX, 0.5, COLORS["shoulder_line"], 2)

    # Draw angle arc for spine
    draw_angle_arc(frame, hip_center, 0, spine_angle, 40, COLORS["spine_line"], 2)


def draw_phase_specific_lines(frame, phase: str, phase_data: dict, height: int, width: int, analysis_data: dict):
    """Draw phase-specific visual guides."""

    # Get the actual measurements from analysis
    measurements = phase_data.get("measurements", {})

    # Position estimates for this golfer (face-on view, centered)
    center_x = width // 2

    # Approximate body positions based on typical proportions
    positions = {
        "head": (center_x, int(height * 0.18)),
        "shoulders": (center_x, int(height * 0.28)),
        "hips": (center_x, int(height * 0.45)),
        "knees": (center_x, int(height * 0.65)),
        "feet": (center_x, int(height * 0.85)),
    }

    spine_angle = measurements.get("spine_angle", 30)
    hip_rotation = measurements.get("hip_rotation", 0)
    shoulder_rotation = measurements.get("shoulder_rotation", 0)
    knee_flex = measurements.get("knee_flex", 20)

    # Colors for different body parts
    colors = {
        "spine": (0, 255, 255),      # Yellow
        "hips": (0, 255, 0),          # Green
        "shoulders": (255, 100, 100), # Light blue
        "knees": (255, 0, 255),       # Magenta
    }

    # Draw vertical reference line
    ref_x = center_x + 150
    cv2.line(frame, (ref_x, int(height * 0.15)), (ref_x, int(height * 0.9)),
             (80, 80, 80), 1, cv2.LINE_AA)
    cv2.putText(frame, "Vertical", (ref_x + 5, int(height * 0.15)),
                cv2.FONT_HERSHEY_SIMPLEX, 0.4, (80, 80, 80), 1)

    # === SPINE LINE ===
    spine_start = positions["hips"]
    spine_length = int(height * 0.22)
    spine_angle_rad = np.radians(spine_angle)
    spine_end = (
        int(spine_start[0] - spine_length * np.sin(spine_angle_rad)),
        int(spine_start[1] - spine_length * np.cos(spine_angle_rad))
    )
    cv2.line(frame, spine_start, spine_end, colors["spine"], 4, cv2.LINE_AA)

    # Spine angle arc
    cv2.ellipse(frame, spine_start, (50, 50), 0, -90, -90 + spine_angle, colors["spine"], 2)

    # Spine label
    label_pos = (spine_end[0] - 80, spine_end[1] - 10)
    cv2.putText(frame, f"Spine: {spine_angle}°", label_pos,
                cv2.FONT_HERSHEY_SIMPLEX, 0.6, colors["spine"], 2)

    # === HIP LINE ===
    hip_width = int(width * 0.12)
    hip_angle_rad = np.radians(hip_rotation)
    hip_y_offset = int(20 * np.sin(hip_angle_rad))  # Perspective effect

    hip_left = (positions["hips"][0] - hip_width, positions["hips"][1] + hip_y_offset)
    hip_right = (positions["hips"][0] + hip_width, positions["hips"][1] - hip_y_offset)
    cv2.line(frame, hip_left, hip_right, colors["hips"], 4, cv2.LINE_AA)

    # Hip label
    cv2.putText(frame, f"Hips: {hip_rotation}°", (hip_right[0] + 10, hip_right[1]),
                cv2.FONT_HERSHEY_SIMPLEX, 0.6, colors["hips"], 2)

    # === SHOULDER LINE ===
    shoulder_width = int(width * 0.15)
    shoulder_angle_rad = np.radians(shoulder_rotation)
    shoulder_y_offset = int(30 * np.sin(shoulder_angle_rad))  # More pronounced perspective

    shoulder_left = (positions["shoulders"][0] - shoulder_width, positions["shoulders"][1] + shoulder_y_offset)
    shoulder_right = (positions["shoulders"][0] + shoulder_width, positions["shoulders"][1] - shoulder_y_offset)
    cv2.line(frame, shoulder_left, shoulder_right, colors["shoulders"], 4, cv2.LINE_AA)

    # Shoulder label
    cv2.putText(frame, f"Shoulders: {shoulder_rotation}°", (shoulder_right[0] + 10, shoulder_right[1]),
                cv2.FONT_HERSHEY_SIMPLEX, 0.6, colors["shoulders"], 2)

    # === KNEE FLEX INDICATOR ===
    knee_y = positions["knees"][1]
    knee_arc_center = (center_x - 50, knee_y)
    cv2.ellipse(frame, knee_arc_center, (30, 30), 0, -90, -90 + knee_flex, colors["knees"], 3)
    cv2.putText(frame, f"Knees: {knee_flex}°", (knee_arc_center[0] - 40, knee_y + 40),
                cv2.FONT_HERSHEY_SIMPLEX, 0.5, colors["knees"], 2)

    # === LEGEND BOX ===
    legend_x = 10
    legend_y = height - 150
    legend_items = [
        ("Spine Angle", colors["spine"]),
        ("Hip Rotation", colors["hips"]),
        ("Shoulder Turn", colors["shoulders"]),
        ("Knee Flex", colors["knees"]),
    ]

    # Draw legend background
    overlay = frame.copy()
    cv2.rectangle(overlay, (legend_x, legend_y), (legend_x + 160, legend_y + 110), (30, 30, 30), -1)
    cv2.addWeighted(overlay, 0.7, frame, 0.3, 0, frame)

    cv2.putText(frame, "BODY LINES", (legend_x + 10, legend_y + 20),
                cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)

    for i, (name, color) in enumerate(legend_items):
        y = legend_y + 40 + i * 18
        cv2.line(frame, (legend_x + 10, y), (legend_x + 30, y), color, 3)
        cv2.putText(frame, name, (legend_x + 40, y + 5), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (255, 255, 255), 1)


def draw_phase_indicator(frame, current_phase: str, width: int):
    """Draw phase indicator bar at top of frame."""
    bar_height = 50
    phase_width = width // len(PHASE_ORDER)

    # Draw background bar
    overlay = frame.copy()
    cv2.rectangle(overlay, (0, 0), (width, bar_height), COLORS["panel_bg"], -1)
    cv2.addWeighted(overlay, 0.8, frame, 0.2, 0, frame)

    # Draw each phase
    for i, phase in enumerate(PHASE_ORDER):
        x_start = i * phase_width
        x_end = (i + 1) * phase_width
        x_center = x_start + phase_width // 2

        # Highlight current phase
        if phase == current_phase:
            cv2.rectangle(frame, (x_start, 0), (x_end, bar_height), COLORS["excellent"], -1)
            text_color = COLORS["black"]
        else:
            text_color = COLORS["white"]

        # Draw phase name
        phase_short = PHASE_NAMES[phase].split()[0][:8]  # Shortened name
        text_size = cv2.getTextSize(phase_short, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 1)[0]
        text_x = x_center - text_size[0] // 2
        cv2.putText(frame, phase_short, (text_x, 32), cv2.FONT_HERSHEY_SIMPLEX, 0.5, text_color, 1)


def draw_metrics_panel(frame, phase_data: dict, height: int, width: int):
    """Draw metrics panel on the right side of the frame."""
    panel_width = 250
    panel_x = width - panel_width - 10
    panel_y = 60

    metrics = phase_data.get("metrics", {})
    if not metrics:
        return

    # Calculate panel height based on metrics
    num_metrics = len([m for m in metrics.values() if m.get("deviation") is not None])
    panel_height = 40 + num_metrics * 32

    # Draw semi-transparent background
    overlay = frame.copy()
    cv2.rectangle(overlay, (panel_x, panel_y), (panel_x + panel_width, panel_y + panel_height),
                  COLORS["panel_bg"], -1)
    cv2.addWeighted(overlay, 0.85, frame, 0.15, 0, frame)

    # Draw border
    cv2.rectangle(frame, (panel_x, panel_y), (panel_x + panel_width, panel_y + panel_height),
                  COLORS["white"], 1)

    # Draw title
    cv2.putText(frame, "vs PGA Average", (panel_x + 10, panel_y + 22),
                cv2.FONT_HERSHEY_SIMPLEX, 0.55, COLORS["white"], 1)

    # Draw metrics
    y_offset = panel_y + 45
    for metric_name, values in metrics.items():
        if values.get("deviation") is None:
            continue

        rating = values.get("rating", "unknown")
        color = COLORS.get(rating, COLORS["unknown"])

        # Format metric name
        name = metric_name.replace("_", " ").title()[:12]
        deviation = values.get("deviation", 0)
        sign = "+" if deviation > 0 else ""

        # Draw metric row
        cv2.putText(frame, name, (panel_x + 10, y_offset),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.4, COLORS["white"], 1)

        # Draw deviation value with color
        dev_text = f"{sign}{deviation:.0f}°"
        cv2.putText(frame, dev_text, (panel_x + 160, y_offset),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.45, color, 2)

        # Draw small indicator dot
        cv2.circle(frame, (panel_x + panel_width - 15, y_offset - 4), 5, color, -1)

        y_offset += 32


def draw_score_badge(frame, score: float, grade: str, width: int):
    """Draw overall score badge."""
    badge_x = 10
    badge_y = 60
    badge_width = 100
    badge_height = 55

    # Determine color based on grade
    if grade in ["A", "B"]:
        badge_color = COLORS["excellent"]
    elif grade == "C":
        badge_color = COLORS["good"]
    elif grade == "D":
        badge_color = COLORS["needs_work"]
    else:
        badge_color = COLORS["significant_deviation"]

    # Draw badge background
    overlay = frame.copy()
    cv2.rectangle(overlay, (badge_x, badge_y), (badge_x + badge_width, badge_y + badge_height),
                  COLORS["panel_bg"], -1)
    cv2.addWeighted(overlay, 0.85, frame, 0.15, 0, frame)
    cv2.rectangle(frame, (badge_x, badge_y), (badge_x + badge_width, badge_y + badge_height),
                  badge_color, 2)

    # Draw score
    score_text = f"{score:.0f}"
    cv2.putText(frame, score_text, (badge_x + 10, badge_y + 32),
                cv2.FONT_HERSHEY_SIMPLEX, 0.9, COLORS["white"], 2)
    cv2.putText(frame, f"/100", (badge_x + 55, badge_y + 32),
                cv2.FONT_HERSHEY_SIMPLEX, 0.45, COLORS["white"], 1)

    # Draw grade
    cv2.putText(frame, f"Grade: {grade}", (badge_x + 10, badge_y + 48),
                cv2.FONT_HERSHEY_SIMPLEX, 0.4, badge_color, 1)


def draw_key_frame_indicator(frame, phase_name: str, height: int, width: int):
    """Draw indicator when on a key frame."""
    text = f"KEY: {PHASE_NAMES[phase_name]}"
    text_size = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, 0.8, 2)[0]

    # Position at bottom center
    text_x = (width - text_size[0]) // 2
    text_y = height - 20

    # Draw background
    padding = 10
    cv2.rectangle(frame, (text_x - padding, text_y - text_size[1] - padding),
                  (text_x + text_size[0] + padding, text_y + padding),
                  COLORS["excellent"], -1)

    # Draw text
    cv2.putText(frame, text, (text_x, text_y),
                cv2.FONT_HERSHEY_SIMPLEX, 0.8, COLORS["black"], 2)


def load_frame_mapping(frames_dir: str) -> dict:
    """Load frame number mapping from extraction metadata."""
    metadata_path = os.path.join(frames_dir, "extraction_metadata.json")
    with open(metadata_path, "r") as f:
        metadata = json.load(f)

    frame_mapping = {}
    for phase, data in metadata.get("phases", {}).items():
        frame_mapping[phase] = data["frame_number"]

    return frame_mapping


def main(video_path: str, comparison_path: str, output_path: str, frames_dir: str = ".tmp/frames/"):
    """Generate annotated video with swing analysis overlay."""

    print(f"Loading comparison data from: {comparison_path}")
    with open(comparison_path, "r") as f:
        comparison_data = json.load(f)

    # Load analysis data for measurements
    analysis_path = os.path.join(os.path.dirname(comparison_path), "analysis.json")
    analysis_data = {}
    if os.path.exists(analysis_path):
        with open(analysis_path, "r") as f:
            analysis_data = json.load(f)

    # Load frame mapping
    frame_mapping = load_frame_mapping(frames_dir)
    print(f"Frame mapping: {frame_mapping}")

    # Open video
    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        raise ValueError(f"Could not open video: {video_path}")

    # Get video properties
    fps = cap.get(cv2.CAP_PROP_FPS)
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))

    print(f"Video: {width}x{height} @ {fps:.1f} FPS, {total_frames} frames")

    # Create output directory
    os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)

    # Initialize video writer
    fourcc = cv2.VideoWriter_fourcc(*'mp4v')
    out = cv2.VideoWriter(output_path, fourcc, fps, (width, height))

    # Get overall score
    overall_score = comparison_data.get("overall_score", {})
    score = overall_score.get("score", 0)
    grade = overall_score.get("grade", "N/A")

    # Process each frame
    frame_num = 0
    while True:
        ret, frame = cap.read()
        if not ret:
            break

        # Determine current phase
        current_phase, is_key_frame = get_phase_for_frame(frame_num, frame_mapping)
        phase_data = comparison_data.get("phases", {}).get(current_phase, {})

        # Get analysis measurements for this phase
        analysis_phase_data = analysis_data.get("phases", {}).get(current_phase, {})

        # Draw overlays
        draw_phase_indicator(frame, current_phase, width)
        draw_score_badge(frame, score, grade, width)
        draw_metrics_panel(frame, phase_data, height, width)

        # Draw body position lines on key frames
        if is_key_frame:
            draw_phase_specific_lines(frame, current_phase, analysis_phase_data, height, width, analysis_data)
            draw_key_frame_indicator(frame, current_phase, height, width)

        # Write frame
        out.write(frame)
        frame_num += 1

        if frame_num % 30 == 0:
            print(f"Processing frame {frame_num}/{total_frames}")

    # Cleanup
    cap.release()
    out.release()

    print(f"\nAnnotated video saved to: {output_path}")
    return {"output_path": output_path, "frames_processed": frame_num}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Generate annotated swing analysis video")
    parser.add_argument("--video", "-v", required=True, help="Path to original video file")
    parser.add_argument("--comparison", "-c", default=".tmp/comparison.json", help="Path to comparison JSON")
    parser.add_argument("--frames-dir", "-f", default=".tmp/frames/", help="Directory with extraction metadata")
    parser.add_argument("--output", "-o", default=".tmp/report/annotated_swing.mp4", help="Output video path")
    args = parser.parse_args()

    result = main(args.video, args.comparison, args.output, args.frames_dir)
    print(json.dumps(result, indent=2))
