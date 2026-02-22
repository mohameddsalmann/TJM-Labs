"""Notepad-specific automation controller."""

import logging
import os
import subprocess
import time
from pathlib import Path
from typing import Optional

from .desktop import DesktopController, WindowManager

logger = logging.getLogger(__name__)


class NotepadController:
    """
    Controller for Notepad-specific automation tasks.
    Handles typing content, saving files, and closing the application.
    """
    
    NOTEPAD_TITLE = "Notepad"
    UNTITLED_TITLE = "Untitled"
    
    def __init__(self, desktop: Optional[DesktopController] = None):
        """
        Initialize the Notepad controller.
        
        Args:
            desktop: DesktopController instance (creates one if not provided)
        """
        self.desktop = desktop or DesktopController()
        self.window_mgr = WindowManager()
        
        # Default save directory — project-local Desktop/tjm-project
        self.default_save_dir = Path(__file__).resolve().parents[2] / "Desktop" / "tjm-project"
        
        logger.info("NotepadController initialized")
    
    def ensure_save_directory(self) -> Path:
        """
        Ensure the save directory exists.
        
        Returns:
            Path to the save directory
        """
        self.default_save_dir.mkdir(parents=True, exist_ok=True)
        logger.info(f"Save directory: {self.default_save_dir}")
        return self.default_save_dir
    
    def wait_for_notepad(self, timeout: float = 10.0) -> Optional[int]:
        """
        Wait for Notepad window to appear.
        
        Args:
            timeout: Maximum wait time in seconds
        
        Returns:
            Window handle or None if not found
        """
        return self.window_mgr.wait_for_window(self.NOTEPAD_TITLE, timeout=timeout)
    
    def is_notepad_open(self) -> bool:
        """Check if Notepad is currently open."""
        hwnd = self.window_mgr.find_window(self.NOTEPAD_TITLE)
        return hwnd is not None
    
    def focus_notepad(self) -> bool:
        """
        Focus the Notepad window.
        
        Returns:
            True if successful
        """
        hwnd = self.window_mgr.find_window(self.NOTEPAD_TITLE)
        if hwnd:
            return self.window_mgr.set_foreground(hwnd)
        return False
    
    def launch_notepad_direct(self, timeout: float = 10.0) -> bool:
        """
        Launch Notepad directly via subprocess — reliable fallback that does not
        depend on icon detection or double-click accuracy.

        Args:
            timeout: Seconds to wait for the window to appear.

        Returns:
            True if Notepad window is detected within timeout.
        """
        logger.info("Launching Notepad via subprocess...")
        subprocess.Popen(["notepad.exe"], shell=False)
        hwnd = self.window_mgr.wait_for_window(self.NOTEPAD_TITLE, timeout=timeout)
        if hwnd:
            logger.info(f"Notepad launched successfully (hwnd={hwnd})")
            self.window_mgr.set_foreground(hwnd)
            self.desktop.wait(0.3)
            return True
        logger.error("Notepad did not appear after subprocess launch")
        return False

    def type_content(self, title: str, body: str) -> bool:
        """
        Type post content into Notepad.
        
        Args:
            title: Post title
            body: Post body
        
        Returns:
            True if successful
        """
        logger.info(f"Typing content: '{title[:30]}...'")
        
        # Format content
        content = f"Title: {title}\n\n{body}"
        
        # Ensure Notepad is focused
        if not self.focus_notepad():
            logger.error("Failed to focus Notepad")
            return False
        
        self.desktop.wait(0.3)
        
        # Clear any existing content (Ctrl+A, Delete)
        self.desktop.hotkey("ctrl", "a")
        self.desktop.wait(0.1)
        self.desktop.press_key("delete")
        self.desktop.wait(0.1)
        
        # Type the content using clipboard for unicode support
        self.desktop.write_text(content)
        
        logger.info("Content typed successfully")
        return True
    
    def _interact_with_save_dialog(self, full_path: Path) -> bool:
        """
        Interact with an open Save As dialog by typing the full file path
        directly into the filename field and pressing Enter.

        Args:
            full_path: Absolute path including filename to save to.

        Returns:
            True if the dialog was handled.
        """
        logger.info(f"Interacting with Save As dialog -> {full_path}")

        # Step 1: Focus the filename edit field.
        # Alt+N is the standard accelerator for the "File name:" field in
        # Windows Save As dialogs (both classic and modern IFileDialog).
        self.desktop.hotkey("alt", "n")
        self.desktop.wait(0.3)

        # Step 2: Select all existing text in the field and replace with full path.
        self.desktop.hotkey("ctrl", "a")
        self.desktop.wait(0.1)
        self.desktop.write_text(str(full_path))
        self.desktop.wait(0.3)

        # Step 3: Confirm.
        self.desktop.press_key("enter")
        self.desktop.wait(1.0)

        # Step 4: Handle "file already exists" overwrite confirmation.
        confirm_dialog = self.window_mgr.find_window("Confirm Save As")
        if not confirm_dialog:
            confirm_dialog = self.window_mgr.find_window("Confirm")
        if confirm_dialog:
            logger.info("Confirm overwrite dialog detected, confirming...")
            self.desktop.press_key("enter")
            self.desktop.wait(0.5)

        return True

    def save_file(self, filename: str, directory: Optional[Path] = None) -> bool:
        """
        Save the current Notepad content to a file.
        
        Args:
            filename: Name of the file (e.g., "post_1.txt")
            directory: Directory to save in (uses default if not specified)
        
        Returns:
            True if save appears successful
        """
        save_dir = directory or self.default_save_dir
        
        # Ensure the correct directory exists
        save_dir.mkdir(parents=True, exist_ok=True)
        logger.info(f"Save directory: {save_dir}")
        
        full_path = save_dir / filename
        logger.info(f"Saving file: {full_path}")
        
        # Focus Notepad
        if not self.focus_notepad():
            logger.error("Failed to focus Notepad for save")
            return False
        
        self.desktop.wait(0.2)
        
        # Try up to 2 methods to open the Save As dialog.
        opened = False
        for attempt in range(1, 3):
            if not self.focus_notepad():
                logger.error("Cannot focus Notepad to open Save As dialog")
                return False
            self.desktop.wait(0.3)

            if attempt == 1:
                logger.info("Attempt 1: Opening Save As via F12...")
                self.desktop.hotkey("f12")
            else:
                logger.info("Attempt 2: Opening Save As via Ctrl+S...")
                self.desktop.hotkey("ctrl", "s")
            self.desktop.wait(1.5)

            save_dialog = self.window_mgr.find_window("Save As")
            if not save_dialog:
                save_dialog = self.window_mgr.find_window("Save")
            if save_dialog:
                logger.info(f"Save As dialog detected on attempt {attempt}")
                opened = True
                break
            logger.warning(f"Save As dialog not found on attempt {attempt}")

        if not opened:
            logger.warning("Could not open Save As dialog after all attempts")
            return False

        self._interact_with_save_dialog(full_path)

        # Verify save — file should now exist on disk
        self.desktop.wait(0.8)
        if full_path.exists():
            logger.info(f"File verified on disk: {full_path}")
            return True

        # Fallback: title-based check (Notepad shows filename in title bar)
        hwnd = self.window_mgr.find_window(filename.replace(".txt", ""))
        if hwnd:
            logger.info(f"File saved successfully (title check): {filename}")
            return True

        logger.warning("Could not verify file save — assuming success")
        return True
    
    def close_notepad(self, save_changes: bool = False) -> bool:
        """
        Close the Notepad window.
        
        Args:
            save_changes: Whether to save changes if prompted
        
        Returns:
            True if closed successfully
        """
        logger.info("Closing Notepad...")
        
        hwnd = self.window_mgr.find_window(self.NOTEPAD_TITLE)
        if not hwnd:
            logger.info("Notepad not found, already closed")
            return True
        
        # Focus and close
        self.window_mgr.set_foreground(hwnd)
        self.desktop.wait(0.2)
        
        # Alt+F4 to close
        self.desktop.hotkey("alt", "F4")
        self.desktop.wait(0.8)  # Give the dialog time to appear
        
        # Windows Notepad "Do you want to save changes?" dialog:
        # - Windows 10: dialog title is "Notepad", buttons are Save / Don't Save / Cancel
        # - Windows 11: same dialog title "Notepad"
        # The dialog IS a child of the Notepad process, so we look for any
        # visible Notepad-titled window that appeared after Alt+F4.
        # We do NOT use find_window("save") — that never matches.
        unsaved_dialog = self.window_mgr.find_window(self.NOTEPAD_TITLE)
        
        if unsaved_dialog:
            logger.info("Unsaved-changes dialog detected")
            if save_changes:
                # Press Enter to click the focused "Save" button
                self.desktop.press_key("enter")
            else:
                # Tab to "Don't Save" (third button) and press Enter,
                # or use the keyboard shortcut 'n' which maps to "Don't Save"
                self.desktop.press_key("tab")   # Move focus: Save -> Don't Save
                self.desktop.wait(0.1)
                self.desktop.press_key("tab")   # Don't Save -> Cancel (skip Cancel)
                # Reset and use direct key: Alt+N = Don't Save on all Notepad versions
                # Re-focus dialog first
                unsaved_dialog = self.window_mgr.find_window(self.NOTEPAD_TITLE)
                if unsaved_dialog:
                    self.window_mgr.set_foreground(unsaved_dialog)
                    self.desktop.wait(0.1)
                    self.desktop.hotkey("alt", "n")  # Don't Save
        
        self.desktop.wait(0.5)
        
        # Verify closed
        if not self.window_mgr.find_window(self.NOTEPAD_TITLE):
            logger.info("Notepad closed successfully")
            return True
        
        # Force close if still open
        hwnd = self.window_mgr.find_window(self.NOTEPAD_TITLE)
        if hwnd:
            self.window_mgr.close_window(hwnd)
            self.desktop.wait(0.3)
        
        return not self.is_notepad_open()
    
    def close_all_notepads(self) -> int:
        """
        Close all open Notepad windows.
        
        Returns:
            Number of windows closed
        """
        logger.info("Closing all Notepad windows...")
        
        closed = 0
        while True:
            hwnd = self.window_mgr.find_window(self.NOTEPAD_TITLE)
            if not hwnd:
                break
            
            self.window_mgr.set_foreground(hwnd)
            self.desktop.wait(0.1)
            self.desktop.hotkey("alt", "F4")
            self.desktop.wait(0.3)
            
            # Handle save dialog
            self.desktop.hotkey("alt", "n")  # Don't Save
            self.desktop.wait(0.2)
            
            closed += 1
            
            if closed > 10:  # Safety limit
                break
        
        logger.info(f"Closed {closed} Notepad window(s)")
        return closed
    
    def write_and_save_post(self, post_id: int, title: str, body: str) -> bool:
        """
        Complete workflow: type content, save, and close.
        
        Args:
            post_id: Post ID for filename
            title: Post title
            body: Post body
        
        Returns:
            True if successful
        """
        filename = f"post_{post_id}.txt"
        
        logger.info(f"Writing post {post_id}: '{title[:30]}...'")
        
        # Wait for Notepad to be ready
        hwnd = self.wait_for_notepad(timeout=5.0)
        if not hwnd:
            logger.error("Notepad not found")
            return False
        
        # Type content
        if not self.type_content(title, body):
            return False
        
        # Save file
        if not self.save_file(filename):
            return False
        
        # Close Notepad
        if not self.close_notepad(save_changes=False):
            logger.warning("Failed to close Notepad cleanly")
        
        return True
