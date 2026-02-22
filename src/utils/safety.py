"""Safety utilities for blocking user input and ensuring clean screenshots."""

import ctypes
import subprocess
import time
import logging
from typing import Optional

import pyautogui
from PIL import ImageGrab

logger = logging.getLogger(__name__)


def minimize_all_windows() -> None:
    """Minimize all open windows to show desktop."""
    try:
        subprocess.run([
            "powershell", "-Command",
            "(New-Object -ComObject Shell.Application).MinimizeAll()"
        ], capture_output=True, check=True)
        logger.info("[INFO] All windows minimized")
    except Exception as e:
        logger.error(f"[ERROR] Failed to minimize windows: {e}")
        raise


def block_input() -> bool:
    """
    Block all user mouse/keyboard input (requires Admin).
    
    Returns:
        True if blocking succeeded, False if failed
    """
    result = ctypes.windll.user32.BlockInput(True)
    if result:
        logger.info("[INFO] User input BLOCKED")
    else:
        logger.warning("[WARN] BlockInput failed — are you running as Administrator?")
    return bool(result)


def unblock_input() -> None:
    """Restore user mouse/keyboard input."""
    ctypes.windll.user32.BlockInput(False)
    logger.info("[INFO] User input UNBLOCKED")


def take_clean_screenshot(save_path: Optional[str] = None):
    """
    Park cursor in corner and take a clean screenshot.
    
    Args:
        save_path: Optional path to save the screenshot
        
    Returns:
        PIL Image of the screenshot
    """
    pyautogui.moveTo(0, 0)
    time.sleep(0.3)
    screenshot = ImageGrab.grab()
    if save_path:
        screenshot.save(save_path)
        logger.info(f"[INFO] Screenshot saved to {save_path}")
    return screenshot


def run_automation_safely(automation_func, *args, **kwargs):
    """
    Master wrapper for safe automation:
    1. Initialize desktop controller (to prevent re-enabling fail-safe)
    2. Disable PyAutoGUI fail-safe
    3. Minimize all windows
    4. Block user input
    5. Run automation with clean screenshot
    6. ALWAYS unblock input when done
    
    Args:
        automation_func: Function that takes screenshot as first argument
        *args, **kwargs: Additional arguments for automation_func
        
    Returns:
        Result of automation_func
    """
    try:
        # Step 1: Import and initialize desktop controller first
        from ..automation.desktop import DesktopController, disable_failsafe
        # This ensures DesktopController is initialized before we disable fail-safe
        _dc = DesktopController()
        
        # Step 2: Disable PyAutoGUI fail-safe (it conflicts with corner movement)
        disable_failsafe()
        
        # Step 3: Minimize everything
        minimize_all_windows()
        time.sleep(1.5)  # Wait for minimize animation to finish

        # Step 4: Block user input
        if not block_input():
            logger.warning("Continuing without input blocking - may be unreliable")

        # Step 5: Park cursor and take clean screenshot
        time.sleep(0.3)
        screenshot = take_clean_screenshot()

        # Step 6: Run the actual automation
        return automation_func(screenshot, *args, **kwargs)

    except Exception as e:
        logger.error(f"[ERROR] Automation failed: {e}")
        raise

    finally:
        # Step 7: Restore fail-safe and ALWAYS unblock — even if crash
        try:
            from ..automation.desktop import enable_failsafe
            enable_failsafe()
        except:
            pass  # If import fails, at least unblock input
        unblock_input()


def check_admin_privileges() -> bool:
    """
    Check if the current process has administrator privileges.
    
    Returns:
        True if running as admin, False otherwise
    """
    try:
        return ctypes.windll.shell32.IsUserAnAdmin() != 0
    except:
        return False


def ensure_admin() -> None:
    """
    Ensure we're running as administrator. Exit if not.
    """
    if not check_admin_privileges():
        logger.error("ERROR: This automation requires administrator privileges!")
        logger.error("Please run this script as Administrator.")
        logger.error("Right-click your terminal/IDE and select 'Run as administrator'")
        raise PermissionError("Administrator privileges required")
