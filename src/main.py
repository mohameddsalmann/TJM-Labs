"""Main entry point for the Vision-Based Desktop Automation application."""

import logging
import os
import sys
from pathlib import Path

# CRITICAL: Patch Florence-2 cache BEFORE any transformers imports
# This must be the first import to ensure cache files are patched
# before transformers loads them with trust_remote_code=True
sys.path.insert(0, str(Path(__file__).parent.parent))
import patch_florence
patch_florence.patch_florence_cache()


def load_env() -> None:
    """Load .env file from project root into os.environ."""
    env_file = Path(__file__).parent.parent / ".env"
    if not env_file.exists():
        return
    for line in env_file.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


def setup_logging(level: int = logging.INFO) -> None:
    """Configure logging for the application."""
    log_format = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    
    # Create logs directory
    log_dir = Path(__file__).parent.parent / "logs"
    log_dir.mkdir(exist_ok=True)
    
    # Configure root logger
    logging.basicConfig(
        level=level,
        format=log_format,
        handlers=[
            logging.StreamHandler(sys.stdout),
            logging.FileHandler(log_dir / "automation.log", encoding="utf-8")
        ]
    )
    
    # Reduce noise from libraries
    logging.getLogger("transformers").setLevel(logging.WARNING)
    logging.getLogger("PIL").setLevel(logging.WARNING)
    logging.getLogger("urllib3").setLevel(logging.WARNING)


def main() -> None:
    """Main entry point."""
    load_env()
    setup_logging()
    
    logger = logging.getLogger(__name__)
    logger.info("Starting Vision-Based Desktop Automation")
    
    try:
        from .gui.app import run_app
        run_app()
    except ImportError as e:
        logger.error(f"Failed to import GUI: {e}")
        logger.info("Running in CLI mode...")
        run_cli()
    except Exception as e:
        logger.exception(f"Application error: {e}")
        sys.exit(1)


def run_cli() -> None:
    """Run in command-line mode (without GUI)."""
    import argparse
    
    parser = argparse.ArgumentParser(
        description="Vision-Based Desktop Automation with Florence-2"
    )
    parser.add_argument(
        "--target",
        default="Notepad shortcut icon on desktop",
        help="Target description for visual grounding"
    )
    parser.add_argument(
        "--text",
        default="Notepad",
        help="Target text label to search for"
    )
    parser.add_argument(
        "--posts",
        type=int,
        default=10,
        help="Number of posts to process"
    )
    # Default to local model if it exists, otherwise use remote
    local_model = str(Path(__file__).parent.parent / "models" / "Florence-2-base-ft")
    default_model = local_model if Path(local_model).exists() else "microsoft/Florence-2-base-ft"
    
    parser.add_argument(
        "--model",
        default=default_model,
        help="Florence-2 model name or local path"
    )
    parser.add_argument(
        "--test",
        action="store_true",
        help="Run grounding test only (no automation)"
    )
    parser.add_argument(
        "--safe",
        action="store_true",
        help="Enable safety features (minimize windows, block input, clean screenshots)"
    )
    
    args = parser.parse_args()
    
    from .automation.workflow import AutomationWorkflow
    
    workflow = AutomationWorkflow(
        target_description=args.target,
        target_text=args.text,
        num_posts=args.posts,
        model_name=args.model
    )
    
    # Set up console logging callback
    workflow.set_log_callback(print)
    
    # Safety features check
    if args.safe:
        from .utils.safety import check_admin_privileges
        if not check_admin_privileges():
            print("\n⚠️  WARNING: Safety features enabled but not running as Administrator!")
            print("For full safety (input blocking), run as Administrator.")
            print("Continuing with limited safety features (window minimization only)...\n")
        else:
            print("\n✅ Safety features enabled with Administrator privileges")
            print("- Windows will be minimized")
            print("- User input will be blocked during automation")
            print("- Clean screenshots guaranteed\n")
    
    if args.test:
        print("Running grounding test...")
        workflow.initialize()
        workflow.load_model()
        paths = workflow.generate_test_screenshots()
        print(f"Saved {len(paths)} annotated screenshot(s)")
    else:
        print("Starting automation workflow...")
        success = workflow.run()
        print(f"Workflow {'completed successfully' if success else 'finished with issues'}")


if __name__ == "__main__":
    main()
