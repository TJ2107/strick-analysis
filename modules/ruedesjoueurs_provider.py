"""
Ruedesjoueurs.com Provider for Strick Analysis V.1.0
Provides football match data from ruedesjoueurs.com using requests and BeautifulSoup
"""

import logging
import requests
from datetime import datetime
from typing import List, Dict
from bs4 import BeautifulSoup
import time
from .utils import get_random_user_agent, exponential_backoff_retry, cache_manager

class RuedesjoueursProvider:
    """Provider for ruedesjoueurs.com football data"""
    
    def __init__(self):
        self.logger = logging.getLogger(__name__)
        self.base_url = "https://www.ruedesjoueurs.com/match-en-direct/foot.html"
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': get_random_user_agent(),
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'fr-FR,fr;q=0.9,en;q=0.8',
            'Accept-Encoding': 'gzip, deflate, br',
            'Connection': 'keep-alive',
            'Upgrade-Insecure-Requests': '1'
        })
        
    @exponential_backoff_retry(max_retries=3, base_delay=2, max_delay=30)
    def get_today_matches(self) -> List[Dict]:
        """
        Fetch today's football matches from ruedesjoueurs.com
        Returns list of match dictionaries with standardized format
        """
        # Check cache first
        cached_data = cache_manager.get_cached_data(self.base_url)
        if cached_data is not None:
            self.logger.info("Using cached data from ruedesjoueurs.com")
            return cached_data
        
        try:
            self.logger.info("Fetching data from ruedesjoueurs.com")
            
            # Update user agent for each request
            self.session.headers.update({'User-Agent': get_random_user_agent()})
            
            # Get the main page
            response = self.session.get(self.base_url, timeout=15)
            response.raise_for_status()
            
            # Check if we got a valid response
            if not response.content:
                self.logger.warning("Empty response from ruedesjoueurs.com")
                return []
            
            # Parse with BeautifulSoup
            soup = BeautifulSoup(response.content, 'html.parser')
            
            # Find match elements
            matches = self._parse_matches(soup)
            
            # Cache the results
            cache_manager.cache_data(self.base_url, matches)
            
            if matches:
                self.logger.info(f"Retrieved {len(matches)} matches from ruedesjoueurs.com")
                return matches
            else:
                self.logger.info("No matches found for today from ruedesjoueurs.com")
                return []
                
        except requests.exceptions.Timeout:
            self.logger.error("Timeout error fetching matches from ruedesjoueurs.com")
            raise
        except requests.exceptions.ConnectionError:
            self.logger.error("Connection error fetching matches from ruedesjoueurs.com")
            raise
        except requests.exceptions.RequestException as e:
            self.logger.error(f"Request error fetching matches from ruedesjoueurs.com: {e}")
            raise
        except Exception as e:
            self.logger.error(f"Error fetching matches from ruedesjoueurs.com: {e}")
            import traceback
            self.logger.error(traceback.format_exc())
            raise
    
    def _parse_matches(self, soup) -> List[Dict]:
        """Parse matches from BeautifulSoup object"""
        matches = []
        
        try:
            # Look for common match containers with more specific selectors based on analysis
            selectors = [
                '.main-top-ligue',  # Main league sections
                '.bloc-prono-sidebar',  # Prono sections
                '.classement_simple',  # Ranking sections that might contain matches
                '.table',  # Table elements that might contain match data
                '.content'  # General content containers
            ]
            
            match_elements = []
            
            # Try each selector
            for selector in selectors:
                elements = soup.select(selector)
                if elements:
                    match_elements.extend(elements)
                    self.logger.info(f"Found {len(elements)} elements with selector: {selector}")
            
            # If we still don't have matches, try to find any elements that might contain match information
            if len(match_elements) == 0:
                self.logger.info("Trying alternative approach to find matches")
                # Look for divs containing team names with more specific patterns
                all_divs = soup.find_all('div')
                for div in all_divs:
                    text = div.get_text(strip=True)
                    # Look for patterns that indicate a match with better validation
                    if (" - " in text or " vs " in text) and len(text) > 10 and len(text) < 200:
                        # Additional check for team names
                        parts = text.split(" - ") if " - " in text else text.split(" vs ")
                        if len(parts) >= 2:
                            home_team = parts[0].strip()
                            away_team = parts[1].split('\n')[0].strip()
                            # Basic team name validation
                            if (len(home_team) > 2 and len(away_team) > 2 and 
                                home_team != away_team and
                                not home_team.isdigit() and not away_team.isdigit()):
                                match_elements.append(div)
            
            # Process each match element
            for i, element in enumerate(match_elements[:20]):  # Increase limit to 20
                try:
                    text = element.get_text(strip=True)
                    self.logger.debug(f"Processing element {i}: {text[:100]}...")
                    
                    # Try to extract match information from the text
                    match_info = self._extract_match_from_text(text)
                    if match_info:
                        matches.append(match_info)
                        self.logger.debug(f"Extracted match: {match_info}")
                        continue
                    
                    # Try structured extraction with better error handling
                    home_team = self._extract_team_structured(element, True)
                    away_team = self._extract_team_structured(element, False)
                    
                    if home_team and away_team and home_team != away_team:
                        # Additional validation
                        if (len(home_team) > 2 and len(away_team) > 2 and
                            not home_team.isdigit() and not away_team.isdigit()):
                            matches.append({
                                'home_team': home_team,
                                'away_team': away_team,
                                'match_date': datetime.now().strftime('%Y-%m-%d'),
                                'match_time': self._extract_time_structured(element),
                                'league': self._extract_league_structured(element),
                                'source': 'ruedesjoueurs.com'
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
                    
                    # Enhanced validation
                    if (self._is_valid_team_name(home_team) and 
                        self._is_valid_team_name(away_team) and
                        home_team != away_team):
                        return {
                            'home_team': home_team,
                            'away_team': away_team,
                            'match_date': datetime.now().strftime('%Y-%m-%d'),
                            'match_time': 'TBD',
                            'league': 'Unknown League',
                            'source': 'ruedesjoueurs.com'
                        }
        except Exception as e:
            self.logger.debug(f"Error extracting match from text: {e}")
        return {}
    
    def _extract_team_structured(self, element, is_home: bool) -> str:
        """Extract team name using structured approach"""
        try:
            # Try various selectors for team names with better specificity based on analysis
            selectors = [
                f".team-{'home' if is_home else 'away'}",
                f".{'home' if is_home else 'away'}-team",
                f".equipe-{'domicile' if is_home else 'exterieur'}",
                f".{'domicile' if is_home else 'exterieur'}",
                ".team-name",
                f".{'home' if is_home else 'away'}",
                ".name"  # Based on analysis, this class might contain team names
            ]
            
            # Try each selector
            for selector in selectors:
                try:
                    team_elements = element.select(selector)
                    for team_element in team_elements:
                        team_name = team_element.get_text(strip=True)
                        if self._is_valid_team_name(team_name):
                            return team_name
                except Exception:
                    continue
            
            # Fallback: try to get team names from child elements with better filtering
            try:
                child_elements = element.find_all()
                team_candidates = []
                
                for child in child_elements:
                    text = child.get_text(strip=True)
                    # More specific filtering for team names
                    if (self._is_valid_team_name(text) and 
                        len(text) > 2 and len(text) < 50 and
                        not text.isdigit()):
                        team_candidates.append(text)
                
                if len(team_candidates) >= 2:
                    # Return appropriate team based on position and is_home flag
                    if is_home:
                        return team_candidates[0]
                    else:
                        # For away team, try to find a different team than home
                        if len(team_candidates) > 1:
                            return team_candidates[1]
                        else:
                            return team_candidates[0]
            except Exception as e:
                self.logger.debug(f"Error in fallback team extraction: {e}")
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
        
        # Skip invalid names with more comprehensive list
        invalid_names = [
            'home', 'away', 'team', 'visitor', 'match', 'time', '',
            'équipe domicile', 'équipe extérieur', 'ad', 'loading',
            'les jeux d’argent', 'ruedesjoueurs', 'publicité',
            'cookie', 'cookies', 'paramètres', 'settings',
            'live', 'direct', 'score', 'result', 'preview',
            'championnat', 'league', 'competition', 'tournoi'
        ]
        
        name_lower = name.lower().strip()
        if any(invalid in name_lower for invalid in invalid_names):
            return False
        
        # Must contain at least one letter
        if not any(c.isalpha() for c in name):
            return False
        
        # Skip if it looks like a time (contains only numbers and :)
        if all(c.isdigit() or c == ':' for c in name.replace(' ', '')):
            return False
            
        return True

    def _extract_time_structured(self, element) -> str:
        """Extract match time"""
        try:
            selectors = [".time", ".match-time", ".heure", ".horloge", ".kickoff"]
            
            for selector in selectors:
                try:
                    time_elements = element.select(selector)
                    for time_element in time_elements:
                        time_text = time_element.get_text(strip=True)
                        # Validate time format
                        if time_text and ':' in time_text:
                            # Simple validation for time format HH:MM
                            parts = time_text.split(':')
                            if (len(parts) == 2 and 
                                parts[0].isdigit() and len(parts[0]) == 2 and
                                parts[1].isdigit() and len(parts[1]) == 2):
                                return time_text
                except Exception:
                    continue
        except Exception as e:
            self.logger.debug(f"Error extracting time: {e}")
            pass
        
        return "TBD"
    
    def _extract_league_structured(self, element) -> str:
        """Extract league information"""
        try:
            selectors = [".league", ".competition", ".championnat", ".tournoi", ".tournament"]
            
            for selector in selectors:
                try:
                    league_elements = element.select(selector)
                    for league_element in league_elements:
                        league_text = league_element.get_text(strip=True)
                        if (league_text and len(league_text) > 1 and len(league_text) < 50 and
                            not league_text.isdigit()):
                            return league_text
                except Exception:
                    continue
        except Exception as e:
            self.logger.debug(f"Error extracting league: {e}")
            pass
        
        return "Unknown League"