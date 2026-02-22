# Download Florence-2 Model Locally

To avoid downloading the Florence-2 model every time (which is ~1.5GB), you can download it once locally.

## Quick Download

Run this command to download the model once:
```bash
python download_florence.py
```

This will:
- Download Florence-2 base-ft to `models/Florence-2-base-ft/`
- Apply necessary patches
- Set it as the default model

## Manual Download

If the script fails, you can manually download:

1. Create directory: `models/Florence-2-base-ft/`
2. Download from: https://huggingface.co/microsoft/Florence-2-base-ft
3. Extract to the directory
4. Run: `python patch_florence.py`

## Benefits

- ✅ **Faster startup** - No download wait time
- ✅ **Offline use** - Works without internet
- ✅ **Consistent** - Same model version every time

## After Download

Once downloaded, the automation will automatically use the local model. You'll see in the logs:
```
Using local model: C:\...\models\Florence-2-base-ft
```

## Switch Back to Remote

To use the remote model again:
```bash
# Delete the local model folder
rmdir /s /q models\Florence-2-base-ft
```

The system will automatically fall back to downloading from Hugging Face.
