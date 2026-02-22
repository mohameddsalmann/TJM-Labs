#!/usr/bin/env python
"""
Download and setup Florence-2 base-ft model locally for offline use.

This script:
1. Downloads the model once to a local directory
2. Applies necessary patches
3. Updates the workflow to use the local model
"""

import os
import shutil
from pathlib import Path
from huggingface_hub import snapshot_download

# Local model directory
LOCAL_MODEL_DIR = Path(__file__).parent / "models" / "Florence-2-base-ft"

def download_model():
    """Download Florence-2 base-ft model locally."""
    print("📥 Downloading Florence-2 base-ft model...")
    print(f"   Target directory: {LOCAL_MODEL_DIR}")
    
    # Remove existing directory if it exists
    if LOCAL_MODEL_DIR.exists():
        print("🗑️  Removing existing model directory...")
        shutil.rmtree(LOCAL_MODEL_DIR, ignore_errors=True)
    
    # Create parent directory
    LOCAL_MODEL_DIR.parent.mkdir(parents=True, exist_ok=True)
    
    # Download model (without symlinks for Windows compatibility)
    print("⬇️  Downloading files (this may take a few minutes)...")
    try:
        local_path = snapshot_download(
            repo_id="microsoft/Florence-2-base-ft",
            local_dir=str(LOCAL_MODEL_DIR),
            local_dir_use_symlinks=False,  # Avoid WinError 1314
        )
        print(f"✅ Model downloaded to: {local_path}")
        return local_path
    except Exception as e:
        print(f"❌ Download failed: {e}")
        return None

def apply_patches():
    """Apply Florence-2 patches to the local model."""
    print("\n🔧 Applying patches...")
    
    try:
        # Import and run patch module
        import patch_florence
        
        # Patch the local model directory
        patch_florence.patch_florence_directory(LOCAL_MODEL_DIR)
        print("✅ Local model patched")
        
        # Also patch the cache for safety
        patch_florence.patch_florence_cache()
        print("✅ Cache patched")
        
    except ImportError:
        print("⚠️  patch_florence module not found - skipping patches")
    except Exception as e:
        print(f"⚠️  Patching failed: {e}")

def update_workflow_config():
    """Update workflow to use local model by default."""
    print("\n📝 Updating workflow configuration...")
    
    # Update main.py default model
    main_file = Path(__file__).parent / "src" / "main.py"
    if main_file.exists():
        content = main_file.read_text(encoding="utf-8")
        
        # Replace default model path
        old_default = 'default="microsoft/Florence-2-base-ft"'
        new_default = f'default="{str(LOCAL_MODEL_DIR)}"'
        
        if old_default in content:
            content = content.replace(old_default, new_default)
            main_file.write_text(content, encoding="utf-8")
            print("✅ Updated main.py default model path")
        else:
            print("⚠️  Could not find default model in main.py")
    
    # Update GUI app.py default model
    gui_file = Path(__file__).parent / "src" / "gui" / "app.py"
    if gui_file.exists():
        content = gui_file.read_text(encoding="utf-8")
        
        # Replace GUI default
        old_gui_default = 'value="microsoft/Florence-2-base-ft"'
        new_gui_default = f'value="{str(LOCAL_MODEL_DIR)}"'
        
        if old_gui_default in content:
            content = content.replace(old_gui_default, new_gui_default)
            gui_file.write_text(content, encoding="utf-8")
            print("✅ Updated GUI default model path")
        else:
            print("⚠️  Could not find default model in GUI")
    
    # Update GUI dropdown values
    if gui_file.exists():
        content = gui_file.read_text(encoding="utf-8")
        
        # Replace dropdown values
        old_values = '''values=[
                "microsoft/Florence-2-base-ft"
            ]'''
        new_values = f'''values=[
                "{str(LOCAL_MODEL_DIR)}"
            ]'''
        
        if old_values in content:
            content = content.replace(old_values, new_values)
            gui_file.write_text(content, encoding="utf-8")
            print("✅ Updated GUI dropdown values")
        else:
            print("⚠️  Could not find GUI dropdown values")

def verify_setup():
    """Verify the local model setup."""
    print("\n🔍 Verifying setup...")
    
    # Check if model directory exists
    if not LOCAL_MODEL_DIR.exists():
        print("❌ Model directory not found")
        return False
    
    # Check for essential files
    essential_files = [
        "config.json",
        "modeling_florence2.py",
        "processing_florence2.py",
        "configuration_florence2.py"
    ]
    
    missing_files = []
    for file in essential_files:
        if not (LOCAL_MODEL_DIR / file).exists():
            missing_files.append(file)
    
    if missing_files:
        print(f"❌ Missing essential files: {missing_files}")
        return False
    
    # Check if patches were applied
    config_file = LOCAL_MODEL_DIR / "configuration_florence2.py"
    if config_file.exists():
        content = config_file.read_text(encoding="utf-8")
        if "_PATCHED_FORCED_BOS" in content:
            print("✅ Patches verified")
        else:
            print("⚠️  Patches may not be applied correctly")
    
    print("✅ Setup verification complete")
    return True

def main():
    """Main setup function."""
    print("=" * 60)
    print("🚀 Florence-2 Local Setup")
    print("=" * 60)
    
    # Step 1: Download model
    model_path = download_model()
    if not model_path:
        print("\n❌ Setup failed: Could not download model")
        return
    
    # Step 2: Apply patches
    apply_patches()
    
    # Step 3: Update configuration
    update_workflow_config()
    
    # Step 4: Verify setup
    if verify_setup():
        print("\n" + "=" * 60)
        print("✅ Florence-2 local setup complete!")
        print("=" * 60)
        print(f"📁 Model location: {LOCAL_MODEL_DIR}")
        print("🎯 The workflow will now use the local model")
        print("⚡ Faster startup and no network required!")
        print("=" * 60)
    else:
        print("\n❌ Setup verification failed")

if __name__ == "__main__":
    main()
