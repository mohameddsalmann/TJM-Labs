#!/usr/bin/env python
"""
Patch Florence-2 cached files BEFORE transformers imports them.

This script patches the cached Florence-2 Python files in the Hugging Face cache
to fix compatibility issues with newer transformers and tokenizers versions.

CRITICAL: Must be imported and run BEFORE any transformers imports.
"""

import os
from pathlib import Path
from typing import Union


def _hf_home() -> Path:
    """Resolve Hugging Face home directory, honoring HF_HOME if set."""
    return Path(os.environ.get("HF_HOME", str(Path.home() / ".cache" / "huggingface")))


def patch_florence_cache():
    """
    Patch all Florence-2 cached files in the HuggingFace cache.
    
    This patches both:
    1. transformers_modules cache (custom code loaded with trust_remote_code=True)
    2. hub cache snapshots (model files)
    
    Safe to run multiple times - will skip already-patched files.
    """
    # Patch both cache locations
    _patch_transformers_modules()
    _patch_hub_snapshots()


def patch_florence_directory(directory: Union[Path, str]) -> None:
    """Patch Florence-2 files inside a specific local directory."""
    root = Path(directory)
    if not root.exists():
        return

    for py_file in root.rglob("*.py"):
        name = py_file.name
        if "modeling_florence2" in name:
            _patch_modeling_file(py_file)
        elif "processing_florence2" in name:
            _patch_processing_file(py_file)
        elif "configuration_florence2" in name:
            _patch_configuration_file(py_file)


def _patch_transformers_modules():
    """Patch transformers_modules cache (where trust_remote_code files go)."""
    cache_base = _hf_home() / "modules" / "transformers_modules"
    
    if not cache_base.exists():
        return
    
    # Find all Florence-2 model directories (all variants: base, base-ft, large, large-ft)
    florence_dirs = list(cache_base.glob("microsoft/Florence*"))
    
    for model_dir in florence_dirs:
        for py_file in model_dir.rglob("*.py"):
            if "modeling_florence2" in py_file.name:
                _patch_modeling_file(py_file)
            elif "processing_florence2" in py_file.name:
                _patch_processing_file(py_file)
            elif "configuration_florence2" in py_file.name:
                _patch_configuration_file(py_file)


def _patch_hub_snapshots():
    """Patch hub cache snapshots (where downloaded model files are stored)."""
    hub_cache = _hf_home() / "hub"
    
    if not hub_cache.exists():
        return
    
    # Find all Florence-2 model directories
    for model_dir in hub_cache.glob("models--microsoft--Florence-2-*"):
        snapshots = model_dir / "snapshots"
        if not snapshots.exists():
            continue
        
        for snapshot in snapshots.iterdir():
            if not snapshot.is_dir():
                continue
            
            # Patch Python files in this snapshot
            modeling_file = snapshot / "modeling_florence2.py"
            processing_file = snapshot / "processing_florence2.py"
            config_file = snapshot / "configuration_florence2.py"
            
            if modeling_file.exists():
                _patch_modeling_file(modeling_file)
            if processing_file.exists():
                _patch_processing_file(processing_file)
            if config_file.exists():
                _patch_configuration_file(config_file)


def _patch_modeling_file(filepath: Path):
    """Patch modeling_florence2.py to add _supports_sdpa class attribute."""
    try:
        content = filepath.read_text(encoding="utf-8")
        
        # Skip if already patched
        if "_supports_sdpa = False" in content:
            return
        
        # Find class definition and insert _supports_sdpa as first class attribute
        class_def = "class Florence2ForConditionalGeneration(Florence2PreTrainedModel):"
        if class_def in content:
            patched = content.replace(
                class_def,
                class_def + "\n    _supports_sdpa = False"
            )
            filepath.write_text(patched, encoding="utf-8")
    except Exception:
        pass  # Fail silently - not critical


def _patch_processing_file(filepath: Path):
    """Patch processing_florence2.py for tokenizer compatibility."""
    try:
        content = filepath.read_text(encoding="utf-8")
        
        # Skip if already patched
        if "getattr(self.tokenizer" in content or "getattr(tokenizer" in content:
            return
        
        import re
        patched = content
        
        # base-ft / large-ft processors
        patched = re.sub(
            r"tokenizer\.additional_special_tokens \+ \\",
            r"getattr(tokenizer, 'additional_special_tokens', []) + \\",
            patched
        )
        patched = re.sub(
            r"tokenizer\.additional_special_tokens_ids",
            r"getattr(tokenizer, 'additional_special_tokens_ids', [])",
            patched
        )
        
        # safety for older variants
        patched = re.sub(
            r"self\.tokenizer\.additional_special_tokens(?!_ids)",
            r"getattr(self.tokenizer, 'additional_special_tokens', [])",
            patched
        )
        patched = re.sub(
            r"self\.tokenizer\.additional_special_tokens_ids",
            r"getattr(self.tokenizer, 'additional_special_tokens_ids', [])",
            patched
        )

        if patched != content:
            filepath.write_text(patched, encoding="utf-8")
    except Exception:
        pass


def _patch_configuration_file(filepath: Path):
    """Patch configuration_florence2.py for forced_bos_token_id compatibility."""
    try:
        content = filepath.read_text(encoding="utf-8")
        
        # Skip if already patched
        if "_PATCHED_FORCED_BOS" in content:
            return
        
        import re
        patched = content
        
        # We want to replace 'self.forced_bos_token_id' when it's being READ,
        # but NOT when it's being ASSIGNED to.
        # Assignment: self.forced_bos_token_id = ...
        # Read: if self.forced_bos_token_id is None:
        
        # 1. Replace 'if self.forced_bos_token_id is None:'
        patched = patched.replace(
            "if self.forced_bos_token_id is None:",
            "if getattr(self, 'forced_bos_token_id', None) is None:"
        )
        
        # 2. Replace other common read patterns if they exist
        patched = patched.replace(
            "return self.forced_bos_token_id",
            "return getattr(self, 'forced_bos_token_id', None)"
        )
        
        # Add marker comment at top to indicate patching
        if patched != content:
            patched = "# _PATCHED_FORCED_BOS\n" + patched
            filepath.write_text(patched, encoding="utf-8")
    except Exception:
        pass


if __name__ == "__main__":
    patch_florence_cache()
    print("✓ Florence-2 cache patched successfully")
