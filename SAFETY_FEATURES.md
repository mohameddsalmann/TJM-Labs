# Safety Features for Reliable Automation

This automation system includes advanced safety features to ensure clean screenshots and prevent user interference during critical operations.

## Features

### 🔒 Input Blocking
- Blocks all mouse and keyboard input during automation
- Prevents accidental user interference
- Requires Administrator privileges
- Automatically unblocks on completion (even if crashes)

### 📱 Window Minimization
- Minimizes all windows to show clean desktop
- Uses PowerShell Shell.Application COM object
- Waits for minimize animation to complete
- Ensures icons are fully visible

### 📸 Clean Screenshots
- Moves cursor to corner before capture
- No accidental hover states or selections
- Perfect for visual grounding
- Saves with timestamp for debugging

## Usage

### Command Line
```bash
# Run with safety features
python src/main.py --safe --posts 5

# Run without safety features (default)
python src/main.py --posts 5

# Test safety features only
python test_safety.py
```

### GUI Application
The GUI automatically uses safety features when available.

## Requirements

### Administrator Privileges (Recommended)
For full safety features:
1. Right-click Command Prompt/PowerShell
2. Select "Run as administrator"
3. Navigate to project directory
4. Run the automation

### Limited Mode (Without Admin)
If not running as administrator:
- Window minimization still works
- Input blocking is disabled
- Screenshots are still clean (cursor moved to corner)

## How It Works

### Safety Wrapper
```python
from utils.safety import run_automation_safely

def my_automation(screenshot):
    # Your automation logic here
    # Screenshot is guaranteed to be clean
    pass

# Wrapper handles:
# 1. Minimize all windows
# 2. Block user input (if admin)
# 3. Move cursor to corner
# 4. Take clean screenshot
# 5. Run your automation
# 6. ALWAYS unblock input
run_automation_safely(my_automation)
```

### Integration Points

1. **Icon Grounding**: Uses clean screenshots for reliable detection
2. **Pre-launch Screenshots**: Captures clean desktop before Notepad launch
3. **Retry Logic**: Each retry gets a fresh clean screenshot

## Safety Guarantees

### ✅ Always Unblocks
The `finally` block ensures input is always unblocked, even if:
- Automation crashes
- Power loss occurs
- Exception is thrown
- Process is killed

### ⚡ Fast Recovery
If input gets stuck (very rare):
- Press `Ctrl + Alt + Del` (never blocked by Windows)
- Use Task Manager to kill the process
- Input will be restored automatically

### 🔄 Retry with Clean State
Each automation retry:
- Gets a fresh clean screenshot
- Re-blocks input
- Ensures consistent state

## Testing

Run the safety test suite:
```bash
python test_safety.py
```

Tests include:
- Admin privilege check
- Window minimization
- Input blocking (if admin)
- Clean screenshot capture
- Full safety wrapper

## Troubleshooting

### "BlockInput failed"
- Run as Administrator
- Right-click terminal → "Run as administrator"

### "Windows not minimized"
- PowerShell may be disabled
- Check execution policy: `Get-ExecutionPolicy`
- Enable if needed: `Set-ExecutionPolicy RemoteSigned`

### Input Stuck After Crash
- Press `Ctrl + Alt + Del`
- Use Task Manager to end process
- Input automatically restored

## Best Practices

1. **Always use safety mode for production**
2. **Test without safety first for development**
3. **Run as Administrator for full protection**
4. **Keep mouse/keyboard away during automation**
5. **Monitor logs for safety feature status**

## Technical Details

### Windows API Used
- `user32.BlockInput()` - Input blocking
- `Shell.Application.MinimizeAll()` - Window minimization
- `ImageGrab.grab()` - Screenshot capture

### Safety Timings
- 1.5s wait after minimize (animation)
- 0.3s wait for cursor movement
- Input blocking before any clicks

### Error Handling
- All safety operations wrapped in try/except
- Graceful degradation without admin
- Always-unblock guarantee via `finally`
