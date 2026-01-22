"""
FastAPI Backend for Golf Swing Analyzer
Mobile-friendly API for video upload and swing analysis
"""

import os
import sys
import uuid
import shutil
import base64
from pathlib import Path
from typing import Dict, Any

from fastapi import FastAPI, File, UploadFile, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware

# Add execution folder to path for imports
EXECUTION_DIR = Path(__file__).parent.parent / "execution"
sys.path.insert(0, str(EXECUTION_DIR))

from phase_frame_analyzer import generate_all_phase_frames

# Create app
app = FastAPI(
    title="Golf Swing Analyzer",
    description="AI-powered golf swing analysis with phase detection",
    version="1.0.0"
)

# Enable CORS for mobile access
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Temp directories
TEMP_DIR = Path(__file__).parent / ".tmp"
UPLOADS_DIR = TEMP_DIR / "uploads"
RESULTS_DIR = TEMP_DIR / "results"

UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
RESULTS_DIR.mkdir(parents=True, exist_ok=True)

# Serve static files (frontend)
STATIC_DIR = Path(__file__).parent / "static"
if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.get("/")
async def root():
    """Serve the main PWA frontend."""
    index_path = STATIC_DIR / "index.html"
    if index_path.exists():
        return FileResponse(index_path)
    return {"message": "Golf Swing Analyzer API", "docs": "/docs"}


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "healthy", "service": "golf-swing-analyzer"}


@app.post("/api/analyze")
async def analyze_swing(video: UploadFile = File(...)) -> Dict[str, Any]:
    """
    Analyze a golf swing video.

    Accepts video upload, performs pose-based phase detection,
    and returns annotated frame images with metrics.
    """
    # Validate file type
    allowed_types = ["video/mp4", "video/quicktime", "video/x-msvideo", "video/webm"]
    if video.content_type and video.content_type not in allowed_types:
        # Be lenient - some mobile browsers don't send correct MIME type
        if not video.filename.lower().endswith(('.mp4', '.mov', '.avi', '.webm')):
            raise HTTPException(
                status_code=400,
                detail=f"Invalid file type. Supported: mp4, mov, avi, webm"
            )

    # Generate unique ID for this analysis
    analysis_id = str(uuid.uuid4())[:8]

    # Save uploaded video
    video_path = UPLOADS_DIR / f"{analysis_id}_{video.filename}"
    results_path = RESULTS_DIR / analysis_id
    results_path.mkdir(parents=True, exist_ok=True)

    try:
        # Save video
        with open(video_path, "wb") as f:
            content = await video.read()
            f.write(content)

        # Run analysis
        results = generate_all_phase_frames(str(video_path), str(results_path))

        if "error" in results:
            raise HTTPException(status_code=500, detail=results["error"])

        # Convert frame images to base64 for mobile response
        phases_data = []
        phase_order = ['address', 'takeaway', 'top', 'downswing', 'impact', 'follow_through', 'finish']

        for phase_name in phase_order:
            phase_result = results.get(phase_name, {})
            if "error" in phase_result:
                continue

            frame_path = phase_result.get("frame_path", "")

            # Read and encode image
            image_base64 = ""
            if frame_path and os.path.exists(frame_path):
                with open(frame_path, "rb") as img_file:
                    image_base64 = base64.b64encode(img_file.read()).decode("utf-8")

            phases_data.append({
                "phase": phase_name,
                "display_name": {
                    'address': 'SETUP',
                    'takeaway': 'TAKEAWAY',
                    'top': 'TOP OF BACKSWING',
                    'downswing': 'DOWNSWING',
                    'impact': 'IMPACT',
                    'follow_through': 'FOLLOW THROUGH',
                    'finish': 'FINISH',
                }.get(phase_name, phase_name.upper()),
                "frame_number": phase_result.get("frame_number", 0),
                "score": phase_result.get("score", 0),
                "overall_rating": phase_result.get("overall_rating", ""),
                "metrics": phase_result.get("metrics", {}),
                "pga_reference": phase_result.get("pga_reference", {}),
                "rating_counts": phase_result.get("rating_counts", {}),
                "image": image_base64,
            })

        # Summary
        summary = results.get("summary", {})

        return {
            "analysis_id": analysis_id,
            "status": "success",
            "phases": phases_data,
            "summary": {
                "total_phases": summary.get("total_phases", 7),
                "average_score": summary.get("average_score", 0),
                "detection_method": summary.get("detection_method", "unknown"),
            }
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

    finally:
        # Cleanup uploaded video (keep results for potential re-fetch)
        if video_path.exists():
            os.remove(video_path)


@app.get("/api/results/{analysis_id}")
async def get_results(analysis_id: str):
    """Get previously computed analysis results."""
    results_path = RESULTS_DIR / analysis_id

    if not results_path.exists():
        raise HTTPException(status_code=404, detail="Analysis not found")

    # Build response from saved frames
    phases_data = []
    phase_order = ['address', 'takeaway', 'top', 'downswing', 'impact', 'follow_through', 'finish']

    for phase_name in phase_order:
        frame_path = results_path / f"{phase_name}_annotated.jpg"
        if frame_path.exists():
            with open(frame_path, "rb") as img_file:
                image_base64 = base64.b64encode(img_file.read()).decode("utf-8")

            phases_data.append({
                "phase": phase_name,
                "display_name": phase_name.replace("_", " ").upper(),
                "image": image_base64,
            })

    return {
        "analysis_id": analysis_id,
        "status": "success",
        "phases": phases_data,
    }


@app.delete("/api/results/{analysis_id}")
async def delete_results(analysis_id: str):
    """Delete analysis results to free up storage."""
    results_path = RESULTS_DIR / analysis_id

    if results_path.exists():
        shutil.rmtree(results_path)
        return {"status": "deleted", "analysis_id": analysis_id}

    raise HTTPException(status_code=404, detail="Analysis not found")


# Serve manifest and service worker at root level for PWA
@app.get("/manifest.json")
async def manifest():
    """Serve PWA manifest."""
    manifest_path = STATIC_DIR / "manifest.json"
    if manifest_path.exists():
        return FileResponse(manifest_path, media_type="application/json")
    raise HTTPException(status_code=404)


@app.get("/sw.js")
async def service_worker():
    """Serve service worker."""
    sw_path = STATIC_DIR / "sw.js"
    if sw_path.exists():
        return FileResponse(sw_path, media_type="application/javascript")
    raise HTTPException(status_code=404)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000, reload=True)
