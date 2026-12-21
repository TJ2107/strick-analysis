"""
Strick Analysis V.1.0 - Football Betting Analysis Application
Main application entry point
"""

import tkinter as tk
import pandas as pd
import schedule
import time
import threading
import logging
from modules.analyzer import MatchAnalyzer
from modules.email_service import EmailService
from modules.gui import StrickAnalysisGUI
from modules.real_data_provider import RealDataProvider
from config.settings import *

def setup_logging():
    """Configure logging for the application"""
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[
            logging.FileHandler('strick_analysis.log', encoding='utf-8'),
            logging.StreamHandler()
        ]
    )

def run_daily_analysis():
    """Main function to run daily football analysis using ESPN data only"""
    logging.info("Début de l'analyse quotidienne avec données ESPN...")
    
    try:
        # Initialize components
        analyzer = MatchAnalyzer()
        data_provider = RealDataProvider()
        
        # Train ML models if enabled
        if hasattr(analyzer, 'ml_enabled') and analyzer.ml_enabled:
            try:
                # Get historical data for training
                logging.info("Training ML models with historical data...")
                # In a real implementation, this would fetch historical match data
                # For now, we'll use a simplified approach
                historical_data = _get_sample_historical_data()
                if analyzer.ml_models:
                    analyzer.ml_models.train_models(historical_data)
            except Exception as e:
                logging.warning(f"ML model training failed: {e}")
        
        # Get today's matches from ESPN only
        logging.info("[DATA] Récupération depuis ESPN...")
        matches = data_provider.get_todays_matches()
        
        if not matches:
            logging.warning("Aucun match trouvé aujourd'hui via ESPN.")
            return
        
        logging.info(f"[ANALYSIS] {len(matches)} matchs trouvés pour analyse")
        
        # Analyze matches
        results = analyzer.select_high_confidence_matches(matches)
        if not results:
            logging.warning("Aucun résultat d'analyse disponible.")
            return
        
        # Save results
        df = pd.DataFrame(results).sort_values(by="confidence", ascending=False)
        df.to_csv("Strick_Analysis_V1.0.csv", index=False)
        logging.info(f"[SAVE] Résultats sauvegardés: {len(results)} analyses")
        
        # Send email summary (optional)
        try:
            if EMAIL_ENABLED and EMAIL_ADDRESS and EMAIL_PASSWORD:
                email_service = EmailService()
                email_service.send_summary(df)
            else:
                logging.info("Email désactivé ou non configuré")
        except Exception as e:
            logging.warning(f"Email non envoyé: {e}")
        
    except Exception as e:
        logging.error("Erreur critique: %s", e)

def _get_sample_historical_data():
    """Generate sample historical data for ML model training"""
    # This is a simplified example - in practice, you would fetch real historical data
    sample_data = []
    
    # Sample match data with statistics
    sample_matches = [
        {
            'home_team': 'Manchester City',
            'away_team': 'Arsenal',
            'home_avg_goals_scored': 2.8,
            'home_avg_goals_conceded': 0.8,
            'home_xG': 2.5,
            'home_possession': 65,
            'home_shots_on_target': 6.2,
            'home_fouls': 10,
            'away_avg_goals_scored': 2.1,
            'away_avg_goals_conceded': 1.2,
            'away_xG': 1.8,
            'away_possession': 55,
            'away_shots_on_target': 5.1,
            'away_fouls': 12,
            'result': 'H'  # Home win
        },
        {
            'home_team': 'Liverpool',
            'away_team': 'Chelsea',
            'home_avg_goals_scored': 2.3,
            'home_avg_goals_conceded': 1.1,
            'home_xG': 2.1,
            'home_possession': 58,
            'home_shots_on_target': 5.5,
            'home_fouls': 11,
            'away_avg_goals_scored': 1.8,
            'away_avg_goals_conceded': 1.3,
            'away_xG': 1.6,
            'away_possession': 52,
            'away_shots_on_target': 4.8,
            'away_fouls': 13,
            'result': 'D'  # Draw
        },
        {
            'home_team': 'Tottenham',
            'away_team': 'Brighton',
            'home_avg_goals_scored': 1.9,
            'home_avg_goals_conceded': 1.4,
            'home_xG': 1.7,
            'home_possession': 54,
            'home_shots_on_target': 4.9,
            'home_fouls': 12,
            'away_avg_goals_scored': 2.2,
            'away_avg_goals_conceded': 1.1,
            'away_xG': 2.0,
            'away_possession': 56,
            'away_shots_on_target': 5.3,
            'away_fouls': 11,
            'result': 'A'  # Away win
        }
    ]
    
    sample_data.extend(sample_matches)
    return sample_data

def schedule_loop():
    """Run scheduled tasks in background"""
    while True:
        schedule.run_pending()
        time.sleep(60)

def main():
    """Main application entry point"""
    setup_logging()
    
    # Schedule daily analysis at 8:30 AM
    schedule.every().day.at("08:30").do(run_daily_analysis)
    
    # Schedule automatic updates every 3 minutes
    schedule.every(3).minutes.do(run_daily_analysis)
    
    # Start scheduler in background thread
    threading.Thread(target=schedule_loop, daemon=True).start()
    
    # Start GUI
    app = StrickAnalysisGUI(run_daily_analysis)
    app.run()

if __name__ == "__main__":
    main()