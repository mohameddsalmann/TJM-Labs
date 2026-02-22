"""Utility modules for API and screenshot handling."""

from .api import JSONPlaceholderAPI
from .screenshot import (
    ScreenshotAnnotator,
    save_annotated_screenshot,
    generate_three_position_screenshots,
    detect_desktop_theme,
)

__all__ = [
    "JSONPlaceholderAPI",
    "ScreenshotAnnotator",
    "save_annotated_screenshot",
    "generate_three_position_screenshots",
    "detect_desktop_theme",
]
