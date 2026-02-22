#!/usr/bin/env python
"""Test the safety wrapper functionality."""

import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent / "src"))

from utils.safety import (
    check_admin_privileges,
    minimize_all_windows,
    block_input,
    unblock_input,
    take_clean_screenshot,
    run_automation_safely
)

def test_admin_check():
    """Test admin privileges check."""
    print("=== Testing Admin Privileges ===")
    is_admin = check_admin_privileges()
    print(f"Running as Administrator: {is_admin}")
    if not is_admin:
        print("⚠️  For full safety features, run as Administrator")
    return is_admin

def test_minimize():
    """Test window minimization."""
    print("\n=== Testing Window Minimization ===")
    try:
        minimize_all_windows()
        print("✅ Windows minimized successfully")
        return True
    except Exception as e:
        print(f"❌ Failed to minimize windows: {e}")
        return False

def test_input_block():
    """Test input blocking (requires admin)."""
    print("\n=== Testing Input Blocking ===")
    if not check_admin_privileges():
        print("⚠️  Skipping input blocking test (requires admin)")
        return False
    
    try:
        blocked = block_input()
        if blocked:
            print("✅ Input blocked - try moving mouse or typing (5 seconds)")
            import time
            time.sleep(5)
            unblock_input()
            print("✅ Input unblocked")
            return True
        else:
            print("❌ Failed to block input")
            return False
    except Exception as e:
        print(f"❌ Input blocking failed: {e}")
        unblock_input()  # Ensure we unblock
        return False

def test_clean_screenshot():
    """Test clean screenshot capture."""
    print("\n=== Testing Clean Screenshot ===")
    try:
        screenshot = take_clean_screenshot("test_clean_screenshot.png")
        print(f"✅ Clean screenshot captured: {screenshot.size}")
        return True
    except Exception as e:
        print(f"❌ Failed to capture clean screenshot: {e}")
        return False

def test_safety_wrapper():
    """Test the complete safety wrapper."""
    print("\n=== Testing Safety Wrapper ===")
    
    def dummy_automation(screenshot):
        """Dummy automation function."""
        print(f"✅ Automation running with clean screenshot: {screenshot.size}")
        import time
        time.sleep(1)
        return "success"
    
    try:
        result = run_automation_safely(dummy_automation)
        print(f"✅ Safety wrapper completed: {result}")
        return True
    except Exception as e:
        print(f"❌ Safety wrapper failed: {e}")
        return False

def main():
    """Run all safety tests."""
    print("🔒 Testing Safety Features\n")
    
    results = []
    
    # Test 1: Admin check
    results.append(("Admin Check", test_admin_check()))
    
    # Test 2: Minimize windows
    results.append(("Minimize Windows", test_minimize()))
    
    # Test 3: Input blocking (if admin)
    if results[0][1]:  # If admin
        results.append(("Input Blocking", test_input_block()))
    else:
        results.append(("Input Blocking", None))
    
    # Test 4: Clean screenshot
    results.append(("Clean Screenshot", test_clean_screenshot()))
    
    # Test 5: Full safety wrapper
    results.append(("Safety Wrapper", test_safety_wrapper()))
    
    # Summary
    print("\n" + "="*50)
    print("📊 TEST RESULTS")
    print("="*50)
    
    for test_name, result in results:
        if result is True:
            status = "✅ PASS"
        elif result is False:
            status = "❌ FAIL"
        else:
            status = "⚠️  SKIP"
        print(f"{test_name:20} {status}")
    
    print("\n💡 Tips:")
    print("- Run as Administrator for full safety features")
    print("- Safety wrapper ensures clean screenshots every time")
    print("- Input blocking prevents user interference during automation")

if __name__ == "__main__":
    main()
