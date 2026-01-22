#!/usr/bin/env python3
"""
Script: generate_swing_report.py
Purpose: Generate visual report showing swing phases with annotations and PGA comparison

Usage:
    python generate_swing_report.py --frames-dir .tmp/frames/ --comparison .tmp/comparison.json --output .tmp/report/
"""

import argparse
import os
import json
from pathlib import Path
from datetime import datetime

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont


# Colors for ratings
RATING_COLORS = {
    "excellent": (0, 200, 0),      # Green
    "good": (100, 200, 100),       # Light green
    "needs_work": (255, 165, 0),   # Orange
    "significant_deviation": (255, 0, 0),  # Red
    "unknown": (128, 128, 128)     # Gray
}

# Phase display names
PHASE_NAMES = {
    "address": "Address",
    "takeaway": "Takeaway",
    "top": "Top of Backswing",
    "downswing": "Downswing",
    "impact": "Impact",
    "follow_through": "Follow Through",
    "finish": "Finish"
}


def get_font(size: int = 20):
    """Get a font for drawing text."""
    try:
        # Try to use a system font
        return ImageFont.truetype("arial.ttf", size)
    except:
        try:
            return ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", size)
        except:
            return ImageFont.load_default()


def annotate_frame(image_path: str, phase: str, comparison_data: dict, output_path: str):
    """
    Annotate a single frame with comparison data.
    """
    # Load image
    img = Image.open(image_path)
    draw = ImageDraw.Draw(img)

    font_title = get_font(24)
    font_text = get_font(16)

    # Get dimensions
    width, height = img.size

    # Draw phase name at top
    phase_name = PHASE_NAMES.get(phase, phase)
    draw.rectangle([0, 0, width, 40], fill=(0, 0, 0, 180))
    draw.text((10, 8), phase_name, fill=(255, 255, 255), font=font_title)

    # Draw metrics on the side
    metrics = comparison_data.get("metrics", {})
    y_pos = 50

    for metric, values in metrics.items():
        if values.get("deviation") is not None:
            rating = values.get("rating", "unknown")
            color = RATING_COLORS.get(rating, (128, 128, 128))

            metric_name = metric.replace("_", " ").title()
            user_val = values.get("user_value", "?")
            pga_val = values.get("pga_value", "?")
            dev = values.get("deviation", 0)

            text = f"{metric_name}: {user_val}° (PGA: {pga_val}°, {dev:+.0f}°)"

            # Draw background
            bbox = draw.textbbox((10, y_pos), text, font=font_text)
            draw.rectangle([bbox[0]-2, bbox[1]-2, bbox[2]+2, bbox[3]+2], fill=(0, 0, 0, 180))
            draw.text((10, y_pos), text, fill=color, font=font_text)

            y_pos += 25

    # Save annotated image
    img.save(output_path)
    return output_path


def create_composite_image(frames_dir: str, comparison_data: dict, output_path: str):
    """
    Create a composite image showing all phases side by side.
    """
    phases = ["address", "takeaway", "top", "downswing", "impact", "follow_through", "finish"]

    # Load all images
    images = []
    for phase in phases:
        frame_path = os.path.join(frames_dir, f"{phase}.jpg")
        if os.path.exists(frame_path):
            img = Image.open(frame_path)
            images.append((phase, img))

    if not images:
        print("No images found to create composite")
        return None

    # Calculate composite dimensions
    # Arrange in 2 rows: 4 on top, 3 on bottom
    first_img = images[0][1]
    thumb_width = 400
    thumb_height = int(thumb_width * first_img.height / first_img.width)

    # Create composite canvas
    cols_row1 = min(4, len(images))
    cols_row2 = max(0, len(images) - 4)

    composite_width = max(cols_row1, cols_row2) * thumb_width
    composite_height = thumb_height * 2 + 150  # Extra space for title and score

    composite = Image.new('RGB', (composite_width, composite_height), (30, 30, 30))
    draw = ImageDraw.Draw(composite)

    font_title = get_font(32)
    font_subtitle = get_font(20)
    font_text = get_font(16)

    # Draw title
    draw.text((20, 10), "Golf Swing Analysis - PGA Comparison", fill=(255, 255, 255), font=font_title)

    # Draw overall score
    score_data = comparison_data.get("overall_score", {})
    score = score_data.get("score", "N/A")
    grade = score_data.get("grade", "N/A")
    draw.text((20, 50), f"Overall Score: {score}/100 (Grade: {grade})", fill=(200, 200, 200), font=font_subtitle)

    # Place images
    y_offset = 90

    for idx, (phase, img) in enumerate(images):
        # Resize
        img_resized = img.resize((thumb_width, thumb_height), Image.Resampling.LANCZOS)

        # Calculate position
        if idx < 4:
            x = idx * thumb_width
            y = y_offset
        else:
            x = (idx - 4) * thumb_width
            y = y_offset + thumb_height

        composite.paste(img_resized, (x, y))

        # Draw phase label
        phase_name = PHASE_NAMES.get(phase, phase)
        draw.rectangle([x, y, x + thumb_width, y + 30], fill=(0, 0, 0, 200))
        draw.text((x + 10, y + 5), phase_name, fill=(255, 255, 255), font=font_text)

        # Draw rating indicator
        phase_comparison = comparison_data.get("phases", {}).get(phase, {})
        metrics = phase_comparison.get("metrics", {})

        # Calculate average rating for this phase
        ratings = [m.get("rating") for m in metrics.values() if m.get("rating")]
        if ratings:
            # Use worst rating as indicator
            rating_priority = ["significant_deviation", "needs_work", "good", "excellent"]
            worst_rating = "excellent"
            for r in rating_priority:
                if r in ratings:
                    worst_rating = r
                    break

            color = RATING_COLORS.get(worst_rating, (128, 128, 128))
            draw.ellipse([x + thumb_width - 25, y + 5, x + thumb_width - 5, y + 25], fill=color)

    # Save composite
    composite.save(output_path)
    print(f"Composite image saved to: {output_path}")
    return output_path


def create_recommendations_image(comparison_data: dict, output_path: str):
    """
    Create an image showing recommendations.
    """
    recommendations = comparison_data.get("recommendations", [])

    # Create canvas
    width = 800
    height = 100 + len(recommendations) * 80

    img = Image.new('RGB', (width, height), (30, 30, 30))
    draw = ImageDraw.Draw(img)

    font_title = get_font(28)
    font_text = get_font(18)
    font_small = get_font(14)

    # Title
    draw.text((20, 20), "Improvement Recommendations", fill=(255, 255, 255), font=font_title)

    y_pos = 70

    for idx, rec in enumerate(recommendations):
        priority = rec.get("priority", "medium")
        phase = rec.get("phase", "")
        issue = rec.get("issue", "")
        suggestion = rec.get("suggestion", "")

        # Priority color
        color = (255, 100, 100) if priority == "high" else (255, 200, 100)

        # Draw recommendation box
        draw.rectangle([20, y_pos, width - 20, y_pos + 70], outline=color, width=2)

        # Priority badge
        badge_text = f"#{idx + 1} - {priority.upper()}"
        draw.text((30, y_pos + 5), badge_text, fill=color, font=font_small)

        # Issue
        draw.text((30, y_pos + 25), issue, fill=(255, 255, 255), font=font_text)

        # Suggestion
        draw.text((30, y_pos + 48), suggestion, fill=(180, 180, 180), font=font_small)

        y_pos += 80

    img.save(output_path)
    print(f"Recommendations image saved to: {output_path}")
    return output_path


def main(frames_dir: str, comparison_path: str, output_dir: str) -> dict:
    """
    Generate visual report from swing analysis.
    """
    print(f"Loading comparison data from: {comparison_path}")
    with open(comparison_path, "r") as f:
        comparison_data = json.load(f)

    os.makedirs(output_dir, exist_ok=True)

    results = {
        "generated_at": datetime.now().isoformat(),
        "outputs": {}
    }

    # Create annotated frames
    print("Creating annotated frames...")
    annotated_dir = os.path.join(output_dir, "annotated")
    os.makedirs(annotated_dir, exist_ok=True)

    phases = ["address", "takeaway", "top", "downswing", "impact", "follow_through", "finish"]
    for phase in phases:
        frame_path = os.path.join(frames_dir, f"{phase}.jpg")
        if os.path.exists(frame_path):
            phase_comparison = comparison_data.get("phases", {}).get(phase, {})
            output_path = os.path.join(annotated_dir, f"{phase}_annotated.jpg")
            annotate_frame(frame_path, phase, phase_comparison, output_path)
            results["outputs"][f"{phase}_annotated"] = output_path

    # Create composite image
    print("Creating composite image...")
    composite_path = os.path.join(output_dir, "swing_composite.jpg")
    create_composite_image(frames_dir, comparison_data, composite_path)
    results["outputs"]["composite"] = composite_path

    # Create recommendations image
    print("Creating recommendations image...")
    recommendations_path = os.path.join(output_dir, "recommendations.jpg")
    create_recommendations_image(comparison_data, recommendations_path)
    results["outputs"]["recommendations"] = recommendations_path

    # Save report metadata
    metadata_path = os.path.join(output_dir, "report_metadata.json")
    with open(metadata_path, "w") as f:
        json.dump(results, f, indent=2)

    print(f"\nReport generation complete!")
    print(f"Output directory: {output_dir}")
    print(f"Main composite: {composite_path}")

    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Generate visual swing analysis report")
    parser.add_argument("--frames-dir", "-f", default=".tmp/frames/", help="Directory containing frames")
    parser.add_argument("--comparison", "-c", default=".tmp/comparison.json", help="Path to comparison JSON")
    parser.add_argument("--output", "-o", default=".tmp/report/", help="Output directory for report")
    args = parser.parse_args()

    result = main(args.frames_dir, args.comparison, args.output)
