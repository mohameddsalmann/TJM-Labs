"""Florence-2 Visual Grounding Engine for desktop icon detection."""

import logging
from dataclasses import dataclass
from typing import Optional, Tuple, List, Dict, Any
from PIL import Image
import torch

logger = logging.getLogger(__name__)


@dataclass
class GroundingResult:
    """Result of a visual grounding operation."""
    x: int
    y: int
    confidence: float
    bbox: Tuple[int, int, int, int]  # x1, y1, x2, y2
    strategy_used: str
    label: str


class GroundingEngine:
    """
    Florence-2 based visual grounding engine for locating UI elements.
    
    Implements multiple strategies for robust icon detection:
    1. Phrase Grounding - Find elements by text description
    2. OCR + Region - Find text labels and their locations
    3. Object Detection - Detect all objects and filter by description
    4. Cascaded Search - Divide screen into quadrants for higher resolution
    """
    
    def __init__(
        self,
        device: str = None,
        torch_dtype=None,
        model_name: str = "microsoft/Florence-2-base-ft",
    ):
        """Initialize the grounding engine.
        
        Args:
            device: Device to run on ('cuda' or 'cpu'). Auto-detected if None.
            torch_dtype: Torch dtype for model. Defaults to float32 on CPU, float16 on CUDA.
            model_name: Florence-2 model repository id.
        """
        self.device = device or ("cuda" if torch.cuda.is_available() else "cpu")
        # Use float32 to avoid "exp_vml_cpu not implemented for Half" errors
        # Float16 can cause issues with CPU fallback operations even on CUDA
        self.torch_dtype = torch_dtype or torch.float32
        self.model_name = model_name
        self.processor = None
        self._loaded = False
        
        logger.info(f"GroundingEngine initialized (device: {self.device}, dtype: {self.torch_dtype})")
    
    def load_model(self, callback=None) -> None:
        """
        Load the Florence-2 model and processor.
        
        Args:
            callback: Optional callback function for progress updates
        
        Note: Florence-2 cache patches are applied at app startup in main.py
        before any transformers imports. This prevents compatibility issues.
        """
        if self._loaded:
            logger.info("Model already loaded")
            return
        
        import os
        import shutil
        from pathlib import Path
        from huggingface_hub import snapshot_download
        from transformers import AutoModelForCausalLM, AutoProcessor

        # Disable symlinks to avoid WinError 1314 on Windows without admin/dev mode
        os.environ["HF_HUB_DISABLE_SYMLINKS_WARNING"] = "1"

        try:
            import patch_florence
        except ImportError:
            patch_florence = None

        if callback:
            callback("Preparing Florence-2 files...")

        logger.info(f"Loading model: {self.model_name}")

        # Check if model_name is a local path
        local_model_path = Path(self.model_name)
        if local_model_path.exists() and local_model_path.is_dir():
            logger.info(f"Using local model: {local_model_path}")
            model_path = local_model_path
        else:
            # Use a local directory to avoid symlink issues on Windows
            # This downloads files directly without symlinks
            cache_dir = Path.home() / ".cache" / "florence2_models" / self.model_name.replace("/", "_")
            cache_dir.mkdir(parents=True, exist_ok=True)
            model_path = cache_dir

        # Only download if not using local path
        if not (local_model_path.exists() and local_model_path.is_dir()):
            try:
                local_model_path = snapshot_download(
                    repo_id=self.model_name,
                    local_dir=str(cache_dir),
                    local_dir_use_symlinks=False,  # Avoid WinError 1314
                )
                model_path = local_model_path

            except Exception as download_err:
                # If download fails (e.g., corrupted cache), clear and retry
                logger.warning(f"Download failed: {download_err}. Clearing cache and retrying...")
                if cache_dir.exists():
                    shutil.rmtree(cache_dir, ignore_errors=True)
                cache_dir.mkdir(parents=True, exist_ok=True)
                local_model_path = snapshot_download(
                    repo_id=self.model_name,
                    local_dir=str(cache_dir),
                    local_dir_use_symlinks=False,
                )
                model_path = local_model_path

        if patch_florence is not None:
            patch_florence.patch_florence_directory(model_path)
            patch_florence.patch_florence_cache()
        else:
            logger.warning("patch_florence module not importable; continuing without pre-patch")

        if callback:
            callback("Loading Florence-2 processor...")

        self.processor = AutoProcessor.from_pretrained(
            model_path,
            trust_remote_code=True,
            tokenizer_kwargs={"use_fast": False},
            local_files_only=True,
        )
        
        # Patch transformers_modules cache that was just created
        if patch_florence is not None:
            patch_florence.patch_florence_cache()

        if callback:
            callback("Loading Florence-2 model (this may take a minute)...")
        
        self.model = AutoModelForCausalLM.from_pretrained(
            model_path,
            torch_dtype=self.torch_dtype,
            trust_remote_code=True,
            low_cpu_mem_usage=False,
            local_files_only=True,
        ).to(self.device)
        
        self._loaded = True
        logger.info("Model loaded successfully")
        
        if callback:
            callback("Model loaded successfully!")
    
    def is_loaded(self) -> bool:
        """Check if the model is loaded."""
        return self._loaded
    
    def _run_inference(self, image: Image.Image, task_prompt: str, text_input: Optional[str] = None) -> Dict[str, Any]:
        """
        Run Florence-2 inference with the given task prompt.
        
        Args:
            image: Input image
            task_prompt: Florence-2 task prompt (e.g., '<OD>', '<OCR_WITH_REGION>')
            text_input: Optional additional text input for the task
        
        Returns:
            Parsed model output
        """
        if not self._loaded:
            raise RuntimeError("Model not loaded. Call load_model() first.")
        
        prompt = task_prompt if text_input is None else task_prompt + text_input
        
        inputs = self.processor(
            text=prompt,
            images=image,
            return_tensors="pt"
        ).to(self.device, self.torch_dtype)
        
        with torch.no_grad():
            generated_ids = self.model.generate(
                input_ids=inputs["input_ids"],
                pixel_values=inputs["pixel_values"],
                max_new_tokens=1024,
                num_beams=3,
                do_sample=False
            )
        
        generated_text = self.processor.batch_decode(generated_ids, skip_special_tokens=False)[0]
        parsed_answer = self.processor.post_process_generation(
            generated_text,
            task=task_prompt,
            image_size=(image.width, image.height)
        )
        
        return parsed_answer
    
    def _bbox_center(self, bbox: List[float]) -> Tuple[int, int]:
        """Calculate center point of a bounding box."""
        x1, y1, x2, y2 = bbox
        return int((x1 + x2) / 2), int((y1 + y2) / 2)
    
    def _bbox_area(self, bbox: List[float]) -> float:
        """Calculate area of a bounding box."""
        x1, y1, x2, y2 = bbox
        return (x2 - x1) * (y2 - y1)
    
    def ground_by_phrase(self, image: Image.Image, target_description: str) -> List[GroundingResult]:
        """
        Strategy A: Use phrase grounding to find elements matching description.
        
        Args:
            image: Screenshot image
            target_description: Text description of the target (e.g., "Notepad icon")
        
        Returns:
            List of grounding results sorted by confidence
        """
        logger.info(f"Phrase grounding: '{target_description}'")
        
        try:
            result = self._run_inference(
                image,
                "<CAPTION_TO_PHRASE_GROUNDING>",
                target_description
            )
            
            results = []
            if "<CAPTION_TO_PHRASE_GROUNDING>" in result:
                data = result["<CAPTION_TO_PHRASE_GROUNDING>"]
                bboxes = data.get("bboxes", [])
                labels = data.get("labels", [])
                
                for bbox, label in zip(bboxes, labels):
                    x, y = self._bbox_center(bbox)
                    results.append(GroundingResult(
                        x=x,
                        y=y,
                        confidence=0.8,  # Florence-2 doesn't provide confidence by default
                        bbox=tuple(map(int, bbox)),
                        strategy_used="phrase_grounding",
                        label=label
                    ))
            
            logger.info(f"Phrase grounding found {len(results)} results")
            return results
            
        except Exception as e:
            logger.error(f"Phrase grounding failed: {e}")
            return []
    
    def ground_by_ocr(self, image: Image.Image, target_text: str) -> List[GroundingResult]:
        """
        Strategy B: Use OCR to find text labels matching the target.
        
        Args:
            image: Screenshot image
            target_text: Text to search for (e.g., "Notepad")
        
        Returns:
            List of grounding results for matching text regions
        """
        logger.info(f"OCR grounding: '{target_text}'")
        
        try:
            result = self._run_inference(image, "<OCR_WITH_REGION>")
            
            results = []
            if "<OCR_WITH_REGION>" in result:
                data = result["<OCR_WITH_REGION>"]
                quad_boxes = data.get("quad_boxes", [])
                labels = data.get("labels", [])
                
                target_lower = target_text.lower()
                
                for quad_box, label in zip(quad_boxes, labels):
                    if target_lower in label.lower():
                        # Convert quad box to bbox (take min/max of corners)
                        xs = quad_box[0::2]  # x1, x2, x3, x4
                        ys = quad_box[1::2]  # y1, y2, y3, y4
                        bbox = [min(xs), min(ys), max(xs), max(ys)]
                        
                        x, y = self._bbox_center(bbox)
                        results.append(GroundingResult(
                            x=x,
                            y=y,
                            confidence=0.9,  # Higher confidence for exact text match
                            bbox=tuple(map(int, bbox)),
                            strategy_used="ocr_grounding",
                            label=label
                        ))
            
            logger.info(f"OCR grounding found {len(results)} results")
            return results
            
        except Exception as e:
            logger.error(f"OCR grounding failed: {e}")
            return []
    
    def ground_by_object_detection(self, image: Image.Image, target_keywords: List[str]) -> List[GroundingResult]:
        """
        Strategy C: Use object detection and filter by keywords.
        
        Args:
            image: Screenshot image
            target_keywords: List of keywords to match (e.g., ["notepad", "icon", "shortcut"])
        
        Returns:
            List of grounding results for matching objects
        """
        logger.info(f"Object detection grounding: {target_keywords}")
        
        try:
            result = self._run_inference(image, "<OD>")
            
            results = []
            if "<OD>" in result:
                data = result["<OD>"]
                bboxes = data.get("bboxes", [])
                labels = data.get("labels", [])
                
                keywords_lower = [kw.lower() for kw in target_keywords]
                
                for bbox, label in zip(bboxes, labels):
                    label_lower = label.lower()
                    if any(kw in label_lower for kw in keywords_lower):
                        x, y = self._bbox_center(bbox)
                        results.append(GroundingResult(
                            x=x,
                            y=y,
                            confidence=0.7,
                            bbox=tuple(map(int, bbox)),
                            strategy_used="object_detection",
                            label=label
                        ))
            
            logger.info(f"Object detection found {len(results)} results")
            return results
            
        except Exception as e:
            logger.error(f"Object detection failed: {e}")
            return []
    
    def ground_by_dense_caption(self, image: Image.Image, target_description: str) -> List[GroundingResult]:
        """
        Strategy D: Use dense region captioning and semantic matching.
        
        Args:
            image: Screenshot image
            target_description: Description to match against region captions
        
        Returns:
            List of grounding results for semantically matching regions
        """
        logger.info(f"Dense caption grounding: '{target_description}'")
        
        try:
            result = self._run_inference(image, "<DENSE_REGION_CAPTION>")
            
            results = []
            if "<DENSE_REGION_CAPTION>" in result:
                data = result["<DENSE_REGION_CAPTION>"]
                bboxes = data.get("bboxes", [])
                labels = data.get("labels", [])
                
                target_words = set(target_description.lower().split())
                
                for bbox, label in zip(bboxes, labels):
                    label_words = set(label.lower().split())
                    overlap = len(target_words & label_words)
                    
                    if overlap > 0:
                        x, y = self._bbox_center(bbox)
                        confidence = overlap / len(target_words) * 0.6
                        results.append(GroundingResult(
                            x=x,
                            y=y,
                            confidence=confidence,
                            bbox=tuple(map(int, bbox)),
                            strategy_used="dense_caption",
                            label=label
                        ))
            
            # Sort by confidence
            results.sort(key=lambda r: r.confidence, reverse=True)
            logger.info(f"Dense caption found {len(results)} results")
            return results
            
        except Exception as e:
            logger.error(f"Dense caption grounding failed: {e}")
            return []
    
    def ground_cascaded(self, image: Image.Image, target_description: str, depth: int = 1) -> List[GroundingResult]:
        """
        Cascaded search: Divide image into quadrants for higher resolution grounding.
        
        Inspired by ScreenSpot-Pro's ScreenSeekeR approach.
        
        Args:
            image: Screenshot image
            target_description: Target description
            depth: Recursion depth for subdivision
        
        Returns:
            List of grounding results from all quadrants
        """
        logger.info(f"Cascaded grounding (depth={depth}): '{target_description}'")
        
        results = []
        
        # Try full image first
        full_results = self.ground_by_phrase(image, target_description)
        if full_results:
            return full_results
        
        if depth <= 0:
            return results
        
        # Divide into quadrants
        w, h = image.size
        quadrants = [
            (0, 0, w // 2, h // 2),       # Top-left
            (w // 2, 0, w, h // 2),        # Top-right
            (0, h // 2, w // 2, h),        # Bottom-left
            (w // 2, h // 2, w, h)         # Bottom-right
        ]
        
        for qx1, qy1, qx2, qy2 in quadrants:
            quadrant_img = image.crop((qx1, qy1, qx2, qy2))
            quadrant_results = self.ground_cascaded(quadrant_img, target_description, depth - 1)
            
            # Adjust coordinates to full image space
            for r in quadrant_results:
                adjusted = GroundingResult(
                    x=r.x + qx1,
                    y=r.y + qy1,
                    confidence=r.confidence,
                    bbox=(r.bbox[0] + qx1, r.bbox[1] + qy1, r.bbox[2] + qx1, r.bbox[3] + qy1),
                    strategy_used=f"cascaded_{r.strategy_used}",
                    label=r.label
                )
                results.append(adjusted)
        
        return results
    
    def detect_popups(self, image: Image.Image) -> List[GroundingResult]:
        """
        Detect unexpected pop-up dialogs on screen.
        
        Uses object detection + OCR to find dialog boxes and their close buttons.
        
        Args:
            image: Screenshot image
        
        Returns:
            List of potential close/dismiss button locations
        """
        logger.info("Detecting pop-ups...")
        
        results = []
        
        # Look for common dialog elements via OCR
        dialog_keywords = ["ok", "cancel", "close", "yes", "no", "dismiss", "×", "x"]
        
        try:
            ocr_result = self._run_inference(image, "<OCR_WITH_REGION>")
            
            if "<OCR_WITH_REGION>" in ocr_result:
                data = ocr_result["<OCR_WITH_REGION>"]
                quad_boxes = data.get("quad_boxes", [])
                labels = data.get("labels", [])
                
                for quad_box, label in zip(quad_boxes, labels):
                    label_lower = label.lower().strip()
                    if label_lower in dialog_keywords:
                        xs = quad_box[0::2]
                        ys = quad_box[1::2]
                        bbox = [min(xs), min(ys), max(xs), max(ys)]
                        
                        x, y = self._bbox_center(bbox)
                        results.append(GroundingResult(
                            x=x,
                            y=y,
                            confidence=0.85,
                            bbox=tuple(map(int, bbox)),
                            strategy_used="popup_detection",
                            label=label
                        ))
        except Exception as e:
            logger.error(f"Popup detection failed: {e}")
        
        return results
    
    def ground(
        self, 
        image: Image.Image, 
        target_description: str,
        target_text: Optional[str] = None,
        use_cascade: bool = True
    ) -> Optional[GroundingResult]:
        """
        Main grounding method - tries multiple strategies to find the target.
        
        Args:
            image: Screenshot image
            target_description: Description of the target (e.g., "Notepad shortcut icon")
            target_text: Optional exact text to match (e.g., "Notepad")
            use_cascade: Whether to use cascaded search as fallback
        
        Returns:
            Best grounding result, or None if not found
        """
        if not self._loaded:
            raise RuntimeError("Model not loaded. Call load_model() first.")
        
        logger.info(f"Grounding target: '{target_description}' (text: '{target_text}')")
        
        all_results = []
        
        # Strategy A: Phrase grounding (most flexible)
        results = self.ground_by_phrase(image, target_description)
        all_results.extend(results)
        
        # Strategy B: OCR grounding (if target text provided)
        if target_text:
            results = self.ground_by_ocr(image, target_text)
            all_results.extend(results)
        
        # Strategy C: Object detection with keywords
        keywords = target_description.lower().split()
        results = self.ground_by_object_detection(image, keywords)
        all_results.extend(results)
        
        # Strategy D: Cascaded search (if no results yet)
        if not all_results and use_cascade:
            results = self.ground_cascaded(image, target_description, depth=1)
            all_results.extend(results)
        
        if not all_results:
            logger.warning("No grounding results found")
            return None
        
        # Sort by confidence and return best
        all_results.sort(key=lambda r: r.confidence, reverse=True)
        best = all_results[0]
        
        logger.info(f"Best result: ({best.x}, {best.y}) conf={best.confidence:.2f} strategy={best.strategy_used}")
        return best
    
    def ground_all(self, image: Image.Image, target_description: str, target_text: Optional[str] = None) -> List[GroundingResult]:
        """
        Return all grounding results from all strategies.
        
        Useful for debugging and visualization.
        """
        if not self._loaded:
            raise RuntimeError("Model not loaded. Call load_model() first.")
        
        all_results = []
        
        all_results.extend(self.ground_by_phrase(image, target_description))
        
        if target_text:
            all_results.extend(self.ground_by_ocr(image, target_text))
        
        keywords = target_description.lower().split()
        all_results.extend(self.ground_by_object_detection(image, keywords))
        
        return all_results

    # ------------------------------------------------------------------
    # Gap 4: Occlusion handling
    # ------------------------------------------------------------------

    def ground_with_occlusion_handling(
        self,
        image: Image.Image,
        target_description: str,
        target_text: Optional[str] = None,
        desktop_controller=None,
        confidence_threshold: float = 0.25,
    ) -> Optional[GroundingResult]:
        """
        Ground the target, handling partially obscured icons.

        If initial confidence is below *confidence_threshold* the method
        minimises all open windows (Win+D) and retakes the screenshot
        before trying again.

        Args:
            image: Initial screenshot.
            target_description: Target description.
            target_text: Optional short text label.
            desktop_controller: DesktopController instance for Win+D and
                                 re-capture.  If None, pyautogui is used directly.
            confidence_threshold: Minimum acceptable confidence; below this
                                  the icon is considered possibly obscured.

        Returns:
            GroundingResult or None.
        """
        import time

        result = self.ground(image, target_description, target_text)

        if result is None or result.confidence < confidence_threshold:
            logger.info(
                "Low confidence (%.2f) — icon may be obscured. "
                "Minimising all windows…",
                result.confidence if result else 0.0,
            )
            if desktop_controller is not None:
                desktop_controller.show_desktop()
                time.sleep(1.5)
                fresh = desktop_controller.capture_screenshot()
            else:
                import pyautogui
                pyautogui.hotkey("win", "d")
                time.sleep(1.5)
                import mss
                from PIL import Image as _PILImage
                with mss.mss() as sct:
                    sct_img = sct.grab(sct.monitors[1])
                    fresh = _PILImage.frombytes(
                        "RGB", sct_img.size, sct_img.bgra, "raw", "BGRX"
                    )
            result = self.ground(fresh, target_description, target_text)

        return result

    # ------------------------------------------------------------------
    # Bonus 1: Multi-icon detection and fuzzy selection
    # ------------------------------------------------------------------

    def _find_nearest_label(
        self, bbox: List[float], ocr_data: Dict[str, Any]
    ) -> str:
        """
        Find the OCR text label closest to the centre of *bbox*.

        Args:
            bbox: Bounding box [x1, y1, x2, y2] of the detected object.
            ocr_data: Parsed ``<OCR_WITH_REGION>`` output dict.

        Returns:
            Nearest label string, or empty string if no OCR data.
        """
        cx, cy = self._bbox_center(bbox)
        quad_boxes = ocr_data.get("quad_boxes", [])
        labels = ocr_data.get("labels", [])

        best_dist = float("inf")
        best_label = ""

        for quad_box, label in zip(quad_boxes, labels):
            xs = quad_box[0::2]
            ys = quad_box[1::2]
            lx = (min(xs) + max(xs)) / 2
            ly = (min(ys) + max(ys)) / 2
            dist = ((cx - lx) ** 2 + (cy - ly) ** 2) ** 0.5
            if dist < best_dist:
                best_dist = dist
                best_label = label

        return best_label

    def ground_all_icons(
        self, image: Image.Image
    ) -> List[Dict[str, Any]]:
        """
        Detect ALL desktop icons and return a labelled list.

        Uses ``<OD>`` for bounding boxes and ``<OCR_WITH_REGION>`` to
        attach the nearest text label to each detected object.

        Args:
            image: Screenshot image.

        Returns:
            List of dicts: ``{bbox, label, x, y, confidence}``
        """
        logger.info("Detecting all icons on desktop…")

        icons: List[Dict[str, Any]] = []

        try:
            od_result = self._run_inference(image, "<OD>")
            ocr_result = self._run_inference(image, "<OCR_WITH_REGION>")

            od_data = od_result.get("<OD>", {})
            ocr_data = ocr_result.get("<OCR_WITH_REGION>", {})

            for bbox, od_label in zip(
                od_data.get("bboxes", []), od_data.get("labels", [])
            ):
                nearest = self._find_nearest_label(bbox, ocr_data)
                label = nearest if nearest else od_label
                x, y = self._bbox_center(bbox)
                icons.append(
                    {
                        "bbox": tuple(map(int, bbox)),
                        "label": label,
                        "x": x,
                        "y": y,
                        "confidence": 0.7,
                    }
                )

        except Exception as e:
            logger.error(f"ground_all_icons failed: {e}")

        logger.info(f"Found {len(icons)} icon(s) on desktop")
        return icons

    def select_icon_by_name(
        self, image: Image.Image, name: str
    ) -> Optional[Dict[str, Any]]:
        """
        From all detected icons select the one whose label best matches *name*.

        Uses ``difflib.SequenceMatcher`` for fuzzy matching so that e.g.
        "Notepad" will score higher than "Notepad++".

        Args:
            image: Screenshot image.
            name: Target icon name (e.g. "Notepad").

        Returns:
            Best-matching icon dict or None if no icons found.
        """
        from difflib import SequenceMatcher

        icons = self.ground_all_icons(image)
        if not icons:
            return None

        name_lower = name.lower()
        best = max(
            icons,
            key=lambda ic: SequenceMatcher(
                None, ic["label"].lower(), name_lower
            ).ratio(),
        )

        logger.info(
            f"select_icon_by_name('{name}') → '{best['label']}' at "
            f"({best['x']}, {best['y']})"
        )
        return best

    # ------------------------------------------------------------------
    # Bonus 2: Icon view-size detection
    # ------------------------------------------------------------------

    def detect_icon_view_size(self, image: Image.Image) -> str:
        """
        Detect whether the desktop uses small, medium, or large icons.

        Examines the average bounding-box area of objects detected by
        Florence-2's ``<OD>`` task.

        Returns:
            ``'small'`` (<32 px avg side), ``'medium'`` (32-64 px), or
            ``'large'`` (>64 px).
        """
        logger.info("Detecting icon view size…")

        try:
            od_result = self._run_inference(image, "<OD>")
            bboxes = od_result.get("<OD>", {}).get("bboxes", [])

            if not bboxes:
                return "medium"

            avg_area = sum(self._bbox_area(b) for b in bboxes) / len(bboxes)

            # Approximate icon sizes (area in px²)
            # Small: ~32×32 = 1 024
            # Medium: ~48×48 = 2 304
            # Large: ~96×96 = 9 216
            if avg_area < 1_500:
                size = "small"
            elif avg_area < 5_000:
                size = "medium"
            else:
                size = "large"

            logger.info(f"Icon view size: {size} (avg_area={avg_area:.0f} px²)")
            return size

        except Exception as e:
            logger.error(f"detect_icon_view_size failed: {e}")
            return "medium"
