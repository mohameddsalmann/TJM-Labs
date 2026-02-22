"""Test Florence-2 model loading with patching."""

import sys
from pathlib import Path
import shutil

# Add src to path
sys.path.insert(0, str(Path(__file__).parent))

# Clear all caches
print("Clearing all Florence-2 caches...")
caches_to_clear = [
    Path.home() / ".cache" / "florence2_models" / "microsoft_Florence-2-base-ft",
    Path.home() / ".cache" / "huggingface" / "hub" / "models--microsoft--Florence-2-base-ft",
    Path.home() / ".cache" / "huggingface" / "modules" / "transformers_modules" / "microsoft_Florence_hyphen_2_hyphen_base_hyphen_ft",
]

for cache_dir in caches_to_clear:
    if cache_dir.exists():
        print(f"  Removing: {cache_dir}")
        shutil.rmtree(cache_dir, ignore_errors=True)

print("\nLoading Florence-2 model...")
from src.grounding.engine import GroundingEngine

engine = GroundingEngine()
try:
    engine.load_model(callback=print)
    print("\n✅ SUCCESS! Model loaded successfully!")
except Exception as e:
    print(f"\n❌ FAILED: {e}")
    import traceback
    traceback.print_exc()
