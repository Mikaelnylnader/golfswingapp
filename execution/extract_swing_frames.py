#!/usr/bin/env python3
"""
Script: extract_swing_frames.py
Purpose: Extract key frames from a golf swing video

Usage:
    python extract_swing_frames.py --video path/to/swing.mp4 --output .tmp/frames/
"""

import argparse
import os
import json
from pathlib import Path
from datetime import datetime

import cv2
import numpy as np


def detect_motion_peaks(video_path: str) -> list[int]:
    """
    Detect frames with significant motion changes (swing phases).
    Returns frame numbers corresponding to key swing positions.
    """
    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        raise ValueError(f"Could not open video: {video_path}")

    fps = cap.get(cv2.CAP_PROP_FPS)
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))

    # Read all frames and compute motion
    prev_frame = None
    motion_scores = []

    while True:
        ret, frame = cap.read()
        if not ret:
            break

        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        gray = cv2.GaussianBlur(gray, (21, 21), 0)

        if prev_frame is not None:
            diff = cv2.absdiff(prev_frame, gray)
            motion_score = np.sum(diff)
            motion_scores.append(motion_score)
        else:
            motion_scores.append(0)

        prev_frame = gray

    cap.release()

    if len(motion_scores) == 0:
        raise ValueError("No frames could be read from video")

    # Normalize motion scores
    motion_scores = np.array(motion_scores)
    if motion_scores.max() > 0:
        motion_scores = motion_scores / motion_scores.max()

    # Find key phases based on motion pattern
    # Golf swing has: low motion (address) -> increasing (backswing) ->
    # peak (transition) -> very high (downswing/impact) -> decreasing (follow-through) -> low (finish)

    key_frames = find_swing_phases(motion_scores, total_frames)

    return key_frames, fps, total_frames


def find_swing_phases(motion_scores: np.ndarray, total_frames: int) -> list[int]:
    """
    Identify the 7 key swing phases from motion data.
    """
    n = len(motion_scores)

    # Smooth the motion curve
    kernel_size = max(3, n // 50)
    if kernel_size % 2 == 0:
        kernel_size += 1
    smoothed = np.convolve(motion_scores, np.ones(kernel_size)/kernel_size, mode='same')

    # Find the frame with maximum motion (likely impact or just after)
    impact_region_start = n // 3
    impact_region_end = 2 * n // 3
    impact_frame = impact_region_start + np.argmax(smoothed[impact_region_start:impact_region_end])

    # Estimate other phases relative to impact
    # Typical timing: address -> takeaway -> top -> downswing -> impact -> follow-through -> finish

    key_frames = {
        'address': int(max(0, impact_frame - int(n * 0.4))),
        'takeaway': int(max(0, impact_frame - int(n * 0.3))),
        'top': int(max(0, impact_frame - int(n * 0.15))),
        'downswing': int(max(0, impact_frame - int(n * 0.05))),
        'impact': int(impact_frame),
        'follow_through': int(min(n - 1, impact_frame + int(n * 0.1))),
        'finish': int(min(n - 1, impact_frame + int(n * 0.3)))
    }

    return key_frames


def extract_frames(video_path: str, frame_numbers: dict, output_dir: str) -> dict:
    """
    Extract specific frames from video and save as images.
    """
    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        raise ValueError(f"Could not open video: {video_path}")

    os.makedirs(output_dir, exist_ok=True)

    extracted = {}

    for phase_name, frame_num in frame_numbers.items():
        cap.set(cv2.CAP_PROP_POS_FRAMES, frame_num)
        ret, frame = cap.read()

        if ret:
            filename = f"{phase_name}.jpg"
            filepath = os.path.join(output_dir, filename)
            cv2.imwrite(filepath, frame)
            extracted[phase_name] = {
                'frame_number': int(frame_num),
                'filepath': filepath
            }
        else:
            print(f"Warning: Could not extract frame {frame_num} for {phase_name}")

    cap.release()
    return extracted


def main(video_path: str, output_dir: str) -> dict:
    """
    Main function to extract key swing frames from video.
    """
    print(f"Processing video: {video_path}")

    # Detect key frames
    print("Analyzing motion to detect swing phases...")
    key_frames, fps, total_frames = detect_motion_peaks(video_path)

    print(f"Video info: {total_frames} frames at {fps:.1f} FPS")
    print(f"Detected swing phases at frames: {key_frames}")

    # Extract frames
    print(f"Extracting frames to: {output_dir}")
    extracted = extract_frames(video_path, key_frames, output_dir)

    # Save metadata
    metadata = {
        'video_path': video_path,
        'fps': fps,
        'total_frames': total_frames,
        'extracted_at': datetime.now().isoformat(),
        'phases': extracted
    }

    metadata_path = os.path.join(output_dir, 'extraction_metadata.json')
    with open(metadata_path, 'w') as f:
        json.dump(metadata, f, indent=2)

    print(f"Extraction complete. Metadata saved to: {metadata_path}")
    return metadata


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Extract key frames from golf swing video")
    parser.add_argument("--video", "-v", required=True, help="Path to video file")
    parser.add_argument("--output", "-o", default=".tmp/frames/", help="Output directory for frames")
    args = parser.parse_args()

    result = main(args.video, args.output)
    print(json.dumps(result, indent=2))
