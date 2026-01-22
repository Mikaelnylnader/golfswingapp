# Directive: Analyze Golf Swing

## Goal
Analyze a user's golf swing video by extracting key frames, measuring body positions/angles at each phase, and comparing them to PGA Tour average benchmarks. Produce a visual report showing the comparison.

## Inputs
- **Video file**: MP4, MOV, or other common video format of a golf swing
- **Swing type** (optional): Driver, iron, wedge (default: driver)
- **Camera angle**: Down-the-line (DTL) or Face-on (default: DTL)

## Key Swing Phases to Analyze
1. **Address** - Setup position before swing starts
2. **Takeaway** - Club parallel to ground (backswing)
3. **Top of Backswing** - Highest point of hands/club
4. **Downswing** - Club parallel to ground (downswing)
5. **Impact** - Moment of ball contact
6. **Follow-through** - Club parallel to ground (follow-through)
7. **Finish** - End position

## Metrics to Measure (per phase)
- Spine angle (degrees)
- Knee flex (degrees)
- Hip rotation (degrees)
- Shoulder rotation (degrees)
- Arm position relative to body
- Club shaft angle
- Head position (movement from address)
- Weight distribution (estimated)

## PGA Tour Averages (Reference Data)
Stored in: `execution/pga_averages.json`

## Execution Steps

1. **Extract frames** → `execution/extract_swing_frames.py`
   - Input: video file path
   - Output: key frames saved to `.tmp/frames/`

2. **Analyze each frame** → `execution/analyze_swing_frame.py`
   - Input: frame images
   - Uses Claude Vision API to measure angles/positions
   - Output: JSON with measurements per frame

3. **Compare to PGA averages** → `execution/compare_to_pga.py`
   - Input: user measurements JSON
   - Output: comparison data with differences

4. **Generate visual report** → `execution/generate_swing_report.py`
   - Input: frames + comparison data
   - Output: annotated images + summary image showing all phases side-by-side

## Output
- **Visual report**: Composite image showing all swing phases with annotations
- **Comparison table**: User vs PGA averages with variance highlighted
- **Recommendations**: Key areas for improvement based on largest deviations

## Edge Cases
- Poor video quality → warn user, attempt analysis anyway
- Wrong camera angle → detect and warn, may affect accuracy
- Multiple people in frame → ask user to specify or crop
- Incomplete swing → analyze available phases only

## Learnings
(To be updated as we discover things)
