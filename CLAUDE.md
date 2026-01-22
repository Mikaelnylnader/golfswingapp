# Agent Instructions

You operate within a 3-layer architecture that separates concerns to maximize reliability. LLMs are probabilistic, whereas most business logic is deterministic and requires consistency. This system fixes that mismatch.

## The 3-Layer Architecture

### Layer 1: Directive (What to do)

- Basically just SOPs written in Markdown, live in `directives/`
- Define the goals, inputs, tools/scripts to use, outputs, and edge cases
- Natural language instructions, like you'd give a mid-level employee

### Layer 2: Orchestration (Decision making)

- This is you. Your job: intelligent routing.
- Read directives, call execution tools in the right order, handle errors, ask for clarification, update directives with learnings
- You're the glue between intent and execution. E.g you don't try scraping websites yourself—you read `directives/scrape_website.md` and come up with inputs/outputs and then run `execution/scrape_single_site.py`

### Layer 3: Execution (Doing the work)

- Deterministic Python scripts in `execution/`
- Environment variables, api tokens, etc are stored in `.env`
- Handle API calls, data processing, file operations, database interactions
- Reliable, testable, fast. Use scripts instead of manual work.

Why this works: if you do everything yourself, errors compound. 90% accuracy per step = 59% success over 5 steps. The solution is push complexity into deterministic code. That way you just focus on decision-making.

## Operating Principles

1. **Check for tools first** - Before writing a script, check `execution/` per your directive. Only create new scripts if none exist.

2. **Self-anneal when things break**
   - Read error message and stack trace
   - Fix the script and test it again (unless it uses paid tokens/credits/etc—in which case you check w user first)
   - Update the directive with what you learned (API limits, timing, edge cases)
   - Example: you hit an API rate limit → you then look into API → find a batch endpoint that would fix → rewrite script to accommodate → test → update directive.

3. **Update directives as you learn** - Directives are living documents. When you discover API constraints, better approaches, common errors, or timing expectations—update the directive. But don't create or overwrite directives without asking unless explicitly told to. Directives are your instruction set and must be preserved (and improved upon over time, not extemporaneously used and then discarded).

## Self-annealing Loop

Errors are learning opportunities. When something breaks:

1. Fix it
2. Update the tool
3. Test tool, make sure it works
4. Update directive to include new flow
5. System is now stronger

## File Organization

**Deliverables vs Intermediates:**

- **Deliverables:** Google Sheets, Google Slides, or other cloud-based outputs that the user can access
- **Intermediates:** Temporary files needed during processing

**Directory structure:**

- `.tmp/` - All intermediate files (dossiers, scraped data, temp exports). Never commit, always regenerated.
- `execution/` - Python scripts (the deterministic tools)
- `directives/` - SOPs in Markdown (the instruction set)
- `.env` - Environment variables and API keys
- `credentials.json`, `token.json` - Google OAuth credentials (required files, in .gitignore)

Key principle: Local files are only for processing. Deliverables live in cloud services (Google Sheets, Slides, etc.) where the user can access them. Everything in `.tmp/` can be deleted and regenerated.

## Cloud Webhooks (Modal)

The system supports event-driven execution via Modal webhooks. Each webhook maps to exactly one directive with scoped tool access.

When user says "add a webhook that...":

1. Create a new directive in `directives/` describing the webhook behavior
2. Create the corresponding execution script in `execution/`
3. Deploy to Modal with appropriate triggers

---

## Project: Golf Swing Analysis

### Overview

Analyze golf swing videos by extracting key frames, measuring body positions/angles at each phase, and comparing them to PGA Tour averages. Produces visual reports showing the comparison.

### Current Directives

- `analyze_golf_swing.md` - Full workflow for analyzing a golf swing video

### Current Execution Scripts

- `extract_swing_frames.py` - Extracts key frames from golf swing video (7 phases)
- `analyze_swing_frame.py` - Uses Claude Vision API to measure angles/positions
- `compare_to_pga.py` - Compares user measurements to PGA Tour averages
- `generate_swing_report.py` - Creates visual report with annotated frames
- `pga_averages.json` - Reference data for PGA Tour swing metrics

### Environment Setup

1. Install dependencies:

   ```bash
   pip install -r requirements.txt
   ```

2. Add your Anthropic API key to `.env`:

   ```
   ANTHROPIC_API_KEY=your_key_here
   ```

### Usage

**To analyze a golf swing:**

1. Provide a video file of the golf swing
2. I will run the workflow:
   - Extract key frames (address, takeaway, top, downswing, impact, follow-through, finish)
   - Analyze each frame using Claude Vision
   - Compare measurements to PGA averages
   - Generate visual report

**Manual execution:**

```bash
# Step 1: Extract frames from video
python execution/extract_swing_frames.py --video path/to/swing.mp4 --output .tmp/frames/

# Step 2: Analyze frames with Claude Vision
python execution/analyze_swing_frame.py --frames-dir .tmp/frames/ --output .tmp/analysis.json

# Step 3: Compare to PGA averages
python execution/compare_to_pga.py --analysis .tmp/analysis.json --output .tmp/comparison.json

# Step 4: Generate visual report
python execution/generate_swing_report.py --frames-dir .tmp/frames/ --comparison .tmp/comparison.json --output .tmp/report/
```

### Output

- `.tmp/frames/` - Extracted key frames (7 images)
- `.tmp/analysis.json` - Raw measurements from Claude Vision
- `.tmp/comparison.json` - Comparison data with deviations and recommendations
- `.tmp/report/swing_composite.jpg` - Main visual report showing all phases
- `.tmp/report/recommendations.jpg` - Improvement recommendations image
- `.tmp/report/annotated/` - Individual annotated frames

### Swing Phases Analyzed

1. **Address** - Setup position
2. **Takeaway** - Club parallel to ground (backswing)
3. **Top** - Top of backswing
4. **Downswing** - Club parallel to ground (downswing)
5. **Impact** - Ball contact
6. **Follow-through** - Club parallel to ground (follow-through)
7. **Finish** - End position

### Metrics Measured

- Spine angle and tilt
- Knee flex
- Hip rotation
- Shoulder rotation
- Head position
- Weight distribution
- Club/arm position

### Notes

- Video should be filmed from "down the line" angle for best results
- Face-on angle also supported but may affect accuracy
- Higher video quality = better analysis
- All intermediate files in `.tmp/` can be regenerated
