#!/usr/bin/env python
"""Test the fixed save functionality."""

import sys
from pathlib import Path

# Add src to path  
sys.path.insert(0, str(Path(__file__).parent / "src"))

def test_save_fix():
    """Test that the save directory fix works."""
    print("Testing save directory fix...")
    
    # Import the fixed NotepadController
    from automation.notepad import NotepadController
    
    # Create controller
    notepad = NotepadController()
    
    # Check default directory
    print(f"Default save directory: {notepad.default_save_dir}")
    print(f"Directory exists: {notepad.default_save_dir.exists()}")
    
    # Test save_file method with default directory
    print("\nTesting save_file with default directory...")
    result1 = notepad.save_file("test_default.txt")
    print(f"Save result (default): {result1}")
    
    # Test save_file method with custom directory
    custom_dir = Path.home() / "Desktop" / "tjm-project"
    print(f"\nTesting save_file with custom directory: {custom_dir}")
    result2 = notepad.save_file("test_custom.txt", directory=custom_dir)
    print(f"Save result (custom): {result2}")
    
    # Check what files were created
    if notepad.default_save_dir.exists():
        files = list(notepad.default_save_dir.iterdir())
        print(f"\nFiles in save directory: {files}")
    
    return result1 and result2

if __name__ == "__main__":
    try:
        success = test_save_fix()
        print(f"\n{'✅' if success else '❌'} Save fix test {'PASSED' if success else 'FAILED'}")
    except Exception as e:
        print(f"❌ Error during test: {e}")
