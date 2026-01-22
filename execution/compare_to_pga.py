#!/usr/bin/env python3
"""
Script: compare_to_pga.py
Purpose: Compare user swing analysis to PGA Tour averages

Usage:
    python compare_to_pga.py --analysis .tmp/analysis.json --output .tmp/comparison.json
"""

import argparse
import os
import json
from pathlib import Path

# Metrics that can be compared numerically
NUMERIC_METRICS = [
    "spine_angle",
    "spine_tilt",
    "knee_flex",
    "hip_rotation",
    "shoulder_rotation"
]


def load_pga_averages() -> dict:
    """Load PGA average data."""
    script_dir = Path(__file__).parent
    pga_path = script_dir / "pga_averages.json"

    with open(pga_path, "r") as f:
        return json.load(f)


def calculate_deviation(user_value: float, pga_value: float) -> dict:
    """Calculate deviation and rating."""
    if user_value is None or pga_value is None:
        return {"deviation": None, "rating": "unknown"}

    deviation = user_value - pga_value
    abs_deviation = abs(deviation)

    if abs_deviation <= 5:
        rating = "excellent"
    elif abs_deviation <= 10:
        rating = "good"
    elif abs_deviation <= 15:
        rating = "needs_work"
    else:
        rating = "significant_deviation"

    return {
        "user_value": user_value,
        "pga_value": pga_value,
        "deviation": deviation,
        "abs_deviation": abs_deviation,
        "rating": rating
    }


def compare_phase(user_phase: dict, pga_phase: dict) -> dict:
    """Compare a single phase to PGA averages."""
    if user_phase.get("error") or user_phase.get("parse_error"):
        return {"error": "User data not available for comparison"}

    measurements = user_phase.get("measurements", {})
    comparison = {
        "metrics": {},
        "observations": user_phase.get("observations", ""),
        "confidence": user_phase.get("confidence", "unknown")
    }

    for metric in NUMERIC_METRICS:
        user_value = measurements.get(metric)
        pga_value = pga_phase.get(metric)

        if user_value is not None and pga_value is not None:
            comparison["metrics"][metric] = calculate_deviation(user_value, pga_value)

    # Include non-numeric data for reference
    comparison["descriptive"] = {
        "head_position": {
            "user": measurements.get("head_position", "N/A"),
            "pga": pga_phase.get("head_position", "N/A")
        },
        "weight_distribution": {
            "user": measurements.get("weight_distribution", "N/A"),
            "pga": pga_phase.get("weight_distribution", "N/A")
        },
        "club_position": {
            "user": measurements.get("club_position", "N/A"),
            "pga": pga_phase.get("notes", "N/A")
        }
    }

    return comparison


def generate_recommendations(comparison_results: dict) -> list:
    """Generate improvement recommendations based on biggest deviations."""
    all_deviations = []

    for phase, data in comparison_results.get("phases", {}).items():
        if "error" in data:
            continue
        for metric, values in data.get("metrics", {}).items():
            if values.get("abs_deviation") is not None:
                all_deviations.append({
                    "phase": phase,
                    "metric": metric,
                    "deviation": values["deviation"],
                    "abs_deviation": values["abs_deviation"],
                    "rating": values["rating"]
                })

    # Sort by absolute deviation (worst first)
    all_deviations.sort(key=lambda x: x["abs_deviation"], reverse=True)

    recommendations = []

    # Generate recommendations for top issues
    for item in all_deviations[:5]:  # Top 5 issues
        if item["rating"] in ["needs_work", "significant_deviation"]:
            direction = "more" if item["deviation"] < 0 else "less"
            metric_readable = item["metric"].replace("_", " ")

            rec = {
                "priority": "high" if item["rating"] == "significant_deviation" else "medium",
                "phase": item["phase"],
                "issue": f"{metric_readable} is {abs(item['deviation']):.0f}° off from PGA average",
                "suggestion": f"Work on {direction} {metric_readable} during {item['phase']}"
            }
            recommendations.append(rec)

    return recommendations


def calculate_overall_score(comparison_results: dict) -> dict:
    """Calculate an overall swing score."""
    total_deviation = 0
    count = 0
    ratings = {"excellent": 0, "good": 0, "needs_work": 0, "significant_deviation": 0}

    for phase, data in comparison_results.get("phases", {}).items():
        if "error" in data:
            continue
        for metric, values in data.get("metrics", {}).items():
            if values.get("abs_deviation") is not None:
                total_deviation += values["abs_deviation"]
                count += 1
                ratings[values["rating"]] += 1

    if count == 0:
        return {"score": None, "grade": "N/A"}

    avg_deviation = total_deviation / count

    # Score out of 100 (lower deviation = higher score)
    # 0 deviation = 100, 20+ deviation = 0
    score = max(0, 100 - (avg_deviation * 5))

    if score >= 90:
        grade = "A"
    elif score >= 80:
        grade = "B"
    elif score >= 70:
        grade = "C"
    elif score >= 60:
        grade = "D"
    else:
        grade = "F"

    return {
        "score": round(score, 1),
        "grade": grade,
        "average_deviation": round(avg_deviation, 1),
        "rating_breakdown": ratings
    }


def main(analysis_path: str, output_path: str) -> dict:
    """
    Compare user swing analysis to PGA averages.
    """
    # Load data
    print(f"Loading analysis from: {analysis_path}")
    with open(analysis_path, "r") as f:
        user_analysis = json.load(f)

    pga_data = load_pga_averages()

    # Compare each phase
    comparison_results = {
        "video_path": user_analysis.get("video_path"),
        "compared_to": "PGA Tour Averages (Driver)",
        "phases": {}
    }

    phases = ["address", "takeaway", "top", "downswing", "impact", "follow_through", "finish"]

    for phase in phases:
        user_phase = user_analysis.get("phases", {}).get(phase, {})
        pga_phase = pga_data.get("phases", {}).get(phase, {})

        print(f"Comparing {phase} phase...")
        comparison_results["phases"][phase] = compare_phase(user_phase, pga_phase)

    # Generate overall assessment
    comparison_results["overall_score"] = calculate_overall_score(comparison_results)
    comparison_results["recommendations"] = generate_recommendations(comparison_results)

    # Save results
    os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
    with open(output_path, "w") as f:
        json.dump(comparison_results, f, indent=2)

    print(f"Comparison complete. Results saved to: {output_path}")
    print(f"Overall Score: {comparison_results['overall_score']['score']}/100 ({comparison_results['overall_score']['grade']})")

    return comparison_results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Compare swing analysis to PGA averages")
    parser.add_argument("--analysis", "-a", default=".tmp/analysis.json", help="Path to analysis JSON")
    parser.add_argument("--output", "-o", default=".tmp/comparison.json", help="Output path for comparison")
    args = parser.parse_args()

    result = main(args.analysis, args.output)
    print(json.dumps(result, indent=2))
