"""Main automation workflow orchestrator."""

import logging
import time
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Callable, Optional, List
from PIL import Image
import requests

from ..grounding.engine import GroundingEngine, GroundingResult
from ..utils.api import JSONPlaceholderAPI, Post
from ..utils.screenshot import ScreenshotAnnotator
from ..utils.safety import (
    run_automation_safely, 
    minimize_all_windows, 
    block_input, 
    unblock_input,
    check_admin_privileges,
    ensure_admin
)
from .desktop import DesktopController, WindowManager
from .notepad import NotepadController

logger = logging.getLogger(__name__)


class IconNotFoundError(Exception):
    """Raised when the target icon cannot be located after all retries."""
    pass


class NotepadLaunchError(Exception):
    """Raised when Notepad fails to launch within the timeout."""
    pass


class WorkflowState(Enum):
    """State of the automation workflow."""
    IDLE = "idle"
    INITIALIZING = "initializing"
    LOADING_MODEL = "loading_model"
    FETCHING_POSTS = "fetching_posts"
    SHOWING_DESKTOP = "showing_desktop"
    GROUNDING_ICON = "grounding_icon"
    LAUNCHING_NOTEPAD = "launching_notepad"
    TYPING_CONTENT = "typing_content"
    SAVING_FILE = "saving_file"
    CLOSING_NOTEPAD = "closing_notepad"
    COMPLETED = "completed"
    ERROR = "error"
    STOPPED = "stopped"


@dataclass
class WorkflowProgress:
    """Progress information for the workflow."""
    state: WorkflowState
    current_post: int
    total_posts: int
    message: str
    screenshot: Optional[Image.Image] = None
    grounding_result: Optional[GroundingResult] = None


class AutomationWorkflow:
    """
    Main automation workflow that orchestrates the entire process:
    1. Capture screenshot
    2. Ground Notepad icon
    3. Launch Notepad
    4. Type and save posts
    5. Repeat for each post
    """
    
    DEFAULT_TARGET_DESCRIPTION = "Notepad shortcut icon on desktop"
    DEFAULT_TARGET_TEXT = "Notepad"
    MAX_RETRIES = 3
    RETRY_DELAY = 1.0
    
    def __init__(
        self,
        target_description: str = DEFAULT_TARGET_DESCRIPTION,
        target_text: str = DEFAULT_TARGET_TEXT,
        num_posts: int = 10,
        model_name: str = "microsoft/Florence-2-large"
    ):
        """
        Initialize the workflow.
        
        Args:
            target_description: Description for visual grounding
            target_text: Text label to search for
            num_posts: Number of posts to process
            model_name: Florence-2 model name
        """
        self.target_description = target_description
        self.target_text = target_text
        self.num_posts = num_posts
        self.model_name = model_name
        
        # Components (lazy initialized)
        self._grounding_engine: Optional[GroundingEngine] = None
        self._desktop: Optional[DesktopController] = None
        self._notepad: Optional[NotepadController] = None
        self._api: Optional[JSONPlaceholderAPI] = None
        self._annotator: Optional[ScreenshotAnnotator] = None
        self._window_mgr: Optional[WindowManager] = None
        
        # State
        self._state = WorkflowState.IDLE
        self._running = False
        self._posts: List[Post] = []
        self._current_post_index = 0
        self._last_screenshot: Optional[Image.Image] = None
        self._last_grounding: Optional[GroundingResult] = None
        
        # Track saved screenshot positions for deliverables
        self._saved_positions = set()  # Track which positions we've captured
        
        # Callbacks
        self._progress_callback: Optional[Callable[[WorkflowProgress], None]] = None
        self._log_callback: Optional[Callable[[str], None]] = None
        
        logger.info("AutomationWorkflow initialized")
    
    def set_progress_callback(self, callback: Callable[[WorkflowProgress], None]) -> None:
        """Set callback for progress updates."""
        self._progress_callback = callback
    
    def set_log_callback(self, callback: Callable[[str], None]) -> None:
        """Set callback for log messages."""
        self._log_callback = callback
    
    def _log(self, message: str) -> None:
        """Log a message and notify callback."""
        logger.info(message)
        if self._log_callback:
            self._log_callback(message)
    
    def _update_progress(
        self,
        state: WorkflowState,
        message: str,
        screenshot: Optional[Image.Image] = None,
        grounding: Optional[GroundingResult] = None
    ) -> None:
        """Update progress and notify callback."""
        self._state = state
        
        progress = WorkflowProgress(
            state=state,
            current_post=self._current_post_index,
            total_posts=self.num_posts,
            message=message,
            screenshot=screenshot or self._last_screenshot,
            grounding_result=grounding or self._last_grounding
        )
        
        if self._progress_callback:
            self._progress_callback(progress)
    
    @property
    def grounding_engine(self) -> GroundingEngine:
        """Get or create grounding engine."""
        if self._grounding_engine is None:
            self._grounding_engine = GroundingEngine()
        return self._grounding_engine
    
    @property
    def desktop(self) -> DesktopController:
        """Get or create desktop controller."""
        if self._desktop is None:
            self._desktop = DesktopController()
        return self._desktop
    
    @property
    def notepad(self) -> NotepadController:
        """Get or create notepad controller."""
        if self._notepad is None:
            self._notepad = NotepadController(self.desktop)
        return self._notepad
    
    @property
    def api(self) -> JSONPlaceholderAPI:
        """Get or create API client."""
        if self._api is None:
            self._api = JSONPlaceholderAPI()
        return self._api
    
    @property
    def annotator(self) -> ScreenshotAnnotator:
        """Get or create screenshot annotator."""
        if self._annotator is None:
            self._annotator = ScreenshotAnnotator()
        return self._annotator
    
    @property
    def window_mgr(self) -> WindowManager:
        """Get or create window manager."""
        if self._window_mgr is None:
            self._window_mgr = WindowManager()
        return self._window_mgr
    
    def is_running(self) -> bool:
        """Check if workflow is running."""
        return self._running
    
    def get_state(self) -> WorkflowState:
        """Get current workflow state."""
        return self._state
    
    def stop(self) -> None:
        """Stop the workflow."""
        self._log("Stopping workflow...")
        self._running = False
        self._update_progress(WorkflowState.STOPPED, "Workflow stopped by user")
    
    def initialize(self) -> bool:
        """
        Initialize all components.
        
        Returns:
            True if initialization successful
        """
        self._update_progress(WorkflowState.INITIALIZING, "Initializing components...")
        
        try:
            # Check admin privileges for safety features
            self._log("Checking administrator privileges...")
            if not check_admin_privileges():
                self._log("WARNING: Not running as administrator - safety features disabled")
                self._log("For best results, run as Administrator to enable input blocking")
            else:
                self._log("Administrator privileges confirmed - safety features enabled")
            
            # Initialize desktop controller
            self._log("Initializing desktop controller...")
            _ = self.desktop
            
            # Initialize notepad controller
            self._log("Initializing notepad controller...")
            _ = self.notepad
            
            # Initialize API client
            self._log("Testing API connection...")
            if not self.api.test_connection():
                self._log("Warning: API not reachable, will use fallback data")
            
            # Initialize annotator
            self._log("Initializing screenshot annotator...")
            _ = self.annotator
            
            # Ensure save directory exists
            self.notepad.ensure_save_directory()
            
            self._log("Initialization complete")
            return True
            
        except Exception as e:
            self._log(f"Initialization failed: {e}")
            self._update_progress(WorkflowState.ERROR, f"Initialization failed: {e}")
            return False
    
    def load_model(self) -> bool:
        """
        Load the Florence-2 model.
        
        Returns:
            True if model loaded successfully
        """
        self._update_progress(WorkflowState.LOADING_MODEL, "Loading Florence-2 model...")
        
        try:
            def model_callback(msg):
                self._log(msg)
                self._update_progress(WorkflowState.LOADING_MODEL, msg)
            
            self.grounding_engine.load_model(callback=model_callback)
            self._log("Model loaded successfully")
            return True
            
        except Exception as e:
            self._log(f"Model loading failed: {e}")
            self._update_progress(WorkflowState.ERROR, f"Model loading failed: {e}")
            return False
    
    def fetch_posts(self) -> bool:
        """
        Fetch posts from the API.
        
        Returns:
            True if posts fetched successfully
        """
        self._update_progress(WorkflowState.FETCHING_POSTS, "Fetching posts from API...")
        
        try:
            self._posts = self.api.fetch_posts(limit=self.num_posts)
            self._log(f"Fetched {len(self._posts)} posts")
            return len(self._posts) > 0
            
        except Exception as e:
            self._log(f"Failed to fetch posts: {e}")
            self._update_progress(WorkflowState.ERROR, f"Failed to fetch posts: {e}")
            return False
    
    def ground_with_retry(
        self,
        screenshot: Image.Image,
        target_desc: str,
        target_text: Optional[str] = None,
    ) -> GroundingResult:
        """
        Run grounding with up to MAX_RETRIES attempts.

        Each failed attempt is followed by a RETRY_DELAY second pause.
        If the icon is still not found after all attempts an
        IconNotFoundError is raised.

        Args:
            screenshot: Desktop screenshot to analyse.
            target_desc: Natural language target description.
            target_text: Optional exact text label.

        Returns:
            GroundingResult with confidence > 0.3.

        Raises:
            IconNotFoundError: After MAX_RETRIES unsuccessful attempts.
        """
        for attempt in range(1, self.MAX_RETRIES + 1):
            self._log(f"Grounding attempt {attempt}/{self.MAX_RETRIES}...")
            result = self.grounding_engine.ground(
                screenshot, target_desc, target_text
            )
            if result and result.confidence > 0.3:
                return result
            self._log(
                f"Attempt {attempt} failed (conf={result.confidence:.2f} if result else 'None'). "
                f"Retrying in {self.RETRY_DELAY}s..."
            )
            time.sleep(self.RETRY_DELAY)

        raise IconNotFoundError(
            f"Could not locate '{target_desc}' after {self.MAX_RETRIES} attempts"
        )

    def validate_notepad_launched(self, timeout: float = 10.0) -> bool:
        """
        Validate Notepad actually launched via window title check.

        Args:
            timeout: Maximum seconds to wait.

        Returns:
            True if a Notepad window is found.

        Raises:
            NotepadLaunchError: If no window found within *timeout*.
        """
        try:
            import win32gui
            start = time.time()
            while time.time() - start < timeout:
                hwnd = win32gui.FindWindow(None, "Untitled - Notepad")
                if not hwnd:
                    hwnd = win32gui.FindWindow("Notepad", None)
                if hwnd:
                    self._log(f"✓ Notepad window detected (hwnd={hwnd})")
                    return True
                time.sleep(0.5)
        except ImportError:
            # Fallback: use WindowManager
            hwnd = self.window_mgr.wait_for_window("Notepad", timeout=timeout)
            if hwnd:
                return True

        raise NotepadLaunchError(
            f"Notepad did not launch within {timeout}s"
        )

    def fetch_posts_safe(self) -> List[Post]:
        """
        Fetch posts with graceful degradation if the API is unavailable.

        Returns:
            List of Post objects (may be fallback data).
        """
        try:
            posts = self.api.fetch_posts(limit=self.num_posts)
            self._log(f"Fetched {len(posts)} posts from API")
            return posts
        except (requests.ConnectionError, requests.Timeout) as e:
            self._log(f"API unavailable: {e}. Using fallback data.")
            return self._generate_fallback_posts()

    def _generate_fallback_posts(self) -> List[Post]:
        """Return placeholder posts when the API is unreachable."""
        return [
            Post(
                id=i,
                user_id=1,
                title=f"Fallback Post {i}",
                body=(
                    f"API was unavailable. This is placeholder content for post {i}. "
                    f"In production this would contain real blog post content."
                ),
            )
            for i in range(1, self.num_posts + 1)
        ]

    def _determine_icon_position(self, x: int, y: int, width: int, height: int) -> str:
        """
        Determine which position category the icon is in.
        
        Args:
            x, y: Icon center coordinates
            width, height: Screen dimensions
            
        Returns:
            Position label: 'top_left', 'center', or 'bottom_right'
        """
        third_w = width / 3
        third_h = height / 3
        
        # Top-left quadrant
        if x < third_w and y < third_h:
            return "top_left"
        # Bottom-right quadrant
        elif x > 2 * third_w and y > 2 * third_h:
            return "bottom_right"
        # Center region
        elif abs(x - width/2) < third_w and abs(y - height/2) < third_h:
            return "center"
        else:
            # Default to closest position
            positions = {
                "top_left": (third_w/2, third_h/2),
                "center": (width/2, height/2),
                "bottom_right": (width - third_w/2, height - third_h/2),
            }
            min_dist = float('inf')
            closest = "center"
            for name, (px, py) in positions.items():
                dist = ((x - px)**2 + (y - py)**2)**0.5
                if dist < min_dist:
                    min_dist = dist
                    closest = name
            return closest
    
    def _save_position_screenshot(self, screenshot: Image.Image, result: GroundingResult) -> None:
        """
        Save annotated screenshot with position-based naming for deliverables.
        Only saves once per position to generate the required 3 screenshots.
        
        Args:
            screenshot: The captured screenshot
            result: Grounding result with coordinates
        """
        w, h = screenshot.size
        position = self._determine_icon_position(result.x, result.y, w, h)
        
        # Only save if we haven't captured this position yet
        if position not in self._saved_positions:
            annotated = self.annotator.annotate_grounding_result(
                screenshot,
                result.x,
                result.y,
                result.bbox,
                result.confidence,
                result.strategy_used,
                result.label,
            )
            
            filename = f"icon_detected_{position}.png"
            filepath = self.annotator.save(annotated, filename)
            self._saved_positions.add(position)
            self._log(f"📸 Saved deliverable screenshot: {filepath} ({position})")
    
    def save_file_safe(self, post_id: int, filename: str) -> bool:
        """
        Save the current Notepad content, overwriting any existing file.

        Args:
            post_id: Numeric post ID (used for logging).
            filename: Target filename (e.g. ``post_1.txt``).

        Returns:
            True if save succeeded.
        """
        filepath = self.notepad.default_save_dir / filename
        if filepath.exists():
            self._log(f"File {filename} already exists — overwriting.")
        # Explicitly pass the correct directory to ensure saving in Desktop/tjm-project
        return self.notepad.save_file(filename, directory=self.notepad.default_save_dir)

    def _safe_ground_icon(self, screenshot: Image.Image) -> Optional[GroundingResult]:
        """
        Perform grounding on a clean screenshot (already minimized and input blocked).
        
        Args:
            screenshot: Clean screenshot with no cursor or windows
            
        Returns:
            Grounding result or None if not found
        """
        self._last_screenshot = screenshot

        self._update_progress(
            WorkflowState.GROUNDING_ICON,
            f"Running visual grounding on clean desktop: '{self.target_description}'...",
            screenshot=screenshot,
        )

        try:
            result = self.ground_with_retry(
                screenshot, self.target_description, self.target_text
            )
        except IconNotFoundError as e:
            self._log(str(e))
            # Check for pop-ups that might be blocking the desktop
            popups = self.grounding_engine.detect_popups(screenshot)
            if popups:
                self._log(
                    f"Detected {len(popups)} potential popup button(s), "
                    "attempting to dismiss..."
                )
                for popup in popups[:1]:
                    self.desktop.click(popup.x, popup.y)
                    time.sleep(0.3)
            raise

        self._last_grounding = result
        self._log(
            f"Icon found at ({result.x}, {result.y}) "
            f"conf={result.confidence:.1%} via {result.strategy_used}"
        )

        # Save position-based screenshot for deliverables (auto-generates the 3 required screenshots)
        self._save_position_screenshot(screenshot, result)

        # Save annotated screenshot for GUI display
        annotated = self.annotator.annotate_grounding_result(
            screenshot,
            result.x, result.y,
            result.bbox,
            result.confidence,
            result.strategy_used,
            result.label,
        )
        self._last_screenshot = annotated
        self._update_progress(
            WorkflowState.GROUNDING_ICON,
            f"Icon found at ({result.x}, {result.y})",
            screenshot=annotated,
            grounding=result,
        )
        return result

    def _ground_icon_with_retry(self) -> Optional[GroundingResult]:
        """
        Ground the target icon using safety wrapper for clean screenshots.
        
        Returns:
            Grounding result, or None if all retries are exhausted.
        """
        for attempt in range(self.MAX_RETRIES):
            if not self._running:
                return None

            try:
                # Use safety wrapper to get clean screenshot and block input
                result = run_automation_safely(self._safe_ground_icon)
                return result
            except IconNotFoundError as e:
                self._log(f"Grounding attempt {attempt + 1}/{self.MAX_RETRIES} failed: {e}")
                if attempt < self.MAX_RETRIES - 1:
                    self._log(f"Retrying in {self.RETRY_DELAY}s...")
                    time.sleep(self.RETRY_DELAY)
                else:
                    self._log("Failed to ground icon after all retries")
            except Exception as e:
                self._log(f"Unexpected error during grounding: {e}")
                if attempt < self.MAX_RETRIES - 1:
                    time.sleep(self.RETRY_DELAY)
                else:
                    self._log("Failed to ground icon after all retries due to errors")

        return None
    
    def _launch_notepad(self, x: int, y: int) -> bool:
        """
        Launch Notepad by double-clicking at the given coordinates,
        then validate it actually opened via window-title check.

        Args:
            x, y: Click coordinates.

        Returns:
            True if Notepad launched and was validated successfully.
        """
        # Close any existing Notepad instances first to ensure fresh launch
        self.notepad.close_all_notepads()
        time.sleep(0.3)

        # Capture and save a clean screenshot immediately before opening Notepad
        self._update_progress(
            WorkflowState.LAUNCHING_NOTEPAD,
            "Capturing clean pre-launch screenshot...",
        )
        
        def capture_pre_launch(screenshot: Image.Image):
            """Save the clean pre-launch screenshot."""
            pre_filename = f"pre_launch_post_{self._current_post_index}.png"
            pre_path = self.annotator.save(screenshot, pre_filename)
            self._log(f"📸 Clean pre-launch screenshot saved: {pre_path}")
            self._last_screenshot = screenshot
            self._update_progress(
                WorkflowState.LAUNCHING_NOTEPAD,
                f"Clean pre-launch screenshot saved: {pre_filename}",
                screenshot=screenshot,
            )
            return screenshot
        
        # Use safety wrapper for clean screenshot
        run_automation_safely(capture_pre_launch)

        self._update_progress(
            WorkflowState.LAUNCHING_NOTEPAD,
            f"Double-clicking at ({x}, {y})...",
        )
        self.desktop.double_click(x, y)

        self._log("Waiting for Notepad to open...")
        try:
            self.validate_notepad_launched(timeout=8.0)
            time.sleep(0.5)
            return True
        except NotepadLaunchError:
            self._log(
                "Double-click did not open Notepad "
                "(icon may have been mis-detected) — falling back to direct launch..."
            )

        # Fallback: launch Notepad directly via subprocess
        self._update_progress(
            WorkflowState.LAUNCHING_NOTEPAD,
            "Launching Notepad via subprocess fallback...",
        )
        if self.notepad.launch_notepad_direct(timeout=10.0):
            self._log("Notepad launched via subprocess fallback")
            time.sleep(0.5)
            return True

        self._log("All Notepad launch attempts failed")
        return False
    
    def _process_post(self, post: Post) -> bool:
        """
        Process a single post: type, save, close.
        
        Args:
            post: Post to process
        
        Returns:
            True if processed successfully
        """
        self._log(f"Processing post {post.id}: '{post.title[:40]}...'")
        
        # Type content
        self._update_progress(
            WorkflowState.TYPING_CONTENT,
            f"Typing post {post.id} content..."
        )
        
        if not self.notepad.type_content(post.title, post.body):
            self._log(f"Failed to type content for post {post.id}")
            return False
        
        time.sleep(0.3)
        
        # Save file (handles existing files gracefully)
        filename = f"post_{post.id}.txt"
        self._update_progress(
            WorkflowState.SAVING_FILE,
            f"Saving {filename}..."
        )

        if not self.save_file_safe(post.id, filename):
            self._log(f"Failed to save {filename}")
            return False
        
        time.sleep(0.3)
        
        # Close Notepad
        self._update_progress(
            WorkflowState.CLOSING_NOTEPAD,
            "Closing Notepad..."
        )
        
        if not self.notepad.close_notepad():
            self._log("Warning: Notepad may not have closed cleanly")
            # Force close any remaining instances
            self.notepad.close_all_notepads()
        
        time.sleep(0.3)
        
        self._log(f"Post {post.id} processed successfully")
        return True
    
    def run(self) -> bool:
        """
        Run the complete automation workflow.
        
        Returns:
            True if completed successfully
        """
        self._running = True
        self._current_post_index = 0
        
        try:
            # Initialize
            if not self.initialize():
                return False
            
            if not self._running:
                return False
            
            # Load model
            if not self.load_model():
                return False
            
            if not self._running:
                return False
            
            # Fetch posts (with graceful API fallback)
            self._posts = self.fetch_posts_safe()
            if not self._posts:
                self._log("No posts available — aborting")
                return False
            
            if not self._running:
                return False
            
            # Close any existing Notepad instances
            self.notepad.close_all_notepads()
            
            # Process each post
            for i, post in enumerate(self._posts):
                if not self._running:
                    break
                
                self._current_post_index = i + 1
                self._log(f"\n=== Processing post {i + 1}/{len(self._posts)} ===")
                
                # Ground the icon
                result = self._ground_icon_with_retry()
                if not result:
                    self._log(f"Skipping post {post.id} - could not find icon")
                    continue
                
                if not self._running:
                    break
                
                # Launch Notepad
                if not self._launch_notepad(result.x, result.y):
                    self._log(f"Skipping post {post.id} - could not launch Notepad")
                    continue
                
                if not self._running:
                    break
                
                # Process the post
                if not self._process_post(post):
                    self._log(f"Error processing post {post.id}")
                    # Try to clean up
                    self.notepad.close_all_notepads()
                
                time.sleep(0.5)
            
            # Done
            if self._running:
                self._update_progress(
                    WorkflowState.COMPLETED,
                    f"Completed! Processed {self._current_post_index} posts."
                )
                self._log(f"\n=== Workflow completed: {self._current_post_index} posts processed ===")
                return True
            else:
                return False
                
        except Exception as e:
            self._log(f"Workflow error: {e}")
            self._update_progress(WorkflowState.ERROR, f"Error: {e}")
            return False
            
        finally:
            self._running = False
    
    def generate_test_screenshots(self) -> List[Path]:
        """
        Generate annotated screenshots for different icon positions.
        
        Returns:
            List of paths to saved screenshots
        """
        self._log("Generating test screenshots...")
        
        if not self.grounding_engine.is_loaded():
            self.load_model()
        
        saved_paths = []
        
        # Capture and annotate current desktop
        self.desktop.show_desktop()
        time.sleep(0.5)
        
        screenshot = self.desktop.capture_screenshot()
        
        # Get all grounding results
        results = self.grounding_engine.ground_all(
            screenshot,
            self.target_description,
            self.target_text
        )
        
        if results:
            # Best result
            best = max(results, key=lambda r: r.confidence)
            
            annotated = self.annotator.annotate_grounding_result(
                screenshot,
                best.x, best.y,
                best.bbox,
                best.confidence,
                best.strategy_used,
                best.label
            )
            
            # Determine position description
            w, h = screenshot.size
            if best.x < w / 3 and best.y < h / 3:
                position = "top_left"
            elif best.x > 2 * w / 3 and best.y > 2 * h / 3:
                position = "bottom_right"
            else:
                position = "center"
            
            path = self.annotator.save(annotated, f"icon_detected_{position}.png")
            saved_paths.append(path)
            
            self._log(f"Saved: {path}")
        else:
            self._log("No grounding results to save")
        
        return saved_paths
