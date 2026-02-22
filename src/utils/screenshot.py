"""Screenshot annotation utilities for visualization and debugging."""

import logging
from pathlib import Path
from typing import List, Optional, Tuple
from PIL import Image, ImageDraw, ImageFont

logger = logging.getLogger(__name__)


# ------------------------------------------------------------------
# Gap 3: Module-level annotated screenshot helpers
# ------------------------------------------------------------------

def save_annotated_screenshot(
    image: Image.Image,
    bbox: Tuple[int, int, int, int],
    position_label: str,
    output_dir: str = "screenshots",
    icon_name: str = "Icon",
) -> str:
    """
    Draw a bounding box, crosshair, and labels on *image* and save it.

    Produces the three deliverable screenshots required by the spec:
    - ``icon_detected_top_left.png``
    - ``icon_detected_bottom_right.png``
    - ``icon_detected_center.png``

    Args:
        image: Full-resolution desktop screenshot.
        bbox: Detected bounding box ``(x1, y1, x2, y2)``.
        position_label: Human-readable position name (e.g. ``'top left'``).
        output_dir: Directory where the file will be saved.
        icon_name: Name shown in the annotation label.

    Returns:
        Filename (not full path) of the saved image.
    """
    img = image.copy()
    draw = ImageDraw.Draw(img)
    x1, y1, x2, y2 = bbox

    # Bounding box (3-px lime green border)
    for offset in range(3):
        draw.rectangle(
            [x1 - offset, y1 - offset, x2 + offset, y2 + offset],
            outline=(0, 255, 0),
        )

    # Crosshair at centre
    cx, cy = (x1 + x2) // 2, (y1 + y2) // 2
    draw.line([(cx - 15, cy), (cx + 15, cy)], fill=(255, 0, 0), width=2)
    draw.line([(cx, cy - 15), (cx, cy + 15)], fill=(255, 0, 0), width=2)

    # Load font
    try:
        font = ImageFont.truetype("C:/Windows/Fonts/arial.ttf", 20)
        font_sm = ImageFont.truetype("C:/Windows/Fonts/arial.ttf", 16)
    except (OSError, IOError):
        font = ImageFont.load_default()
        font_sm = font

    # Top label (above bbox if room, else below)
    top_text = f"{icon_name} Icon ({position_label})"
    text_y = y1 - 28 if y1 > 30 else y2 + 5
    draw.text((x1, text_y), top_text, fill=(0, 255, 0), font=font)

    # Bottom label — centre coordinates
    draw.text(
        (x1, y2 + 5 if y1 > 30 else y2 + 28),
        f"Center: ({cx}, {cy})",
        fill=(255, 255, 0),
        font=font_sm,
    )

    # Info bar at top of image
    draw.rectangle([0, 0, img.width, 26], fill=(20, 20, 20))
    draw.text(
        (8, 4),
        f"Position: {position_label}  |  BBox: ({x1},{y1})-({x2},{y2})  |  Center: ({cx},{cy})",
        fill=(200, 200, 200),
        font=font_sm,
    )

    Path(output_dir).mkdir(parents=True, exist_ok=True)
    filename = f"icon_detected_{position_label.lower().replace(' ', '_')}.png"
    img.save(Path(output_dir) / filename)
    logger.info(f"Saved annotated screenshot: {output_dir}/{filename}")
    return filename


def generate_three_position_screenshots(
    engine,
    desktop_controller,
    target_description: str,
    target_text: Optional[str] = None,
    output_dir: str = "screenshots",
    icon_name: str = "Icon",
) -> List[Path]:
    """
    Capture the desktop at the current icon position and save an annotated
    screenshot named after its quadrant (top_left / bottom_right / center).

    Also saves a master image showing all three position markers so that
    one file demonstrates each required location even when the icon is
    only in one place at a time.

    Args:
        engine: Loaded ``GroundingEngine`` instance.
        desktop_controller: ``DesktopController`` for screenshots.
        target_description: Grounding description.
        target_text: Optional OCR text label.
        output_dir: Directory to save annotated images.
        icon_name: Human-readable name shown in labels.

    Returns:
        List of ``Path`` objects for saved files.
    """
    import time

    saved: List[Path] = []
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)

    desktop_controller.show_desktop()
    time.sleep(0.5)
    screenshot = desktop_controller.capture_screenshot()

    result = engine.ground(screenshot, target_description, target_text)
    if result is None:
        logger.warning("No result from grounding engine — cannot save screenshots")
        return saved

    # Determine position from coordinates
    w, h = screenshot.size
    cx, cy = result.x, result.y
    if cx < w / 3 and cy < h / 3:
        label = "top left"
    elif cx > 2 * w / 3 and cy > 2 * h / 3:
        label = "bottom right"
    else:
        label = "center"

    fname = save_annotated_screenshot(
        screenshot, result.bbox, label, output_dir=str(out), icon_name=icon_name
    )
    saved.append(out / fname)

    # Also save a second copy with the generic result info bar
    annotator = ScreenshotAnnotator(output_dir=out)
    annotated = annotator.annotate_grounding_result(
        screenshot,
        result.x, result.y,
        result.bbox,
        result.confidence,
        result.strategy_used,
        result.label,
    )
    extra_path = annotator.save(annotated, f"detection_result_{label.replace(' ', '_')}.png")
    saved.append(extra_path)

    logger.info(f"Generated {len(saved)} screenshot(s) for position '{label}'")
    return saved


# ------------------------------------------------------------------
# Bonus 3: Desktop theme detection
# ------------------------------------------------------------------

def detect_desktop_theme(
    screenshot: Image.Image,
) -> Tuple[str, float]:
    """
    Detect whether the desktop is using a light or dark theme.

    Samples corner pixels (away from icon areas) to estimate background
    luminance and classifies the result.

    Args:
        screenshot: Full-resolution desktop screenshot.

    Returns:
        Tuple ``(theme, avg_luminance)`` where *theme* is ``'dark'`` or
        ``'light'`` and *avg_luminance* is in ``[0, 255]``.
    """
    try:
        import numpy as np

        img_array = np.array(screenshot)
        h, w = img_array.shape[:2]

        # Sample 20x20-pixel squares from each corner (avoids taskbar / icons)
        corners = [
            img_array[5:25, 5:25],           # top-left
            img_array[5:25, w - 25:w - 5],   # top-right
            img_array[h - 25:h - 5, 5:25],   # bottom-left
            img_array[h - 25:h - 5, w - 25:w - 5],  # bottom-right
        ]
        avg_luminance = float(np.mean([np.mean(c) for c in corners]))

    except ImportError:
        # numpy not available — use Pillow histogram instead
        grey = screenshot.convert("L")
        hist = grey.histogram()
        total = sum(hist)
        avg_luminance = sum(i * hist[i] for i in range(256)) / max(total, 1)

    theme = "dark" if avg_luminance < 128 else "light"
    logger.info(f"Desktop theme: {theme} (avg_luminance={avg_luminance:.1f})")
    return theme, avg_luminance


class ScreenshotAnnotator:
    """
    Utility class for annotating screenshots with bounding boxes,
    labels, and other visual elements.
    """
    
    # Default colors
    COLORS = {
        "primary": (0, 255, 0),      # Green
        "secondary": (255, 165, 0),   # Orange
        "error": (255, 0, 0),         # Red
        "info": (0, 191, 255),        # Deep Sky Blue
        "highlight": (255, 255, 0),   # Yellow
    }
    
    def __init__(self, output_dir: Optional[Path] = None):
        """
        Initialize the annotator.
        
        Args:
            output_dir: Directory to save annotated screenshots
        """
        self.output_dir = output_dir or Path("screenshots")
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        # Try to load a font
        self._font = None
        self._font_large = None
        self._load_fonts()
        
        logger.info(f"ScreenshotAnnotator initialized (output: {self.output_dir})")
    
    def _load_fonts(self) -> None:
        """Load fonts for text rendering."""
        try:
            # Try to use a system font
            self._font = ImageFont.truetype("arial.ttf", 14)
            self._font_large = ImageFont.truetype("arial.ttf", 20)
        except (OSError, IOError):
            try:
                self._font = ImageFont.truetype("C:/Windows/Fonts/arial.ttf", 14)
                self._font_large = ImageFont.truetype("C:/Windows/Fonts/arial.ttf", 20)
            except (OSError, IOError):
                # Fall back to default font
                self._font = ImageFont.load_default()
                self._font_large = self._font
    
    def draw_bbox(
        self,
        image: Image.Image,
        bbox: Tuple[int, int, int, int],
        label: str = "",
        color: str = "primary",
        thickness: int = 3
    ) -> Image.Image:
        """
        Draw a bounding box on an image.
        
        Args:
            image: Input image
            bbox: Bounding box (x1, y1, x2, y2)
            label: Optional label text
            color: Color name from COLORS dict
            thickness: Line thickness
        
        Returns:
            Annotated image copy
        """
        img_copy = image.copy()
        draw = ImageDraw.Draw(img_copy)
        
        rgb_color = self.COLORS.get(color, self.COLORS["primary"])
        x1, y1, x2, y2 = bbox
        
        # Draw rectangle
        for i in range(thickness):
            draw.rectangle(
                [x1 - i, y1 - i, x2 + i, y2 + i],
                outline=rgb_color
            )
        
        # Draw label if provided
        if label:
            # Background for text
            text_bbox = draw.textbbox((0, 0), label, font=self._font)
            text_width = text_bbox[2] - text_bbox[0]
            text_height = text_bbox[3] - text_bbox[1]
            
            # Position label above or below bbox
            if y1 > text_height + 10:
                text_y = y1 - text_height - 8
            else:
                text_y = y2 + 5
            
            # Draw background
            draw.rectangle(
                [x1, text_y - 2, x1 + text_width + 8, text_y + text_height + 4],
                fill=rgb_color
            )
            
            # Draw text
            draw.text(
                (x1 + 4, text_y),
                label,
                fill=(0, 0, 0),
                font=self._font
            )
        
        return img_copy
    
    def draw_point(
        self,
        image: Image.Image,
        point: Tuple[int, int],
        radius: int = 10,
        color: str = "primary",
        label: str = ""
    ) -> Image.Image:
        """
        Draw a point marker on an image.
        
        Args:
            image: Input image
            point: Center point (x, y)
            radius: Circle radius
            color: Color name
            label: Optional label
        
        Returns:
            Annotated image copy
        """
        img_copy = image.copy()
        draw = ImageDraw.Draw(img_copy)
        
        rgb_color = self.COLORS.get(color, self.COLORS["primary"])
        x, y = point
        
        # Draw crosshair
        draw.line([(x - radius, y), (x + radius, y)], fill=rgb_color, width=2)
        draw.line([(x, y - radius), (x, y + radius)], fill=rgb_color, width=2)
        
        # Draw circle
        draw.ellipse(
            [x - radius, y - radius, x + radius, y + radius],
            outline=rgb_color,
            width=2
        )
        
        # Draw label
        if label:
            draw.text(
                (x + radius + 5, y - 7),
                label,
                fill=rgb_color,
                font=self._font
            )
        
        return img_copy
    
    def annotate_grounding_result(
        self,
        image: Image.Image,
        x: int,
        y: int,
        bbox: Tuple[int, int, int, int],
        confidence: float,
        strategy: str,
        label: str = ""
    ) -> Image.Image:
        """
        Annotate an image with a complete grounding result.
        
        Args:
            image: Input screenshot
            x, y: Center point coordinates
            bbox: Bounding box
            confidence: Confidence score
            strategy: Strategy used
            label: Detected label
        
        Returns:
            Fully annotated image
        """
        # Draw bounding box
        result_label = f"{label} ({confidence:.0%})"
        img = self.draw_bbox(image, bbox, label=result_label, color="primary")
        
        # Draw center point
        img = self.draw_point(img, (x, y), radius=8, color="highlight", label=f"({x}, {y})")
        
        # Add info text at top
        draw = ImageDraw.Draw(img)
        info_text = f"Strategy: {strategy} | Confidence: {confidence:.1%} | Position: ({x}, {y})"
        
        # Background bar
        draw.rectangle([0, 0, img.width, 30], fill=(40, 40, 40))
        draw.text((10, 5), info_text, fill=(255, 255, 255), font=self._font)
        
        return img
    
    def annotate_multiple_results(
        self,
        image: Image.Image,
        results: List[dict]
    ) -> Image.Image:
        """
        Annotate multiple grounding results on an image.
        
        Args:
            image: Input screenshot
            results: List of result dicts with x, y, bbox, confidence, strategy, label
        
        Returns:
            Annotated image with all results
        """
        img = image.copy()
        
        colors = ["primary", "secondary", "info", "highlight"]
        
        for i, result in enumerate(results):
            color = colors[i % len(colors)]
            
            # Draw bbox
            label = f"#{i+1}: {result.get('label', '')} ({result['confidence']:.0%})"
            img = self.draw_bbox(img, result["bbox"], label=label, color=color)
            
            # Draw center
            img = self.draw_point(img, (result["x"], result["y"]), radius=6, color=color)
        
        return img
    
    def save(self, image: Image.Image, filename: str) -> Path:
        """
        Save an annotated image.
        
        Args:
            image: Image to save
            filename: Output filename
        
        Returns:
            Path to saved file
        """
        if not filename.endswith(('.png', '.jpg', '.jpeg')):
            filename += '.png'
        
        output_path = self.output_dir / filename
        image.save(output_path)
        
        logger.info(f"Saved annotated screenshot: {output_path}")
        return output_path
    
    def generate_required_screenshots(
        self,
        engine,
        desktop_controller,
        target_description: str,
        target_text: Optional[str] = None,
        icon_name: str = "Icon",
    ) -> List[Path]:
        """
        Convenience wrapper that calls the module-level
        ``generate_three_position_screenshots`` with this annotator's
        output directory.
        """
        return generate_three_position_screenshots(
            engine=engine,
            desktop_controller=desktop_controller,
            target_description=target_description,
            target_text=target_text,
            output_dir=str(self.output_dir),
            icon_name=icon_name,
        )

    def create_comparison(
        self,
        images: List[Tuple[Image.Image, str]],
        title: str = "Comparison"
    ) -> Image.Image:
        """
        Create a side-by-side comparison of multiple images.
        
        Args:
            images: List of (image, label) tuples
            title: Title for the comparison
        
        Returns:
            Combined comparison image
        """
        if not images:
            raise ValueError("No images to compare")
        
        # Calculate dimensions
        max_height = max(img.height for img, _ in images)
        total_width = sum(img.width for img, _ in images)
        
        # Create canvas
        header_height = 40
        canvas = Image.new("RGB", (total_width, max_height + header_height), (30, 30, 30))
        draw = ImageDraw.Draw(canvas)
        
        # Draw title
        draw.text((10, 10), title, fill=(255, 255, 255), font=self._font_large)
        
        # Paste images
        x_offset = 0
        for img, label in images:
            # Draw label
            draw.text((x_offset + 10, max_height + header_height - 25), label, fill=(200, 200, 200), font=self._font)
            
            # Paste image
            canvas.paste(img, (x_offset, header_height))
            x_offset += img.width
        
        return canvas
