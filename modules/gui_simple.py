"""
Simple GUI module for Strick Analysis V.1.0
"""

import tkinter as tk
from tkinter import ttk, messagebox
import pandas as pd
import logging
import os
from typing import Callable, Optional
from config.settings import GUI_CONFIG, ANALYSIS_CONFIG


class StrickAnalysisGUI:
    """Simple GUI application for Strick Analysis"""
    
    def __init__(self, analysis_callback: Callable[[], None]):
        """
        Initialize the GUI
        
        Args:
            analysis_callback (function): Function to call for running analysis
        """
        self.analysis_callback = analysis_callback
        self.root: Optional[tk.Tk] = None
        self.tree: Optional[ttk.Treeview] = None
        self.setup_gui()
    
    def setup_gui(self):
        """Setup the main GUI window and components"""
        self.root = tk.Tk()
        self.root.title("Strick Analysis V.1.0")
        
        # Set window size and position
        screen_width = self.root.winfo_screenwidth()
        screen_height = self.root.winfo_screenheight()
        width = min(1200, screen_width - 100)
        height = min(800, screen_height - 100)
        x = (screen_width // 2) - (width // 2)
        y = (screen_height // 2) - (height // 2)
        
        self.root.geometry(f"{width}x{height}+{x}+{y}")
        self.root.minsize(800, 600)
        self.root.configure(bg="#0a0e1a")
        
        # Create components
        self._create_header()
        self._create_api_status()
        self._create_control_buttons()
        self._create_results_table()
        self._setup_style()
        
        logging.info("[OK] GUI initialisé avec succès")
    
    def _create_header(self):
        """Create header with title"""
        header_frame = tk.Frame(self.root, bg="#0a0e1a")
        header_frame.pack(fill="x", padx=20, pady=20)
        
        # Title
        title_label = tk.Label(
            header_frame,
            text="STRICK ANALYSIS V.1.0",
            font=("Arial", 24, "bold"),
            bg="#0a0e1a",
            fg="#00d4ff"
        )
        title_label.pack()
        
        # Subtitle
        subtitle_label = tk.Label(
            header_frame,
            text="Football Betting Analysis System",
            font=("Arial", 12),
            bg="#0a0e1a",
            fg="#b0b8c8"
        )
        subtitle_label.pack(pady=(5, 0))
    
    def _create_api_status(self):
        """Create API status panel"""
        status_frame = tk.Frame(self.root, bg="#0a0e1a")
        status_frame.pack(fill="x", padx=20, pady=10)
        
        # Status label
        status_label = tk.Label(
            status_frame,
            text="[INFO] Statut des APIs: Génération de données activée (mode démo)",
            font=("Arial", 10),
            bg="#0a0e1a",
            fg="#ffdd00"
        )
        status_label.pack()
    
    def _create_control_buttons(self):
        """Create control buttons"""
        button_frame = tk.Frame(self.root, bg="#0a0e1a")
        button_frame.pack(pady=20)
        
        # Generate Analysis button
        generate_btn = tk.Button(
            button_frame,
            text="🚀 GÉNÉRER ANALYSE",
            command=self.run_and_display_analysis,
            bg="#00d4ff",
            fg="white",
            font=("Arial", 12, "bold"),
            relief="flat",
            padx=25,
            pady=12,
            cursor="hand2"
        )
        generate_btn.pack(side="left", padx=10)
        
        # Refresh button
        refresh_btn = tk.Button(
            button_frame,
            text="🔄 ACTUALISER",
            command=self.refresh_display,
            bg="#00ff88",
            fg="white",
            font=("Arial", 12, "bold"),
            relief="flat",
            padx=25,
            pady=12,
            cursor="hand2"
        )
        refresh_btn.pack(side="left", padx=10)
        
        # Clear button
        clear_btn = tk.Button(
            button_frame,
            text="🗑️ EFFACER",
            command=self.clear_results,
            bg="#ff4444",
            fg="white",
            font=("Arial", 12, "bold"),
            relief="flat",
            padx=25,
            pady=12,
            cursor="hand2"
        )
        clear_btn.pack(side="left", padx=10)
    
    def _create_results_table(self):
        """Create results table"""
        # Container for table
        table_frame = tk.Frame(self.root, bg="#0a0e1a")
        table_frame.pack(fill="both", expand=True, padx=20, pady=(0, 20))
        
        # Table header
        header_label = tk.Label(
            table_frame,
            text="📊 RÉSULTATS DE L'ANALYSE",
            font=("Arial", 16, "bold"),
            bg="#0a0e1a",
            fg="#00d4ff"
        )
        header_label.pack(pady=(0, 15))
        
        # Define columns
        columns = [
            "home_team", "away_team", "league", 
            "prob_under_2_5", "prob_btts", "confidence", "bet"
        ]
        
        # Create Treeview
        self.tree = ttk.Treeview(
            table_frame,
            columns=columns,
            show="headings",
            height=15
        )
        
        # Configure columns
        column_config = {
            "home_team": ("🏠 Domicile", 140),
            "away_team": ("✈️ Extérieur", 140),
            "league": ("🏆 Ligue", 120),
            "prob_under_2_5": ("📉 Under 2.5", 100),
            "prob_btts": ("⚽ BTTS", 90),
            "confidence": ("🎯 Confiance", 100),
            "bet": ("💰 Pari", 100)
        }
        
        for col in columns:
            heading, width = column_config.get(col, (col, 100))
            self.tree.heading(col, text=heading)
            self.tree.column(col, width=width, anchor="center")
        
        # Scrollbar
        scrollbar = ttk.Scrollbar(table_frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)
        
        # Pack table and scrollbar
        self.tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
    
    def _setup_style(self):
        """Setup styling for the GUI"""
        style = ttk.Style()
        style.theme_use("clam")
        
        # Configure Treeview
        style.configure(
            "Treeview",
            background="#2a3441",
            foreground="#ffffff",
            rowheight=30,
            fieldbackground="#2a3441",
            font=("Arial", 10),
            borderwidth=0
        )
        
        # Configure Treeview headings
        style.configure(
            "Treeview.Heading",
            background="#00d4ff",
            foreground="white",
            font=("Arial", 10, "bold"),
            borderwidth=1,
            relief="solid"
        )
        
        # Configure selection
        style.map(
            'Treeview',
            background=[('selected', '#0099cc')],
            foreground=[('selected', 'white')]
        )
        
        # Configure tags for confidence levels
        if self.tree is not None:
            self.tree.tag_configure("high", background="#1a4d3a", foreground="#00ff88")
            self.tree.tag_configure("medium", background="#4d3d1a", foreground="#ffdd00")
            self.tree.tag_configure("low", background="#4d1a1a", foreground="#ff4444")
    
    def run_and_display_analysis(self):
        """Run analysis and display results"""
        try:
            # Show loading message
            self.show_status("[PROGRESS] Analyse en cours...")
            if self.root is not None:
                self.root.update()
            
            # Run analysis
            self.analysis_callback()
            
            # Display results
            self.refresh_display()
            
            self.show_status("[OK] Analyse terminée avec succès")
            
        except Exception as e:
            error_msg = f"Erreur lors de l'analyse: {e}"
            logging.error(error_msg)
            messagebox.showerror("Erreur", error_msg)
            self.show_status("[ERROR] Erreur lors de l'analyse")
    
    def refresh_display(self):
        """Refresh the display with latest results"""
        if self.tree is None:
            return
            
        try:
            # Load results from CSV
            df = pd.read_csv(ANALYSIS_CONFIG["csv_filename"])
            
            # Clear existing items
            if self.tree is not None:
                for item in self.tree.get_children():
                    self.tree.delete(item)
            
            # Add new items
            for _, row in df.iterrows():
                confidence = row.get('confidence', 0)
                
                # Determine color tag based on confidence
                if confidence is not None and confidence > 8:
                    tag = "high"
                elif confidence is not None and confidence > 5:
                    tag = "medium"
                else:
                    tag = "low"
                
                # Format display values
                prob_under = row.get('prob_under_2_5', 0)
                prob_btts = row.get('prob_btts', 0)
                
                # Safe formatting with null checks
                if prob_under is not None and prob_under <= 1:
                    prob_under_str = f"{prob_under*100:.1f}%"
                elif prob_under is not None:
                    prob_under_str = f"{prob_under:.1f}%"
                else:
                    prob_under_str = "N/A"
                    
                if prob_btts is not None and prob_btts <= 1:
                    prob_btts_str = f"{prob_btts*100:.1f}%"
                elif prob_btts is not None:
                    prob_btts_str = f"{prob_btts:.1f}%"
                else:
                    prob_btts_str = "N/A"
                
                display_values = [
                    row.get('home_team', 'N/A'),
                    row.get('away_team', 'N/A'),
                    row.get('league', 'Unknown'),
                    prob_under_str,
                    prob_btts_str,
                    f"{confidence:.1f}" if confidence is not None else "N/A",
                    row.get('bet', 'N/A')
                ]
                
                # Insert row if tree exists
                if self.tree is not None:
                    self.tree.insert("", "end", values=display_values, tags=(tag,))
            
            self.show_status(f"[OK] Affichage de {len(df)} résultats")
            
        except FileNotFoundError:
            self.show_status("[WARNING] Aucun résultat disponible - Lancez une analyse")
        except Exception as e:
            error_msg = f"Erreur affichage: {e}"
            logging.error(error_msg)
            self.show_status("[ERROR] Erreur affichage")
    
    def clear_results(self):
        """Clear all results from the table"""
        if self.tree is not None:
            for item in self.tree.get_children():
                self.tree.delete(item)
        self.show_status("[CLEAR] Résultats effacés")
    
    def show_status(self, message):
        """Show status message"""
        logging.info(f"Status: {message}")
        print(f"Status: {message}")  # Also print to console
    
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