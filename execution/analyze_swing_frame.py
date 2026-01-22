#!/usr/bin/env python3
"""
Script: analyze_swing_frame.py
Purpose: Analyze golf swing frames using Claude Vision API to measure angles and positions

Usage:
    python analyze_swing_frame.py --frames-dir .tmp/frames/ --output .tmp/analysis.json
"""

import argparse
import os
import json
import base64
from pathlib import Path
from datetime import datetime

import anthropic
from dotenv import load_dotenv

load_dotenv()


def encode_image(image_path: str) -> str:
    """Encode image to base64 for API."""
    with open(image_path, "rb") as f:
        return base64.standard_b64encode(f.read()).decode("utf-8")


def get_image_media_type(image_path: str) -> str:
    """Get media type based on file extension."""
    ext = Path(image_path).suffix.lower()
    media_types = {
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".png": "image/png",
        ".gif": "image/gif",
        ".webp": "image/webp"
    }
    return media_types.get(ext, "image/jpeg")


def analyze_frame(client: anthropic.Anthropic, image_path: str, phase: str) -> dict:
    """
    Analyze a single frame using Claude Vision.
    Returns measurements for the swing phase.
    """
    image_data = encode_image(image_path)
    media_type = get_image_media_type(image_path)

    prompt = f"""Analyze this golf swing image. This is the "{phase}" phase of the swing.

Please measure and estimate the following (provide numerical values in degrees where applicable):

1. **Spine angle**: Angle of spine relative to vertical (degrees)
2. **Spine tilt**: Side bend toward/away from target (degrees)
3. **Knee flex**: Bend in the knees (degrees)
4. **Hip rotation**: How much hips have rotated from address (degrees)
5. **Shoulder rotation**: How much shoulders have rotated from address (degrees)
6. **Head position**: Describe position relative to ball/address position
7. **Weight distribution**: Estimate percentage on lead vs trail foot
8. **Club position**: Describe shaft angle and club head position
9. **Arm position**: Describe arm angles and extension

Also note any obvious swing flaws or areas of concern you observe.

Respond in this exact JSON format:
{{
    "phase": "{phase}",
    "measurements": {{
        "spine_angle": <number>,
        "spine_tilt": <number>,
        "knee_flex": <number>,
        "hip_rotation": <number>,
        "shoulder_rotation": <number>,
        "head_position": "<description>",
        "weight_distribution": "<e.g., 60-40_lead>",
        "club_position": "<description>",
        "arm_position": "<description>"
    }},
    "observations": "<any notable observations or concerns>",
    "confidence": "<high/medium/low based on image quality and visibility>"
}}"""

    message = client.messages.create(
        model="claude-sonnet-4-20250514",
        max_tokens=1024,
        messages=[
            {
                "role": "user",
                "content": [
                    {
                        "type": "image",
                        "source": {
                            "type": "base64",
                            "media_type": media_type,
                            "data": image_data
                        }
                    },
                    {
                        "type": "text",
                        "text": prompt
                    }
                ]
            }
        ]
    )

    # Parse the response
    response_text = message.content[0].text

    # Try to extract JSON from response
    try:
        # Find JSON in response
        start = response_text.find('{')
        end = response_text.rfind('}') + 1
        if start != -1 and end > start:
            json_str = response_text[start:end]
            return json.loads(json_str)
    except json.JSONDecodeError:
        pass

    # If JSON parsing fails, return raw response
    return {
        "phase": phase,
        "raw_response": response_text,
        "parse_error": True
    }


def main(frames_dir: str, output_path: str) -> dict:
    """
    Analyze all extracted frames and compile results.
    """
    # Initialize Anthropic client
    api_key = os.getenv("ANTHROPIC_API_KEY")
    if not api_key:
        raise ValueError("ANTHROPIC_API_KEY not found in environment variables")

    client = anthropic.Anthropic(api_key=api_key)

    # Load extraction metadata
    metadata_path = os.path.join(frames_dir, "extraction_metadata.json")
    if not os.path.exists(metadata_path):
        raise FileNotFoundError(f"Extraction metadata not found: {metadata_path}")

    with open(metadata_path, "r") as f:
        metadata = json.load(f)

    # Analyze each phase
    phases = ["address", "takeaway", "top", "downswing", "impact", "follow_through", "finish"]
    analysis_results = {
        "video_path": metadata.get("video_path"),
        "analyzed_at": datetime.now().isoformat(),
        "phases": {}
    }

    for phase in phases:
        phase_data = metadata.get("phases", {}).get(phase)
        if phase_data and os.path.exists(phase_data["filepath"]):
            print(f"Analyzing {phase} phase...")
            result = analyze_frame(client, phase_data["filepath"], phase)
            analysis_results["phases"][phase] = result
        else:
            print(f"Skipping {phase} - frame not available")
            analysis_results["phases"][phase] = {"error": "Frame not available"}

    # Save results
    os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
    with open(output_path, "w") as f:
        json.dump(analysis_results, f, indent=2)

    print(f"Analysis complete. Results saved to: {output_path}")
    return analysis_results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Analyze golf swing frames using Claude Vision")
    parser.add_argument("--frames-dir", "-f", default=".tmp/frames/", help="Directory containing extracted frames")
    parser.add_argument("--output", "-o", default=".tmp/analysis.json", help="Output path for analysis results")
    args = parser.parse_args()

    result = main(args.frames_dir, args.output)
    print(json.dumps(result, indent=2))
