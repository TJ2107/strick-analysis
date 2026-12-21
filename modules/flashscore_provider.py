"""
FlashScore.fr Provider for Strick Analysis V.1.0
Provides football match data from flashscore.fr using Selenium
"""

import logging
from datetime import datetime
from typing import List, Dict
from selenium import webdriver
from selenium.webdriver.common.by import By
import time
import random

class FlashScoreProvider:
    """Provider for flashscore.fr football data using Selenium"""
    
    def __init__(self, driver=None):
        self.logger = logging.getLogger(__name__)
        self.driver = driver
        self.base_url = "https://www.flashscore.fr"
        
    def get_today_matches(self) -> List[Dict]:
        """
        Fetch today's football matches from flashscore.fr using Selenium
        Returns list of match dictionaries with standardized format
        """
        # If no driver provided, we can't scrape
        if not self.driver:
            self.logger.warning("No Selenium driver provided, cannot scrape flashscore.fr")
            return []
        
        try:
            self.logger.info("Fetching data from flashscore.fr using Selenium")
            
            # Navigate to the main page
            self.driver.get(self.base_url)
            
            # Wait for page to load
            time.sleep(5)
            
            # Try to accept cookies if present
            try:
                cookie_buttons = self.driver.find_elements(By.CSS_SELECTOR, "button, .cookies, .gdpr, .accept")
                for button in cookie_buttons:
                    if any(keyword in button.text.lower() for keyword in ['accept', 'accepter', 'ok', 'agree']):
                        button.click()
                        time.sleep(1)
                        break
            except Exception:
                pass
            
            # Find match elements
            matches = self._parse_matches_with_selenium()
            
            if matches:
                self.logger.info(f"Retrieved {len(matches)} matches from flashscore.fr")
                return matches
            else:
                self.logger.info("No matches found for today from flashscore.fr")
                return []
                
        except Exception as e:
            self.logger.error(f"Error fetching matches from flashscore.fr: {e}")
            import traceback
            self.logger.error(traceback.format_exc())
            return []
    
    def _parse_matches_with_selenium(self) -> List[Dict]:
        """Parse matches using Selenium"""
        matches = []
        
        # Check if driver is available before using it
        if not self.driver:
            self.logger.warning("No Selenium driver available for parsing matches")
            return matches
            
        try:
            # Try to get the page source to understand the structure
            page_source = self.driver.page_source
            self.logger.debug(f"Page source length: {len(page_source)}")
            
            # Look for common match containers
            # FlashScore typically uses these selectors
            selectors = [
                "[id^='g_']",
                ".event__match",
                ".sportEvent"
            ]
            
            match_elements = []
            
            # Try each selector
            for selector in selectors:
                try:
                    elements = self.driver.find_elements(By.CSS_SELECTOR, selector)
                    if elements:
                        match_elements.extend(elements)
                        self.logger.info(f"Found {len(elements)} elements with selector: {selector}")
                except Exception:
                    continue
            
            # Remove duplicates while preserving order
            seen_ids = set()
            unique_elements = []
            for element in match_elements:
                try:
                    element_id = element.id
                    if element_id not in seen_ids:
                        seen_ids.add(element_id)
                        unique_elements.append(element)
                except Exception:
                    unique_elements.append(element)
            
            match_elements = unique_elements
            self.logger.info(f"Processing {len(match_elements)} unique match elements")
            
            # If we still don't have matches, try a different approach
            if len(match_elements) == 0:
                self.logger.info("Trying alternative approach to find matches")
                # Try to find any elements that might contain match information
                all_elements = self.driver.find_elements(By.CSS_SELECTOR, "div")
                for element in all_elements:
                    try:
                        text = element.text.strip()
                        # Look for patterns that indicate a match
                        if ("vs" in text or " - " in text) and len(text) > 10:
                            match_elements.append(element)
                    except Exception:
                        continue
            
            # Process each match element
            for i, element in enumerate(match_elements[:20]):  # Limit to first 20
                try:
                    text = element.text.strip()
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
                            'source': 'flashscore.fr'
                        })
                        self.logger.debug(f"Extracted structured match: {home_team} vs {away_team}")
                        
                except Exception as e:
                    self.logger.debug(f"Error processing element {i}: {e}")
                    continue
                    
        except Exception as e:
            self.logger.error(f"Error parsing matches with Selenium: {e}")
            import traceback
            self.logger.error(traceback.format_exc())
        
        self.logger.info(f"Successfully parsed {len(matches)} valid matches")
        return matches
    
    def _extract_match_from_text(self, text: str) -> Dict:
        """Extract match information from text content"""
        try:
            # Look for patterns like "Team A vs Team B" or "Team A - Team B"
            lines = [line.strip() for line in text.split('\n') if line.strip()]
            
            # Look for team names in consecutive lines
            for i in range(len(lines) - 1):
                line1 = lines[i]
                line2 = lines[i + 1]
                
                # Check if these look like team names (contain letters, not too long)
                if (len(line1) > 1 and len(line1) < 50 and any(c.isalpha() for c in line1) and
                    len(line2) > 1 and len(line2) < 50 and any(c.isalpha() for c in line2) and
                    line1 != line2):
                    
                    # Skip obvious non-team names
                    invalid_names = ['publicité', 'cookie', 'paramètres', 'settings', 'loading']
                    if not any(invalid in line1.lower() or invalid in line2.lower() for invalid in invalid_names):
                        return {
                            'home_team': line1,
                            'away_team': line2,
                            'match_date': datetime.now().strftime('%Y-%m-%d'),
                            'match_time': 'TBD',
                            'league': 'Unknown League',
                            'source': 'flashscore.fr'
                        }
        except Exception:
            pass
        return {}
    
    def _extract_team_structured(self, element, is_home: bool) -> str:
        """Extract team name using structured approach"""
        # Check if driver is available before using it
        if not self.driver:
            return ""
            
        try:
            # Try various selectors for team names
            selectors = [
                f".event__participant--{'home' if is_home else 'away'}",
                f".participant--{'home' if is_home else 'away'}",
                f".team-{'home' if is_home else 'away'}"
            ]
            
            # Try each selector
            for selector in selectors:
                try:
                    team_elements = element.find_elements(By.CSS_SELECTOR, selector)
                    for team_element in team_elements:
                        team_name = team_element.text.strip()
                        if self._is_valid_team_name(team_name):
                            return team_name
                except Exception:
                    continue
            
            # Fallback: try to get team names from child elements
            try:
                child_elements = element.find_elements(By.CSS_SELECTOR, "*")
                team_candidates = []
                
                for child in child_elements:
                    text = child.text.strip()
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
            'les jeux d’argent', 'flashscore.fr', 'publicité',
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
        # Check if driver is available before using it
        if not self.driver:
            return "TBD"
            
        try:
            selectors = [".event__time", ".time", ".matchTime"]
            
            for selector in selectors:
                try:
                    time_elements = element.find_elements(By.CSS_SELECTOR, selector)
                    for time_element in time_elements:
                        time_text = time_element.text.strip()
                        if time_text and ':' in time_text:
                            return time_text
                except Exception:
                    continue
        except:
            pass
        
        return "TBD"
    
    def _extract_league_structured(self, element) -> str:
        """Extract league information"""
        # Check if driver is available before using it
        if not self.driver:
            return "Unknown League"
            
        try:
            selectors = [".event__title", ".categoryHeader", ".tournament", ".league"]
            
            for selector in selectors:
                try:
                    league_elements = element.find_elements(By.CSS_SELECTOR, selector)
                    for league_element in league_elements:
                        league_text = league_element.text.strip()
                        if league_text and len(league_text) > 1 and len(league_text) < 50:
                            return league_text
                except Exception:
                    continue
        except:
            pass
        
        return "Unknown League"
    
    def get_live_matches(self) -> List[Dict]:
        """Get currently live matches"""
        # Implementation would be similar to get_today_matches
        # but looking for live match indicators
        return []