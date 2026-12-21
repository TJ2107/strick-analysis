"""
Web scraping module for football data from WhoScored
"""

import time
import logging
import requests
from typing import Dict, List, Optional, Any
from bs4 import BeautifulSoup
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.remote.webelement import WebElement
from selenium.common.exceptions import WebDriverException, TimeoutException
from webdriver_manager.chrome import ChromeDriverManager


class FootballScraper:
    """Handles web scraping of football match data"""
    
    def __init__(self, config: Dict[str, Any]):
        """Initialize the scraper with configuration"""
        self.config = config
        self.driver: Optional[webdriver.Chrome] = None
        self._setup_driver()
    
    def _setup_driver(self):
        """Setup Chrome WebDriver with options"""
        try:
            chrome_options = Options()
            if self.config.get("headless", True):
                chrome_options.add_argument("--headless")
            chrome_options.add_argument("--disable-gpu")
            chrome_options.add_argument("--no-sandbox")
            chrome_options.add_argument("--disable-dev-shm-usage")
            chrome_options.add_argument("--disable-blink-features=AutomationControlled")
            chrome_options.add_experimental_option("excludeSwitches", ["enable-automation"])
            chrome_options.add_experimental_option('useAutomationExtension', False)
            chrome_options.add_argument(f"--window-size={self.config.get('window_size', '1920,1080')}")
            chrome_options.add_argument("--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36")
            
            # Use webdriver-manager to automatically download and manage ChromeDriver
            service = Service(ChromeDriverManager().install())
            self.driver = webdriver.Chrome(service=service, options=chrome_options)
            
            # Execute script to remove webdriver property
            if self.driver:
                self.driver.execute_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
                
                # Set timeouts
                self.driver.set_page_load_timeout(self.config.get("page_load_timeout", 15))
                self.driver.implicitly_wait(self.config.get("implicit_wait", 5))
            
            logging.info("✅ WebDriver initialisé avec succès")
            
        except Exception as e:
            logging.error(f"Erreur initialisation WebDriver: {e}")
            self.driver = None
    
    def get_todays_matches(self) -> List[Dict[str, str]]:
        """Scrape today's matches from multiple sources"""
        matches = []
        
        # Try API first (faster)
        api_matches = self._get_matches_from_api()
        if api_matches:
            logging.info(f"✅ {len(api_matches)} matchs récupérés via API")
            return api_matches
        
        # Fallback to web scraping
        if self.driver:
            matches = self._scrape_whoscored_matches()
            if matches:
                logging.info(f"✅ {len(matches)} matchs récupérés via scraping")
                return matches
        
        # Final fallback to sample data
        logging.warning("⚠️ Utilisation de données d'exemple")
        return self._get_sample_matches()
    
    def _get_matches_from_api(self) -> List[Dict[str, str]]:
        """Get matches from football API"""
        try:
            # Using a free football API
            url = "https://api.football-data.org/v4/matches"
            headers = {
                'X-Auth-Token': 'YOUR_API_KEY',  # Replace with actual API key
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
            }
            
            response = requests.get(url, headers=headers, timeout=10)
            if response.status_code == 200:
                data = response.json()
                matches = []
                
                for match in data.get('matches', [])[:20]:
                    if match.get('status') == 'SCHEDULED':
                        matches.append({
                            "home_team": match['homeTeam']['name'],
                            "away_team": match['awayTeam']['name'],
                            "home_url": f"https://api.football-data.org/v4/teams/{match['homeTeam']['id']}",
                            "away_url": f"https://api.football-data.org/v4/teams/{match['awayTeam']['id']}",
                            "match_date": match.get('utcDate', ''),
                            "competition": match.get('competition', {}).get('name', '')
                        })
                
                return matches
                
        except Exception as e:
            logging.warning(f"Erreur API football: {e}")
        
        return []
    
    def _scrape_whoscored_matches(self) -> List[Dict[str, str]]:
        """Scrape matches from WhoScored"""
        matches = []
        
        # Check if driver is available
        if not self.driver:
            logging.warning("⚠️ WebDriver not available, using sample data")
            return self._get_sample_matches()
            
        try:
            logging.info("🔍 Scraping WhoScored...")
            self.driver.get("https://www.whoscored.com/Matches")
            time.sleep(8)
            
            # Wait for page to load
            self.driver.execute_script("window.scrollTo(0, 500);")
            time.sleep(3)
            
            # Try multiple selectors
            selectors = [
                ".fixture",
                ".match-preview",
                "[data-testid='fixture']",
                ".match-centre-header",
                ".fixture-list .fixture"
            ]
            
            match_elements = []
            for selector in selectors:
                try:
                    if self.driver:
                        elements = self.driver.find_elements(By.CSS_SELECTOR, selector)
                        if elements:
                            match_elements = elements[:20]
                            logging.info(f"✅ Trouvé {len(match_elements)} matchs avec sélecteur: {selector}")
                            break
                except Exception:
                    continue
            
            if not match_elements:
                logging.warning("⚠️ Aucun match trouvé avec les sélecteurs")
                return self._get_sample_matches()
            
            for i, match_element in enumerate(match_elements):
                try:
                    # Try different ways to extract team names
                    home_team = self._extract_team_name(match_element, True)
                    away_team = self._extract_team_name(match_element, False)
                    
                    if home_team and away_team:
                        matches.append({
                            "home_team": home_team,
                            "away_team": away_team,
                            "home_url": f"https://www.whoscored.com/Teams/{home_team.replace(' ', '-')}",
                            "away_url": f"https://www.whoscored.com/Teams/{away_team.replace(' ', '-')}",
                            "source": "whoscored"
                        })
                        logging.info(f"✅ Match {i+1}: {home_team} vs {away_team}")
                    
                except Exception as e:
                    logging.warning(f"Erreur extraction match {i+1}: {e}")
                    continue
                    
        except Exception as e:
            logging.error(f"Erreur scraping WhoScored: {e}")
        
        return matches if matches else self._get_sample_matches()
    
    def _extract_team_name(self, element: WebElement, is_home: bool) -> Optional[str]:
        """Extract team name from match element"""
        selectors = [
            ".home-team" if is_home else ".away-team",
            ".team-home" if is_home else ".team-away",
            ".home" if is_home else ".away",
            "[data-home-team]" if is_home else "[data-away-team]",
            ".team:first-child" if is_home else ".team:last-child"
        ]
        
        for selector in selectors:
            try:
                team_element = element.find_element(By.CSS_SELECTOR, selector)
                team_name = team_element.text.strip()
                if team_name:
                    return team_name
            except Exception:
                continue
        
        return None
    
    def _get_sample_matches(self) -> List[Dict[str, str]]:
        """Return sample matches for testing"""
        return [
            {"home_team": "Manchester City", "away_team": "Liverpool", "home_url": "#", "away_url": "#", "source": "sample"},
            {"home_team": "Arsenal", "away_team": "Chelsea", "home_url": "#", "away_url": "#", "source": "sample"},
            {"home_team": "Tottenham", "away_team": "Newcastle", "home_url": "#", "away_url": "#", "source": "sample"},
            {"home_team": "Brighton", "away_team": "Crystal Palace", "home_url": "#", "away_url": "#", "source": "sample"},
            {"home_team": "West Ham", "away_team": "Everton", "home_url": "#", "away_url": "#", "source": "sample"},
            {"home_team": "Aston Villa", "away_team": "Wolves", "home_url": "#", "away_url": "#", "source": "sample"},
            {"home_team": "Brentford", "away_team": "Fulham", "home_url": "#", "away_url": "#", "source": "sample"},
            {"home_team": "Nottingham Forest", "away_team": "Sheffield United", "home_url": "#", "away_url": "#", "source": "sample"}
        ]
    
    def get_team_stats(self, team_url: str) -> Dict[str, Any]:
        """Get team statistics from team page"""
        if not self.driver:
            return self._empty_stats()
        
        try:
            self.driver.get(team_url)
            time.sleep(3)
            
            # Extract team statistics (selectors may need adjustment)
            stats = {
                "avg_goals_scored": self._safe_extract_float(".average-goals-for"),
                "avg_goals_conceded": self._safe_extract_float(".average-goals-against"),
                "xG": self._safe_extract_float(".xG"),
                "possession": self._safe_extract_percentage(".possession"),
                "shots_on_target": self._safe_extract_float(".shots-on-target"),
                "fouls": self._safe_extract_float(".fouls"),
                "form": self._extract_form()
            }
            
            return stats
            
        except Exception as e:
            logging.warning(f"Erreur extraction stats équipe {team_url}: {e}")
            return self._empty_stats()
    
    def get_h2h_stats(self, home_team: str, away_team: str) -> tuple[float, float]:
        """Get head-to-head statistics between teams"""
        if not self.driver:
            return 0, 0
        
        try:
            self.driver.get(f"https://www.whoscored.com/Teams/H2H/{home_team}/{away_team}")
            time.sleep(3)
            
            last_matches = self.driver.find_elements(By.CSS_SELECTOR, ".match-result")[:5]
            goals_home, goals_away = [], []
            
            for match in last_matches:
                try:
                    score = match.text.split("-")
                    if len(score) == 2:
                        goals_home.append(int(score[0].strip()))
                        goals_away.append(int(score[1].strip()))
                except (ValueError, IndexError):
                    continue
            
            avg_home = sum(goals_home) / len(goals_home) if goals_home else 0
            avg_away = sum(goals_away) / len(goals_away) if goals_away else 0
            
            return avg_home, avg_away
            
        except Exception as e:
            logging.warning(f"Erreur H2H {home_team} vs {away_team}: {e}")
            return 0, 0
    
    def _safe_extract_float(self, selector: str) -> float:
        """Safely extract float value from element"""
        if not self.driver:
            return 0.0
            
        try:
            element = self.driver.find_element(By.CSS_SELECTOR, selector)
            return float(element.text.strip())
        except Exception:
            return 0.0
    
    def _safe_extract_percentage(self, selector: str) -> float:
        """Safely extract percentage value from element"""
        if not self.driver:
            return 0.0
            
        try:
            element = self.driver.find_element(By.CSS_SELECTOR, selector)
            return float(element.text.replace("%", "").strip())
        except Exception:
            return 0.0
    
    def _extract_form(self) -> str:
        """Extract team form (W/D/L sequence)"""
        if not self.driver:
            return ""
            
        try:
            form_elements = self.driver.find_elements(By.CSS_SELECTOR, ".last-results span.result")[:10]
            return "".join([elem.text for elem in form_elements])
        except Exception:
            return ""
    
    def _empty_stats(self) -> Dict[str, Any]:
        """Return empty stats dictionary"""
        return {
            "avg_goals_scored": 0,
            "avg_goals_conceded": 0,
            "xG": 0,
            "possession": 0,
            "shots_on_target": 0,
            "fouls": 0,
            "form": ""
        }
    
    def close(self) -> None:
        """Close the WebDriver"""
        if self.driver:
            try:
                self.driver.quit()
            except Exception as e:
                logging.error(f"Erreur fermeture WebDriver: {e}")