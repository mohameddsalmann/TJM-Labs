"""CustomTkinter GUI for the automation application."""

import logging
import threading
import time
from datetime import datetime
from pathlib import Path
from typing import Optional
from PIL import Image, ImageTk
import customtkinter as ctk

from ..automation.workflow import AutomationWorkflow, WorkflowProgress, WorkflowState
from ..utils.screenshot import detect_desktop_theme

logger = logging.getLogger(__name__)

# Set appearance
ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")


class AutomationApp(ctk.CTk):
    """
    Main GUI application for the Vision-Based Desktop Automation.
    
    Features:
    - Control Panel: Start/Stop buttons, target configuration
    - Live Preview: Screenshot with bounding box overlay
    - Log Console: Timestamped status messages
    """
    
    WINDOW_WIDTH = 1200
    WINDOW_HEIGHT = 800
    PREVIEW_WIDTH = 640
    PREVIEW_HEIGHT = 360
    
    def __init__(self):
        """Initialize the application."""
        super().__init__()
        
        # Configure window
        self.title("Vision-Based Desktop Automation")
        self.geometry(f"{self.WINDOW_WIDTH}x{self.WINDOW_HEIGHT}")
        self.minsize(900, 600)
        
        # Workflow
        self._workflow: Optional[AutomationWorkflow] = None
        self._workflow_thread: Optional[threading.Thread] = None
        
        # State
        self._is_running = False
        self._preview_image: Optional[ImageTk.PhotoImage] = None
        
        # Build UI
        self._setup_ui()
        
        # Protocol for window close
        self.protocol("WM_DELETE_WINDOW", self._on_close)
        
        logger.info("AutomationApp initialized")
    
    def _setup_ui(self) -> None:
        """Set up the user interface."""
        # Configure grid
        self.grid_columnconfigure(0, weight=1)
        self.grid_columnconfigure(1, weight=2)
        self.grid_rowconfigure(0, weight=1)
        
        # Left panel (Control + Log)
        self._setup_left_panel()
        
        # Right panel (Preview)
        self._setup_right_panel()
    
    def _setup_left_panel(self) -> None:
        """Set up the left panel with controls and log."""
        left_frame = ctk.CTkFrame(self)
        left_frame.grid(row=0, column=0, padx=10, pady=10, sticky="nsew")
        left_frame.grid_columnconfigure(0, weight=1)
        left_frame.grid_rowconfigure(2, weight=1)
        
        # Control Panel
        control_frame = ctk.CTkFrame(left_frame)
        control_frame.grid(row=0, column=0, padx=10, pady=10, sticky="ew")
        control_frame.grid_columnconfigure(1, weight=1)
        
        # Title
        title_label = ctk.CTkLabel(
            control_frame,
            text="🖥️ Control Panel",
            font=ctk.CTkFont(size=18, weight="bold")
        )
        title_label.grid(row=0, column=0, columnspan=2, padx=10, pady=(10, 15), sticky="w")
        
        # Target Description
        target_label = ctk.CTkLabel(control_frame, text="Target Description:")
        target_label.grid(row=1, column=0, padx=10, pady=5, sticky="w")
        
        self.target_entry = ctk.CTkEntry(
            control_frame,
            placeholder_text="Notepad shortcut icon on desktop",
            width=250
        )
        self.target_entry.grid(row=1, column=1, padx=10, pady=5, sticky="ew")
        self.target_entry.insert(0, "Notepad shortcut icon on desktop")
        
        # Target Text
        text_label = ctk.CTkLabel(control_frame, text="Target Text:")
        text_label.grid(row=2, column=0, padx=10, pady=5, sticky="w")
        
        self.text_entry = ctk.CTkEntry(
            control_frame,
            placeholder_text="Notepad",
            width=250
        )
        self.text_entry.grid(row=2, column=1, padx=10, pady=5, sticky="ew")
        self.text_entry.insert(0, "Notepad")
        
        # Number of Posts
        posts_label = ctk.CTkLabel(control_frame, text="Number of Posts:")
        posts_label.grid(row=3, column=0, padx=10, pady=5, sticky="w")
        
        self.posts_var = ctk.IntVar(value=10)
        self.posts_slider = ctk.CTkSlider(
            control_frame,
            from_=1,
            to=20,
            number_of_steps=19,
            variable=self.posts_var,
            command=self._on_posts_change
        )
        self.posts_slider.grid(row=3, column=1, padx=10, pady=5, sticky="ew")
        
        self.posts_value_label = ctk.CTkLabel(control_frame, text="10")
        self.posts_value_label.grid(row=3, column=2, padx=5, pady=5)
        
        # Model Selection
        model_label = ctk.CTkLabel(control_frame, text="Model:")
        model_label.grid(row=4, column=0, padx=10, pady=5, sticky="w")
        
        # Default to local model if it exists
        local_model = str(Path(__file__).parent.parent.parent / "models" / "Florence-2-base-ft")
        default_model = local_model if Path(local_model).exists() else "microsoft/Florence-2-base-ft"
        
        self.model_var = ctk.StringVar(value=default_model)
        self.model_menu = ctk.CTkOptionMenu(
            control_frame,
            values=[default_model],
            variable=self.model_var
        )
        self.model_menu.grid(row=4, column=1, padx=10, pady=5, sticky="ew")
        
        # Buttons
        button_frame = ctk.CTkFrame(control_frame, fg_color="transparent")
        button_frame.grid(row=5, column=0, columnspan=3, padx=10, pady=15)
        
        self.start_button = ctk.CTkButton(
            button_frame,
            text="▶ Start",
            command=self._on_start,
            width=120,
            height=40,
            font=ctk.CTkFont(size=14, weight="bold"),
            fg_color="#28a745",
            hover_color="#218838"
        )
        self.start_button.grid(row=0, column=0, padx=10)
        
        self.stop_button = ctk.CTkButton(
            button_frame,
            text="⏹ Stop",
            command=self._on_stop,
            width=120,
            height=40,
            font=ctk.CTkFont(size=14, weight="bold"),
            fg_color="#dc3545",
            hover_color="#c82333",
            state="disabled"
        )
        self.stop_button.grid(row=0, column=1, padx=10)
        
        self.test_button = ctk.CTkButton(
            button_frame,
            text="📸 Test Grounding",
            command=self._on_test,
            width=140,
            height=40,
            font=ctk.CTkFont(size=14),
            fg_color="#17a2b8",
            hover_color="#138496"
        )
        self.test_button.grid(row=0, column=2, padx=10)
        
        # Progress Section
        progress_frame = ctk.CTkFrame(left_frame)
        progress_frame.grid(row=1, column=0, padx=10, pady=10, sticky="ew")
        progress_frame.grid_columnconfigure(0, weight=1)
        
        progress_title = ctk.CTkLabel(
            progress_frame,
            text="📊 Progress",
            font=ctk.CTkFont(size=16, weight="bold")
        )
        progress_title.grid(row=0, column=0, padx=10, pady=(10, 5), sticky="w")
        
        self.status_label = ctk.CTkLabel(
            progress_frame,
            text="Status: Idle",
            font=ctk.CTkFont(size=13)
        )
        self.status_label.grid(row=1, column=0, padx=10, pady=5, sticky="w")
        
        self.progress_bar = ctk.CTkProgressBar(progress_frame, width=300)
        self.progress_bar.grid(row=2, column=0, padx=10, pady=5, sticky="ew")
        self.progress_bar.set(0)
        
        self.progress_label = ctk.CTkLabel(
            progress_frame,
            text="0 / 0 posts",
            font=ctk.CTkFont(size=12)
        )
        self.progress_label.grid(row=3, column=0, padx=10, pady=(5, 10), sticky="w")
        
        # Log Console
        log_frame = ctk.CTkFrame(left_frame)
        log_frame.grid(row=2, column=0, padx=10, pady=10, sticky="nsew")
        log_frame.grid_columnconfigure(0, weight=1)
        log_frame.grid_rowconfigure(1, weight=1)
        
        log_title = ctk.CTkLabel(
            log_frame,
            text="📝 Log Console",
            font=ctk.CTkFont(size=16, weight="bold")
        )
        log_title.grid(row=0, column=0, padx=10, pady=(10, 5), sticky="w")
        
        self.log_text = ctk.CTkTextbox(
            log_frame,
            font=ctk.CTkFont(family="Consolas", size=11),
            wrap="word"
        )
        self.log_text.grid(row=1, column=0, padx=10, pady=(5, 10), sticky="nsew")
        
        # Clear log button
        clear_button = ctk.CTkButton(
            log_frame,
            text="Clear Log",
            command=self._clear_log,
            width=80,
            height=25,
            font=ctk.CTkFont(size=11)
        )
        clear_button.grid(row=2, column=0, padx=10, pady=(0, 10), sticky="e")
    
    def _setup_right_panel(self) -> None:
        """Set up the right panel with preview."""
        right_frame = ctk.CTkFrame(self)
        right_frame.grid(row=0, column=1, padx=10, pady=10, sticky="nsew")
        right_frame.grid_columnconfigure(0, weight=1)
        right_frame.grid_rowconfigure(1, weight=1)
        
        # Title
        preview_title = ctk.CTkLabel(
            right_frame,
            text="🔍 Live Preview",
            font=ctk.CTkFont(size=18, weight="bold")
        )
        preview_title.grid(row=0, column=0, padx=10, pady=10, sticky="w")
        
        # Preview canvas
        self.preview_frame = ctk.CTkFrame(right_frame, fg_color="#1a1a1a")
        self.preview_frame.grid(row=1, column=0, padx=10, pady=10, sticky="nsew")
        self.preview_frame.grid_columnconfigure(0, weight=1)
        self.preview_frame.grid_rowconfigure(0, weight=1)
        
        self.preview_label = ctk.CTkLabel(
            self.preview_frame,
            text="Screenshot preview will appear here\nwhen automation starts",
            font=ctk.CTkFont(size=14),
            text_color="#888888"
        )
        self.preview_label.grid(row=0, column=0, padx=20, pady=20)
        
        # Info panel below preview
        info_frame = ctk.CTkFrame(right_frame)
        info_frame.grid(row=2, column=0, padx=10, pady=(10, 4), sticky="ew")
        info_frame.grid_columnconfigure(1, weight=1)

        # Coordinates
        coord_label = ctk.CTkLabel(info_frame, text="Last Detection:", font=ctk.CTkFont(weight="bold"))
        coord_label.grid(row=0, column=0, padx=10, pady=5, sticky="w")

        self.coord_value = ctk.CTkLabel(info_frame, text="N/A")
        self.coord_value.grid(row=0, column=1, padx=10, pady=5, sticky="w")

        # Confidence
        conf_label = ctk.CTkLabel(info_frame, text="Confidence:", font=ctk.CTkFont(weight="bold"))
        conf_label.grid(row=1, column=0, padx=10, pady=5, sticky="w")

        self.conf_value = ctk.CTkLabel(info_frame, text="N/A")
        self.conf_value.grid(row=1, column=1, padx=10, pady=5, sticky="w")

        # Strategy
        strat_label = ctk.CTkLabel(info_frame, text="Strategy:", font=ctk.CTkFont(weight="bold"))
        strat_label.grid(row=2, column=0, padx=10, pady=5, sticky="w")

        self.strat_value = ctk.CTkLabel(info_frame, text="N/A")
        self.strat_value.grid(row=2, column=1, padx=10, pady=5, sticky="w")

        # Theme indicator
        theme_label = ctk.CTkLabel(info_frame, text="Desktop Theme:", font=ctk.CTkFont(weight="bold"))
        theme_label.grid(row=3, column=0, padx=10, pady=5, sticky="w")

        self.theme_value = ctk.CTkLabel(info_frame, text="N/A")
        self.theme_value.grid(row=3, column=1, padx=10, pady=5, sticky="w")

        # Bonus 4: Detection Results Panel
        self.detection_panel = DetectionResultsPanel(right_frame)
        self.detection_panel.grid(row=3, column=0, padx=10, pady=(4, 10), sticky="nsew")
    
    def _on_posts_change(self, value: float) -> None:
        """Handle posts slider change."""
        self.posts_value_label.configure(text=str(int(value)))
    
    def _log_message(self, message: str) -> None:
        """Add a message to the log console."""
        timestamp = datetime.now().strftime("%H:%M:%S")
        formatted = f"[{timestamp}] {message}\n"
        
        self.log_text.insert("end", formatted)
        self.log_text.see("end")
    
    def _clear_log(self) -> None:
        """Clear the log console."""
        self.log_text.delete("1.0", "end")
    
    def _update_preview(self, image: Optional[Image.Image]) -> None:
        """Update the preview image."""
        if image is None:
            return
        
        # Resize to fit preview area
        img = image.copy()
        img.thumbnail((self.PREVIEW_WIDTH, self.PREVIEW_HEIGHT), Image.Resampling.LANCZOS)
        
        # Convert to PhotoImage
        self._preview_image = ImageTk.PhotoImage(img)
        
        # Update label
        self.preview_label.configure(image=self._preview_image, text="")
    
    def _update_progress(self, progress: WorkflowProgress) -> None:
        """Update UI from workflow progress."""
        # Schedule update on main thread
        self.after(0, lambda: self._apply_progress_update(progress))
    
    def _apply_progress_update(self, progress: WorkflowProgress) -> None:
        """Apply progress update on main thread."""
        # Update status
        state_names = {
            WorkflowState.IDLE: "Idle",
            WorkflowState.INITIALIZING: "Initializing...",
            WorkflowState.LOADING_MODEL: "Loading Model...",
            WorkflowState.FETCHING_POSTS: "Fetching Posts...",
            WorkflowState.SHOWING_DESKTOP: "Showing Desktop...",
            WorkflowState.GROUNDING_ICON: "Grounding Icon...",
            WorkflowState.LAUNCHING_NOTEPAD: "Launching Notepad...",
            WorkflowState.TYPING_CONTENT: "Typing Content...",
            WorkflowState.SAVING_FILE: "Saving File...",
            WorkflowState.CLOSING_NOTEPAD: "Closing Notepad...",
            WorkflowState.COMPLETED: "Completed ✓",
            WorkflowState.ERROR: "Error ✗",
            WorkflowState.STOPPED: "Stopped"
        }
        
        status_text = state_names.get(progress.state, str(progress.state))
        self.status_label.configure(text=f"Status: {status_text}")
        
        # Update progress bar
        if progress.total_posts > 0:
            prog_value = progress.current_post / progress.total_posts
            self.progress_bar.set(prog_value)
            self.progress_label.configure(
                text=f"{progress.current_post} / {progress.total_posts} posts"
            )
        
        # Update preview
        if progress.screenshot:
            self._update_preview(progress.screenshot)
        
        # Update detection info
        if progress.grounding_result:
            r = progress.grounding_result
            self.coord_value.configure(text=f"({r.x}, {r.y})")
            self.conf_value.configure(text=f"{r.confidence:.1%}")
            self.strat_value.configure(text=r.strategy_used)
        
        # Handle completion states
        if progress.state in (WorkflowState.COMPLETED, WorkflowState.ERROR, WorkflowState.STOPPED):
            self._on_workflow_finished()
    
    def _on_start(self) -> None:
        """Handle start button click."""
        if self._is_running:
            return
        
        self._log_message("Starting automation workflow...")
        
        # Update UI state
        self._is_running = True
        self.start_button.configure(state="disabled")
        self.stop_button.configure(state="normal")
        self.test_button.configure(state="disabled")
        self.progress_bar.set(0)
        
        # Create workflow
        self._workflow = AutomationWorkflow(
            target_description=self.target_entry.get(),
            target_text=self.text_entry.get(),
            num_posts=int(self.posts_var.get()),
            model_name=self.model_var.get()
        )
        
        # Set callbacks
        self._workflow.set_progress_callback(self._update_progress)
        self._workflow.set_log_callback(lambda msg: self.after(0, lambda: self._log_message(msg)))
        
        # Start workflow in thread
        self._workflow_thread = threading.Thread(target=self._run_workflow, daemon=True)
        self._workflow_thread.start()
    
    def _run_workflow(self) -> None:
        """Run the workflow in a background thread."""
        try:
            success = self._workflow.run()
            if success:
                self.after(0, lambda: self._log_message("Workflow completed successfully!"))
            else:
                self.after(0, lambda: self._log_message("Workflow finished with issues."))
        except Exception as e:
            self.after(0, lambda: self._log_message(f"Workflow error: {e}"))
        finally:
            self.after(0, self._on_workflow_finished)
    
    def _on_stop(self) -> None:
        """Handle stop button click."""
        if self._workflow:
            self._log_message("Stopping workflow...")
            self._workflow.stop()
    
    def _on_test(self) -> None:
        """Handle test grounding button click."""
        self._log_message("Testing visual grounding...")
        
        # Disable buttons during test
        self.start_button.configure(state="disabled")
        self.test_button.configure(state="disabled")
        
        # Run test in thread
        def run_test():
            try:
                workflow = AutomationWorkflow(
                    target_description=self.target_entry.get(),
                    target_text=self.text_entry.get(),
                    model_name=self.model_var.get()
                )
                workflow.set_log_callback(lambda msg: self.after(0, lambda: self._log_message(msg)))
                
                # Initialize and load model
                workflow.initialize()
                workflow.load_model()
                
                # Capture screenshot and detect theme
                from ..automation.desktop import DesktopController
                dc = DesktopController()
                dc.show_desktop()
                import time
                time.sleep(0.5)
                screenshot = dc.capture_screenshot()

                theme, lum = detect_desktop_theme(screenshot)
                self.after(
                    0,
                    lambda t=theme, l=lum: self.theme_value.configure(
                        text=f"{t.capitalize()} (lum={l:.0f})"
                    ),
                )

                # Detect all icons and populate the results panel
                all_icons = workflow.grounding_engine.ground_all_icons(screenshot)
                if all_icons:
                    self.after(
                        0,
                        lambda icons=all_icons: self.detection_panel.update_results(icons),
                    )
                    self.after(
                        0,
                        lambda n=len(all_icons): self._log_message(
                            f"Detected {n} icon(s) on desktop"
                        ),
                    )

                # Generate test screenshots
                paths = workflow.generate_test_screenshots()

                if paths:
                    self.after(0, lambda: self._log_message(f"Saved {len(paths)} annotated screenshot(s)"))

                    if workflow._last_screenshot:
                        self.after(0, lambda: self._update_preview(workflow._last_screenshot))

                    if workflow._last_grounding:
                        r = workflow._last_grounding
                        self.after(0, lambda: self.coord_value.configure(text=f"({r.x}, {r.y})"))
                        self.after(0, lambda: self.conf_value.configure(text=f"{r.confidence:.1%}"))
                        self.after(0, lambda: self.strat_value.configure(text=r.strategy_used))
                else:
                    self.after(0, lambda: self._log_message("No icon detected in test"))
                    
            except Exception as e:
                err_msg = str(e)  # Capture immediately to avoid closure issue
                self.after(0, lambda msg=err_msg: self._log_message(f"Test error: {msg}"))
            finally:
                self.after(0, lambda: self.start_button.configure(state="normal"))
                self.after(0, lambda: self.test_button.configure(state="normal"))
        
        threading.Thread(target=run_test, daemon=True).start()
    
    def _on_workflow_finished(self) -> None:
        """Handle workflow completion."""
        self._is_running = False
        self.start_button.configure(state="normal")
        self.stop_button.configure(state="disabled")
        self.test_button.configure(state="normal")
    
    def _on_close(self) -> None:
        """Handle window close."""
        if self._is_running and self._workflow:
            self._workflow.stop()
            time.sleep(0.5)
        
        self.destroy()


class DetectionResultsPanel(ctk.CTkFrame):
    """
    Shows all detected icons with labels, confidence bars, and coordinates.
    Populated after a grounding scan via update_results().
    """

    def __init__(self, parent, **kwargs):
        super().__init__(parent, **kwargs)
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        # Header
        header = ctk.CTkLabel(
            self,
            text="🗂️ Detected Icons",
            font=ctk.CTkFont(size=14, weight="bold"),
        )
        header.grid(row=0, column=0, padx=10, pady=(8, 4), sticky="w")

        # Scrollable container
        self._scroll = ctk.CTkScrollableFrame(self, height=160)
        self._scroll.grid(row=1, column=0, padx=8, pady=(0, 8), sticky="nsew")
        self._scroll.grid_columnconfigure(0, weight=3)
        self._scroll.grid_columnconfigure(1, weight=2)
        self._scroll.grid_columnconfigure(2, weight=2)

        # Column labels
        for col, text in enumerate(("Label", "Confidence", "Position")):
            ctk.CTkLabel(
                self._scroll,
                text=text,
                font=ctk.CTkFont(size=11, weight="bold"),
                text_color="#aaaaaa",
            ).grid(row=0, column=col, padx=4, pady=2, sticky="w")

        self._rows: list = []

    def update_results(self, icons: list) -> None:
        """
        Populate the panel with a list of icon dicts.

        Each dict must contain keys: ``label``, ``confidence``, ``x``, ``y``.
        """
        # Clear previous rows
        for widget in self._rows:
            widget.destroy()
        self._rows.clear()

        for i, icon in enumerate(icons, start=1):
            label_txt = icon.get("label", "?")[:22]
            conf = float(icon.get("confidence", 0.0))
            x, y = icon.get("x", 0), icon.get("y", 0)

            # Label
            lbl = ctk.CTkLabel(
                self._scroll,
                text=label_txt,
                font=ctk.CTkFont(size=11),
                anchor="w",
            )
            lbl.grid(row=i, column=0, padx=4, pady=2, sticky="w")

            # Confidence bar
            bar_frame = ctk.CTkFrame(self._scroll, fg_color="transparent")
            bar_frame.grid(row=i, column=1, padx=4, pady=2, sticky="ew")
            bar = ctk.CTkProgressBar(bar_frame, width=80, height=12)
            bar.set(min(conf, 1.0))
            bar.pack(side="left")
            ctk.CTkLabel(
                bar_frame,
                text=f" {conf:.0%}",
                font=ctk.CTkFont(size=10),
            ).pack(side="left")

            # Coordinates
            pos_lbl = ctk.CTkLabel(
                self._scroll,
                text=f"({x}, {y})",
                font=ctk.CTkFont(size=11),
            )
            pos_lbl.grid(row=i, column=2, padx=4, pady=2, sticky="w")

            self._rows.extend([lbl, bar_frame, pos_lbl])

    def clear(self) -> None:
        """Remove all result rows."""
        for widget in self._rows:
            widget.destroy()
        self._rows.clear()


def run_app() -> None:
    """Run the application."""
    app = AutomationApp()
    app.mainloop()
