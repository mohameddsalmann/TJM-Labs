#!/usr/bin/env python
"""
Simple script to download Florence-2 base-ft model locally.
Run this once to download the model for offline use.
"""

from pathlib import Path
from huggingface_hub import snapshot_download

def main():
    """Download Florence-2 base-ft model."""
    print("📥 Downloading Florence-2 base-ft...")
    
    # Local directory in project
    model_dir = Path(__file__).parent / "models" / "Florence-2-base-ft"
    model_dir.parent.mkdir(parents=True, exist_ok=True)
    
    # Remove existing if present
    if model_dir.exists():
        import shutil
        shutil.rmtree(model_dir, ignore_errors=True)
        print("🗑️  Removed existing model directory")
    
    # Download
    print("⬇️  Starting download (this will take several minutes)...")
    try:
        snapshot_download(
            repo_id="microsoft/Florence-2-base-ft",
            local_dir=str(model_dir),
            local_dir_use_symlinks=False,
        )
        print(f"✅ Model downloaded to: {model_dir}")
        print(f"📁 Size: {sum(f.stat().st_size for f in model_dir.rglob('*') if f.is_file()) / 1024**3:.1f} GB")
        
        # Apply patches
        try:
            import patch_florence
            patch_florence.patch_florence_directory(model_dir)
            print("✅ Patches applied")
        except ImportError:
            print("⚠️  Run 'python patch_florence.py' to apply patches")
        
    except Exception as e:
        print(f"❌ Download failed: {e}")

if __name__ == "__main__":
    main()
