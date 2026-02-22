#!/usr/bin/env python
"""Test script to verify save directory and file creation."""

import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent / "src"))

from automation.notepad import NotepadController

def test_save_directory():
    """Test if the save directory can be created and accessed."""
    print("Testing save directory...")
    
    # Create NotepadController
    notepad = NotepadController()
    
    # Check default save directory
    print(f"Default save directory: {notepad.default_save_dir}")
    
    # Ensure directory exists
    created_dir = notepad.ensure_save_directory()
    print(f"Directory created/verified: {created_dir}")
    
    # Check if directory actually exists
    if created_dir.exists():
        print("✅ Directory exists!")
        print(f"Contents: {list(created_dir.iterdir())}")
    else:
        print("❌ Directory does not exist!")
    
    # Test creating a simple file
    test_file = created_dir / "test_save.txt"
    try:
        test_file.write_text("Test content", encoding="utf-8")
        print(f"✅ Test file created: {test_file}")
        
        # Verify file content
        content = test_file.read_text(encoding="utf-8")
        print(f"File content: {content}")
        
        # Clean up
        test_file.unlink()
        print("✅ Test file cleaned up")
        
    except Exception as e:
        print(f"❌ Failed to create test file: {e}")

if __name__ == "__main__":
    test_save_directory()
