#!/usr/bin/env python
"""Debug script to check window detection and save dialog."""

import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent / "src"))

def debug_window_detection():
    """Debug window detection for save dialogs."""
    print("=== Window Detection Debug ===")
    
    try:
        # Import directly to avoid __init__.py issues
        import sys
        import os
        sys.path.append(os.path.join(os.path.dirname(__file__), 'src', 'automation'))
        from desktop import WindowManager
        
        window_mgr = WindowManager()
        
        # Check if pywin32 is available
        if not window_mgr._available:
            print("❌ pywin32 not available - window detection won't work")
            return
        
        # List all visible windows
        print("\n--- All Visible Windows ---")
        windows = window_mgr.find_windows("")
        for hwnd, title in windows[:20]:  # Show first 20
            print(f"  [{hwnd}] {title}")
        
        # Look for Notepad
        print("\n--- Looking for Notepad ---")
        notepad_hwnd = window_mgr.find_window("Notepad")
        if notepad_hwnd:
            title = window_mgr.get_window_title(notepad_hwnd)
            print(f"✅ Found Notepad: [{notepad_hwnd}] {title}")
        else:
            print("❌ Notepad not found")
        
        # Look for Save dialogs
        print("\n--- Looking for Save Dialogs ---")
        save_as_hwnd = window_mgr.find_window("Save As")
        if save_as_hwnd:
            title = window_mgr.get_window_title(save_as_hwnd)
            print(f"✅ Found Save As: [{save_as_hwnd}] {title}")
        else:
            print("❌ Save As dialog not found")
        
        save_hwnd = window_mgr.find_window("Save")
        if save_hwnd:
            title = window_mgr.get_window_title(save_hwnd)
            print(f"✅ Found Save: [{save_hwnd}] {title}")
        else:
            print("❌ Save dialog not found")
            
        # Check for any window with "save" in title
        print("\n--- Windows with 'save' in title ---")
        save_windows = window_mgr.find_windows("save")
        for hwnd, title in save_windows:
            print(f"  [{hwnd}] {title}")
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    debug_window_detection()
