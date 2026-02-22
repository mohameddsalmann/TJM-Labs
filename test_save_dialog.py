#!/usr/bin/env python
"""Test save dialog with actual Notepad interaction."""

import sys
import os
import time
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent / "src"))

def test_save_with_notepad():
    """Test saving with actual Notepad interaction."""
    print("=== Testing Save Dialog with Notepad ===")
    
    try:
        # Import directly
        sys.path.append(os.path.join(os.path.dirname(__file__), 'src', 'automation'))
        from desktop import DesktopController, WindowManager
        
        desktop = DesktopController()
        window_mgr = WindowManager()
        
        # Check if pywin32 is available
        if not window_mgr._available:
            print("❌ pywin32 not available")
            return False
        
        # Launch Notepad
        print("\n1. Launching Notepad...")
        desktop.hotkey("win", "r")
        time.sleep(0.5)
        desktop.write_text("notepad")
        desktop.press_key("enter")
        time.sleep(2.0)
        
        # Check if Notepad opened
        notepad_hwnd = window_mgr.find_window("Notepad")
        if not notepad_hwnd:
            print("❌ Failed to open Notepad")
            return False
        
        print("✅ Notepad opened")
        
        # Type some content
        print("\n2. Typing test content...")
        window_mgr.set_foreground(notepad_hwnd)
        time.sleep(0.3)
        
        content = "Test save content\nThis is a test file."
        desktop.write_text(content)
        time.sleep(0.5)
        
        # Try to save
        print("\n3. Opening Save dialog...")
        desktop.hotkey("ctrl", "s")
        time.sleep(1.0)
        
        # Check for Save As dialog
        print("\n4. Checking for Save dialog...")
        save_hwnd = window_mgr.find_window("Save As")
        if not save_hwnd:
            save_hwnd = window_mgr.find_window("Save")
        
        if save_hwnd:
            title = window_mgr.get_window_title(save_hwnd)
            print(f"✅ Found dialog: [{save_hwnd}] {title}")
            
            # Try to navigate to target directory
            target_dir = Path.home() / "Desktop" / "tjm-project"
            print(f"\n5. Navigating to: {target_dir}")
            
            # Focus address bar
            desktop.hotkey("alt", "d")
            time.sleep(0.3)
            desktop.write_text(str(target_dir))
            desktop.press_key("enter")
            time.sleep(0.5)
            
            # Type filename
            desktop.hotkey("alt", "n")  # Focus filename field
            time.sleep(0.2)
            desktop.write_text("test_save.txt")
            time.sleep(0.2)
            
            # Save
            desktop.press_key("enter")
            time.sleep(1.0)
            
            # Check if file was created
            target_file = target_dir / "test_save.txt"
            if target_file.exists():
                print(f"✅ File saved: {target_file}")
                print(f"Content: {target_file.read_text()}")
                return True
            else:
                print("❌ File not found after save")
                return False
        else:
            print("❌ No Save dialog found")
            
            # List all windows to debug
            print("\n--- All Windows After Ctrl+S ---")
            windows = window_mgr.find_windows("")
            for hwnd, title in windows[:15]:
                print(f"  [{hwnd}] {title}")
            
            return False
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()
        return False
    finally:
        # Clean up - close Notepad
        try:
            notepad_hwnd = window_mgr.find_window("Notepad")
            if notepad_hwnd:
                window_mgr.close_window(notepad_hwnd)
        except:
            pass

if __name__ == "__main__":
    success = test_save_with_notepad()
    print(f"\n{'✅' if success else '❌'} Test {'PASSED' if success else 'FAILED'}")
