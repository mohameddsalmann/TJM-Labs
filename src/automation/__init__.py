"""Desktop automation module."""

from .workflow import AutomationWorkflow, IconNotFoundError, NotepadLaunchError
from .desktop import DesktopController
from .notepad import NotepadController

__all__ = [
    "AutomationWorkflow",
    "IconNotFoundError",
    "NotepadLaunchError",
    "DesktopController",
    "NotepadController",
]
