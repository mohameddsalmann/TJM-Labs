#!/usr/bin/env python
"""Test if local model detection works."""

from pathlib import Path
import sys

# Add src to path
sys.path.insert(0, str(Path(__file__).parent / "src"))

def test_local_model_detection():
    """Test if the system detects local model correctly."""
    
    # Test paths
    local_model = Path(__file__).parent / "models" / "Florence-2-base-ft"
    remote_model = "microsoft/Florence-2-base-ft"
    
    print("🔍 Testing Model Detection")
    print("=" * 50)
    print(f"Local model path: {local_model}")
    print(f"Local model exists: {local_model.exists()}")
    print()
    
    # Simulate the logic in main.py
    default_model = str(local_model) if local_model.exists() else remote_model
    print(f"Default model would be: {default_model}")
    print()
    
    # Test grounding engine
    try:
        from src.grounding.engine import GroundingEngine
        
        engine = GroundingEngine(model_name=default_model)
        print(f"✅ GroundingEngine created with model: {engine.model_name}")
        
        # Check if it's a local path
        model_path = Path(engine.model_name)
        if model_path.exists() and model_path.is_dir():
            print("✅ Engine correctly detected local path")
        else:
            print("⚠️  Engine will download from remote")
            
    except Exception as e:
        print(f"❌ Error creating engine: {e}")

if __name__ == "__main__":
    test_local_model_detection()
