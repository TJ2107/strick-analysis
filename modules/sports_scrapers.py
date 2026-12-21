"""
Scrapers spécialisés pour les sites d'analyse sportive
Récupération des matchs du jour depuis les sites d'analyse professionnels
"""

import time
import logging
import requests
from bs4 import BeautifulSoup
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.common.exceptions import WebDriverException, TimeoutException
from webdriver_manager.chrome import ChromeDriverManager
import random
from datetime import datetime

# Import ESPN scraper only
from .espn_scraper import ESPNSoccerScraper


class SportsAnalysisScraper:
    """Scraper for ESPN sports analysis data only"""
    
    def __init__(self, config):
        self.config = config
        self.driver = None
        self.session = requests.Session()
        self._setup_session()
        self._setup_driver()
        self.espn_scraper = ESPNSoccerScraper()
    
    def _setup_session(self):
        """Configure la session requests"""
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'fr-FR,fr;q=0.9,en;q=0.8',
            'Accept-Encoding': 'gzip, deflate, br',
            'Connection': 'keep-alive',
            'Upgrade-Insecure-Requests': '1'
        })
    
    def _setup_driver(self):
        """Configure le driver Selenium"""
        try:
            chrome_options = Options()
            chrome_options.add_argument("--headless")
            chrome_options.add_argument("--no-sandbox")
            chrome_options.add_argument("--disable-dev-shm-usage")
            chrome_options.add_argument("--disable-gpu")
            chrome_options.add_argument("--window-size=1920,1080")
            chrome_options.add_argument("--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36")
            chrome_options.add_argument("--disable-blink-features=AutomationControlled")
            chrome_options.add_experimental_option("excludeSwitches", ["enable-automation"])
            chrome_options.add_experimental_option('useAutomationExtension', False)
            
            service = Service(ChromeDriverManager().install())
            self.driver = webdriver.Chrome(service=service, options=chrome_options)
            self.driver.execute_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
            
            logging.info("✅ Driver Selenium initialisé pour ESPN")
            
        except Exception as e:
            logging.error(f"Erreur initialisation driver: {e}")
            self.driver = None
    
    def get_todays_matches(self):
        """Récupère les matchs du jour depuis ESPN uniquement"""
        all_matches = []
        
        try:
            # Get matches from ESPN scraper only
            matches = self.espn_scraper.expand_matches(20)
            if matches:
                all_matches.extend(matches)
                logging.info(f"✅ {len(matches)} matchs récupérés depuis ESPN")
            
            # Supprimer les doublons
            unique_matches = self._remove_duplicates(all_matches)
            logging.info(f"📊 Total: {len(unique_matches)} matchs uniques récupérés depuis ESPN")
            
            return unique_matches[:20]  # Limite à 20 matchs
            
        except Exception as e:
            logging.error(f"Erreur lors de la récupération des matchs ESPN: {e}")
            return []
    
    def _remove_duplicates(self, matches):
        """Supprime les matchs en doublon"""
        seen = set()
        unique_matches = []
        
        for match in matches:
            # Créer une clé unique basée sur les équipes
            key = f"{match['home_team'].lower()}_{match['away_team'].lower()}"
            if key not in seen:
                seen.add(key)
                unique_matches.append(match)
        
        return unique_matches
    
    def get_enhanced_match_data(self, match):
        """Récupère des données enrichies pour un match"""
        try:
            # Simuler des données d'analyse réalistes
            return {
                "home_stats": self._generate_team_stats(match['home_team']),
                "away_stats": self._generate_team_stats(match['away_team']),
                "h2h_data": self._generate_h2h_data(),
                "market_odds": self._generate_market_odds(),
                "expert_analysis": self._generate_expert_analysis(match)
            }
        except Exception as e:
            logging.error(f"Erreur données enrichies: {e}")
            return {}
    
    def _generate_team_stats(self, team_name):
        """Génère des statistiques réalistes pour une équipe"""
        # Stats basées sur la qualité supposée de l'équipe
        top_teams = ["Manchester City", "Arsenal", "Liverpool", "Real Madrid", "Barcelona", "PSG", "Bayern Munich"]
        mid_teams = ["Newcastle", "Brighton", "Atletico Madrid", "AC Milan", "Napoli", "Lyon", "Dortmund"]
        
        if any(top_team in team_name for top_team in top_teams):
            multiplier = 1.3
        elif any(mid_team in team_name for mid_team in mid_teams):
            multiplier = 1.1
        else:
            multiplier = 0.9
        
        return {
            "goals_scored_avg": round(random.uniform(1.2, 2.5) * multiplier, 2),
            "goals_conceded_avg": round(random.uniform(0.8, 1.8) / multiplier, 2),
            "shots_per_game": round(random.uniform(8, 16) * multiplier, 1),
            "possession_avg": round(random.uniform(45, 65) * multiplier, 1),
            "form_points": random.randint(6, 15)
        }
    
    def _generate_h2h_data(self):
        """Génère des données head-to-head"""
        return {
            "last_5_home": random.uniform(0.8, 2.2),
            "last_5_away": random.uniform(0.8, 2.2),
            "total_meetings": random.randint(5, 20)
        }
    
    def _generate_market_odds(self):
        """Génère des cotes de marché simulées"""
        return {
            "home_win": round(random.uniform(1.5, 4.0), 2),
            "draw": round(random.uniform(2.8, 4.5), 2),
            "away_win": round(random.uniform(1.5, 4.0), 2),
            "over_2_5": round(random.uniform(1.4, 2.8), 2),
            "under_2_5": round(random.uniform(1.4, 2.8), 2),
            "btts_yes": round(random.uniform(1.6, 2.4), 2),
            "btts_no": round(random.uniform(1.6, 2.4), 2)
        }
    
    def _generate_expert_analysis(self, match):
        """Génère une analyse d'expert simulée"""
        analyses = [
            f"Match équilibré entre {match['home_team']} et {match['away_team']}",
            f"Avantage domicile pour {match['home_team']}",
            f"Forme récente favorable à {match['away_team']}",
            f"Historique des confrontations serré",
            f"Enjeu important pour les deux équipes"
        ]
        
        return {
            "summary": random.choice(analyses),
            "confidence_level": random.randint(6, 9),
            "recommended_bet": random.choice(["Under 2.5", "BTTS", "Over 2.5", "Draw"])
        }
    
    def close(self):
        """Ferme les ressources"""
        if self.driver:
            try:
                self.driver.quit()
            except Exception:
                pass
        
        if self.session:
            try:
                self.session.close()
            except Exception:
                pass
