"""
ScreenSeekeR Planner: Two-stage planner+grounder following the ScreenSpot-Pro paper.

Paper: ScreenSpot-Pro: GUI Grounding for Professional High-Resolution Computer Use
       https://arxiv.org/abs/2504.07981

The ScreenSeekeR approach works in two stages:
  Stage 1 (Plan): A strong MLLM planner (GPT-4o / Qwen-VL) analyses the full
                  screenshot and returns the sub-region most likely to contain
                  the target element.
  Stage 2 (Ground): Florence-2 is applied to that zoomed-in crop, yielding
                    higher effective resolution and better accuracy on small icons.
"""

import base64
import io
import json
import logging
from dataclasses import dataclass
from typing import Optional, Tuple

from PIL import Image

from .engine import GroundingEngine, GroundingResult

logger = logging.getLogger(__name__)


@dataclass
class PlannerRegion:
    """Region returned by the planner stage."""
    x1: int
    y1: int
    x2: int
    y2: int
    rationale: str = ""


class ScreenSeekeRPlanner:
    """
    Two-stage planner + grounder following the ScreenSpot-Pro paper.

    Stage 1 — Planner (GPT-4o / Qwen-VL):
        Sends the full screenshot to a strong MLLM and asks which screen
        region likely contains the target element.  Returns a bounding box.

    Stage 2 — Grounder (Florence-2):
        Crops to that region and runs Florence-2 for precise pixel-level
        grounding at higher effective resolution.

    Fallback:
        If the planner API is unavailable, falls back to pure Florence-2
        grounding on the full image.
    """

    # Confidence threshold below which we consider grounding failed
    CONFIDENCE_THRESHOLD = 0.25

    # Fraction of screen to use for each quadrant in blind-split fallback
    QUADRANT_FRACTIONS = [
        (0.0, 0.0, 0.5, 0.5),   # top-left
        (0.5, 0.0, 1.0, 0.5),   # top-right
        (0.0, 0.5, 0.5, 1.0),   # bottom-left
        (0.5, 0.5, 1.0, 1.0),   # bottom-right
    ]

    def __init__(
        self,
        grounder: Optional[GroundingEngine] = None,
        planner_model: str = "gpt-4o",
        openai_api_key: Optional[str] = None,
        use_openai: bool = False,
    ):
        """
        Initialise the planner.

        Args:
            grounder: Pre-loaded GroundingEngine instance (Florence-2).
                      If None a default engine will be created.
            planner_model: OpenAI / Qwen model name for the planning stage.
            openai_api_key: OpenAI API key.  If None the key is read from the
                            ``OPENAI_API_KEY`` environment variable.
            use_openai: Whether to use the OpenAI API for planning.
                        Set False (default) to use Florence-2-only mode.
        """
        self.grounder = grounder or GroundingEngine()
        self.planner_model = planner_model
        self.openai_api_key = openai_api_key
        self.use_openai = use_openai

        self._openai_client = None
        logger.info(
            f"ScreenSeekeRPlanner initialised "
            f"(planner={planner_model}, openai={use_openai})"
        )

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def load_grounder(self, callback=None) -> None:
        """Load the Florence-2 grounder model."""
        self.grounder.load_model(callback=callback)

    def plan_search_region(
        self, screenshot: Image.Image, target_description: str
    ) -> Optional[PlannerRegion]:
        """
        Stage 1: Ask the planner MLLM which region of the screen likely
        contains the target element.

        Args:
            screenshot: Full desktop screenshot.
            target_description: Natural language description of the target.

        Returns:
            PlannerRegion with absolute pixel coordinates, or None on failure.
        """
        if self.use_openai:
            return self._plan_with_openai(screenshot, target_description)
        else:
            logger.info("OpenAI disabled — using Florence-2 dense caption for planning")
            return self._plan_with_florence(screenshot, target_description)

    def cascaded_ground(
        self,
        screenshot: Image.Image,
        target_description: str,
        target_text: Optional[str] = None,
    ) -> Optional[GroundingResult]:
        """
        Full ScreenSeekeR pipeline:
          1. Plan — identify the most promising sub-region.
          2. Ground — run Florence-2 on that crop for high-res detection.
          3. Translate — map crop-relative coordinates back to full-screen.

        Falls back to full-image grounding if planning returns None.

        Args:
            screenshot: Full desktop screenshot.
            target_description: Target description string.
            target_text: Optional short text label (e.g. "Notepad").

        Returns:
            GroundingResult in full-screen coordinates, or None.
        """
        if not self.grounder.is_loaded():
            raise RuntimeError("Grounder model not loaded. Call load_grounder() first.")

        logger.info(f"ScreenSeekeR cascaded grounding: '{target_description}'")

        # --- Stage 1: Plan ---
        region = self.plan_search_region(screenshot, target_description)

        if region is not None:
            logger.info(
                f"Planner region: ({region.x1},{region.y1})→"
                f"({region.x2},{region.y2}) — {region.rationale}"
            )
            result = self._ground_in_region(
                screenshot, region, target_description, target_text
            )
            if result and result.confidence >= self.CONFIDENCE_THRESHOLD:
                return result
            logger.info("Planned region grounding below threshold, trying other quadrants")

        # --- Fallback: sweep quadrants ---
        return self._sweep_quadrants(screenshot, target_description, target_text)

    def ground_with_occlusion_handling(
        self,
        screenshot: Image.Image,
        target_description: str,
        target_text: Optional[str] = None,
        desktop_controller=None,
    ) -> Optional[GroundingResult]:
        """
        Ground the target, handling partially obscured icons by minimising
        all windows and retaking the screenshot if confidence is low.

        Args:
            screenshot: Initial screenshot.
            target_description: Target description.
            target_text: Optional text label.
            desktop_controller: DesktopController for Win+D and re-capture.

        Returns:
            GroundingResult or None.
        """
        import time

        result = self.grounder.ground(screenshot, target_description, target_text)

        if result is None or result.confidence < self.CONFIDENCE_THRESHOLD:
            logger.info(
                "Low confidence — icon may be obscured. Minimising all windows…"
            )
            if desktop_controller is not None:
                desktop_controller.show_desktop()
                time.sleep(1.5)
                fresh_screenshot = desktop_controller.capture_screenshot()
            else:
                import pyautogui
                pyautogui.hotkey("win", "d")
                time.sleep(1.5)
                from ..automation.desktop import DesktopController
                fresh_screenshot = DesktopController().capture_screenshot()

            result = self.cascaded_ground(
                fresh_screenshot, target_description, target_text
            )

        return result

    # ------------------------------------------------------------------
    # Internal: Planning stage
    # ------------------------------------------------------------------

    def _plan_with_openai(
        self, screenshot: Image.Image, target_description: str
    ) -> Optional[PlannerRegion]:
        """Use GPT-4o vision to identify the target region."""
        try:
            client = self._get_openai_client()
            if client is None:
                return None

            # Encode screenshot as base64 JPEG
            buf = io.BytesIO()
            screenshot.save(buf, format="JPEG", quality=85)
            b64 = base64.b64encode(buf.getvalue()).decode()

            w, h = screenshot.size
            prompt = (
                f"Look at this desktop screenshot ({w}x{h} pixels). "
                f"I need to find: '{target_description}'. "
                f"Which region of the screen is it most likely in? "
                f"Return ONLY a JSON object with keys x1, y1, x2, y2 (integer pixel "
                f"coordinates) and 'rationale' (one sentence). "
                f"Example: {{\"x1\": 50, \"y1\": 50, \"x2\": 200, \"y2\": 200, "
                f"\"rationale\": \"Icons are usually in the top-left corner.\"}}"
            )

            response = client.chat.completions.create(
                model=self.planner_model,
                messages=[
                    {
                        "role": "user",
                        "content": [
                            {
                                "type": "image_url",
                                "image_url": {
                                    "url": f"data:image/jpeg;base64,{b64}",
                                    "detail": "low",
                                },
                            },
                            {"type": "text", "text": prompt},
                        ],
                    }
                ],
                max_tokens=200,
            )

            raw = response.choices[0].message.content.strip()
            # Extract JSON from response (may be wrapped in markdown)
            if "```" in raw:
                raw = raw.split("```")[1].strip()
                if raw.startswith("json"):
                    raw = raw[4:].strip()

            data = json.loads(raw)
            region = PlannerRegion(
                x1=int(data["x1"]),
                y1=int(data["y1"]),
                x2=int(data["x2"]),
                y2=int(data["y2"]),
                rationale=data.get("rationale", ""),
            )
            # Clamp to image bounds
            region.x1 = max(0, region.x1)
            region.y1 = max(0, region.y1)
            region.x2 = min(w, region.x2)
            region.y2 = min(h, region.y2)
            return region

        except Exception as e:
            logger.warning(f"OpenAI planning failed: {e}")
            return None

    def _plan_with_florence(
        self, screenshot: Image.Image, target_description: str
    ) -> Optional[PlannerRegion]:
        """
        Use Florence-2 dense captioning as a lightweight planner.
        Finds the region whose caption best matches the target description.
        """
        try:
            result = self.grounder._run_inference(
                screenshot, "<DENSE_REGION_CAPTION>"
            )
            if "<DENSE_REGION_CAPTION>" not in result:
                return None

            data = result["<DENSE_REGION_CAPTION>"]
            bboxes = data.get("bboxes", [])
            labels = data.get("labels", [])

            if not bboxes:
                return None

            target_words = set(target_description.lower().split())
            best_score = 0.0
            best_bbox = None
            best_label = ""

            for bbox, label in zip(bboxes, labels):
                label_words = set(label.lower().split())
                score = len(target_words & label_words) / max(len(target_words), 1)
                if score > best_score:
                    best_score = score
                    best_bbox = bbox
                    best_label = label

            if best_bbox is None or best_score == 0:
                return None

            # Expand the matched bbox by 50 % to form the search region
            x1, y1, x2, y2 = best_bbox
            w_box = x2 - x1
            h_box = y2 - y1
            padding_x = w_box * 0.5
            padding_y = h_box * 0.5

            W, H = screenshot.size
            return PlannerRegion(
                x1=max(0, int(x1 - padding_x)),
                y1=max(0, int(y1 - padding_y)),
                x2=min(W, int(x2 + padding_x)),
                y2=min(H, int(y2 + padding_y)),
                rationale=f"Dense caption matched: '{best_label}' (score={best_score:.2f})",
            )

        except Exception as e:
            logger.warning(f"Florence planning failed: {e}")
            return None

    # ------------------------------------------------------------------
    # Internal: Grounding helpers
    # ------------------------------------------------------------------

    def _ground_in_region(
        self,
        screenshot: Image.Image,
        region: PlannerRegion,
        target_description: str,
        target_text: Optional[str],
    ) -> Optional[GroundingResult]:
        """Crop to region, run grounder, translate coordinates back."""
        crop = screenshot.crop((region.x1, region.y1, region.x2, region.y2))

        if crop.width < 10 or crop.height < 10:
            return None

        result = self.grounder.ground(crop, target_description, target_text)
        if result is None:
            return None

        # Translate to full-screen coordinates
        return GroundingResult(
            x=result.x + region.x1,
            y=result.y + region.y1,
            confidence=result.confidence,
            bbox=(
                result.bbox[0] + region.x1,
                result.bbox[1] + region.y1,
                result.bbox[2] + region.x1,
                result.bbox[3] + region.y1,
            ),
            strategy_used=f"screenseeker_{result.strategy_used}",
            label=result.label,
        )

    def _sweep_quadrants(
        self,
        screenshot: Image.Image,
        target_description: str,
        target_text: Optional[str],
    ) -> Optional[GroundingResult]:
        """Try each quadrant in turn and return the best result."""
        W, H = screenshot.size
        best: Optional[GroundingResult] = None

        for fx1, fy1, fx2, fy2 in self.QUADRANT_FRACTIONS:
            region = PlannerRegion(
                x1=int(fx1 * W),
                y1=int(fy1 * H),
                x2=int(fx2 * W),
                y2=int(fy2 * H),
            )
            result = self._ground_in_region(
                screenshot, region, target_description, target_text
            )
            if result and (best is None or result.confidence > best.confidence):
                best = result

        return best

    # ------------------------------------------------------------------
    # Internal: OpenAI client
    # ------------------------------------------------------------------

    def _get_openai_client(self):
        """Lazily initialise the OpenAI client."""
        if self._openai_client is not None:
            return self._openai_client

        import os
        try:
            import openai

            key = self.openai_api_key or os.environ.get("OPENAI_API_KEY")
            if not key:
                logger.warning(
                    "OpenAI API key not set. "
                    "Pass openai_api_key= or set OPENAI_API_KEY env var."
                )
                return None

            self._openai_client = openai.OpenAI(api_key=key)
            return self._openai_client

        except ImportError:
            logger.warning(
                "openai package not installed. "
                "Run: uv add openai  to enable GPT-4o planning."
            )
            return None
