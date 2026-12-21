"""
GUI module for Strick Analysis V1.2
"""

import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import pandas as pd
import logging
import os
from typing import Callable, Optional, Dict, Any
from PIL import Image, ImageTk
from config.settings import GUI_CONFIG, ANALYSIS_CONFIG
import threading
import time
import random

# Import new modules
from modules.notification_service import NotificationService
from modules.team_comparator import TeamComparator
from modules.performance_history import PerformanceHistory
from modules.export_service import ExportService
from modules.advanced_filters import AdvancedFilters
from modules.real_time_stats import RealTimeStats
from modules.real_data_provider import RealDataProvider
from modules.played_matches_filter import PlayedMatchesFilter

class LoadingSpinner:
    """A loading spinner widget for showing progress during operations"""
    
    def __init__(self, parent, size=20, color="#00ffff"):
        self.parent = parent
        self.size = size
        self.color = color
        self.is_spinning = False
        self.spinner_canvas: Optional[tk.Canvas] = None
        self.angle = 0
        self.spinner_id: Optional[str] = None
        
    def create_spinner(self):
        """Create the spinner canvas"""
        self.spinner_canvas = tk.Canvas(
            self.parent, 
            width=self.size, 
            height=self.size, 
            bg=self.parent.cget('bg'), 
            highlightthickness=0
        )
        return self.spinner_canvas
    
    def start(self):
        """Start the spinning animation"""
        if not self.is_spinning and self.spinner_canvas:
            self.is_spinning = True
            self._spin()
    
    def stop(self):
        """Stop the spinning animation"""
        self.is_spinning = False
        if self.spinner_id and self.spinner_canvas:
            self.spinner_canvas.after_cancel(self.spinner_id)
            self.spinner_id = None
    
    def _spin(self):
        """Perform the spinning animation"""
        if self.is_spinning and self.spinner_canvas:
            self.spinner_canvas.delete("all")
            
            # Draw spinner arc
            extent = 120  # Size of the arc
            start = self.angle % 360
            
            self.spinner_canvas.create_arc(
                2, 2, self.size-2, self.size-2,
                start=start, 
                extent=extent, 
                outline=self.color, 
                width=3, 
                style=tk.ARC
            )
            
            self.angle = (self.angle + 10) % 360
            if self.spinner_canvas:
                self.spinner_id = self.spinner_canvas.after(50, self._spin)

class SportButton:
    """A button with loading spinner and sport animation"""
    
    def __init__(self, parent, text, command, bg_color, fg_color, hover_color, glow_color):
        self.parent = parent
        self.original_text = text
        self.command = command
        self.bg_color = bg_color
        self.fg_color = fg_color
        self.hover_color = hover_color
        self.glow_color = glow_color
        self.is_loading = False
        
        # Sports to display during loading
        self.sports = ["⚽ Football", "🏀 Basketball", "🏊 Natation", "🎾 Tennis", "🏐 Volleyball", 
                      "⚾ Baseball", "🥎 Softball", "🏉 Rugby", "🏒 Hockey", "🥏 Frisbee",
                      "⛳ Golf", "🏹 Tir à l'arc", "🥊 Boxe", "🥋 Arts martiaux", "⛷️ Ski",
                      "🚴 Cyclisme", "🏃 Athlétisme", "🧗 Escalade", "🏄 Surf", "🏇 Hippisme"]
        
        # Create the 3D button with spinner
        self._create_3d_button()
        
    def _create_3d_button(self):
        """Create a 3D holographic button with enhanced quantum glow effects"""
        # Triple-layer glow frame for quantum effect
        self.outer_glow = tk.Frame(self.parent, bg=self.glow_color, bd=0)
        self.middle_glow = tk.Frame(self.outer_glow, bg="#ffffff", bd=0)
        self.inner_glow = tk.Frame(self.middle_glow, bg=self.glow_color, bd=0)
        
        self.middle_glow.pack(padx=1, pady=1)
        self.inner_glow.pack(padx=1, pady=1)
        
        # Button frame to hold text and spinner
        self.button_frame = tk.Frame(self.inner_glow, bg=self.bg_color)
        self.button_frame.pack(padx=1, pady=1)
        
        # Button text
        self.button_text = tk.Label(
            self.button_frame,
            text=self.original_text,
            bg=self.bg_color,
            fg=self.fg_color,
            font=("Tahoma", 8, "bold"),
            cursor="hand2"
        )
        self.button_text.pack(side="left", padx=2, pady=2)
        
        # Loading spinner (initially hidden)
        self.spinner = LoadingSpinner(self.button_frame, size=16, color=self.fg_color)
        self.spinner_widget = self.spinner.create_spinner()
        
        # Bind events
        self._bind_events()
        
        return self.outer_glow
    
    def _bind_events(self):
        """Bind hover events to the button"""
        def on_enter(e):
            if not self.is_loading:
                self.button_frame.config(bg=self.hover_color)
                self.button_text.config(bg=self.hover_color)
                self.outer_glow.config(bg="#ffff00")  # Yellow quantum flash
                self.middle_glow.config(bg=self.glow_color)
                # Schedule return to normal glow
                self.parent.after(100, lambda: self.outer_glow.config(bg=self.glow_color) if self.outer_glow.winfo_exists() else None)
        
        def on_leave(e):
            if not self.is_loading:
                self.button_frame.config(bg=self.bg_color)
                self.button_text.config(bg=self.bg_color)
                self.outer_glow.config(bg=self.glow_color)
                self.middle_glow.config(bg="#ffffff")
        
        # Bind to all components
        for widget in [self.button_text, self.button_frame, self.inner_glow, self.middle_glow, self.outer_glow]:
            widget.bind("<Enter>", on_enter)
            widget.bind("<Leave>", on_leave)
        
        # Bind click event
        self.button_text.bind("<Button-1>", self._on_click)
    
    def _on_click(self, event):
        """Handle button click"""
        if not self.is_loading:
            self.start_loading()
            # Run the command in a separate thread to avoid blocking the UI
            threading.Thread(target=self._run_command, daemon=True).start()
    
    def _run_command(self):
        """Run the button command in a separate thread"""
        try:
            self.command()
        except Exception as e:
            logging.error(f"Error in button command: {e}")
        finally:
            # Stop loading on the main thread
            if self.parent.winfo_exists():
                self.parent.after(0, self.stop_loading)
    
    def start_loading(self):
        """Start the loading animation"""
        if not self.is_loading:
            self.is_loading = True
            
            # Hide text and show spinner
            self.button_text.pack_forget()
            self.spinner_widget.pack(side="left", padx=2, pady=2)
            self.spinner.start()
            
            # Start sport animation
            self._animate_sports()
    
    def stop_loading(self):
        """Stop the loading animation"""
        if self.is_loading:
            self.is_loading = False
            
            # Stop spinner
            self.spinner.stop()
            
            # Show original text
            self.spinner_widget.pack_forget()
            self.button_text.config(text=self.original_text)
            self.button_text.pack(side="left", padx=2, pady=2)
    
    def _animate_sports(self):
        """Animate sports during loading"""
        if self.is_loading:
            # Select a random sport
            sport = random.choice(self.sports)
            self.button_text.config(text=sport)
            
            # Schedule next animation
            self.parent.after(500, self._animate_sports)
    
    def pack(self, **kwargs):
        """Pack the button"""
        self.outer_glow.pack(**kwargs)
    
    def grid(self, **kwargs):
        """Grid the button"""
        self.outer_glow.grid(**kwargs)
    
    def place(self, **kwargs):
        """Place the button"""
        self.outer_glow.place(**kwargs)

class StrickAnalysisGUI:
    """Main GUI application for Strick Analysis"""
    
    def __init__(self, analysis_callback: Callable[[], None]):
        """
        Initialize the GUI
        
        Args:
            analysis_callback (function): Function to call for running analysis
        """
        self.analysis_callback = analysis_callback
        self.root: Optional[tk.Tk] = None
        self.tree: Optional[ttk.Treeview] = None
        self.api_status_labels: Dict[str, Any] = {}
        self.api_frames: Dict[str, Any] = {}
        self.current_screen_size = "desktop"  # default
        self.block_played_matches = False  # New flag for blocking played matches
        self.notification_button = None  # Reference to the notification button
        
        # Initialize new services
        self.notification_service = NotificationService()
        self.team_comparator = TeamComparator()
        self.performance_history = PerformanceHistory()
        self.export_service = ExportService()
        self.advanced_filters = AdvancedFilters()
        self.real_time_stats = RealTimeStats()
        # Initialize data provider
        self.data_provider = RealDataProvider()
        
        self.setup_gui()
        # Notify user if settings created or migrated the CSV automatically
        try:
            self._show_csv_created_notice()
        except Exception:
            # Don't block GUI on any notification failure
            logging.debug("_show_csv_created_notice failed", exc_info=True)

        self._update_notification_button()  # Initialize notification button text

    def _show_csv_created_notice(self):
        """Show a popup to inform user if the CSV was auto-created or migrated."""
        try:
            # ANALYSIS_CONFIG may contain the csv_auto_created flag set by config/settings
            created = ANALYSIS_CONFIG.get("csv_auto_created", False)
            if created and self.root is not None:
                # Friendly info for the user
                message = (
                    "Un fichier CSV de résultats a été créé ou déplacé automatiquement dans le dossier 'data/'.\n\n"
                    "Chemin: {}\n\n"
                    "Vous pouvez déplacer votre ancien fichier CSV vers ce dossier si vous souhaitez le conserver."
                ).format(ANALYSIS_CONFIG.get("csv_filename"))
                # Use a non-blocking after to ensure the mainloop is running when showing
                self.root.after(200, lambda: messagebox.showinfo("CSV créé/migré", message))
                # Reset the flag so the message doesn't repeat on subsequent imports
                ANALYSIS_CONFIG["csv_auto_created"] = False
        except Exception as e:
            logging.debug(f"Failed to show CSV created notice: {e}")

    def _on_window_resize(self, event):
        """Handle window resize events for responsive design"""
        if self.root is None or not self.root.winfo_exists():
            return
            
        width = self.root.winfo_width()
        config = GUI_CONFIG["breakpoints"]
        
        # Determine current screen size
        if width <= config["mobile"]:
            new_size = "mobile"
        elif width <= config["tablet"]:
            new_size = "tablet"
        else:
            new_size = "desktop"
            
        # Only update if size changed
        if new_size != self.current_screen_size:
            self.current_screen_size = new_size
            self._update_ui_for_screen_size()
            
        # Update canvas scroll region after resize
        if self.root is not None:
            self.root.after(100, self._update_scroll_region)
    
    def _update_scroll_region(self, event=None):
        """Update the scroll region to encompass all widgets"""
        if hasattr(self, 'canvas'):
            self.canvas.configure(scrollregion=self.canvas.bbox("all"))
    
    def _update_ui_for_screen_size(self):
        """Update UI components based on current screen size"""
        if not hasattr(self, 'tree') or not self.tree:
            return
            
        config = GUI_CONFIG["responsive"][self.current_screen_size]
        
        # Update table columns
        self._update_table_columns(config["table_columns"])
        
        # Update fonts and spacing
        self._update_fonts_and_spacing(config)
    
    def _update_table_columns(self, visible_columns):
        """Show/hide table columns based on screen size"""
        if self.tree is None:
            return
            
        all_columns = ["home_team", "away_team", "match_date", "match_time", "season", "league", "prob_under_2_5", "prob_over_2_5", "prob_btts", "confidence", "bet", "analysis_status"]
        config = GUI_CONFIG["responsive"][self.current_screen_size]
        
        # Configure column visibility and width
        for col in all_columns:
            if col in visible_columns:
                width = config["column_widths"].get(col, 100)
                self.tree.column(col, stretch=tk.YES, width=width)
                # Update heading text
                if col == "home_team":
                    self.tree.heading(col, text="🏠 HOME_UNIT")
                elif col == "away_team":
                    self.tree.heading(col, text="✈️ AWAY_UNIT")
                else:
                    self.tree.heading(col, text=col.replace("_", " ").title())
            else:
                self.tree.column(col, stretch=tk.NO, width=0, minwidth=0)
    
    def _update_fonts_and_spacing(self, config):
        """Update fonts and spacing based on screen size"""
        # Remove references to non-existent header_label
        
        # Update table font
        style = ttk.Style()
        style.configure("Treeview", 
                       font=("Tahoma", 
                            config["font_sizes"]["p"]))
        
        # Update padding for widgets that exist
        for widget in [getattr(self, 'header_frame', None), 
                      getattr(self, 'stats_frame', None), 
                      getattr(self, 'api_frame', None)]:
            if widget and hasattr(widget, 'winfo_exists') and widget.winfo_exists():
                widget.pack_configure(padx=config["padding"], pady=config["padding"] // 2)
    
    def setup_gui(self):
        """Setup the main GUI window and components"""
        self.root = tk.Tk()
        self.root.title("Strick Analysis V1.2 - Football Betting Predictions")
        
        # Optimize window size for maximum match visibility
        screen_width = self.root.winfo_screenwidth()
        screen_height = self.root.winfo_screenheight()
        
        # Maximize window for optimal match results display
        width = min(1600, screen_width - 50)  # Maximized width for table visibility
        height = min(900, screen_height - 50)  # Maximized height for more matches
        x = (screen_width // 2) - (width // 2)
        y = (screen_height // 2) - (height // 2)
        
        self.root.geometry(f"{width}x{height}+{x}+{y}")
        self.root.minsize(1400, 800)  # Larger minimum size for match visibility
        self.root.configure(bg=GUI_CONFIG["colors"]["bg_dark"])
        
        # Create main components
        self._create_main_layout()
        self._create_futuristic_header()
        self._create_api_status_panel()
        self._create_stats_panel()
        self._create_filters_panel()
        self._create_futuristic_control_buttons()
        self._create_enhanced_results_table()
        self._create_footer_branding()  # Add footer with app branding
        self._setup_futuristic_style()
        
        # Bind mousewheel for Windows
        self.root.bind_all("<MouseWheel>", self._on_mousewheel)
        # Bind mousewheel for Linux
        self.root.bind_all("<Button-4>", self._on_mousewheel)
        self.root.bind_all("<Button-5>", self._on_mousewheel)
        
        # Start API status monitoring
        self._start_api_monitoring()
    
    def _create_main_layout(self):
        """Create the main layout structure"""
        # Main container
        self.main_frame = tk.Frame(self.root, bg=GUI_CONFIG["colors"]["bg_dark"])
        self.main_frame.pack(fill="both", expand=True)
        
        # Compact header frame to maximize match display area
        self.header_frame = tk.Frame(self.main_frame, bg=GUI_CONFIG["colors"]["bg_dark"])
        self.header_frame.pack(fill="x", padx=10, pady=3)  # Reduced padding to save space
        
        # Maximized results container for optimal match visibility
        self.results_container = tk.Frame(self.main_frame, bg=GUI_CONFIG["colors"]["bg_dark"])
        self.results_container.pack(fill="both", expand=True, padx=5, pady=2)  # Minimal padding to maximize space
        
        # Canvas and scrollbar for results
        self.canvas = tk.Canvas(
            self.results_container, 
            bg=GUI_CONFIG["colors"]["bg_dark"],
            highlightthickness=0
        )
        self.scrollbar = ttk.Scrollbar(
            self.results_container, 
            orient="vertical", 
            command=self.canvas.yview
        )
        
        self.scrollable_frame = tk.Frame(self.canvas, bg=GUI_CONFIG["colors"]["bg_dark"])
        
        # Configure scroll region
        self.scrollable_frame.bind(
            "<Configure>",
            lambda e: self.canvas.configure(
                scrollregion=self.canvas.bbox("all")
            )
        )
        
        # Create window in canvas
        self.canvas.create_window((0, 0), window=self.scrollable_frame, anchor="nw")
        self.canvas.configure(yscrollcommand=self.scrollbar.set)
        
        # Pack canvas and scrollbar
        self.canvas.pack(side="left", fill="both", expand=True)
        self.scrollbar.pack(side="right", fill="y")
    
    def _on_mousewheel(self, event):
        """Handle mousewheel scrolling"""
        try:
            # Only process if cursor is over the canvas
            if not self.canvas.winfo_containing(event.x_root, event.y_root):
                return
        except (KeyError, tk.TclError):
            # Ignore errors from winfo_containing (combobox popdowns, etc.)
            return
            
        if event.num == 4 or event.num == 5:
            # Linux
            delta = -1 if event.num == 4 else 1
            self.canvas.yview_scroll(delta, "units")
        else:
            # Windows/Mac - smoother scrolling
            delta = -1 * (event.delta // 40)  # Reduced scroll step for better control
            self.canvas.yview_scroll(delta, "units")
    
    def _create_futuristic_header(self):
        """Create ultra-futuristic header with advanced holographic effects"""
        # Compact header container to save vertical space
        header_container = tk.Frame(self.header_frame, bg="#000008", height=50)  # Reduced height
        header_container.pack(fill="x", pady=2)  # Minimal padding
        header_container.pack_propagate(False)
        
        # Simplified border for space efficiency
        outer_border = tk.Frame(header_container, bg="#00ffff", height=48)
        outer_border.pack(fill="x", padx=1, pady=1)
        
        inner_frame = tk.Frame(outer_border, bg="#000818", height=46)  # Simplified structure
        inner_frame.pack(fill="x", padx=1, pady=1)
        
        # Content frame with advanced cyberpunk styling
        content_frame = tk.Frame(inner_frame, bg="#000818")
        content_frame.pack(expand=True, fill="both")
        
        # Compact logo for space efficiency
        logo_frame = tk.Frame(content_frame, bg="#000818")
        logo_frame.pack(side="left", padx=5)
        
        # Single compact logo
        logo_main = tk.Label(
            logo_frame,
            text="⚡STRICK⚡",
            font=("Tahoma", 14, "bold"),  # Reduced font size
            bg="#000818",
            fg="#00ffff"
        )
        logo_main.pack()
        
        # Compact title section
        title_frame = tk.Frame(content_frame, bg="#000818")
        title_frame.pack(side="left", padx=10, expand=True)
        
        # Single compact title
        title_main = tk.Label(
            title_frame,
            text="STRICK ANALYSIS V1.2 - FOOTBALL PREDICTIONS",
            font=("Tahoma", 12, "bold"),  # Reduced font size
            bg="#000818",
            fg="#00ffcc"
        )
        title_main.pack()
        
        # Compact status display
        from datetime import datetime
        
        status_frame = tk.Frame(content_frame, bg="#000818")
        status_frame.pack(side="right", padx=5)
        
        # Single compact status line
        time_label = tk.Label(
            status_frame,
            text=f"⏰ {datetime.now().strftime('%H:%M:%S')}",
            font=("Tahoma", 10),  # Compact font
            bg="#000818",
            fg="#00aaff"
        )
        time_label.pack(anchor="e")
        
        # Start time update animation
        self._update_time_display(time_label)
    
    def _update_time_display(self, time_label):
        """Update time display every second with futuristic animation"""
        from datetime import datetime
        current_time = datetime.now().strftime('%H:%M:%S')
        if hasattr(time_label, 'config'):
            time_label.config(text=f"TIMESTAMP: {current_time}")
        # Schedule next update
        if self.root is not None:
            self.root.after(1000, lambda: self._update_time_display(time_label))
    
    def _create_3d_button(self, parent, text, command, bg_color, fg_color, hover_color, glow_color):
        """Create a 3D holographic button with enhanced quantum glow effects"""
        # Create a SportButton instead of the old 3D button
        sport_button = SportButton(parent, text, command, bg_color, fg_color, hover_color, glow_color)
        return sport_button

    def _create_futuristic_control_buttons(self):
        """Create enhanced control buttons with new features"""
        button_frame = tk.Frame(self.header_frame, bg="#0a0e1a")
        button_frame.pack(fill="x", padx=10, pady=8)
        
        # Simple border for efficiency
        inner_button_frame = tk.Frame(button_frame, bg="#000818")
        inner_button_frame.pack(fill="both", expand=True, padx=2, pady=2)
        
        # Compact status info
        self.auto_update_label = tk.Label(
            inner_button_frame,
            text="⚡ AUTO-UPDATE: ACTIVE | 100 MATCHES ⚡",
            font=("Tahoma", 9, "bold"),  # Reduced font
            bg="#000818",
            fg="#00ff00"
        )
        self.auto_update_label.pack(pady=2)  # Minimal padding
        
        # Button container for advanced 3D buttons
        btn_container = tk.Frame(inner_button_frame, bg="#000818")
        btn_container.pack()
        
        # Compact control buttons with loading spinner
        generate_btn = self._create_3d_button(
            btn_container,
            text="🚀 ANALYZE",
            command=self.run_and_display_analysis,
            bg_color="#006688",
            fg_color="#00ffff",
            hover_color="#0088aa",
            glow_color="#00ffff"
        )
        generate_btn.pack(side="left", padx=3)
        
        # Match Selection Button
        selection_btn = self._create_3d_button(
            btn_container,
            text="📊 100 MATCHES",
            command=self.expand_match_selection,
            bg_color="#440066",
            fg_color="#ff00ff",
            hover_color="#660088",
            glow_color="#ff00ff"
        )
        selection_btn.pack(side="left", padx=3)
        
        # Refresh Button
        refresh_btn = self._create_3d_button(
            btn_container,
            text="🔄 REFRESH",
            command=self.refresh_display,
            bg_color="#004400",
            fg_color="#00ff88",
            hover_color="#006600",
            glow_color="#00ff88"
        )
        refresh_btn.pack(side="left", padx=3)
        
        # Clear Button
        clear_btn = self._create_3d_button(
            btn_container,
            text="🗑️ CLEAR",
            command=self.clear_results,
            bg_color="#440000",
            fg_color="#ff4444",
            hover_color="#660000",
            glow_color="#ff4444"
        )
        clear_btn.pack(side="left", padx=3)
        
        # Daily AI Training Button
        train_btn = self._create_3d_button(
            btn_container,
            text="🧠 DAILY TRAIN",
            command=self.request_daily_training,
            bg_color="#664400",
            fg_color="#ffaa00",
            hover_color="#886600",
            glow_color="#ffaa00"
        )
        train_btn.pack(side="left", padx=3)
        
        # New buttons for enhanced features
        # Team Comparison Button
        compare_btn = self._create_3d_button(
            btn_container,
            text="🆚 COMPARE",
            command=self.open_team_comparison,
            bg_color="#880066",
            fg_color="#ff00ff",
            hover_color="#aa0088",
            glow_color="#ff00ff"
        )
        compare_btn.pack(side="left", padx=3)
        
        # Performance History Button
        perf_btn = self._create_3d_button(
            btn_container,
            text="📈 PERFORMANCE",
            command=self.open_performance_history,
            bg_color="#006600",
            fg_color="#00ff88",
            hover_color="#008800",
            glow_color="#00ff88"
        )
        perf_btn.pack(side="left", padx=3)
        
        # Export Button
        export_btn = self._create_3d_button(
            btn_container,
            text="📤 EXPORT",
            command=self.open_export_dialog,
            bg_color="#664400",
            fg_color="#ffaa00",
            hover_color="#886600",
            glow_color="#ffaa00"
        )
        export_btn.pack(side="left", padx=3)
        
        # Notifications Button
        self.notification_button = self._create_3d_button(
            btn_container,
            text="🔔 NOTIFICATIONS",
            command=self.open_notifications,
            bg_color="#004466",
            fg_color="#00aaff",
            hover_color="#006688",
            glow_color="#00aaff"
        )
        self.notification_button.pack(side="left", padx=3)

    def _update_notification_button(self):
        """Update the notification button text with the number of unread notifications"""
        try:
            unread_notifications = self.notification_service.get_unread_notifications()
            unread_count = len(unread_notifications)
            
            if self.notification_button is not None:
                if unread_count > 0:
                    button_text = f"🔔 NOTIFICATIONS ({unread_count})"
                    # Update button color to indicate unread notifications
                    if hasattr(self.notification_button, 'button_text') and self.notification_button.button_text:
                        self.notification_button.button_text.config(text=button_text)
                    if hasattr(self.notification_button, 'button_frame') and self.notification_button.button_frame:
                        self.notification_button.button_frame.config(bg="#0066aa")
                    if hasattr(self.notification_button, 'button_text') and self.notification_button.button_text:
                        self.notification_button.button_text.config(bg="#0066aa")
                    if hasattr(self.notification_button, 'outer_glow') and self.notification_button.outer_glow:
                        self.notification_button.outer_glow.config(bg="#00ffff")
                else:
                    button_text = "🔔 NOTIFICATIONS"
                    # Reset button color when no unread notifications
                    if hasattr(self.notification_button, 'button_text') and self.notification_button.button_text:
                        self.notification_button.button_text.config(text=button_text)
                    if hasattr(self.notification_button, 'button_frame') and self.notification_button.button_frame:
                        self.notification_button.button_frame.config(bg="#004466")
                    if hasattr(self.notification_button, 'button_text') and self.notification_button.button_text:
                        self.notification_button.button_text.config(bg="#004466")
                    if hasattr(self.notification_button, 'outer_glow') and self.notification_button.outer_glow:
                        self.notification_button.outer_glow.config(bg="#00aaff")
        except Exception as e:
            logging.error(f"Erreur lors de la mise à jour du bouton de notification: {e}")

    def open_notifications(self):
        """Open notifications dialog"""
        try:
            # Créer une fenêtre de dialogue pour les notifications
            notif_window = tk.Toplevel(self.root)
            notif_window.title("🔔 Notifications")
            notif_window.geometry("600x500")
            notif_window.configure(bg="#0a0e1a")
            
            # Ajouter des widgets pour les notifications
            title_label = tk.Label(
                notif_window,
                text="🔔 Centre de Notifications",
                font=("Tahoma", 16, "bold"),
                bg="#0a0e1a",
                fg="#00aaff"
            )
            title_label.pack(pady=20)
            
            # Frame pour les contrôles
            control_frame = tk.Frame(notif_window, bg="#0a0e1a")
            control_frame.pack(pady=10)
            
            # Bouton pour actualiser les notifications
            refresh_btn = tk.Button(
                control_frame,
                text="Actualiser",
                command=self._refresh_notifications,
                bg="#004466",
                fg="#00aaff",
                font=("Tahoma", 10, "bold"),
                relief="raised",
                bd=2,
                padx=15,
                pady=5,
                cursor="hand2"
            )
            refresh_btn.pack(side="left", padx=10)
            
            # Bouton pour effacer les notifications
            clear_btn = tk.Button(
                control_frame,
                text="Effacer Tout",
                command=self._clear_notifications,
                bg="#440000",
                fg="#ff4444",
                font=("Tahoma", 10, "bold"),
                relief="raised",
                bd=2,
                padx=15,
                pady=5,
                cursor="hand2"
            )
            clear_btn.pack(side="left", padx=10)
            
            # Zone de liste pour afficher les notifications
            notif_frame = tk.Frame(notif_window, bg="#0a0e1a")
            notif_frame.pack(pady=20, padx=20, fill="both", expand=True)
            
            # Liste des notifications
            self.notifications_listbox = tk.Listbox(
                notif_frame,
                font=("Tahoma", 10),
                bg="#1a1f2e",
                fg="#ffffff",
                selectbackground="#00aaff",
                selectforeground="#000000"
            )
            self.notifications_listbox.pack(side="left", fill="both", expand=True)
            
            # Barre de défilement
            notif_scrollbar = tk.Scrollbar(notif_frame, orient="vertical", command=self.notifications_listbox.yview)
            notif_scrollbar.pack(side="right", fill="y")
            self.notifications_listbox.config(yscrollcommand=notif_scrollbar.set)
            
            # Charger les notifications existantes
            self._refresh_notifications()
            
            # Update notification button after opening notifications
            if self.root is not None:
                self.root.after(100, self._update_notification_button)
            
        except Exception as e:
            logging.error(f"Erreur lors de l'ouverture du centre de notifications: {e}")
            self.show_status("[ERROR] Impossible d'ouvrir le centre de notifications")

    def open_export_dialog(self):
        """Open export dialog"""
        try:
            # Créer une fenêtre de dialogue pour l'export
            export_window = tk.Toplevel(self.root)
            export_window.title("📤 Export des Données")
            export_window.geometry("500x400")
            export_window.configure(bg="#0a0e1a")
            
            # Ajouter des widgets pour l'export
            title_label = tk.Label(
                export_window,
                text="📤 Export des Données d'Analyse",
                font=("Tahoma", 16, "bold"),
                bg="#0a0e1a",
                fg="#ffaa00"
            )
            title_label.pack(pady=20)
            
            # Frame pour les options d'export
            options_frame = tk.Frame(export_window, bg="#0a0e1a")
            options_frame.pack(pady=10, padx=20, fill="both", expand=True)
            
            # Label pour le format d'export
            format_label = tk.Label(
                options_frame,
                text="Sélectionnez le format d'export:",
                font=("Tahoma", 12),
                bg="#0a0e1a",
                fg="#ffffff"
            )
            format_label.pack(anchor="w", pady=(0, 10))
            
            # Variable pour le format d'export
            self.export_format = tk.StringVar(value="csv")
            
            # Boutons radio pour les formats d'export
            formats = [
                ("CSV (Compatible Excel)", "csv"),
                ("JSON (Pour développeurs)", "json"),
                ("PDF (Rapport imprimable)", "pdf")
            ]
            
            for text, value in formats:
                radio_btn = tk.Radiobutton(
                    options_frame,
                    text=text,
                    variable=self.export_format,
                    value=value,
                    bg="#0a0e1a",
                    fg="#ffffff",
                    selectcolor="#1a1f2e",
                    font=("Tahoma", 10),
                    anchor="w"
                )
                radio_btn.pack(anchor="w", pady=2)
            
            # Frame pour le statut de l'export
            status_frame = tk.Frame(export_window, bg="#0a0e1a")
            status_frame.pack(pady=20, padx=20, fill="x")
            
            # Label pour le statut de l'export
            self.export_status = tk.Label(
                status_frame,
                text="Prêt à exporter",
                font=("Tahoma", 10),
                bg="#0a0e1a",
                fg="#00ff88"
            )
            self.export_status.pack()
            
            # Frame pour les boutons d'action
            button_frame = tk.Frame(export_window, bg="#0a0e1a")
            button_frame.pack(pady=20)
            
            # Bouton pour effectuer l'export
            export_btn = tk.Button(
                button_frame,
                text="📤 EXPORTER",
                command=self._perform_export,
                bg="#664400",
                fg="#ffaa00",
                font=("Tahoma", 12, "bold"),
                relief="raised",
                bd=2,
                padx=20,
                pady=10,
                cursor="hand2"
            )
            export_btn.pack(side="left", padx=10)
            
            # Bouton pour fermer
            close_btn = tk.Button(
                button_frame,
                text="❌ FERMER",
                command=export_window.destroy,
                bg="#440000",
                fg="#ff4444",
                font=("Tahoma", 12, "bold"),
                relief="raised",
                bd=2,
                padx=20,
                pady=10,
                cursor="hand2"
            )
            close_btn.pack(side="left", padx=10)
            
        except Exception as e:
            logging.error(f"Erreur lors de l'ouverture du dialogue d'export: {e}")
            self.show_status("[ERROR] Impossible d'ouvrir le dialogue d'export")

    def _perform_export(self):
        """Perform the actual export"""
        try:
            format_selected = self.export_format.get()
            
            # Charger les données à exporter
            if not os.path.exists(ANALYSIS_CONFIG["csv_filename"]):
                self.export_status.config(text="Aucune donnée à exporter.", fg="#ff4444")
                return
            
            df = pd.read_csv(ANALYSIS_CONFIG["csv_filename"])
            data = df.to_dict('records')
            
            if not data:
                self.export_status.config(text="Aucune donnée à exporter.", fg="#ff4444")
                return
            
            # Effectuer l'export selon le format sélectionné
            filename = None
            try:
                if format_selected == "csv":
                    filename = self.export_service.export_to_csv(data)
                elif format_selected == "json":
                    filename = self.export_service.export_to_json(data)
                elif format_selected == "pdf":
                    filename = self.export_service.export_to_pdf(data)
                
                if filename:
                    self.export_status.config(text=f"Export réussi: {filename}", fg="#00ff88")
                    self.show_status(f"[EXPORT] Export réussi: {filename}")
                    
                    # Ouvrir automatiquement le fichier exporté
                    self._open_exported_file(filename)
                else:
                    error_msg = "Échec de l'export. Vérifiez que ReportLab est installé pour les exports PDF." if format_selected == "pdf" else "Échec de l'export."
                    self.export_status.config(text=error_msg, fg="#ff4444")
                    self.show_status(f"[EXPORT] {error_msg}")
                    
            except Exception as e:
                logging.error(f"Erreur lors de l'export: {e}")
                error_msg = f"Erreur lors de l'export: {str(e)}"
                self.export_status.config(text=error_msg, fg="#ff4444")
                self.show_status(f"[EXPORT] {error_msg}")
                
        except Exception as e:
            logging.error(f"Erreur lors de l'export: {e}")
            error_msg = f"Erreur lors de l'export: {str(e)}"
            self.export_status.config(text=error_msg, fg="#ff4444")
            self.show_status(f"[EXPORT] {error_msg}")

    def _open_exported_file(self, filepath):
        """Open the exported file automatically"""
        try:
            import subprocess
            import platform
            import os
            
            # Vérifier que le fichier existe
            if not os.path.exists(filepath):
                logging.warning(f"[EXPORT] Fichier non trouvé: {filepath}")
                return
            
            system = platform.system()
            
            if system == "Windows":
                # Sur Windows, utiliser start
                subprocess.run(["cmd", "/c", "start", "", filepath], shell=True)
            elif system == "Darwin":
                # Sur macOS, utiliser open
                subprocess.run(["open", filepath])
            else:
                # Sur Linux, utiliser xdg-open
                subprocess.run(["xdg-open", filepath])
                
        except Exception as e:
            logging.error(f"[EXPORT] Erreur lors de l'ouverture du fichier: {e}")
            # Ne pas afficher d'erreur à l'utilisateur car l'export a réussi

    def open_team_comparison(self):
        """Open team comparison dialog"""
        try:
            # Créer une fenêtre de dialogue pour la comparaison d'équipes
            compare_window = tk.Toplevel(self.root)
            compare_window.title("🆚 Comparaison d'Équipes")
            compare_window.geometry("600x500")
            compare_window.configure(bg="#0a0e1a")
            
            # Ajouter des widgets pour la comparaison
            title_label = tk.Label(
                compare_window,
                text="🆚 Comparaison d'Équipes",
                font=("Tahoma", 16, "bold"),
                bg="#0a0e1a",
                fg="#ff00ff"
            )
            title_label.pack(pady=20)
            
            # Frame pour les entrées d'équipes
            input_frame = tk.Frame(compare_window, bg="#0a0e1a")
            input_frame.pack(pady=10, padx=20, fill="x")
            
            # Entrée pour la première équipe
            team1_label = tk.Label(
                input_frame,
                text="Équipe 1:",
                font=("Tahoma", 12),
                bg="#0a0e1a",
                fg="#ffffff"
            )
            team1_label.pack(anchor="w")
            
            self.team1_entry = tk.Entry(
                input_frame,
                font=("Tahoma", 12),
                bg="#1a1f2e",
                fg="#ffffff",
                insertbackground="#ffffff"
            )
            self.team1_entry.pack(fill="x", pady=(5, 15))
            
            # Entrée pour la deuxième équipe
            team2_label = tk.Label(
                input_frame,
                text="Équipe 2:",
                font=("Tahoma", 12),
                bg="#0a0e1a",
                fg="#ffffff"
            )
            team2_label.pack(anchor="w")
            
            self.team2_entry = tk.Entry(
                input_frame,
                font=("Tahoma", 12),
                bg="#1a1f2e",
                fg="#ffffff",
                insertbackground="#ffffff"
            )
            self.team2_entry.pack(fill="x", pady=(5, 15))
            
            # Frame pour le bouton de comparaison
            button_frame = tk.Frame(compare_window, bg="#0a0e1a")
            button_frame.pack(pady=20)
            
            # Bouton pour effectuer la comparaison
            compare_btn = tk.Button(
                button_frame,
                text="🆚 COMPARER",
                command=self._perform_team_comparison,
                bg="#880066",
                fg="#ff00ff",
                font=("Tahoma", 12, "bold"),
                relief="raised",
                bd=2,
                padx=20,
                pady=10,
                cursor="hand2"
            )
            compare_btn.pack(side="left", padx=10)
            
            # Bouton pour fermer
            close_btn = tk.Button(
                button_frame,
                text="❌ FERMER",
                command=compare_window.destroy,
                bg="#440000",
                fg="#ff4444",
                font=("Tahoma", 12, "bold"),
                relief="raised",
                bd=2,
                padx=20,
                pady=10,
                cursor="hand2"
            )
            close_btn.pack(side="left", padx=10)
            
            # Zone de texte pour afficher les résultats
            result_frame = tk.Frame(compare_window, bg="#0a0e1a")
            result_frame.pack(pady=20, padx=20, fill="both", expand=True)
            
            # Text widget avec scrollbar pour les résultats
            self.compare_result_text = tk.Text(
                result_frame,
                font=("Consolas", 10),
                bg="#1a1f2e",
                fg="#ffffff",
                wrap=tk.WORD
            )
            self.compare_result_text.pack(side="left", fill="both", expand=True)
            
            compare_scrollbar = tk.Scrollbar(result_frame, orient="vertical", command=self.compare_result_text.yview)
            compare_scrollbar.pack(side="right", fill="y")
            self.compare_result_text.config(yscrollcommand=compare_scrollbar.set)
            
        except Exception as e:
            logging.error(f"Erreur lors de l'ouverture du dialogue de comparaison: {e}")
            self.show_status("[ERROR] Impossible d'ouvrir le dialogue de comparaison")

    def _perform_team_comparison(self):
        """Perform the actual team comparison"""
        try:
            team1 = self.team1_entry.get().strip()
            team2 = self.team2_entry.get().strip()
            
            if not team1 or not team2:
                self.compare_result_text.delete(1.0, tk.END)
                self.compare_result_text.insert(tk.END, "Veuillez entrer les noms des deux équipes.")
                return
            
            # Effectuer la comparaison
            comparison_result = self.team_comparator.compare_teams(team1, team2, self.data_provider)
            
            # Afficher les résultats
            self.compare_result_text.delete(1.0, tk.END)
            
            if "error" in comparison_result:
                self.compare_result_text.insert(tk.END, f"Erreur: {comparison_result['error']}")
            else:
                # Formater les résultats
                result_text = []
                result_text.append("=" * 70)
                result_text.append(f"🆚 COMPARAISON: {team1} vs {team2}")
                result_text.append("=" * 70)
                result_text.append("")
                
                # Statistiques des équipes
                result_text.append("📊 STATISTIQUES DES ÉQUIPES")
                result_text.append("-" * 50)
                
                team1_stats = comparison_result["teams"]["team1"]["stats"]
                team2_stats = comparison_result["teams"]["team2"]["stats"]
                
                result_text.append(f"{'Statistique':<25} {team1:<20} {team2:<20}")
                result_text.append("-" * 70)
                
                stats_to_show = [
                    ("Buts/match (marqués)", "avg_goals_scored"),
                    ("Buts/match (encaissés)", "avg_goals_conceded"),
                    ("Possession (%)", "possession"),
                    ("Tirs cadrés/match", "shots_on_target"),
                    ("Cartons jaunes/match", "yellow_cards"),
                    ("Cartons rouges/match", "red_cards"),
                    ("Expected Goals (xG)", "xG")
                ]
                
                for label, key in stats_to_show:
                    val1 = team1_stats.get(key, "N/A")
                    val2 = team2_stats.get(key, "N/A")
                    if isinstance(val1, float):
                        val1 = f"{val1:.2f}"
                    if isinstance(val2, float):
                        val2 = f"{val2:.2f}"
                    result_text.append(f"{label:<25} {str(val1):<20} {str(val2):<20}")
                
                result_text.append("")
                result_text.append("📈 ANALYSE COMPARATIVE")
                result_text.append("-" * 50)
                
                # Résultats de la comparaison
                comparison = comparison_result["comparison"]
                for key, value in comparison.items():
                    if key != "form_differences":
                        result_text.append(f"{key.replace('_', ' ').title()}: {value}")
                
                result_text.append("")
                result_text.append("🔮 ANALYSE PRÉDICTIVE")
                result_text.append("-" * 50)
                
                # Analyse prédictive
                predictive = comparison_result["predictive_analysis"]
                for key, value in predictive.items():
                    result_text.append(f"{key.replace('_', ' ').title()}: {value}")
                
                result_text.append("")
                result_text.append("=" * 70)
                
                self.compare_result_text.insert(tk.END, "\n".join(result_text))
                
        except Exception as e:
            logging.error(f"Erreur lors de la comparaison d'équipes: {e}")
            self.compare_result_text.delete(1.0, tk.END)
            self.compare_result_text.insert(tk.END, f"Erreur lors de la comparaison: {str(e)}")

    def open_performance_history(self):
        """Open performance history dialog"""
        try:
            # Créer une fenêtre de dialogue pour l'historique de performance
            history_window = tk.Toplevel(self.root)
            history_window.title("📈 Historique de Performance")
            history_window.geometry("600x500")
            history_window.configure(bg="#0a0e1a")
            
            # Ajouter des widgets pour l'historique
            title_label = tk.Label(
                history_window,
                text="📈 Historique de Performance",
                font=("Tahoma", 16, "bold"),
                bg="#0a0e1a",
                fg="#00ff88"
            )
            title_label.pack(pady=20)
            
            # Frame pour l'entrée de l'équipe
            input_frame = tk.Frame(history_window, bg="#0a0e1a")
            input_frame.pack(pady=10, padx=20, fill="x")
            
            # Entrée pour le nom de l'équipe
            team_label = tk.Label(
                input_frame,
                text="Nom de l'équipe:",
                font=("Tahoma", 12),
                bg="#0a0e1a",
                fg="#ffffff"
            )
            team_label.pack(anchor="w")
            
            self.team_history_entry = tk.Entry(
                input_frame,
                font=("Tahoma", 12),
                bg="#1a1f2e",
                fg="#ffffff",
                insertbackground="#ffffff"
            )
            self.team_history_entry.pack(fill="x", pady=(5, 15))
            
            # Frame pour les boutons
            button_frame = tk.Frame(history_window, bg="#0a0e1a")
            button_frame.pack(pady=20)
            
            # Bouton pour afficher l'historique
            show_btn = tk.Button(
                button_frame,
                text="📈 AFFICHER",
                command=self._show_performance_history,
                bg="#006600",
                fg="#00ff88",
                font=("Tahoma", 12, "bold"),
                relief="raised",
                bd=2,
                padx=20,
                pady=10,
                cursor="hand2"
            )
            show_btn.pack(side="left", padx=10)
            
            # Bouton pour fermer
            close_btn = tk.Button(
                button_frame,
                text="❌ FERMER",
                command=history_window.destroy,
                bg="#440000",
                fg="#ff4444",
                font=("Tahoma", 12, "bold"),
                relief="raised",
                bd=2,
                padx=20,
                pady=10,
                cursor="hand2"
            )
            close_btn.pack(side="left", padx=10)
            
            # Zone de texte pour afficher les résultats
            result_frame = tk.Frame(history_window, bg="#0a0e1a")
            result_frame.pack(pady=20, padx=20, fill="both", expand=True)
            
            # Text widget avec scrollbar pour les résultats
            self.history_result_text = tk.Text(
                result_frame,
                font=("Consolas", 10),
                bg="#1a1f2e",
                fg="#ffffff",
                wrap=tk.WORD
            )
            self.history_result_text.pack(side="left", fill="both", expand=True)
            
            history_scrollbar = tk.Scrollbar(result_frame, orient="vertical", command=self.history_result_text.yview)
            history_scrollbar.pack(side="right", fill="y")
            self.history_result_text.config(yscrollcommand=history_scrollbar.set)
            
        except Exception as e:
            logging.error(f"Erreur lors de l'ouverture du dialogue d'historique: {e}")
            self.show_status("[ERROR] Impossible d'ouvrir le dialogue d'historique")

    def _show_performance_history(self):
        """Show performance history for a team"""
        try:
            team_name = self.team_history_entry.get().strip()
            
            if not team_name:
                self.history_result_text.delete(1.0, tk.END)
                self.history_result_text.insert(tk.END, "Veuillez entrer le nom d'une équipe.")
                return
            
            # Récupérer l'historique de performance
            history_data = self.performance_history.get_team_history(team_name)
            
            # Afficher les résultats
            self.history_result_text.delete(1.0, tk.END)
            
            if not history_data:
                self.history_result_text.insert(tk.END, f"Aucune donnée disponible pour l'équipe {team_name}.")
                return
            
            # Formater les résultats
            result_text = []
            result_text.append("=" * 70)
            result_text.append(f"📈 HISTORIQUE DE PERFORMANCE: {team_name}")
            result_text.append("=" * 70)
            result_text.append("")
            
            # Statistiques générales
            stats = history_data["statistics"]
            result_text.append("📊 STATISTIQUES GÉNÉRALES")
            result_text.append("-" * 50)
            result_text.append(f"Matchs joués: {stats['total_matches']}")
            result_text.append(f"Victoires: {stats['wins']}")
            result_text.append(f"Nuls: {stats['draws']}")
            result_text.append(f"Défaites: {stats['losses']}")
            result_text.append(f"Clean sheets: {stats['clean_sheets']}")
            result_text.append(f"Buts marqués: {stats['goals_scored']}")
            result_text.append(f"Buts encaissés: {stats['goals_conceded']}")
            result_text.append("")
            
            # Métriques de performance
            metrics = history_data["performance_metrics"]
            result_text.append("📈 MÉTRIQUES DE PERFORMANCE")
            result_text.append("-" * 50)
            result_text.append(f"Taux de victoire: {metrics.get('win_rate', 0):.1f}%")
            result_text.append(f"Différence de buts: {metrics.get('goal_difference', 0):.1f}")
            result_text.append(f"Buts par match: {metrics.get('goals_per_match', 0):.2f}")
            result_text.append(f"Clean sheets (%): {metrics.get('clean_sheet_percentage', 0):.1f}%")
            result_text.append("")
            
            # Matchs récents
            recent_matches = history_data["recent_matches"]
            if recent_matches:
                result_text.append("📅 MATCHS RÉCENTS")
                result_text.append("-" * 50)
                result_text.append(f"{'Date':<12} {'Adversaire':<20} {'Résultat':<10} {'Score':<10}")
                result_text.append("-" * 60)
                
                for match in recent_matches[:10]:  # Afficher les 10 derniers matchs
                    date = match.get("date", "")[:10]  # Prendre seulement la date
                    opponent = match.get("opponent", "N/A")
                    result = match.get("result", "N/A")
                    score = match.get("score", "N/A")
                    result_text.append(f"{date:<12} {opponent:<20} {result:<10} {score:<10}")
            
            result_text.append("")
            result_text.append("=" * 70)
            
            self.history_result_text.insert(tk.END, "\n".join(result_text))
            
        except Exception as e:
            logging.error(f"Erreur lors de l'affichage de l'historique: {e}")
            self.history_result_text.delete(1.0, tk.END)
            self.history_result_text.insert(tk.END, f"Erreur lors de l'affichage de l'historique: {str(e)}")

    def _refresh_notifications(self):
        """Refresh notifications list"""
        try:
            # Effacer la liste actuelle
            self.notifications_listbox.delete(0, tk.END)
            
            # Charger les notifications depuis le service de notification
            unread_notifications = self.notification_service.get_unread_notifications()
            
            for notif in unread_notifications:
                # Format notification display
                notif_type = notif.get("type", "notification")
                timestamp = notif.get("timestamp", "")[:19]  # Take only date and time part
                if notif_type == "match_alert":
                    match = notif.get("match", {})
                    home_team = match.get("home_team", "Équipe inconnue")
                    away_team = match.get("away_team", "Équipe inconnue")
                    league = match.get("league", "Ligue inconnue")
                    reason = notif.get("reason", "")
                    display_text = f"🔔 {home_team} vs {away_team} ({league}) - {reason}"
                else:
                    display_text = f"🔔 Notification: {notif.get('reason', 'Notification système')}"
                
                self.notifications_listbox.insert(tk.END, display_text)
                
        except Exception as e:
            logging.error(f"Erreur lors de l'actualisation des notifications: {e}")

    def _clear_notifications(self):
        """Clear all notifications"""
        try:
            self.notifications_listbox.delete(0, tk.END)
            self.notification_service.clear_all_notifications()
            self._update_notification_button()  # Update button after clearing
        except Exception as e:
            logging.error(f"Erreur lors de l'effacement des notifications: {e}")

    def _load_logo(self, parent_frame):
        """Load and display logo if available"""
        try:
            # Try to load the user's logo image first
            logo_paths = ["assets/logo.png", "assets/logo.jpg", "assets/logo.svg"]
            logo_loaded = False
            
            for logo_path in logo_paths:
                if os.path.exists(logo_path):
                    try:
                        if logo_path.endswith('.svg'):
                            # SVG fallback - use styled text
                            logo_label = tk.Label(
                                parent_frame,
                                text="⚡",
                                font=("Arial", 32),
                                bg="#1a1f2e",
                                fg="#00d4ff"
                            )
                        else:
                            # Load PNG/JPG image
                            logo_image = Image.open(logo_path).resize((50, 50))
                            logo_photo = ImageTk.PhotoImage(logo_image)
                            logo_label = tk.Label(
                                parent_frame,
                                image=logo_photo,
                                bg="#1a1f2e"
                            )
                            # Keep reference to prevent garbage collection
                            setattr(logo_label, 'photo_ref', logo_photo)
                        
                        logo_label.pack(side="left", padx=10)
                        logo_loaded = True
                        break
                    except Exception as e:
                        logging.warning(f"Erreur chargement logo {logo_path}: {e}")
                        continue
            
            if not logo_loaded:
                # Fallback logo using STRICK text design
                logo_label = tk.Label(
                    parent_frame,
                    text="STRICK",
                    font=("Orbitron", 20, "bold"),
                    bg="#1a1f2e",
                    fg="#00ff88"
                )
                logo_label.pack(side="left", padx=10)
        except Exception as e:
            logging.warning(f"Impossible de charger le logo: {e}")
            # Simple text fallback
            logo_label = tk.Label(
                parent_frame,
                text="⚡",
                font=("Arial", 24),
                bg="#1a1f2e",
                fg="#00d4ff"
            )
            logo_label.pack(side="left", padx=10)
    
    def _create_stats_panel(self):
        """Create compact statistics panel with Strick Analysis branding"""
        stats_frame = tk.Frame(self.header_frame, bg="#0a0e1a")
        stats_frame.pack(fill="x", padx=10, pady=5)  # Reduced padding
        
        # Add Strick Analysis branding to stats section
        stats_title = tk.Label(
            stats_frame,
            text="📊 STRICK ANALYSIS v1.2- LIVE STATS",
            font=("Tahoma", 9, "bold"),
            bg="#0a0e1a",
            fg="#00d4ff"
        )
        stats_title.pack(pady=(0, 3))
        
        # Container for stats cards
        cards_frame = tk.Frame(stats_frame, bg="#0a0e1a")
        cards_frame.pack(fill="x")
        
        # Compact stats cards
        self.stats_cards = []
        stats_data = [
            ("Matchs", "0", "#00d4ff"),
            ("Confiance", "0.0", "#00ff88"),
            ("Paris", "0", "#ffdd00"),
            ("MAJ", "Jamais", "#ff4444")
        ]
        
        for i, (label, value, color) in enumerate(stats_data):
            card = tk.Frame(cards_frame, bg="#1a1f2e", relief="raised", bd=1)
            card.pack(side="left", fill="both", expand=True, padx=3)  # Reduced padding
            
            value_label = tk.Label(
                card,
                text=value,
                font=("Tahoma", 12, "bold"),  # Reduced from 18
                bg="#1a1f2e",
                fg=color
            )
            value_label.pack(pady=(5, 0))  # Reduced padding
            
            label_label = tk.Label(
                card,
                text=label,
                font=("Tahoma", 8),  # Reduced from 9
                bg="#1a1f2e",
                fg="#b0b8c8"
            )
            label_label.pack(pady=(0, 5))  # Reduced padding
            
            self.stats_cards.append((value_label, label_label))
    
    def _create_filters_panel(self):
        """Create compact filters panel for date, time and league"""
        filters_frame = tk.Frame(self.header_frame, bg="#1a1f2e")
        filters_frame.pack(fill="x", padx=10, pady=5)  # Reduced padding
        
        # Compact title
        title_label = tk.Label(
            filters_frame,
            text="🔍 FILTRES",
            font=("Tahoma", 10, "bold"),  # Reduced from 14
            bg="#1a1f2e",
            fg="#00d4ff"
        )
        title_label.pack(pady=(5, 8))  # Reduced padding
        
        # Compact filters container
        filters_container = tk.Frame(filters_frame, bg="#1a1f2e")
        filters_container.pack(fill="x", pady=(0, 5))  # Reduced padding
        
        # Compact date filter
        date_frame = tk.Frame(filters_container, bg="#1a1f2e")
        date_frame.pack(side="left", padx=5, fill="x", expand=True)  # Reduced padding
        
        tk.Label(
            date_frame,
            text="📅 Date:",
            font=("Tahoma", 8, "bold"),  # Reduced from 10
            bg="#1a1f2e",
            fg="#b0b8c8"
        ).pack(anchor="w")
        
        self.date_filter = ttk.Combobox(
            date_frame,
            values=["Toutes", "Matchs à venir", "Aujourd'hui", "Demain", "Cette semaine"],
            state="readonly",
            width=12  # Reduced from 15
        )
        self.date_filter.set("Matchs à venir")  # Default to upcoming matches
        self.date_filter.pack(pady=3, fill="x")  # Reduced padding
        
        # Compact time filter
        time_frame = tk.Frame(filters_container, bg="#1a1f2e")
        time_frame.pack(side="left", padx=5, fill="x", expand=True)  # Reduced padding
        
        tk.Label(
            time_frame,
            text="⏰ Heure:",
            font=("Tahoma", 8, "bold"),  # Reduced from 10
            bg="#1a1f2e",
            fg="#b0b8c8"
        ).pack(anchor="w")
        
        self.time_filter = ttk.Combobox(
            time_frame,
            values=["Toutes", "Matin (6h-12h)", "Après-midi (12h-18h)", "Soirée (18h-24h)"],
            state="readonly",
            width=15  # Reduced from 20
        )
        self.time_filter.set("Toutes")
        self.time_filter.pack(pady=3, fill="x")  # Reduced padding
        
        # Compact league filter
        league_frame = tk.Frame(filters_container, bg="#1a1f2e")
        league_frame.pack(side="left", padx=5, fill="x", expand=True)  # Reduced padding
        
        tk.Label(
            league_frame,
            text="🏆 Ligue:",
            font=("Tahoma", 8, "bold"),  # Reduced from 10
            bg="#1a1f2e",
            fg="#b0b8c8"
        ).pack(anchor="w")
        
        # Compact leagues list - Expanded with more leagues from ESPN
        leagues = [
            "Toutes", "Premier League", "La Liga", "Serie A", "Bundesliga", "Ligue 1",
            "Champions League", "Europa League", "MLS", "NWSL", "Primeira Liga", 
            "Süper Lig", "Jupiler Pro League", "Super League Greece", "Eredivisie", 
            "Swiss Super League", "Saudi Pro League", "Championship", "Ligue 2",
            "Israeli Premier League", "Ukrainian Premier League", "Croatian First League",
            "South African Premier Division", "Bulgarian First League"
        ]
        
        self.league_filter = ttk.Combobox(
            league_frame,
            values=leagues,
            state="readonly",
            width=12  # Reduced from 18
        )
        self.league_filter.set("Toutes")
        self.league_filter.pack(pady=3, fill="x")  # Reduced padding
        
        # Compact apply filters button
        filter_btn = tk.Button(
            filters_container,
            text="🔍 APPLIQUER",
            command=self.apply_filters,
            bg="#00ff88",
            fg="white",
            font=("Tahoma", 8, "bold"),  # Reduced from 10
            relief="flat",
            bd=0,
            padx=10,  # Reduced from 15
            pady=5,   # Reduced from 8
            cursor="hand2"
        )
        filter_btn.pack(side="right", padx=5, pady=10)  # Reduced padding
    
    def _create_api_status_panel(self):
        """Create compact API status indicators panel"""
        self.status_frame = tk.Frame(self.header_frame, bg="#1a1f2e")
        self.status_frame.pack(fill="x", padx=10, pady=3)  # Reduced padding
        
        # Compact title with Strick Analysis branding
        title_label = tk.Label(
            self.status_frame,
            text="🔌 STATUS DES SOURCES DE DONNÉES",
            font=("Tahoma", 8, "bold"),  # Reduced from 12
            bg="#1a1f2e",
            fg="#00d4ff"
        )
        title_label.pack(pady=(5, 3))  # Reduced padding
        
        # Compact status indicators container
        self.indicators_frame = tk.Frame(self.status_frame, bg="#1a1f2e")
        self.indicators_frame.pack(fill="x", pady=(0, 5))  # Reduced padding
        
        # API status indicators - Multiple sources now active
        apis = [
            ("Route2", "Route2"),
            ("Route3", "Route3"),
            ("Route4", "Route4"),
            ("Route5", "Route5"),
            ("Route6", "Route6"),
            ("Route7", "Route7"),
            ("Route8", "Route8")
        ]
        
        # Store frame references for show/hide functionality
        self.api_frames = {}
        
        for api_name, api_key in apis:
            api_frame = tk.Frame(self.indicators_frame, bg="#1a1f2e")
            api_frame.pack(side="left", padx=10, fill="x", expand=True)  # Reduced padding
            
            # Compact status indicator (name hidden for discretion)
            status_label = tk.Label(
                api_frame,
                text="🔴 Déconnecté",
                font=("Tahoma", 9, "bold"),  # Slightly larger for better visibility
                bg="#1a1f2e",
                fg="#ff4444"
            )
            status_label.pack(pady=1)  # Reduced padding
            
            self.api_status_labels[api_key] = status_label
            self.api_frames[api_key] = api_frame
    
    def _create_footer_branding(self):
        """Create footer with Strick Analysis branding"""
        # Footer container with cyberpunk styling
        footer_frame = tk.Frame(self.main_frame, bg="#0a0a0a", height=40)
        footer_frame.pack(fill="x", side="bottom", padx=15, pady=(5, 10))
        footer_frame.pack_propagate(False)
        
        # Holographic border for footer
        footer_border = tk.Frame(footer_frame, bg="#00ffff", height=38)
        footer_border.pack(fill="x", padx=1, pady=1)
        
        footer_inner = tk.Frame(footer_border, bg="#001122", height=36)
        footer_inner.pack(fill="x", padx=1, pady=1)
        
        # Footer content
        footer_content = tk.Frame(footer_inner, bg="#001122")
        footer_content.pack(expand=True, fill="both")
        
        # Left side - Application branding
        left_frame = tk.Frame(footer_content, bg="#001122")
        left_frame.pack(side="left", padx=10, pady=5)
        
        app_name_label = tk.Label(
            left_frame,
            text="⚡ STRICK ANALYSIS V1.2 ⚡",
            font=("Tahoma", 9, "bold"),
            bg="#001122",
            fg="#00ffff"
        )
        app_name_label.pack(side="left")
        
        # Right side - Copyright and status
        right_frame = tk.Frame(footer_content, bg="#001122")
        right_frame.pack(side="right", padx=10, pady=5)
        
        status_text = tk.Label(
            right_frame,
            text="© 2025 | FOOTBALL BETTING PREDICTIONS | QUANTUM ANALYSIS ACTIVE",
            font=("Tahoma", 7),
            bg="#001122",
            fg="#00ff88"
        )
        status_text.pack(side="right")
    
    def _create_control_buttons(self):
        """Create modern control buttons"""
        button_frame = tk.Frame(self.header_frame, bg="#0a0e1a")
        button_frame.pack(pady=15)
        
        # Auto-update status label
        self.auto_update_label = tk.Label(
            button_frame,
            text="🔄 Mise à jour automatique: Activée (toutes les 3 min)",
            font=("Roboto", 10),
            bg="#0a0e1a",
            fg="#00ff88"
        )
        self.auto_update_label.pack(pady=(0, 10))
        
        # Schedule info label
        schedule_label = tk.Label(
            button_frame,
            text="⏰ Analyse quotidienne: 8h30",
            font=("Roboto", 10),
            bg="#0a0e1a",
            fg="#ffaa00"
        )
        schedule_label.pack(pady=(0, 10))
        
        # Modern button style
        btn_style = {
            "font": ("Roboto", 11, "bold"),
            "relief": "flat",
            "bd": 0,
            "padx": 25,
            "pady": 12,
            "cursor": "hand2"
        }
        
        # Generate Analysis button (primary)
        generate_btn = tk.Button(
            button_frame,
            text="🚀 GÉNÉRER ANALYSE",
            command=self.run_and_display_analysis,
            bg="#00d4ff",
            fg="white",
            activebackground="#0099cc",
            **btn_style
        )
        generate_btn.pack(side="left", padx=8)
        
        # Refresh button
        refresh_btn = tk.Button(
            button_frame,
            text="🔄 ACTUALISER",
            command=self.refresh_display,
            bg="#00ff88",
            fg="white",
            activebackground="#00cc6a",
            **btn_style
        )
        refresh_btn.pack(side="left", padx=8)
        # Clear button
        clear_btn = tk.Button(
            button_frame,
            text="🗑️ EFFACER",
            command=self.clear_results,
            bg="#ff4444",
            fg="white",
            activebackground="#cc0000",
            **btn_style
        )
        clear_btn.pack(side="left", padx=8)
        
        # ESPN Expansion button
        espn_btn = tk.Button(
            button_frame,
            text="📡 ESPN EXPANSION",
            command=self.run_espn_expansion,
            bg="#ff6600",
            fg="white",
            activebackground="#cc4400",
            **btn_style
        )
        espn_btn.pack(side="left", padx=8)
        
        # New Dashboard button
        dashboard_btn = tk.Button(
            button_frame,
            text="📊 NEW DASHBOARD",
            command=self.switch_to_new_dashboard,
            bg="#9900ff",
            fg="white",
            activebackground="#7700cc",
            **btn_style
        )
        dashboard_btn.pack(side="left", padx=8)

    
    def _create_new_dashboard_style(self):
        """Create a new dashboard style with enhanced match cards"""
        # Remove existing table if it exists
        if hasattr(self, 'tree') and self.tree:
            self.tree.pack_forget()
        if hasattr(self, 'scrollable_frame'):
            for widget in self.scrollable_frame.winfo_children():
                widget.destroy()
        
        # Create new dashboard container
        self.dashboard_frame = tk.Frame(self.scrollable_frame, bg="#001122")
        self.dashboard_frame.pack(fill="both", expand=True, padx=10, pady=10)
        
        # Add title for new dashboard
        title_label = tk.Label(
            self.dashboard_frame,
            text="🎯 STRICK ANALYSIS DASHBOARD - MATCH PREDICTIONS",
            font=("Tahoma", 16, "bold"),
            bg="#001122",
            fg="#00ffff"
        )
        title_label.pack(pady=(10, 20))
        
        # Create scrollable frame for match cards
        self.match_cards_container = tk.Frame(self.dashboard_frame, bg="#001122")
        self.match_cards_container.pack(fill="both", expand=True)
        
        # Add scrollbar for match cards
        self.dashboard_canvas = tk.Canvas(self.match_cards_container, bg="#001122", highlightthickness=0)
        self.dashboard_scrollbar = ttk.Scrollbar(self.match_cards_container, orient="vertical", command=self.dashboard_canvas.yview)
        self.scrollable_cards_frame = tk.Frame(self.dashboard_canvas, bg="#001122")
        
        self.scrollable_cards_frame.bind(
            "<Configure>",
            lambda e: self.dashboard_canvas.configure(scrollregion=self.dashboard_canvas.bbox("all"))
        )
        
        self.dashboard_canvas.create_window((0, 0), window=self.scrollable_cards_frame, anchor="nw")
        self.dashboard_canvas.configure(yscrollcommand=self.dashboard_scrollbar.set)
        
        self.dashboard_canvas.pack(side="left", fill="both", expand=True)
        self.dashboard_scrollbar.pack(side="right", fill="y")
        
        # Bind mousewheel to new canvas
        self.dashboard_canvas.bind_all("<MouseWheel>", self._on_dashboard_mousewheel)
        
        # Load existing data if available
        self._load_dashboard_data()

    def _on_dashboard_mousewheel(self, event):
        """Handle mousewheel scrolling for dashboard"""
        try:
            if not self.dashboard_canvas.winfo_containing(event.x_root, event.y_root):
                return
        except (KeyError, tk.TclError):
            return
            
        if event.num == 4 or event.num == 5:
            delta = -1 if event.num == 4 else 1
            self.dashboard_canvas.yview_scroll(delta, "units")
        else:
            delta = -1 * (event.delta // 40)
            self.dashboard_canvas.yview_scroll(delta, "units")

    def _load_dashboard_data(self):
        """Load data into the new dashboard style"""
        try:
            # Load data from CSV file
            if os.path.exists(ANALYSIS_CONFIG["csv_filename"]):
                df = pd.read_csv(ANALYSIS_CONFIG["csv_filename"])
                df = PlayedMatchesFilter().filter_dataframe_exclude_played(df)
                
                # Sort by confidence in descending order
                df = df.sort_values(by="confidence", ascending=False)
                
                if not df.empty:
                    # Clear existing cards
                    for widget in self.scrollable_cards_frame.winfo_children():
                        widget.destroy()
                    
                    # Create match cards
                    for _, row in df.iterrows():
                        self._create_match_card(row)
                        
                    self.show_status(f"[DASHBOARD] Loaded {len(df)} matches in new dashboard style")
                else:
                    self._show_empty_dashboard()
            else:
                self._show_empty_dashboard()
        except Exception as e:
            logging.error(f"Error loading dashboard data: {e}")
            self.show_status(f"[ERROR] Dashboard load failed: {str(e)}")
            self._show_empty_dashboard()

    def _create_match_card(self, row):
        """Create a match card with the requested features"""
        # Create main card frame
        card_frame = tk.Frame(self.scrollable_cards_frame, bg="#0a0e1a", relief="raised", bd=2)
        card_frame.pack(fill="x", padx=10, pady=5)
        
        # Get match data
        home_team = str(row.get('home_team', 'N/A'))
        away_team = str(row.get('away_team', 'N/A'))
        match_date = str(row.get('match_date', 'TBD'))
        match_time = str(row.get('match_time', 'TBD'))
        league = str(row.get('league', 'Unknown'))
        confidence_val = row.get('confidence', 0)
        bet = str(row.get('bet', 'N/A'))
        analysis_status = str(row.get('analysis_status', 'N/A'))
        
        # Format date to include day of week
        try:
            from datetime import datetime
            date_obj = datetime.strptime(match_date, '%Y-%m-%d')
            day_of_week = date_obj.strftime('%A')
            formatted_date = f"{day_of_week}, {match_date}"
        except Exception:
            formatted_date = match_date
        
        # Determine confidence color
        if confidence_val >= 8.0:
            confidence_color = "#00ff88"  # Green for high confidence
            confidence_bg = "#003300"
        elif confidence_val >= 6.0:
            confidence_color = "#ffff00"  # Yellow for medium confidence
            confidence_bg = "#333300"
        elif confidence_val >= 4.0:
            confidence_color = "#ffaa00"  # Orange for low-medium confidence
            confidence_bg = "#332200"
        else:
            confidence_color = "#ff4444"  # Red for low confidence
            confidence_bg = "#330000"
        
        # Header with teams and league
        header_frame = tk.Frame(card_frame, bg="#1a1f2e")
        header_frame.pack(fill="x", padx=5, pady=5)
        
        # Home team
        home_label = tk.Label(
            header_frame,
            text=f"🏠 {home_team}",
            font=("Tahoma", 12, "bold"),
            bg="#1a1f2e",
            fg="#00d4ff"
        )
        home_label.pack(side="left", padx=5)
        
        # VS indicator
        vs_label = tk.Label(
            header_frame,
            text="VS",
            font=("Tahoma", 10, "bold"),
            bg="#1a1f2e",
            fg="#ffffff"
        )
        vs_label.pack(side="left", padx=10)
        
        # Away team
        away_label = tk.Label(
            header_frame,
            text=f"✈️ {away_team}",
            font=("Tahoma", 12, "bold"),
            bg="#1a1f2e",
            fg="#00d4ff"
        )
        away_label.pack(side="left", padx=5)
        
        # League (right aligned)
        league_label = tk.Label(
            header_frame,
            text=f"🏆 {league}",
            font=("Tahoma", 9),
            bg="#1a1f2e",
            fg="#00ffaa"
        )
        league_label.pack(side="right", padx=5)
        
        # Date and time
        datetime_frame = tk.Frame(card_frame, bg="#0a0e1a")
        datetime_frame.pack(fill="x", padx=10, pady=2)
        
        datetime_label = tk.Label(
            datetime_frame,
            text=f"📅 {formatted_date} ⏰ {match_time}",
            font=("Tahoma", 9),
            bg="#0a0e1a",
            fg="#b0b8c8"
        )
        datetime_label.pack(side="left")
        
        # Main content frame
        content_frame = tk.Frame(card_frame, bg="#0a0e1a")
        content_frame.pack(fill="x", padx=10, pady=5)
        
        # Left side - Predictive Analysis
        analysis_frame = tk.Frame(content_frame, bg="#0a0e1a")
        analysis_frame.pack(side="left", fill="both", expand=True)
        
        analysis_title = tk.Label(
            analysis_frame,
            text="📊 PREDICTIVE ANALYSIS",
            font=("Tahoma", 10, "bold"),
            bg="#0a0e1a",
            fg="#00d4ff"
        )
        analysis_title.pack(anchor="w")
        
        # Get probability values
        prob_under_val = row.get('prob_under_2_5', 0)
        prob_over_val = row.get('prob_over_2_5', 0)
        prob_btts_val = row.get('prob_btts', 0)
        
        # Format probabilities
        prob_under = f"{prob_under_val*100:.1f}%" if prob_under_val is not None and prob_under_val <= 1 else f"{prob_under_val:.1f}%" if prob_under_val is not None else "N/A"
        prob_over = f"{prob_over_val*100:.1f}%" if prob_over_val is not None and prob_over_val <= 1 else f"{prob_over_val:.1f}%" if prob_over_val is not None else "N/A"
        prob_btts = f"{prob_btts_val*100:.1f}%" if prob_btts_val is not None and prob_btts_val <= 1 else f"{prob_btts_val:.1f}%" if prob_btts_val is not None else "N/A"
        
        # Analysis details
        analysis_details = tk.Frame(analysis_frame, bg="#0a0e1a")
        analysis_details.pack(fill="x", pady=2)
        
        # Under 2.5
        under_frame = tk.Frame(analysis_details, bg="#0a0e1a")
        under_frame.pack(side="left", padx=5)
        under_label = tk.Label(
            under_frame,
            text=f"📉 Under 2.5: {prob_under}",
            font=("Tahoma", 8),
            bg="#0a0e1a",
            fg="#00ff88"
        )
        under_label.pack()
        
        # Over 2.5
        over_frame = tk.Frame(analysis_details, bg="#0a0e1a")
        over_frame.pack(side="left", padx=5)
        over_label = tk.Label(
            over_frame,
            text=f"📈 Over 2.5: {prob_over}",
            font=("Tahoma", 8),
            bg="#0a0e1a",
            fg="#ffaa00"
        )
        over_label.pack()
        
        # BTTS
        btts_frame = tk.Frame(analysis_details, bg="#0a0e1a")
        btts_frame.pack(side="left", padx=5)
        btts_label = tk.Label(
            btts_frame,
            text=f"⚽ BTTS: {prob_btts}",
            font=("Tahoma", 8),
            bg="#0a0e1a",
            fg="#00aaff"
        )
        btts_label.pack()
        
        # Right side - Q-Score and Bet
        right_frame = tk.Frame(content_frame, bg="#0a0e1a")
        right_frame.pack(side="right")
        
        # Q-Score with color coding
        qscore_frame = tk.Frame(right_frame, bg=confidence_bg, relief="raised", bd=1)
        qscore_frame.pack(pady=2)
        
        qscore_label = tk.Label(
            qscore_frame,
            text=f"🎯 Q-SCORE: {confidence_val:.1f}",
            font=("Tahoma", 10, "bold"),
            bg=confidence_bg,
            fg=confidence_color
        )
        qscore_label.pack(padx=5, pady=2)
        
        # Bet recommendation
        bet_frame = tk.Frame(right_frame, bg="#1a1f2e")
        bet_frame.pack(fill="x", pady=2)
        
        bet_label = tk.Label(
            bet_frame,
            text=f"💎 BET: {bet}",
            font=("Tahoma", 9, "bold"),
            bg="#1a1f2e",
            fg="#ffdd00"
        )
        bet_label.pack(padx=5, pady=2)
        
        # Status comment
        status_frame = tk.Frame(card_frame, bg="#001122", relief="sunken", bd=1)
        status_frame.pack(fill="x", padx=5, pady=5)
        
        status_label = tk.Label(
            status_frame,
            text=f"🔬 STATUS: {analysis_status}",
            font=("Tahoma", 8),
            bg="#001122",
            fg="#00ffaa"
        )
        status_label.pack(padx=5, pady=3)

    def _show_empty_dashboard(self):
        """Show empty dashboard message"""
        # Clear existing content
        for widget in self.scrollable_cards_frame.winfo_children():
            widget.destroy()
            
        empty_label = tk.Label(
            self.scrollable_cards_frame,
            text="📭 NO MATCH DATA AVAILABLE\nClick 'ANALYZE' to generate predictions",
            font=("Tahoma", 14, "bold"),
            bg="#001122",
            fg="#ff4444"
        )
        empty_label.pack(pady=50)

    def switch_to_new_dashboard(self):
        """Switch to the new dashboard style"""
        try:
            self.show_status("[DASHBOARD] Switching to new dashboard style...")
            
            # Hide existing table components
            if hasattr(self, 'tree') and self.tree:
                self.tree.pack_forget()
            
            # Create new dashboard
            self._create_new_dashboard_style()
            
            self.show_status("[DASHBOARD] Switched to new dashboard style")
        except Exception as e:
            logging.error(f"Error switching to new dashboard: {e}")
            self.show_status(f"[ERROR] Dashboard switch failed: {str(e)}")

    def _create_enhanced_results_table(self):
        """Create enhanced results table with futuristic styling and match details"""
        # Main container with cyberpunk border - expanded for better analysis display
        table_main_container = tk.Frame(self.scrollable_frame, bg="#0a0a0a")
        table_main_container.pack(fill="both", expand=True, pady=15)  # Increased padding for better spacing
        
        # Holographic border effect with expanded dimensions
        border_frame = tk.Frame(table_main_container, bg="#00ffff")
        border_frame.pack(fill="both", expand=True, padx=3, pady=3)  # Increased border for better definition
        
        table_container = tk.Frame(border_frame, bg="#001122")
        table_container.pack(fill="both", expand=True, padx=3, pady=3)  # Increased internal padding
        
        # Expanded status indicators for better visibility
        status_frame = tk.Frame(table_container, bg="#001122")
        status_frame.pack(fill="x", pady=(5, 8))  # Increased padding
        
        indicators = [
            ("NEURAL_NETWORK: ONLINE", "#00ff00"),
            ("QUANTUM_STATE: STABLE", "#00aaff"),
            ("PREDICTION_ENGINE: ACTIVE", "#ffaa00")
        ]
        
        for i, (text, color) in enumerate(indicators):
            indicator = tk.Label(
                status_frame,
                text=f"[{text}]",
                font=("Tahoma", 9, "bold"),  # Increased font size for better readability
                bg="#001122",
                fg=color
            )
            indicator.pack(side="left", padx=15)  # Increased padding for better spacing
        
        # Enhanced columns with match details including Over 2.5 Goals
        columns = [
            "home_team", "away_team", "match_date", "match_time", 
            "season", "league", "prob_under_2_5", "prob_over_2_5", "prob_btts", 
            "confidence", "bet", "analysis_status"
        ]
        
        # Maximized Treeview for optimal match visibility
        self.tree = ttk.Treeview(
            table_container,
            columns=columns,
            show="headings",
            height=25,  # Increased for more visible matches
            style="Cyberpunk.Treeview"
        )
        
        # Optimized column configuration for HOME_UNIT, AWAY_UNIT, and LEAGUE_NET visibility
        column_config = {
            "home_team": ("🏠 HOME_UNIT", 160),  # Enhanced for better team name visibility
            "away_team": ("✈️ AWAY_UNIT", 160),  # Enhanced for better team name visibility
            "match_date": ("📅 DATE", 100),
            "match_time": ("⏰ TIME", 90),
            "season": ("🏆 SEASON", 100),
            "league": ("🌟 LEAGUE_NET", 150),    # Updated to LEAGUE_NET as requested
            "prob_under_2_5": ("📉 U2.5", 80),
            "prob_over_2_5": ("📈 O2.5", 80),
            "prob_btts": ("⚽ BTTS", 80),
            "confidence": ("🎯 Q_SCORE", 90),
            "bet": ("💎 BET", 120),
            "analysis_status": ("🔬 STATUS", 130)
        }
        
        for col in columns:
            heading, width = column_config.get(col, (col, 100))
            self.tree.heading(col, text=heading)
            self.tree.column(col, width=width, anchor="center")
        

        
        # Scrollbars with futuristic styling
        v_scrollbar = ttk.Scrollbar(table_container, orient="vertical", command=self.tree.yview, style="Cyberpunk.Vertical.TScrollbar")
        
        self.tree.configure(yscrollcommand=v_scrollbar.set)
        
        # Pack table and scrollbar
        self.tree.pack(side="left", fill="both", expand=True)
        v_scrollbar.pack(side="right", fill="y")
        

        

    
    def _setup_futuristic_style(self):
        """Setup futuristic cyberpunk theme styling"""
        style = ttk.Style()
        style.theme_use("clam")
        
        # Configure expanded Cyberpunk Treeview for better readability
        style.configure(
            "Cyberpunk.Treeview",
            background="#001122",
            foreground="#00ffaa",
            rowheight=30,  # Increased for better text visibility
            fieldbackground="#001122",
            font=("Tahoma", 9, "bold"),  # Increased font size for better readability
            borderwidth=2,
            relief="raised"
        )
        
        # Configure expanded Cyberpunk Treeview headings for better visibility
        style.configure(
            "Cyberpunk.Treeview.Heading",
            background="#003366",
            foreground="#00ffff",
            font=("Tahoma", 9, "bold"),  # Increased font size for better heading visibility
            borderwidth=3,  # Restored border width for better definition
            relief="raised",
            anchor="center"
        )
        
        # Configure selection and hover effects
        style.map(
            'Cyberpunk.Treeview',
            background=[('selected', '#0066aa'), ('focus', '#004488')],
            foreground=[('selected', '#ffffff'), ('focus', '#ffffff')]
        )
        
        # Expanded confidence level tags with holographic effects for better visibility
        if self.tree is not None:
            self.tree.tag_configure("optimal", background="#003300", foreground="#00ff88", font=("Tahoma", 9, "bold"))  # Increased font
            self.tree.tag_configure("stable", background="#333300", foreground="#ffff00", font=("Tahoma", 9, "bold"))  # Increased font
            self.tree.tag_configure("unstable", background="#330000", foreground="#ff4444", font=("Tahoma", 9, "bold"))  # Increased font
            self.tree.tag_configure("critical", background="#440000", foreground="#ff0000", font=("Tahoma", 9, "bold"))  # Increased font
        
        # Configure Cyberpunk scrollbars
        style.configure(
            "Cyberpunk.Vertical.TScrollbar",
            background="#001122",
            troughcolor="#000811",
            borderwidth=2,
            arrowcolor="#00ffff",
            darkcolor="#001122",
            lightcolor="#003344"
        )
        
        style.configure(
            "Cyberpunk.Horizontal.TScrollbar",
            background="#001122",
            troughcolor="#000811",
            borderwidth=2,
            arrowcolor="#00ffff",
            darkcolor="#001122",
            lightcolor="#003344"
        )
    
    def run_and_display_analysis(self):
        """Run quantum analysis and display results"""
        try:
            # Show loading message with futuristic styling
            self.show_status("[QUANTUM_SCAN] Initializing ESPN data retrieval...")
            if self.root is not None:
                self.root.update()
            
            # Run analysis
            self.analysis_callback()
            
            # Refresh display with ESPN data
            self.refresh_display()
            
            # Update status
            self.show_status("[ANALYSIS_COMPLETE] ESPN data analysis finished")
            
        except Exception as e:
            logging.error(f"Erreur lors de l'analyse: {e}")
            self.show_status(f"[ERROR] Analysis failed: {str(e)}")
            if self.root is not None:
                messagebox.showerror("Erreur", f"Échec de l'analyse: {str(e)}")

    # Méthode supprimée - le blocage des matchs joués est maintenant toujours actif
    
    def refresh_display(self):
        """Refresh the display with current data, applying filters if needed"""
        try:
            # Load current data
            df = pd.read_csv(ANALYSIS_CONFIG["csv_filename"])
            
            # Always apply played matches filter
            played_filter = PlayedMatchesFilter()
            df = played_filter.filter_dataframe_exclude_played(df)
            logging.info(f"[GUI] Applied played matches filter, {len(df)} matches remaining")
            
            # Clear existing items if tree exists
            if self.tree is not None:
                for item in self.tree.get_children():
                    self.tree.delete(item)
            
            # Display data in treeview
            if not df.empty and self.tree is not None:
                for _, row in df.iterrows():
                    # Extract data with safe defaults
                    home_team = str(row.get('home_team', 'N/A'))
                    away_team = str(row.get('away_team', 'N/A'))
                    match_date = str(row.get('match_date', 'TBD'))
                    match_time = str(row.get('match_time', 'TBD'))
                    season = str(row.get('season', 'N/A'))
                    league = str(row.get('league', 'Unknown'))
                    prob_under = float(row.get('prob_under_2_5', 0.0) or 0.0)
                    prob_over = float(row.get('prob_over_2_5', 0.0) or 0.0)
                    prob_btts = float(row.get('prob_btts', 0.0) or 0.0)
                    confidence = float(row.get('confidence', 0.0) or 0.0)
                    bet = str(row.get('bet', 'N/A'))
                    analysis_status = str(row.get('analysis_status', 'N/A'))
                    
                    # Insert row into treeview
                    item_id = self.tree.insert("", "end", values=(
                        home_team,
                        away_team,
                        match_date,
                        match_time,
                        season,
                        league,
                        f"{prob_under:.2f}",
                        f"{prob_over:.2f}",
                        f"{prob_btts:.2f}",
                        f"{confidence:.1f}",
                        bet,
                        analysis_status
                    ))
                    
                    # Apply color coding based on confidence
                    if confidence is not None:
                        if confidence >= 8.0:
                            self.tree.item(item_id, tags=("optimal",))
                        elif confidence >= 5.0:
                            self.tree.item(item_id, tags=("stable",))
                        else:
                            self.tree.item(item_id, tags=("unstable",))
                    else:
                        self.tree.item(item_id, tags=("unstable",))
            
            # Update stats
            self._update_stats_cards(df)
            
            # Update API status to show ESPN is active
            if "Route2" in self.api_status_labels:
                self.api_status_labels["Route2"].config(
                    text="🟢 Connecté (ESPN)",
                    fg="#00ff00"
                )
            
            self.show_status(f"[DISPLAY_REFRESH] {len(df)} matches displayed")
        except Exception as e:
            logging.error(f"Erreur lors du rafraîchissement: {e}")
            self.show_status(f"[ERROR] Refresh failed: {str(e)}")

    def clear_results(self):
        """Purge all results from the quantum matrix"""
        # Check if we're in dashboard mode
        if hasattr(self, 'dashboard_frame') and self.dashboard_frame.winfo_exists():
            # Clear dashboard
            for widget in self.scrollable_cards_frame.winfo_children():
                widget.destroy()
            self._show_empty_dashboard()
            self.show_status("[PURGED] Dashboard cleared")
            return
        
        if self.tree is not None:
            for item in self.tree.get_children():
                self.tree.delete(item)
        self.show_status("[PURGED] Quantum matrix cleared")
    
    def expand_match_selection(self):
        """Expand match selection to 100 matches using quantum expansion system"""
        try:
            self.show_status("[QUANTUM_EXPANSION] Initializing 100-match neural expansion...")
            if self.root is not None:
                self.root.update()
            
            # Import the data provider and analyzer
            from modules.real_data_provider import RealDataProvider
            from modules.analyzer import MatchAnalyzer
            
            data_provider = RealDataProvider()
            analyzer = MatchAnalyzer()
            
            # Get 100 matches from expanded system
            matches = data_provider.expand_matches(100)
            
            if not matches:
                self.show_status("[EXPANSION_ERROR] No matches retrieved from quantum expansion")
                return
            
            self.show_status(f"[EXPANSION_SUCCESS] Retrieved {len(matches)} matches for quantum analysis")
            
            # Run enhanced analysis on 100 matches
            results = analyzer.analyze_100_upcoming_matches_with_criteria(matches, data_provider)
            
            if not results:
                self.show_status("[ANALYSIS_ERROR] No quantum analysis results generated")
                return
            
            # Save results
            import pandas as pd
            df = pd.DataFrame(results).sort_values(by="confidence", ascending=False)
            from config.settings import ANALYSIS_CONFIG
            df.to_csv(ANALYSIS_CONFIG["csv_filename"], index=False)
            
            # Display results
            self.refresh_display()
            
            # Enhanced stats for 100-match expansion
            under_eligible = len([r for r in results if r.get('under_2_5_eligible', False)])
            over_eligible = len([r for r in results if r.get('over_2_5_eligible', False)])
            btts_eligible = len([r for r in results if r.get('btts_eligible', False)])
            high_confidence = len([r for r in results if r['confidence'] >= 7.0])
            
            self.show_status(f"[QUANTUM_COMPLETE] ⚡ 100 MATCHES ANALYZED ⚡ | Under2.5: {under_eligible} | Over2.5: {over_eligible} | BTTS: {btts_eligible} | High-Conf: {high_confidence}")
            
        except Exception as e:
            error_msg = f"Quantum expansion error: {e}"
            logging.error(error_msg)
            self.show_status(f"[EXPANSION_ERROR] {error_msg}")
    
    def request_daily_training(self):
        """Request daily AI training for the ML models"""
        try:
            self.show_status("[AI_TRAINING] Initializing daily AI training...")
            if self.root is not None:
                self.root.update()
            
            # Import required modules
            from modules.analyzer import MatchAnalyzer
            from modules.real_data_provider import RealDataProvider
            
            # Initialize components
            analyzer = MatchAnalyzer()
            data_provider = RealDataProvider()
            
            # Check if ML is enabled
            if not hasattr(analyzer, 'ml_enabled') or not analyzer.ml_enabled:
                self.show_status("[AI_TRAINING] ML models are not enabled")
                if self.root is not None:
                    messagebox.showinfo("AI Training", "ML models are not enabled in this configuration.\n\nIMPORTANT: Training must focus on analytical precision and expected results, not emotional or sentimental factors.")
                return
            
            # Show training in progress message
            self.show_status("[AI_TRAINING] Collecting match data for training...")
            if self.root is not None:
                self.root.update()
            
            # Get match data for training (using a larger dataset for better training)
            matches = data_provider.expand_matches(200)  # Get more matches for training
            
            if not matches:
                self.show_status("[AI_TRAINING_ERROR] No match data available for training")
                if self.root is not None:
                    messagebox.showwarning("AI Training", "No match data available for training.\n\nIMPORTANT: Training must focus on analytical precision and expected results, not emotional or sentimental factors.")
                return
            
            self.show_status(f"[AI_TRAINING] Training ML models with {len(matches)} matches...")
            if self.root is not None:
                self.root.update()
            
            # Train ML models
            if analyzer.ml_models:
                try:
                    # INSTRUCTION IMPORTANTE: L'entraînement doit se concentrer sur la précision analytique
                    # et les résultats escomptés, sans tenir compte des émotions ou des sentiments.
                    # L'objectif est d'améliorer la précision des prédictions basées sur les données objectives.
                    analyzer.ml_models.train_models(matches)
                    self.show_status("[AI_TRAINING_SUCCESS] Daily AI training completed successfully")
                    if self.root is not None:
                        messagebox.showinfo("AI Training", f"Daily AI training completed successfully with {len(matches)} matches!\n\n🎯 OBJECTIF DE L'ENTRAÎNEMENT:\n• FOCUS sur la précision analytique et les résultats escomptés\n• Éviter les facteurs émotionnels ou sentimentaux\n• Améliorer les prédictions basées sur les données objectives")
                except Exception as e:
                    logging.error(f"AI training failed: {e}")
                    self.show_status(f"[AI_TRAINING_ERROR] Training failed: {str(e)}")
                    if self.root is not None:
                        messagebox.showerror("AI Training Error", f"Training failed: {str(e)}\n\nIMPORTANT: Training must focus on analytical precision and expected results, not emotional or sentimental factors.")
            else:
                self.show_status("[AI_TRAINING_ERROR] No ML models available for training")
                if self.root is not None:
                    messagebox.showerror("AI Training Error", "No ML models available for training.\n\nIMPORTANT: Training must focus on analytical precision and expected results, not emotional or sentimental factors.")
                    
        except Exception as e:
            logging.error(f"Error during AI training request: {e}")
            self.show_status(f"[AI_TRAINING_ERROR] {str(e)}")
            if self.root is not None:
                messagebox.showerror("AI Training Error", f"Error during training: {str(e)}\n\nIMPORTANT: Training must focus on analytical precision and expected results, not emotional or sentimental factors.")
    
    def run_espn_expansion(self):
        """Run ESPN expansion to get 20 matches and analyze them"""
        try:
            self.show_status("[ESPN_EXPANSION] Initializing ESPN data retrieval...")
            if self.root is not None:
                self.root.update()
            
            # Import the data provider
            from modules.real_data_provider import RealDataProvider
            data_provider = RealDataProvider()
            
            # Get 20 matches from ESPN expansion
            matches = data_provider.expand_matches(20)
            
            if not matches:
                self.show_status("[ESPN_ERROR] No matches retrieved from ESPN")
                return
            
            self.show_status(f"[ESPN_SUCCESS] Retrieved {len(matches)} matches from ESPN")
            
            # Run analysis on ESPN matches
            from modules.analyzer import MatchAnalyzer
            analyzer = MatchAnalyzer()
            
            # Analyze matches
            results = analyzer.select_high_confidence_matches(matches, None)
            
            if not results:
                self.show_status("[ANALYSIS_ERROR] No analysis results generated")
                return
            
            # Save results
            import pandas as pd
            df = pd.DataFrame(results).sort_values(by="confidence", ascending=False)
            from config.settings import ANALYSIS_CONFIG
            df.to_csv(ANALYSIS_CONFIG["csv_filename"], index=False)
            
            # Display results
            self.refresh_display()
            
            self.show_status(f"[ESPN_COMPLETE] Successfully analyzed {len(results)} ESPN matches")
            
        except Exception as e:
            error_msg = f"ESPN expansion error: {e}"
            logging.error(error_msg)
            self.show_status(f"[ESPN_ERROR] {error_msg}")
    
    def show_status(self, message):
        """Show status message with cyberpunk styling"""

        logging.info(f"Status: {message}")
        print(f"[SYSTEM] {message}")  # Console output with system prefix
    
    def _update_stats_cards(self, df):
        """Update statistics cards with current data"""
        try:
            from datetime import datetime
            
            total_matches = len(df)
            avg_confidence = df['confidence'].mean() if not df.empty else 0
            recommended_bets = len(df[df['confidence'] > 6]) if not df.empty else 0
            last_update = datetime.now().strftime('%H:%M')
            
            stats_values = [
                str(total_matches),
                f"{avg_confidence:.1f}",
                str(recommended_bets),
                last_update
            ]
            
            for i, value in enumerate(stats_values):
                if i < len(self.stats_cards):
                    self.stats_cards[i][0].config(text=value)
                    
        except Exception as e:
            logging.error(f"Erreur mise à jour stats: {e}")
    

    

    
    def apply_filters(self):
        """Apply filters to the displayed results"""
        try:
            # Load results from CSV and ensure it's a DataFrame
            csv_path = ANALYSIS_CONFIG["csv_filename"]
            df = pd.read_csv(csv_path)
            df = PlayedMatchesFilter().filter_dataframe_exclude_played(df)
            
            # Sort by confidence in descending order (as it was before)
            df = df.sort_values(by="confidence", ascending=False)
            
            if not isinstance(df, pd.DataFrame):
                self.show_status("⚠️ Invalid data format")
                return
            
            if df.empty:
                self.show_status("⚠️ Aucune donnée à filtrer")
                return
            
            # Get filter values
            date_filter = self.date_filter.get()
            time_filter = self.time_filter.get()
            league_filter = self.league_filter.get()
            
            # Apply date filter with weekly matches support
            if date_filter != "Toutes":
                from datetime import datetime, timedelta
                from modules.weekly_match_filter import WeeklyMatchFilter
                
                today = datetime.now().date()
                
                if date_filter == "Matchs à venir":
                    # Filter for weekly matches only
                    weekly_filter = WeeklyMatchFilter()
                    df_filtered = weekly_filter.filter_dataframe_weekly(df)
                    df = df_filtered
                    logging.info(f"[GUI_FILTER] Applied weekly matches filter: {len(df)} matches remaining")
                elif date_filter == "Aujourd'hui":
                    df = df[df['match_date'].str.contains(today.strftime('%Y-%m-%d'), na=False)]
                elif date_filter == "Demain":
                    tomorrow = today + timedelta(days=1)
                    df = df[df['match_date'].str.contains(tomorrow.strftime('%Y-%m-%d'), na=False)]
                elif date_filter == "Cette semaine":
                    week_end = today + timedelta(days=7)
                    df = df[df['match_date'] >= today.strftime('%Y-%m-%d')]
                    df = df[df['match_date'] <= week_end.strftime('%Y-%m-%d')]
            
            # Apply time filter with safe DataFrame operations
            if time_filter != "Toutes":
                try:
                    # Ensure we're working with a DataFrame
                    if not isinstance(df, pd.DataFrame):
                        logging.warning("df is not a DataFrame, skipping time filter")
                        return
                    
                    # Create a mask for time filtering
                    time_mask = pd.Series([True] * len(df), index=df.index)
                    
                    # Check if match_time column exists
                    if 'match_time' in df.columns:
                        match_time_series = df['match_time']
                        
                        for idx in match_time_series.index:
                            time_str = match_time_series.loc[idx]
                            if pd.isna(time_str) or time_str == 'TBD':
                                continue
                            try:
                                # Extract hour from time string
                                import re
                                hour_match = re.search(r'(\d+)', str(time_str))
                                if hour_match:
                                    hour = int(hour_match.group(1))
                                    
                                    if time_filter == "Matin (6h-12h)":
                                        time_mask.loc[idx] = 6 <= hour <= 11
                                    elif time_filter == "Après-midi (12h-18h)":
                                        time_mask.loc[idx] = 12 <= hour <= 17
                                    elif time_filter == "Soirée (18h-24h)":
                                        time_mask.loc[idx] = 18 <= hour <= 23
                                    else:
                                        time_mask.loc[idx] = False
                                else:
                                    time_mask.loc[idx] = False
                            except (ValueError, IndexError, AttributeError):
                                time_mask.loc[idx] = False
                    
                    df = df[time_mask]
                except Exception as e:
                    logging.warning(f"Time filter error: {e}")
            
            # Apply league filter with safe DataFrame operations
            if league_filter != "Toutes" and isinstance(df, pd.DataFrame) and 'league' in df.columns:
                df = df[df['league'].astype(str).str.contains(league_filter, case=False, na=False)]
            
            # Clear existing items
            if self.tree is not None:
                for item in self.tree.get_children():
                    self.tree.delete(item)
            
                # Add filtered items with safe DataFrame operations
                if isinstance(df, pd.DataFrame):
                    for idx, row in df.iterrows():
                        confidence_val = row.get('confidence', 0)
                        
                        # Determine color tag based on confidence
                        if confidence_val is not None:
                            if confidence_val > 8:
                                tag = "optimal"
                            elif confidence_val > 5:
                                tag = "stable"
                            else:
                                tag = "unstable"
                        else:
                            tag = "unstable"
                    
                        # Get league value with proper handling
                        league_value = row.get('league', 'Unknown')
                        league_display = league_value.upper() if league_value else 'Unknown'
                        
                        # Format display values with percentages including Over 2.5 and safe operations
                        prob_under = row.get('prob_under_2_5', 0)
                        prob_over = row.get('prob_over_2_5', 0)
                        prob_btts = row.get('prob_btts', 0)
                        
                        # Safe percentage calculations - convert to percentages
                        if prob_under is not None and prob_under <= 1:
                            prob_under_str = f"{prob_under*100:.1f}%"
                        elif prob_under is not None:
                            prob_under_str = f"{prob_under:.1f}%"
                        else:
                            prob_under_str = "N/A"
                            
                        if prob_over is not None and prob_over <= 1:
                            prob_over_str = f"{prob_over*100:.1f}%"
                        elif prob_over is not None:
                            prob_over_str = f"{prob_over:.1f}%"
                        else:
                            prob_over_str = "N/A"
                            
                        if prob_btts is not None and prob_btts <= 1:
                            prob_btts_str = f"{prob_btts*100:.1f}%"
                        elif prob_btts is not None:
                            prob_btts_str = f"{prob_btts:.1f}%"
                        else:
                            prob_btts_str = "N/A"
                        
                        # Get team values with proper handling and emojis for better visualization
                        home_team = str(row.get('home_team', 'N/A'))
                        away_team = str(row.get('away_team', 'N/A'))
                        
                        # Add emojis to team names for better visualization
                        home_team_display = f"🏠 {home_team}"  # House emoji for home team
                        away_team_display = f"✈️ {away_team}"   # Airplane emoji for away team
                        
                        confidence_display = f"{confidence_val:.1f}" if confidence_val is not None else "N/A"
                        
                        # Enhanced display with clear league information and emojis
                        display_values = [
                            home_team_display,  # HOME_UNIT - first column (.Table_TD:first-child) with house emoji
                            away_team_display,  # AWAY_UNIT - second column (.Table_TD:nth-child(2)) with airplane emoji
                            row.get('match_date', 'TBD'),
                            row.get('match_time', 'TBD'),
                            row.get('season', '2025-2026'),
                            f"🏆 {league_display}",  # LEAGUE_NET - sixth column (.Table_TD:nth-child(6)) with trophy emoji
                            prob_under_str,
                            prob_over_str,  # NEW: Over 2.5 Goals
                            prob_btts_str,
                            confidence_display,
                            row.get('bet', 'N/A'),
                            row.get('analysis_status', 'N/A')
                        ]
                        
                        item_id = self.tree.insert("", "end", values=display_values, tags=(tag,))
                        
                        # Apply color coding based on confidence (same as in refresh_display)
                        if confidence_val is not None:
                            if confidence_val >= 8.0:
                                self.tree.item(item_id, tags=("optimal",))
                            elif confidence_val >= 5.0:
                                self.tree.item(item_id, tags=("stable",))
                            else:
                                self.tree.item(item_id, tags=("unstable",))
                
        except Exception as e:
            logging.error(f"Erreur mise à jour tableau: {e}")
    
    def _start_api_monitoring(self):
        """Start monitoring API status"""
        self._check_api_status()
        # Schedule next check in 30 seconds
        if self.root is not None:
            self.root.after(30000, self._start_api_monitoring)
    
    def _check_api_status(self):
        """Check status of all APIs"""
        import threading
        
        def check_apis():
            try:
                from modules.real_data_provider import RealDataProvider
                provider = RealDataProvider()
                
                # Check all active providers
                
                # Check ESPN
                if hasattr(provider, 'espn_scraper') and provider.espn_scraper:
                    try:
                        # Test ESPN scraper by getting a small number of matches
                        test_matches = provider.espn_scraper.expand_matches(5)
                        if test_matches:
                            self._update_api_status("Route2", True)  # ESPN is Route2
                        else:
                            self._update_api_status("Route2", False)
                    except Exception:
                        self._update_api_status("Route2", False)
                else:
                    self._update_api_status("Route2", False)
                
                # Check Ruedesjoueurs
                if hasattr(provider, 'ruedesjoueurs_provider') and provider.ruedesjoueurs_provider:
                    try:
                        test_matches = provider.ruedesjoueurs_provider.get_today_matches()
                        if test_matches:
                            self._update_api_status("Route3", True)  # Ruedesjoueurs is Route3
                        else:
                            self._update_api_status("Route3", False)
                    except Exception:
                        self._update_api_status("Route3", False)
                else:
                    self._update_api_status("Route3", False)
                
                # Check Betmines
                if hasattr(provider, 'betmines_provider') and provider.betmines_provider:
                    try:
                        test_matches = provider.betmines_provider.get_today_matches()
                        if test_matches:
                            self._update_api_status("Route4", True)  # Betmines is Route4
                        else:
                            self._update_api_status("Route4", False)
                    except Exception:
                        self._update_api_status("Route4", False)
                else:
                    self._update_api_status("Route4", False)
                
                # Check JogosDeHoje
                if hasattr(provider, 'jogosdehoje_provider') and provider.jogosdehoje_provider:
                    try:
                        test_matches = provider.jogosdehoje_provider.get_today_matches()
                        if test_matches:
                            self._update_api_status("Route5", True)  # JogosDeHoje is Route5
                        else:
                            self._update_api_status("Route5", False)
                    except Exception:
                        self._update_api_status("Route5", False)
                else:
                    self._update_api_status("Route5", False)
                
                # Check WhoScored
                if hasattr(provider, 'whoscored_provider') and provider.whoscored_provider:
                    try:
                        test_matches = provider.whoscored_provider.get_today_matches()
                        if test_matches:
                            self._update_api_status("Route6", True)  # WhoScored is Route6
                        else:
                            self._update_api_status("Route6", False)
                    except Exception:
                        self._update_api_status("Route6", False)
                else:
                    self._update_api_status("Route6", False)
                
                # Check MeritPredict
                if hasattr(provider, 'meritpredict_provider') and provider.meritpredict_provider:
                    try:
                        test_matches = provider.meritpredict_provider.get_today_matches()
                        if test_matches:
                            self._update_api_status("Route7", True)  # MeritPredict is Route7
                        else:
                            self._update_api_status("Route7", False)
                    except Exception:
                        self._update_api_status("Route7", False)
                else:
                    self._update_api_status("Route7", False)
                
                # Check BSMSummit
                if hasattr(provider, 'bsmsummit_provider') and provider.bsmsummit_provider:
                    try:
                        test_matches = provider.bsmsummit_provider.get_today_matches()
                        if test_matches:
                            self._update_api_status("Route8", True)  # BSMSummit is Route8
                        else:
                            self._update_api_status("Route8", False)
                    except Exception:
                        self._update_api_status("Route8", False)
                else:
                    self._update_api_status("Route8", False)
                    
            except Exception as e:
                logging.error(f"Error checking API status: {e}")
        
        # Run in separate thread to avoid blocking GUI
        threading.Thread(target=check_apis, daemon=True).start()
    
    def _update_api_status(self, api_key, is_connected):
        """Update API status indicator and show/hide panel based on connection status"""
        if api_key in self.api_status_labels:
            label = self.api_status_labels[api_key]
            if is_connected:
                label.config(text="🟢 Connecté", fg="#00ff88")
                # Show the panel for connected sources
                if api_key in self.api_frames:
                    self.api_frames[api_key].pack(side="left", padx=10, fill="x", expand=True)
            else:
                label.config(text="🔴 Déconnecté", fg="#ff4444")
                # Hide the panel for disconnected sources
                if api_key in self.api_frames:
                    self.api_frames[api_key].pack_forget()
    
    def run(self):
        """Start the GUI application"""
        if self.root is None:
            logging.error("GUI root not initialized")
            return
            
        try:
            self.root.mainloop()
        except KeyboardInterrupt:
            logging.info("Application fermée par l'utilisateur")
        except Exception as e:
            logging.error(f"Erreur GUI: {e}")
            raise
