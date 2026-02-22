"""Desktop control module for screenshots, mouse, and keyboard operations."""

import logging
import time
from typing import Optional, Tuple, List
from PIL import Image
import mss
import pyautogui

logger = logging.getLogger(__name__)

# Configure pyautogui safety
pyautogui.FAILSAFE = True
pyautogui.PAUSE = 0.1


def disable_failsafe():
    """Disable PyAutoGUI fail-safe for safety features."""
    global FAILSAFE_ENABLED
    pyautogui.FAILSAFE = False
    FAILSAFE_ENABLED = False
    logger.info(f"PyAutoGUI fail-safe disabled (was: {pyautogui.FAILSAFE})")


def enable_failsafe():
    """Re-enable PyAutoGUI fail-safe."""
    global FAILSAFE_ENABLED
    pyautogui.FAILSAFE = True
    FAILSAFE_ENABLED = True
    logger.info(f"PyAutoGUI fail-safe re-enabled (now: {pyautogui.FAILSAFE})")


FAILSAFE_ENABLED = True


class DesktopController:
    """
    Controller for desktop interactions including screenshots,
    mouse movements, clicks, and keyboard input.
    """
    
    def __init__(self):
        """Initialize the desktop controller."""
        self.sct = mss.mss()
        self._screen_size = pyautogui.size()
        logger.info(f"DesktopController initialized (screen: {self._screen_size})")
    
    @property
    def screen_width(self) -> int:
        """Get screen width."""
        return self._screen_size[0]
    
    @property
    def screen_height(self) -> int:
        """Get screen height."""
        return self._screen_size[1]
    
    def capture_screenshot(self, monitor: int = 1) -> Image.Image:
        """
        Capture a screenshot of the specified monitor.
        
        Args:
            monitor: Monitor number (1 = primary, 0 = all monitors combined)
        
        Returns:
            PIL Image of the screenshot
        """
        logger.debug(f"Capturing screenshot (monitor={monitor})")
        
        sct_img = self.sct.grab(self.sct.monitors[monitor])
        
        # Convert to PIL Image (mss returns BGRA)
        img = Image.frombytes("RGB", sct_img.size, sct_img.bgra, "raw", "BGRX")
        
        logger.debug(f"Screenshot captured: {img.size}")
        return img
    
    def capture_region(self, x1: int, y1: int, x2: int, y2: int) -> Image.Image:
        """
        Capture a specific region of the screen.
        
        Args:
            x1, y1: Top-left corner
            x2, y2: Bottom-right corner
        
        Returns:
            PIL Image of the region
        """
        region = {"left": x1, "top": y1, "width": x2 - x1, "height": y2 - y1}
        sct_img = self.sct.grab(region)
        img = Image.frombytes("RGB", sct_img.size, sct_img.bgra, "raw", "BGRX")
        return img
    
    def show_desktop(self) -> None:
        """
        Show the desktop by minimizing all windows (Win+D).
        Useful before icon detection to ensure icons are visible.
        """
        logger.info("Showing desktop (Win+D)")
        pyautogui.hotkey("win", "d")
        time.sleep(0.5)  # Wait for animation
    
    def move_to(self, x: int, y: int, duration: float = 0.2) -> None:
        """
        Move mouse cursor to specified position.
        
        Args:
            x, y: Target coordinates
            duration: Movement duration in seconds
        """
        logger.debug(f"Moving mouse to ({x}, {y})")
        pyautogui.moveTo(x, y, duration=duration)
    
    def click(self, x: int, y: int, clicks: int = 1, button: str = "left") -> None:
        """
        Click at specified position.
        
        Args:
            x, y: Click coordinates
            clicks: Number of clicks
            button: Mouse button ('left', 'right', 'middle')
        """
        logger.info(f"Clicking at ({x}, {y}) - {clicks}x {button}")
        pyautogui.click(x, y, clicks=clicks, button=button)
    
    def double_click(self, x: int, y: int) -> None:
        """
        Double-click at specified position.
        
        Args:
            x, y: Click coordinates
        """
        logger.info(f"Double-clicking at ({x}, {y}) - fail-safe: {pyautogui.FAILSAFE}")
        # Move to position first to ensure focus
        pyautogui.moveTo(x, y, duration=0.1)
        time.sleep(0.1)
        # Single click to focus, then double-click
        pyautogui.click(x, y)
        time.sleep(0.2)
        pyautogui.doubleClick(x, y, interval=0.1)
        time.sleep(0.3)
    
    def right_click(self, x: int, y: int) -> None:
        """
        Right-click at specified position.
        
        Args:
            x, y: Click coordinates
        """
        logger.info(f"Right-clicking at ({x}, {y})")
        pyautogui.rightClick(x, y)
    
    def type_text(self, text: str, interval: float = 0.02) -> None:
        """
        Type text using the keyboard.
        
        Args:
            text: Text to type
            interval: Delay between keystrokes
        """
        logger.info(f"Typing text ({len(text)} chars)")
        pyautogui.typewrite(text, interval=interval) if text.isascii() else self._type_unicode(text)
    
    def _type_unicode(self, text: str) -> None:
        """
        Type unicode text character by character.
        Uses clipboard for non-ASCII characters.
        """
        import pyperclip
        
        for char in text:
            if char.isascii():
                pyautogui.typewrite(char)
            else:
                # Use clipboard for unicode
                pyperclip.copy(char)
                pyautogui.hotkey("ctrl", "v")
                time.sleep(0.01)
    
    def write_text(self, text: str) -> None:
        """
        Write text using clipboard (handles unicode properly).
        
        Args:
            text: Text to write
        """
        import pyperclip
        
        logger.info(f"Writing text via clipboard ({len(text)} chars)")
        pyperclip.copy(text)
        pyautogui.hotkey("ctrl", "v")
        time.sleep(0.1)
    
    def press_key(self, key: str) -> None:
        """
        Press a single key.
        
        Args:
            key: Key name (e.g., 'enter', 'tab', 'escape')
        """
        logger.debug(f"Pressing key: {key}")
        pyautogui.press(key)
    
    def hotkey(self, *keys: str) -> None:
        """
        Press a keyboard shortcut.
        
        Args:
            *keys: Keys to press together (e.g., 'ctrl', 's')
        """
        logger.info(f"Hotkey: {'+'.join(keys)}")
        pyautogui.hotkey(*keys)
    
    def wait(self, seconds: float) -> None:
        """
        Wait for specified duration.
        
        Args:
            seconds: Duration to wait
        """
        time.sleep(seconds)
    
    def get_mouse_position(self) -> Tuple[int, int]:
        """Get current mouse position."""
        return pyautogui.position()
    
    def scroll(self, clicks: int, x: Optional[int] = None, y: Optional[int] = None) -> None:
        """
        Scroll the mouse wheel.
        
        Args:
            clicks: Number of scroll clicks (positive = up, negative = down)
            x, y: Position to scroll at (optional)
        """
        pyautogui.scroll(clicks, x, y)


class WindowManager:
    """Manager for Windows window operations using win32 API."""
    
    def __init__(self):
        """Initialize the window manager."""
        try:
            import win32gui
            import win32con
            self.win32gui = win32gui
            self.win32con = win32con
            self._available = True
        except ImportError:
            logger.warning("pywin32 not available, window management limited")
            self._available = False
    
    def find_window(self, title_contains: str) -> Optional[int]:
        """
        Find a window by partial title match.
        
        Args:
            title_contains: Substring to search for in window title
        
        Returns:
            Window handle (hwnd) or None if not found
        """
        if not self._available:
            return None
        
        result = []
        
        def callback(hwnd, _):
            if self.win32gui.IsWindowVisible(hwnd):
                title = self.win32gui.GetWindowText(hwnd)
                if title_contains.lower() in title.lower():
                    result.append(hwnd)
            return True
        
        self.win32gui.EnumWindows(callback, None)
        
        return result[0] if result else None
    
    def find_windows(self, title_contains: str) -> List[Tuple[int, str]]:
        """
        Find all windows matching partial title.
        
        Args:
            title_contains: Substring to search for in window title
        
        Returns:
            List of (hwnd, title) tuples
        """
        if not self._available:
            return []
        
        results = []
        
        def callback(hwnd, _):
            if self.win32gui.IsWindowVisible(hwnd):
                title = self.win32gui.GetWindowText(hwnd)
                if title_contains.lower() in title.lower():
                    results.append((hwnd, title))
            return True
        
        self.win32gui.EnumWindows(callback, None)
        return results
    
    def get_window_title(self, hwnd: int) -> str:
        """Get the title of a window."""
        if not self._available:
            return ""
        return self.win32gui.GetWindowText(hwnd)
    
    def get_foreground_window(self) -> Optional[int]:
        """Get the handle of the foreground (active) window."""
        if not self._available:
            return None
        return self.win32gui.GetForegroundWindow()
    
    def get_foreground_title(self) -> str:
        """Get the title of the foreground window."""
        hwnd = self.get_foreground_window()
        if hwnd:
            return self.get_window_title(hwnd)
        return ""
    
    def set_foreground(self, hwnd: int) -> bool:
        """
        Bring a window to the foreground.
        
        Args:
            hwnd: Window handle
        
        Returns:
            True if successful
        """
        if not self._available:
            return False
        
        try:
            self.win32gui.SetForegroundWindow(hwnd)
            return True
        except Exception as e:
            logger.error(f"Failed to set foreground window: {e}")
            return False
    
    def close_window(self, hwnd: int) -> bool:
        """
        Close a window.
        
        Args:
            hwnd: Window handle
        
        Returns:
            True if successful
        """
        if not self._available:
            return False
        
        try:
            self.win32gui.PostMessage(hwnd, self.win32con.WM_CLOSE, 0, 0)
            return True
        except Exception as e:
            logger.error(f"Failed to close window: {e}")
            return False
    
    def wait_for_window(self, title_contains: str, timeout: float = 10.0, interval: float = 0.5) -> Optional[int]:
        """
        Wait for a window with matching title to appear.
        
        Args:
            title_contains: Substring to search for
            timeout: Maximum wait time in seconds
            interval: Check interval in seconds
        
        Returns:
            Window handle or None if timeout
        """
        logger.info(f"Waiting for window: '{title_contains}' (timeout={timeout}s)")
        
        start = time.time()
        while time.time() - start < timeout:
            hwnd = self.find_window(title_contains)
            if hwnd:
                logger.info(f"Window found: {self.get_window_title(hwnd)}")
                return hwnd
            time.sleep(interval)
        
        logger.warning(f"Window not found after {timeout}s: '{title_contains}'")
        return None
