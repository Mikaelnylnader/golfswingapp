"""
Golf Swing Analyzer - Streamlit Web App
A professional golf swing analysis tool inspired by Sportsbox AI and SwingSlapp.
"""

import streamlit as st
import os
import sys
import json
import shutil
import subprocess
from pathlib import Path
import cv2
import numpy as np
from PIL import Image
import plotly.graph_objects as go
import plotly.express as px

# Add execution directory to path
EXEC_DIR = Path(__file__).parent
sys.path.insert(0, str(EXEC_DIR))

# Import phase frame analyzer
from phase_frame_analyzer import generate_all_phase_frames

# Create persistent temp directory for videos
TEMP_VIDEO_DIR = EXEC_DIR / "temp_videos"
TEMP_VIDEO_DIR.mkdir(exist_ok=True)

# Phase frames directory
PHASE_FRAMES_DIR = TEMP_VIDEO_DIR / "phase_frames"
PHASE_FRAMES_DIR.mkdir(exist_ok=True)

# Page config
st.set_page_config(
    page_title="Golf Swing Analyzer",
    page_icon="⛳",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS for modern glassmorphism look
st.markdown("""
<style>
    /* Import modern font */
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&display=swap');

    /* Global styling */
    * {
        font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif !important;
    }

    /* Dark gradient background */
    .stApp {
        background: linear-gradient(135deg, #0a0f1a 0%, #1a1f35 50%, #0d1321 100%);
        background-attachment: fixed;
    }

    /* Add subtle animated gradient orbs */
    .stApp::before {
        content: '';
        position: fixed;
        top: 10%;
        left: 10%;
        width: 400px;
        height: 400px;
        background: radial-gradient(circle, rgba(100, 255, 218, 0.08) 0%, transparent 70%);
        border-radius: 50%;
        pointer-events: none;
        z-index: 0;
    }

    .stApp::after {
        content: '';
        position: fixed;
        bottom: 20%;
        right: 15%;
        width: 300px;
        height: 300px;
        background: radial-gradient(circle, rgba(72, 219, 251, 0.06) 0%, transparent 70%);
        border-radius: 50%;
        pointer-events: none;
        z-index: 0;
    }

    /* Glassmorphism metric cards */
    .metric-card {
        background: rgba(255, 255, 255, 0.03);
        backdrop-filter: blur(20px);
        -webkit-backdrop-filter: blur(20px);
        border-radius: 16px;
        padding: 24px;
        margin: 12px 0;
        border: 1px solid rgba(255, 255, 255, 0.08);
        box-shadow: 0 8px 32px rgba(0, 0, 0, 0.3);
        transition: all 0.3s ease;
    }

    .metric-card:hover {
        background: rgba(255, 255, 255, 0.05);
        border-color: rgba(100, 255, 218, 0.3);
        transform: translateY(-2px);
        box-shadow: 0 12px 40px rgba(0, 0, 0, 0.4);
    }

    /* Modern buttons */
    .stButton > button {
        background: linear-gradient(135deg, rgba(100, 255, 218, 0.15) 0%, rgba(72, 219, 251, 0.15) 100%) !important;
        backdrop-filter: blur(10px);
        border: 1px solid rgba(100, 255, 218, 0.3) !important;
        border-radius: 12px !important;
        color: #64ffda !important;
        font-weight: 500 !important;
        padding: 12px 24px !important;
        transition: all 0.3s ease !important;
    }

    .stButton > button:hover {
        background: linear-gradient(135deg, rgba(100, 255, 218, 0.25) 0%, rgba(72, 219, 251, 0.25) 100%) !important;
        border-color: rgba(100, 255, 218, 0.6) !important;
        box-shadow: 0 4px 20px rgba(100, 255, 218, 0.2) !important;
        transform: translateY(-1px);
    }

    .stButton > button[data-testid="baseButton-primary"] {
        background: linear-gradient(135deg, #64ffda 0%, #48dbfb 100%) !important;
        color: #0a0f1a !important;
        font-weight: 600 !important;
        border: none !important;
    }

    .stButton > button[data-testid="baseButton-primary"]:hover {
        box-shadow: 0 6px 30px rgba(100, 255, 218, 0.4) !important;
    }

    /* Status indicators */
    .status-excellent { color: #64ffda; }
    .status-good { color: #48dbfb; }
    .status-warning { color: #ffd93d; }
    .status-bad { color: #ff6b6b; }

    /* Title styling */
    .main-title {
        font-size: 2.8rem;
        font-weight: 700;
        background: linear-gradient(135deg, #64ffda 0%, #48dbfb 50%, #a78bfa 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        background-clip: text;
        margin-bottom: 0;
        letter-spacing: -0.5px;
    }

    .subtitle {
        color: rgba(255, 255, 255, 0.5);
        font-size: 1.1rem;
        font-weight: 400;
        margin-top: 8px;
    }

    /* Hide Streamlit branding */
    #MainMenu {visibility: hidden;}
    footer {visibility: hidden;}
    header {visibility: hidden;}

    /* Video container with glow */
    .video-wrapper {
        background: rgba(0, 0, 0, 0.4);
        border-radius: 20px;
        padding: 4px;
        border: 1px solid rgba(100, 255, 218, 0.2);
        box-shadow: 0 0 40px rgba(100, 255, 218, 0.1);
    }

    /* Streamlit video element */
    video {
        border-radius: 16px !important;
    }

    /* Sidebar styling */
    [data-testid="stSidebar"] {
        background: rgba(10, 15, 26, 0.95) !important;
        backdrop-filter: blur(20px);
        border-right: 1px solid rgba(255, 255, 255, 0.05);
    }

    [data-testid="stSidebar"] .stMarkdown {
        color: rgba(255, 255, 255, 0.8);
    }

    /* File uploader */
    [data-testid="stFileUploader"] {
        background: rgba(255, 255, 255, 0.02);
        border-radius: 16px;
        padding: 20px;
        border: 2px dashed rgba(100, 255, 218, 0.3);
    }

    [data-testid="stFileUploader"]:hover {
        border-color: rgba(100, 255, 218, 0.6);
        background: rgba(100, 255, 218, 0.03);
    }

    /* Selectbox styling */
    [data-testid="stSelectbox"] {
        background: rgba(255, 255, 255, 0.02);
        border-radius: 12px;
    }

    /* Divider */
    hr {
        border-color: rgba(255, 255, 255, 0.05) !important;
        margin: 24px 0 !important;
    }

    /* Subheader styling */
    .stSubheader {
        color: rgba(255, 255, 255, 0.9) !important;
        font-weight: 600 !important;
        font-size: 1.3rem !important;
    }

    /* Phase indicator pill */
    .phase-pill {
        background: linear-gradient(135deg, rgba(100, 255, 218, 0.15) 0%, rgba(72, 219, 251, 0.1) 100%);
        backdrop-filter: blur(10px);
        border: 1px solid rgba(100, 255, 218, 0.3);
        border-radius: 50px;
        padding: 16px 28px;
        text-align: center;
        margin-bottom: 24px;
    }

    /* Info/success/error boxes */
    .stAlert {
        background: rgba(255, 255, 255, 0.03) !important;
        backdrop-filter: blur(10px);
        border-radius: 12px !important;
        border: 1px solid rgba(255, 255, 255, 0.1) !important;
    }

    /* Spinner */
    .stSpinner > div {
        border-color: #64ffda !important;
    }

    /* Charts background */
    .js-plotly-plot {
        background: transparent !important;
    }

    /* Column gaps */
    [data-testid="column"] {
        padding: 0 12px;
    }

    /* Phase thumbnail cards */
    .phase-thumb {
        background: rgba(255, 255, 255, 0.03);
        border-radius: 12px;
        padding: 8px;
        border: 2px solid rgba(255, 255, 255, 0.08);
        transition: all 0.3s ease;
        cursor: pointer;
    }

    .phase-thumb:hover {
        border-color: rgba(100, 255, 218, 0.4);
        transform: translateY(-2px);
    }

    .phase-thumb.active {
        border-color: #64ffda;
        box-shadow: 0 0 20px rgba(100, 255, 218, 0.2);
    }

    .phase-thumb img {
        border-radius: 8px;
        width: 100%;
    }

    /* Rating indicator dots */
    .rating-dot {
        width: 12px;
        height: 12px;
        border-radius: 50%;
        display: inline-block;
        margin-right: 6px;
    }

    .rating-excellent { background: #64ffda; }
    .rating-good { background: #ffd93d; }
    .rating-needs_work { background: #ff9f43; }
    .rating-bad { background: #ff6b6b; }

    /* Score badge */
    .score-badge {
        background: linear-gradient(135deg, rgba(100, 255, 218, 0.2) 0%, rgba(72, 219, 251, 0.15) 100%);
        border: 1px solid rgba(100, 255, 218, 0.4);
        border-radius: 8px;
        padding: 8px 16px;
        display: inline-block;
    }

    /* Phase frame display */
    .frame-display {
        background: rgba(0, 0, 0, 0.3);
        border-radius: 16px;
        padding: 8px;
        border: 1px solid rgba(100, 255, 218, 0.15);
    }

    .frame-display img {
        border-radius: 12px;
        width: 100%;
    }
</style>
""", unsafe_allow_html=True)

# PGA Tour averages
PGA_AVERAGES = {
    'address': {'spine': 35, 'shoulders': 0, 'hips': 0, 'knee_flex': 25},
    'takeaway': {'spine': 35, 'shoulders': 30, 'hips': 15, 'knee_flex': 25},
    'top': {'spine': 35, 'shoulders': 90, 'hips': 45, 'knee_flex': 25},
    'downswing': {'spine': 35, 'shoulders': 60, 'hips': 25, 'knee_flex': 30},
    'impact': {'spine': 30, 'shoulders': 30, 'hips': 40, 'knee_flex': 20},
    'follow_through': {'spine': 25, 'shoulders': 60, 'hips': 60, 'knee_flex': 15},
    'finish': {'spine': 15, 'shoulders': 100, 'hips': 90, 'knee_flex': 10},
}

PHASE_NAMES = {
    'address': 'Setup',
    'takeaway': 'Takeaway',
    'top': 'Top',
    'downswing': 'Down',
    'impact': 'Impact',
    'follow_through': 'Follow',
    'finish': 'Finish'
}


def get_base64_image(image_path):
    """Convert image to base64 for embedding in HTML."""
    import base64
    with open(image_path, "rb") as f:
        return base64.b64encode(f.read()).decode()


def get_rating_color(diff):
    """Get color based on deviation from PGA average."""
    abs_diff = abs(diff)
    if abs_diff <= 5:
        return "#64ffda", "Excellent"
    elif abs_diff <= 10:
        return "#ffd93d", "Good"
    elif abs_diff <= 15:
        return "#ff9f43", "Fair"
    else:
        return "#ff6b6b", "Needs Work"


def create_gauge_chart(value, pga_value, title, max_val=90):
    """Create a gauge chart for a metric."""
    diff = value - pga_value
    color, _ = get_rating_color(diff)

    fig = go.Figure(go.Indicator(
        mode="gauge+number+delta",
        value=value,
        delta={'reference': pga_value, 'relative': False, 'position': "bottom"},
        title={'text': title, 'font': {'size': 16, 'color': 'white'}},
        number={'font': {'size': 28, 'color': 'white'}, 'suffix': '°'},
        gauge={
            'axis': {'range': [0, max_val], 'tickcolor': 'white', 'tickfont': {'color': 'white'}},
            'bar': {'color': color},
            'bgcolor': '#1a1f2e',
            'borderwidth': 2,
            'bordercolor': '#3d4663',
            'steps': [
                {'range': [0, pga_value - 10], 'color': '#2d3548'},
                {'range': [pga_value - 10, pga_value + 10], 'color': '#1a3a3a'},
                {'range': [pga_value + 10, max_val], 'color': '#2d3548'}
            ],
            'threshold': {
                'line': {'color': '#64ffda', 'width': 3},
                'thickness': 0.8,
                'value': pga_value
            }
        }
    ))

    fig.update_layout(
        paper_bgcolor='rgba(0,0,0,0)',
        plot_bgcolor='rgba(0,0,0,0)',
        font={'color': 'white'},
        height=200,
        margin=dict(l=20, r=20, t=40, b=20)
    )

    return fig


def create_comparison_chart(metrics, phase):
    """Create a bar chart comparing user vs PGA."""
    pga = PGA_AVERAGES.get(phase, PGA_AVERAGES['address'])

    categories = ['Spine', 'Shoulders', 'Hips', 'Knees']
    user_values = [
        metrics.get('spine_angle', 0),
        metrics.get('shoulder_rotation', 0),
        metrics.get('hip_rotation', 0),
        metrics.get('knee_flex', 0)
    ]
    pga_values = [pga['spine'], pga['shoulders'], pga['hips'], pga['knee_flex']]

    fig = go.Figure()

    fig.add_trace(go.Bar(
        name='Your Swing',
        x=categories,
        y=user_values,
        marker_color='#48dbfb',
        text=[f'{v:.0f}°' for v in user_values],
        textposition='outside'
    ))

    fig.add_trace(go.Bar(
        name='PGA Average',
        x=categories,
        y=pga_values,
        marker_color='#64ffda',
        text=[f'{v}°' for v in pga_values],
        textposition='outside'
    ))

    fig.update_layout(
        barmode='group',
        paper_bgcolor='rgba(0,0,0,0)',
        plot_bgcolor='rgba(0,0,0,0)',
        font={'color': 'white'},
        height=300,
        margin=dict(l=20, r=20, t=40, b=20),
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="right",
            x=1
        ),
        xaxis=dict(gridcolor='#3d4663'),
        yaxis=dict(gridcolor='#3d4663', title='Degrees')
    )

    return fig


def process_video(video_path, output_dir):
    """Run the swing analysis pipeline."""
    # Run pose detection and video generation
    script_path = EXEC_DIR / "generate_enhanced_video.py"
    output_video = output_dir / "analyzed_swing.mp4"

    result = subprocess.run([
        sys.executable, str(script_path),
        "--video", str(video_path),
        "--output", str(output_video)
    ], capture_output=True, text=True, cwd=str(EXEC_DIR.parent))

    return output_video if output_video.exists() else None


def extract_frame_at_phase(video_path, phase_percent, output_dir):
    """Extract a frame at a specific percentage of the video."""
    cap = cv2.VideoCapture(str(video_path))
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    frame_num = int(total_frames * phase_percent)

    cap.set(cv2.CAP_PROP_POS_FRAMES, frame_num)
    ret, frame = cap.read()
    cap.release()

    if ret:
        frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        return Image.fromarray(frame_rgb)
    return None


def get_phase_frames(video_path):
    """Extract frames for each swing phase."""
    phases = {
        'address': 0.10,
        'takeaway': 0.22,
        'top': 0.40,
        'downswing': 0.50,
        'impact': 0.55,
        'follow_through': 0.70,
        'finish': 0.85
    }

    frames = {}
    for phase, pct in phases.items():
        frame = extract_frame_at_phase(video_path, pct, None)
        if frame:
            frames[phase] = frame

    return frames


def main():
    # Header
    st.markdown("""
    <div style="margin-bottom: 32px;">
        <h1 class="main-title">Golf Swing Analyzer</h1>
        <p class="subtitle">AI-powered analysis with PGA Tour comparison</p>
    </div>
    """, unsafe_allow_html=True)

    # Initialize session state
    if 'analyzed' not in st.session_state:
        st.session_state.analyzed = False
    if 'current_phase' not in st.session_state:
        st.session_state.current_phase = 'address'
    if 'metrics' not in st.session_state:
        st.session_state.metrics = {}
    if 'phase_frames' not in st.session_state:
        st.session_state.phase_frames = {}

    # Sidebar
    with st.sidebar:
        st.header("📤 Upload Video")
        uploaded_file = st.file_uploader(
            "Drop your swing video here",
            type=['mp4', 'mov', 'avi'],
            help="Record from face-on or down-the-line angle"
        )

        st.divider()

        st.header("⚙️ Settings")
        show_skeleton = st.checkbox("Show Skeleton Overlay", value=True)
        slow_motion = st.checkbox("Slow Motion at Key Frames", value=True)

        st.divider()

        st.header("📊 Analysis Options")
        compare_to_pro = st.selectbox(
            "Compare to",
            ["PGA Tour Average", "Tiger Woods", "Rory McIlroy", "Custom"]
        )

        st.divider()

        # Quick stats
        if st.session_state.analyzed:
            st.header("📈 Quick Stats")
            phase = st.session_state.current_phase
            metrics = st.session_state.metrics.get(phase, {})
            pga = PGA_AVERAGES.get(phase, PGA_AVERAGES['address'])

            for name, key, pga_key in [
                ("Spine", "spine_angle", "spine"),
                ("Shoulders", "shoulder_rotation", "shoulders"),
                ("Hips", "hip_rotation", "hips"),
                ("Knees", "knee_flex", "knee_flex")
            ]:
                val = metrics.get(key, 0)
                pga_val = pga[pga_key]
                diff = val - pga_val
                color, rating = get_rating_color(diff)

                st.markdown(f"""
                <div style="margin-bottom: 10px;">
                    <span style="color: #888;">{name}</span><br>
                    <span style="font-size: 1.5em; color: {color};">{val:.0f}°</span>
                    <span style="color: #666; font-size: 0.8em;"> (PGA: {pga_val}°)</span>
                </div>
                """, unsafe_allow_html=True)

    # Main content area
    if uploaded_file is not None:
        # Save uploaded file to persistent directory
        video_path = TEMP_VIDEO_DIR / f"input_{uploaded_file.name}"

        # Only write if not already saved or if it's a new upload
        if 'uploaded_file_name' not in st.session_state or st.session_state.uploaded_file_name != uploaded_file.name:
            with open(video_path, 'wb') as f:
                f.write(uploaded_file.read())
            st.session_state.uploaded_file_name = uploaded_file.name
            st.session_state.input_video_path = str(video_path)
            st.session_state.analyzed = False  # Reset analysis for new video

        # Analysis section
        col1, col2 = st.columns([2, 1])

        with col1:
            st.markdown("#### 🎬 Swing Video")

            # Analyze button
            if st.button("🔍 Analyze Swing", type="primary", width="stretch"):
                with st.spinner("Analyzing your swing... This may take a moment."):
                    # Step 1: Generate phase frames with annotations
                    phase_results = generate_all_phase_frames(
                        str(video_path),
                        str(PHASE_FRAMES_DIR)
                    )

                    # Store phase data
                    st.session_state.phase_frames = phase_results

                    # Extract metrics from phase results
                    for phase_name, phase_data in phase_results.items():
                        if phase_name != 'summary' and isinstance(phase_data, dict) and 'metrics' in phase_data:
                            st.session_state.metrics[phase_name] = phase_data['metrics']

                    # Step 2: Generate enhanced video
                    output_video = process_video(video_path, TEMP_VIDEO_DIR)

                    if output_video and output_video.exists():
                        st.session_state.output_video = str(output_video)

                    st.session_state.analyzed = True
                    st.success("Analysis complete!")
                    st.rerun()

            # Show phase frame or video
            if st.session_state.analyzed and st.session_state.phase_frames:
                # Show annotated phase frame
                phase = st.session_state.current_phase
                phase_data = st.session_state.phase_frames.get(phase, {})

                if phase_data and 'frame_path' in phase_data:
                    frame_path = phase_data['frame_path']
                    if os.path.exists(frame_path):
                        st.markdown('<div class="frame-display">', unsafe_allow_html=True)
                        st.image(frame_path, use_container_width=True)
                        st.markdown('</div>', unsafe_allow_html=True)

                        # Show score badge
                        score = phase_data.get('score', 0)
                        rating = phase_data.get('overall_rating', 'unknown')
                        rating_colors = {
                            'excellent': '#64ffda',
                            'good': '#ffd93d',
                            'needs_work': '#ff9f43',
                            'bad': '#ff6b6b',
                            'unknown': '#888'
                        }
                        color = rating_colors.get(rating, '#888')

                        st.markdown(f"""
                        <div style="display: flex; justify-content: space-between; align-items: center; margin-top: 12px;">
                            <div class="score-badge">
                                <span style="color: rgba(255,255,255,0.6); font-size: 0.8em;">SCORE</span>
                                <span style="color: #64ffda; font-size: 1.4em; font-weight: 700; margin-left: 8px;">{score}/100</span>
                            </div>
                            <div style="display: flex; align-items: center; gap: 8px;">
                                <span class="rating-dot rating-{rating}"></span>
                                <span style="color: {color}; font-weight: 500; text-transform: uppercase;">{rating.replace('_', ' ')}</span>
                            </div>
                        </div>
                        """, unsafe_allow_html=True)
                    else:
                        st.warning("Phase frame not found")
                else:
                    st.info("Select a phase to view analysis")
            else:
                # Show original video before analysis
                st.markdown('<div class="video-wrapper">', unsafe_allow_html=True)
                st.video(str(video_path))
                st.markdown('</div>', unsafe_allow_html=True)

            # Phase thumbnail gallery
            st.markdown("#### 📍 Swing Phases")
            phase_cols = st.columns(7)

            for i, (phase_key, phase_name) in enumerate(PHASE_NAMES.items()):
                with phase_cols[i]:
                    is_active = st.session_state.current_phase == phase_key

                    # Get phase data for indicator
                    phase_data = st.session_state.phase_frames.get(phase_key, {})
                    rating = phase_data.get('overall_rating', 'unknown') if phase_data else 'unknown'

                    rating_colors = {
                        'excellent': '#64ffda',
                        'good': '#ffd93d',
                        'needs_work': '#ff9f43',
                        'bad': '#ff6b6b',
                        'unknown': '#555'
                    }
                    indicator_color = rating_colors.get(rating, '#555')

                    # Show thumbnail if available
                    if phase_data and 'frame_path' in phase_data and os.path.exists(phase_data['frame_path']):
                        border_color = '#64ffda' if is_active else 'rgba(255,255,255,0.1)'
                        st.markdown(f"""
                        <div style="border: 2px solid {border_color}; border-radius: 8px; padding: 4px;
                                    background: rgba(0,0,0,0.2); margin-bottom: 8px;">
                            <img src="data:image/jpeg;base64,{get_base64_image(phase_data['frame_path'])}"
                                 style="width: 100%; border-radius: 4px;">
                        </div>
                        """, unsafe_allow_html=True)

                    # Phase button with indicator
                    btn_type = "primary" if is_active else "secondary"
                    if st.button(phase_name, key=f"phase_{phase_key}", type=btn_type, width="stretch"):
                        st.session_state.current_phase = phase_key
                        st.rerun()

                    # Color indicator dot
                    if st.session_state.analyzed:
                        st.markdown(f"""
                        <div style="text-align: center; margin-top: -8px;">
                            <span style="display: inline-block; width: 10px; height: 10px;
                                   border-radius: 50%; background: {indicator_color};"></span>
                        </div>
                        """, unsafe_allow_html=True)

        with col2:
            st.markdown("#### 📊 Metrics Dashboard")

            phase = st.session_state.current_phase
            phase_display = PHASE_NAMES.get(phase, phase.title())

            st.markdown(f"""
            <div class="phase-pill">
                <span style="color: rgba(255,255,255,0.6); font-size: 0.85em; text-transform: uppercase;
                       letter-spacing: 1px;">Current Phase</span><br>
                <span style="color: #64ffda; font-size: 1.4em; font-weight: 600;">{phase_display}</span>
            </div>
            """, unsafe_allow_html=True)

            if st.session_state.analyzed:
                metrics = st.session_state.metrics.get(phase, {})
                pga = PGA_AVERAGES.get(phase, PGA_AVERAGES['address'])

                # Metric cards
                for name, key, pga_key, max_val in [
                    ("Spine Angle", "spine_angle", "spine", 60),
                    ("Shoulder Rotation", "shoulder_rotation", "shoulders", 120),
                    ("Hip Rotation", "hip_rotation", "hips", 100),
                    ("Knee Flex", "knee_flex", "knee_flex", 50)
                ]:
                    val = metrics.get(key, 0)
                    pga_val = pga[pga_key]
                    diff = val - pga_val
                    color, rating = get_rating_color(diff)

                    st.markdown(f"""
                    <div class="metric-card">
                        <div style="display: flex; justify-content: space-between; align-items: center;">
                            <span style="color: rgba(255,255,255,0.6); font-size: 0.9em;">{name}</span>
                            <span style="color: {color}; font-size: 0.75em; padding: 4px 10px;
                                   background: rgba(100,255,218,0.1); border-radius: 20px; font-weight: 500;">{rating}</span>
                        </div>
                        <div style="margin-top: 12px;">
                            <span style="font-size: 2.2em; color: {color}; font-weight: 700;">{val:.0f}°</span>
                            <span style="color: rgba(255,255,255,0.4); font-size: 0.9em; margin-left: 12px;">
                                vs PGA {pga_val}° <span style="color: {'#64ffda' if diff >= 0 else '#ff6b6b'};">({'+' if diff > 0 else ''}{diff:.0f}°)</span>
                            </span>
                        </div>
                        <div style="margin-top: 12px; height: 4px; background: rgba(255,255,255,0.05); border-radius: 2px; overflow: hidden;">
                            <div style="width: {min(100, (val/max_val)*100):.0f}%; height: 100%;
                                 background: linear-gradient(90deg, {color}, {color}88); border-radius: 2px;"></div>
                        </div>
                    </div>
                    """, unsafe_allow_html=True)
            else:
                st.info("👆 Click 'Analyze Swing' to see metrics")

        # Bottom section - Comparison and Recommendations
        if st.session_state.analyzed:
            st.divider()

            bottom_col1, bottom_col2 = st.columns(2)

            with bottom_col1:
                st.markdown("#### 📈 PGA Comparison")
                metrics = st.session_state.metrics.get(st.session_state.current_phase, {})
                fig = create_comparison_chart(metrics, st.session_state.current_phase)
                st.plotly_chart(fig, width="stretch")

            with bottom_col2:
                st.markdown("#### 💡 Recommendations")

                phase = st.session_state.current_phase
                metrics = st.session_state.metrics.get(phase, {})
                pga = PGA_AVERAGES.get(phase, PGA_AVERAGES['address'])

                recommendations = []

                # Generate recommendations based on deviations
                spine_diff = metrics.get('spine_angle', 0) - pga['spine']
                if abs(spine_diff) > 5:
                    if spine_diff > 0:
                        recommendations.append(("error", "Your spine angle is too upright. Try to maintain more forward tilt."))
                    else:
                        recommendations.append(("error", "You're bending too far forward. Stand slightly taller at address."))
                else:
                    recommendations.append(("success", "Great spine angle! Matches PGA Tour average."))

                shoulder_diff = metrics.get('shoulder_rotation', 0) - pga['shoulders']
                if abs(shoulder_diff) > 10:
                    if shoulder_diff > 0:
                        recommendations.append(("warning", "Good shoulder turn, but watch for over-rotation."))
                    else:
                        recommendations.append(("error", "Try to increase your shoulder turn for more power."))
                else:
                    recommendations.append(("success", "Excellent shoulder rotation!"))

                hip_diff = metrics.get('hip_rotation', 0) - pga['hips']
                if abs(hip_diff) > 10:
                    recommendations.append(("warning", f"Hip rotation is {'high' if hip_diff > 0 else 'low'}. Focus on hip-shoulder separation."))

                for rec_type, text in recommendations:
                    if rec_type == "success":
                        border_color = "#64ffda"
                        bg_color = "rgba(100, 255, 218, 0.05)"
                        icon = "✓"
                    elif rec_type == "warning":
                        border_color = "#ffd93d"
                        bg_color = "rgba(255, 217, 61, 0.05)"
                        icon = "!"
                    else:
                        border_color = "#ff6b6b"
                        bg_color = "rgba(255, 107, 107, 0.05)"
                        icon = "×"

                    st.markdown(f"""
                    <div style="background: {bg_color}; backdrop-filter: blur(10px); padding: 16px 20px;
                                border-radius: 12px; margin-bottom: 12px; border: 1px solid {border_color}30;
                                display: flex; align-items: center; gap: 14px;">
                        <div style="width: 28px; height: 28px; border-radius: 50%; background: {border_color}20;
                                    display: flex; align-items: center; justify-content: center;
                                    color: {border_color}; font-weight: bold; flex-shrink: 0;">{icon}</div>
                        <span style="color: rgba(255,255,255,0.85); font-size: 0.95em; line-height: 1.4;">{text}</span>
                    </div>
                    """, unsafe_allow_html=True)

                # Export buttons
                st.markdown("<div style='height: 20px;'></div>", unsafe_allow_html=True)
                col_a, col_b = st.columns(2)
                with col_a:
                    if st.button("📥 Export Report", width="stretch"):
                        st.info("Report export coming soon!")
                with col_b:
                    if st.button("🔗 Share Analysis", width="stretch"):
                        st.info("Sharing feature coming soon!")

            # Video expander at the bottom
            st.divider()
            with st.expander("🎬 Watch Full Analyzed Video", expanded=False):
                if 'output_video' in st.session_state and os.path.exists(st.session_state.output_video):
                    st.video(st.session_state.output_video)
                else:
                    st.info("Video with skeleton overlay will appear here after analysis")

    else:
        # Welcome screen with modern hero section
        st.markdown("""
        <div style="text-align: center; padding: 80px 20px 60px;">
            <div style="font-size: 5em; margin-bottom: 24px; filter: drop-shadow(0 0 30px rgba(100, 255, 218, 0.3));">🏌️</div>
            <h1 style="color: white; font-size: 2.5em; font-weight: 700; margin-bottom: 16px;
                      background: linear-gradient(135deg, #fff 0%, rgba(255,255,255,0.8) 100%);
                      -webkit-background-clip: text; -webkit-text-fill-color: transparent;">
                Upload a Golf Swing Video
            </h1>
            <p style="color: rgba(255,255,255,0.5); max-width: 550px; margin: 0 auto 40px; font-size: 1.15em; line-height: 1.6;">
                AI-powered analysis compares your swing frame-by-frame to PGA Tour professionals.
                Get instant feedback on your form.
            </p>
            <div style="display: inline-block; padding: 12px 24px; background: rgba(100, 255, 218, 0.1);
                        border: 1px solid rgba(100, 255, 218, 0.3); border-radius: 50px;
                        color: #64ffda; font-size: 0.9em;">
                ← Upload video in the sidebar to begin
            </div>
        </div>
        """, unsafe_allow_html=True)

        # Feature cards with glassmorphism
        feat_cols = st.columns(4)

        features = [
            ("🎯", "Pose Detection", "AI tracks 33 body landmarks in real-time"),
            ("📊", "PGA Comparison", "Compare your metrics to Tour averages"),
            ("🎬", "Frame Analysis", "Review all 7 swing phases"),
            ("💡", "Smart Tips", "Get personalized improvement feedback")
        ]

        for col, (icon, title, desc) in zip(feat_cols, features):
            with col:
                st.markdown(f"""
                <div style="background: rgba(255, 255, 255, 0.02); backdrop-filter: blur(20px);
                            padding: 36px 24px; border-radius: 20px; text-align: center;
                            border: 1px solid rgba(255, 255, 255, 0.06);
                            box-shadow: 0 8px 32px rgba(0, 0, 0, 0.2);
                            transition: all 0.3s ease;">
                    <div style="font-size: 2.8em; margin-bottom: 20px;
                                filter: drop-shadow(0 4px 12px rgba(0,0,0,0.3));">{icon}</div>
                    <h3 style="color: white; margin-bottom: 12px; font-size: 1.1em; font-weight: 600;">{title}</h3>
                    <p style="color: rgba(255,255,255,0.45); font-size: 0.9em; line-height: 1.5;">{desc}</p>
                </div>
                """, unsafe_allow_html=True)


if __name__ == "__main__":
    main()
