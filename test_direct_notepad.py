#!/usr/bin/env python
"""Test direct Notepad launch and file saving."""

import sys
import time
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent / "src"))

from automation.desktop import DesktopController
from automation.notepad import NotepadController

def test_direct_notepad():
    """Test launching Notepad directly and saving a file."""
    print("Testing direct Notepad launch...")
    
    desktop = DesktopController()
    notepad = NotepadController(desktop)
    
    try:
        # Launch Notepad directly using Windows run command
        print("Launching Notepad...")
        desktop.hotkey("win", "r")  # Open Run dialog
        time.sleep(0.5)
        desktop.write_text("notepad")
        desktop.press_key("enter")
        time.sleep(2.0)
        
        # Check if Notepad opened
        if not notepad.is_notepad_open():
            print("❌ Notepad failed to open")
            return False
        
        print("✅ Notepad opened successfully")
        
        # Type some test content
        title = "Test Post"
        body = "This is a test post created by the automation system."
        
        if notepad.type_content(title, body):
            print("✅ Content typed successfully")
        else:
            print("❌ Failed to type content")
            return False
        
        # Save the file
        filename = "post_test.txt"
        if notepad.save_file(filename):
            print(f"✅ File saved: {filename}")
        else:
            print("❌ Failed to save file")
            return False
        
        # Close Notepad
        if notepad.close_notepad():
            print("✅ Notepad closed")
        else:
            print("⚠️ Notepad may not have closed cleanly")
        
        # Check if file was created
        save_path = notepad.default_save_dir / filename
        if save_path.exists():
            print(f"✅ File verified at: {save_path}")
            print(f"Content: {save_path.read_text(encoding='utf-8')[:100]}...")
            return True
        else:
            print("❌ File not found after save")
            return False
            
    except Exception as e:
        print(f"❌ Error: {e}")
        return False

if __name__ == "__main__":
    success = test_direct_notepad()
    if success:
        print("\n🎉 Direct Notepad launch test PASSED!")
        print("The save system works - the issue is the missing desktop shortcut.")
    else:
        print("\n❌ Direct Notepad launch test FAILED!")
