<div align="center">
  <img src="logo.png" alt="TJM Labs Logo" width="200"/>
  <h1>TJM Labs: Vision-Based Desktop Automation</h1>
  <p><b>Next-Generation Dynamic Icon Grounding with Florence-2</b></p>
  <p><i>Built for the TJM Labs Team to revolutionize desktop automation.</i></p>
</div>

A state-of-the-art Python application that leverages the powerful **Florence-2** computer vision model to dynamically locate and interact with desktop icons on Windows. This system intelligently finds the target icon regardless of its position on the desktop, enabling unbreakable automation even in volatile environments.

## Features

- **Visual Grounding**: Uses Microsoft's Florence-2 model for flexible icon detection
- **Multi-Strategy Detection**: Phrase grounding, OCR, object detection, and cascaded search
- **Modern GUI**: CustomTkinter interface with live preview and log console
- **Robust Automation**: Retry logic, pop-up handling, and validation
- **Flexible Target**: Works for any icon/button - just change the text prompt

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    MODERN GUI (CustomTkinter)                │
│  ┌─────────────┐  ┌──────────────┐  ┌────────────────────┐  │
│  │ Control Panel│  │ Live Preview │  │   Log Console      │  │
│  │ [Start/Stop] │  │ (Screenshot) │  │   (Status msgs)    │  │
│  └──────┬───────┘  └──────┬───────┘  └────────┬───────────┘  │
└─────────┼─────────────────┼────────────────────┼──────────────┘
          │                 │                    │
          ▼                 ▼                    ▼
┌─────────────────────────────────────────────────────────────┐
│                    AUTOMATION ENGINE                         │
│  1. Screenshot → 2. Visual Grounding (Florence-2) →         │
│  3. Click Icon → 4. Fetch API Data →                        │
│  5. Type Content → 6. Save File → 7. Close → Repeat         │
└─────────────────────────────────────────────────────────────┘
```

## Requirements

- **OS**: Windows 10/11 (1920x1080 resolution recommended)
- **Python**: 3.10+
- **GPU**: CUDA-capable GPU recommended (CPU mode available but slower)
- **Pre-requisite**: Create a Notepad shortcut icon on the desktop

## Installation

### Using uv (Recommended)

```bash
# Install uv if not already installed
pip install uv

# Clone and navigate to project
cd TjmLabs

# Create virtual environment and install dependencies
uv sync

# Run the application
uv run python -m src.main
```

### Using pip

```bash
# Create virtual environment
python -m venv .venv
.venv\Scripts\activate  # Windows

# Install dependencies
pip install torch transformers Pillow pyautogui pywin32 customtkinter requests mss einops timm pyperclip

# Run the application
python -m src.main
```

## Usage

### GUI Mode (Default)

```bash
uv run python -m src.main
```

1. **Configure Target**: Set the target description (e.g., "Notepad shortcut icon on desktop")
2. **Set Number of Posts**: Use slider to select how many posts to process (1-20)
3. **Select Model**: Choose Florence-2 variant (large recommended for accuracy)
4. **Test Grounding**: Click "Test Grounding" to verify icon detection
5. **Start Automation**: Click "Start" to begin the full workflow

### CLI Mode

```bash
# Full automation
uv run python -m src.main --target "Notepad shortcut icon" --text "Notepad" --posts 10

# Test grounding only
uv run python -m src.main --test
```

## Visual Grounding Strategies

The system implements multiple detection strategies for maximum flexibility:

### Strategy A: Phrase Grounding (`<CAPTION_TO_PHRASE_GROUNDING>`)
- **Primary method**: Pass natural language description → get bounding boxes
- **Most flexible**: Works for any icon/button by changing the text prompt
- Example: "Notepad shortcut icon on desktop"

### Strategy B: OCR + Region (`<OCR_WITH_REGION>`)
- **Fallback method**: Detect all text labels, find matching target
- **Handles**: Cases where icon text is visible (e.g., "Notepad" label under icon)

### Strategy C: Object Detection (`<OD>`)
- Detect all objects on screen, filter by keywords
- Useful for general UI element detection

### Strategy D: Cascaded Search (ScreenSeekeR-inspired)
- Divide screen into quadrants for higher-resolution grounding
- Activates when full-screen grounding fails

### Pop-up Handling
- Automatically detects dialog boxes via OCR
- Finds and clicks dismiss buttons (OK, Cancel, Close, X)
- No need to know pop-up appearance in advance

## Project Structure

```
TjmLabs/
├── pyproject.toml              # uv/pip configuration
├── README.md                   # This file
├── src/
│   ├── __init__.py
│   ├── main.py                 # Entry point
│   ├── gui/
│   │   ├── __init__.py
│   │   └── app.py              # CustomTkinter GUI
│   ├── grounding/
│   │   ├── __init__.py
│   │   └── engine.py           # Florence-2 grounding engine
│   ├── automation/
│   │   ├── __init__.py
│   │   ├── workflow.py         # Main workflow orchestrator
│   │   ├── desktop.py          # Screenshot, mouse/keyboard
│   │   └── notepad.py          # Notepad interactions
│   └── utils/
│       ├── __init__.py
│       ├── api.py              # JSONPlaceholder client
│       └── screenshot.py       # Screenshot annotation
├── screenshots/                # Annotated screenshots output
├── logs/                       # Application logs
└── tjm-project/                # Saved posts directory
```

## Interview Discussion Topics

### Icon Detection Approach
- **Why Florence-2?**: State-of-the-art vision-language model with strong zero-shot grounding
- **Why multi-strategy?**: Robustness - if one method fails, others can succeed
- **Why natural language?**: Maximum flexibility - works for ANY icon without pre-captured templates

### Architectural Tradeoffs (ScreenSeekeR Implementation)

The [ScreenSpot-Pro paper](https://arxiv.org/abs/2504.07981) uses a **two-stage architecture**:
- **Stage 1 (Planner)**: A strong MLLM (GPT-4o) identifies promising screen regions
- **Stage 2 (Grounder)**: A specialized model performs precise localization on crops

**Our implementation choice**: We use Florence-2 for **both** planning and grounding stages.

| Aspect | Paper Approach | Our Approach | Tradeoff |
|--------|---------------|--------------|----------|
| Planner Model | GPT-4o (cloud API) | Florence-2 (local) | Lower accuracy, but zero cost & offline |
| Latency | ~2-5s (API round-trip) | ~1-3s (local inference) | Faster |
| Cost | ~$0.01-0.03 per call | Free | Significant savings at scale |
| Privacy | Screenshots sent to cloud | Fully local | Better for sensitive data |

**Compensation strategy**: We implement **quadrant sweeping** as a fallback. If the planner's first region doesn't contain the target, we systematically search all quadrants. This achieves similar robustness to a stronger planner at the cost of additional inference passes.

**Upgrade path**: The `ScreenSeekeRPlanner` class supports OpenRouter/OpenAI integration. Setting `use_openai=True` enables GPT-4o as the planner for maximum accuracy when budget allows.

### Failure Cases
- **When it might fail**: Very small icons, heavily cluttered desktops, unusual icon themes
- **Improvementsed
### Performance
- **Model loading**: ~10-30 seconds (one-time)
- **Grounding inference**: ~1-3 seconds per screenshot (GPU), ~5-10 seconds (CPU)
- **Optimization**: Use Florence-2-base for speed, batch processing, model caching

### Robustness Handling
- **Different themes**: Florence-2's training covers diverse visual styles
- **Icon sizes**: Cascaded search helps with smaller icons
- **Custom backgrounds**: Model learns to focus on icon features, not backgrounds
- **Similar icons**: OCR strategy distinguishes by text label

### Scaling
- **Any icon**: Change `target_description` and `target_text` parameters
- **Different resolutions**: Coordinates are resolution-aware
- **Cross-application**: Same grounding engine works for any UI element

## Output Files

- **Screenshots**: `screenshots/icon_detected_*.png` - Annotated detection results
- **Posts**: `Desktop/tjm-project/post_*.txt` - Saved blog posts
- **Logs**: `logs/automation.log` - Detailed execution log

## API Reference

### GroundingEngine

```python
from src.grounding import GroundingEngine

engine = GroundingEngine(model_name="microsoft/Florence-2-base-ft")
engine.load_model()

# Ground any target
result = engine.ground(
    image=screenshot,
    target_description="Chrome browser icon",
    target_text="Chrome"
)
# Returns: GroundingResult(x, y, confidence, bbox, strategy_used, label)
```

### AutomationWorkflow

```python
from src.automation import AutomationWorkflow

workflow = AutomationWorkflow(
    target_description="Notepad shortcut icon",
    target_text="Notepad",
    num_posts=10
)
workflow.set_log_callback(print)
workflow.run()
```

## License

MIT License

## Acknowledgments

- [Microsoft Florence-2](https://huggingface.co/microsoft/Florence-2-base-ft)
- [ScreenSpot-Pro Paper](https://arxiv.org/abs/2504.07981) - Cascaded search inspiration
- [JSONPlaceholder](https://jsonplaceholder.typicode.com/) - Test API
