"""
Maxifoot Live Provider for Strick Analysis V.1.0
Provides football match data from maxifoot-live.com using requests and BeautifulSoup
"""

import logging
import requests
from datetime import datetime
from typing import List, Dict
from bs4 import BeautifulSoup
import time

class MaxifootProvider:
    """Provider for maxifoot-live.com football data"""
    
    def __init__(self):
        self.logger = logging.getLogger(__name__)
        self.base_url = "https://www.maxifoot-live.com"
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'fr-FR,fr;q=0.9,en;q=0.8',
            'Accept-Encoding': 'gzip, deflate, br',
            'Connection': 'keep-alive',
            'Upgrade-Insecure-Requests': '1'
        })
        
    def get_today_matches(self) -> List[Dict]:
        """
        Fetch today's football matches from maxifoot-live.com
        Returns list of match dictionaries with standardized format
        """
        try:
            self.logger.info("Fetching data from maxifoot-live.com")
            
            # Get the main page
            response = self.session.get(self.base_url, timeout=10)
            response.raise_for_status()
            
            # Parse with BeautifulSoup
            soup = BeautifulSoup(response.content, 'html.parser')
            
            # Find match elements
            matches = self._parse_matches(soup)
            
            if matches:
                self.logger.info(f"Retrieved {len(matches)} matches from maxifoot-live.com")
                return matches
            else:
                self.logger.info("No matches found for today from maxifoot-live.com")
                return []
                
        except Exception as e:
            self.logger.error(f"Error fetching matches from maxifoot-live.com: {e}")
            import traceback
            self.logger.error(traceback.format_exc())
            return []
    
    def _parse_matches(self, soup) -> List[Dict]:
        """Parse matches from BeautifulSoup object"""
        matches = []
        
        try:
            # Look for common match containers
            # Maxifoot typically uses various selectors for match information
            selectors = [
                '.match',
                '.match-item',
                '.live-match',
                '.programme-match',
                '.match-container'
            ]
            
            match_elements = []
            
            # Try each selector
            for selector in selectors:
                elements = soup.find_all(class_=lambda x: x and selector.replace('.', '') in x.lower() if x else False)
                if elements:
                    match_elements.extend(elements)
                    self.logger.info(f"Found {len(elements)} elements with selector: {selector}")
            
            # If we still don't have matches, try to find any elements that might contain match information
            if len(match_elements) == 0:
                self.logger.info("Trying alternative approach to find matches")
                # Look for divs containing team names
                all_divs = soup.find_all('div')
                for div in all_divs:
                    text = div.get_text(strip=True)
                    # Look for patterns that indicate a match
                    if (" - " in text or " vs " in text) and len(text) > 5:
                        match_elements.append(div)
            
            # Process each match element
            for i, element in enumerate(match_elements[:15]):  # Limit to first 15
                try:
                    text = element.get_text(strip=True)
                    self.logger.debug(f"Processing element {i}: {text[:100]}...")
                    
                    # Try to extract match information from the text
                    match_info = self._extract_match_from_text(text)
                    if match_info:
                        matches.append(match_info)
                        self.logger.debug(f"Extracted match: {match_info}")
                        continue
                    
                    # Try structured extraction
                    home_team = self._extract_team_structured(element, True)
                    away_team = self._extract_team_structured(element, False)
                    
                    if home_team and away_team and home_team != away_team:
                        matches.append({
                            'home_team': home_team,
                            'away_team': away_team,
                            'match_date': datetime.now().strftime('%Y-%m-%d'),
                            'match_time': self._extract_time_structured(element),
                            'league': self._extract_league_structured(element),
                            'source': 'maxifoot-live.com'
                        })
                        self.logger.debug(f"Extracted structured match: {home_team} vs {away_team}")
                        
                except Exception as e:
                    self.logger.debug(f"Error processing element {i}: {e}")
                    continue
                    
        except Exception as e:
            self.logger.error(f"Error parsing matches: {e}")
            import traceback
            self.logger.error(traceback.format_exc())
        
        self.logger.info(f"Successfully parsed {len(matches)} valid matches")
        return matches
    
    def _extract_match_from_text(self, text: str) -> Dict:
        """Extract match information from text content"""
        try:
            # Look for patterns like "Team A - Team B" or "Team A vs Team B"
            # Check if text contains team separator
            if ' - ' in text or ' vs ' in text:
                separator = ' - ' if ' - ' in text else ' vs '
                parts = text.split(separator)
                
                if len(parts) >= 2:
                    home_team = parts[0].strip()
                    away_team = parts[1].split('\n')[0].strip()  # Take first line after separator
                    
                    # Basic validation
                    if self._is_valid_team_name(home_team) and self._is_valid_team_name(away_team):
                        return {
                            'home_team': home_team,
                            'away_team': away_team,
                            'match_date': datetime.now().strftime('%Y-%m-%d'),
                            'match_time': 'TBD',
                            'league': 'Unknown League',
                            'source': 'maxifoot-live.com'
                        }
        except Exception:
            pass
        return {}
    
    def _extract_team_structured(self, element, is_home: bool) -> str:
        """Extract team name using structured approach"""
        try:
            # Try various selectors for team names
            selectors = [
                f".team-{'home' if is_home else 'away'}",
                f".{'home' if is_home else 'away'}-team",
                f".equipe-{'domicile' if is_home else 'exterieur'}",
                f".{'domicile' if is_home else 'exterieur'}"
            ]
            
            # Try each selector
            for selector in selectors:
                try:
                    team_elements = element.find_all(class_=lambda x: x and selector.replace('.', '') in x.lower() if x else False)
                    for team_element in team_elements:
                        team_name = team_element.get_text(strip=True)
                        if self._is_valid_team_name(team_name):
                            return team_name
                except Exception:
                    continue
            
            # Fallback: try to get team names from child elements
            try:
                child_elements = element.find_all()
                team_candidates = []
                
                for child in child_elements:
                    text = child.get_text(strip=True)
                    if self._is_valid_team_name(text):
                        team_candidates.append(text)
                
                if len(team_candidates) >= 2:
                    return team_candidates[0] if is_home else team_candidates[1]
            except Exception:
                pass
                
        except Exception as e:
            self.logger.debug(f"Error extracting team: {e}")
        
        return ""
    
    def _is_valid_team_name(self, name: str) -> bool:
        """Check if a string is a valid team name"""
        if not name or len(name) < 2 or len(name) > 50:
            return False
        
        if name.isdigit():
            return False
        
        # Skip invalid names
        invalid_names = [
            'home', 'away', 'team', 'visitor', 'match', 'time', '',
            'équipe domicile', 'équipe extérieur', 'ad', 'loading',
            'les jeux d’argent', 'maxifoot', 'publicité',
            'cookie', 'cookies', 'paramètres', 'settings'
        ]
        
        name_lower = name.lower()
        if any(invalid in name_lower for invalid in invalid_names):
            return False
        
        # Must contain at least one letter
        if not any(c.isalpha() for c in name):
            return False
        
        return True
    
    def _extract_time_structured(self, element) -> str:
        """Extract match time"""
        try:
            selectors = [".time", ".match-time", ".heure", ".horloge"]
            
            for selector in selectors:
                try:
                    time_elements = element.find_all(class_=lambda x: x and selector.replace('.', '') in x.lower() if x else False)
                    for time_element in time_elements:
                        time_text = time_element.get_text(strip=True)
                        if time_text and ':' in time_text:
                            return time_text
                except Exception:
                    continue
        except:
            pass
        
        return "TBD"
    
    def _extract_league_structured(self, element) -> str:
        """Extract league information"""
        try:
            selectors = [".league", ".competition", ".championnat", ".tournoi"]
            
            for selector in selectors:
                try:
                    league_elements = element.find_all(class_=lambda x: x and selector.replace('.', '') in x.lower() if x else False)
                    for league_element in league_elements:
                        league_text = league_element.get_text(strip=True)
                        if league_text and len(league_text) > 1 and len(league_text) < 50:
                            return league_text
                except Exception:
                    continue
        except:
            pass
        
        return "Unknown League"