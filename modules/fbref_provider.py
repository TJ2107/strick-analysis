"""
FBRef.com Provider for Strick Analysis V.1.0
Provides football match data from fbref.com
"""

import requests
import logging
from datetime import datetime, timedelta
from typing import List, Dict, Optional
import json
from bs4 import BeautifulSoup, Tag
from bs4.element import NavigableString
import time

class FBRefProvider:
    """Provider for fbref.com football data"""
    
    def __init__(self):
        self.base_url = "https://fbref.com"
        self.logger = logging.getLogger(__name__)
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.5',
            'Accept-Encoding': 'gzip, deflate',
            'Connection': 'keep-alive',
            'Upgrade-Insecure-Requests': '1',
        })
        
    def get_today_matches(self) -> List[Dict]:
        """
        Fetch today's football matches from fbref.com
        Returns list of match dictionaries with standardized format
        """
        try:
            # Get today's date in the format used by fbref
            today = datetime.now()
            date_str = today.strftime('%Y-%m-%d')
            
            # FBRef uses a specific URL structure for matches
            url = f"{self.base_url}/en/matches/"
            
            # Add a small delay to be respectful
            time.sleep(1)
            
            response = self.session.get(url, timeout=30)
            response.raise_for_status()
            
            soup = BeautifulSoup(response.content, 'html.parser')
            
            # Find matches for today
            matches = self._parse_matches(soup, today)
            
            if matches:
                self.logger.info(f"Retrieved {len(matches)} matches from fbref.com")
                return matches
            else:
                self.logger.info("No matches found for today from fbref.com")
                return []
                
        except requests.exceptions.RequestException as e:
            self.logger.error(f"Request error getting matches: {e}")
            return []
        except Exception as e:
            self.logger.error(f"Error fetching matches from fbref.com: {e}")
            return []
    
    def _parse_matches(self, soup, target_date) -> List[Dict]:
        """Parse matches from the fbref page"""
        matches = []
        
        try:
            # Look for scheduled matches section
            scheduled_section = soup.find('div', {'id': 'div_sched_scores_1'})
            if not scheduled_section:
                scheduled_section = soup.find('div', class_='table_container')
            
            if scheduled_section and isinstance(scheduled_section, Tag):
                # Find all match rows
                match_rows = scheduled_section.find_all('tr') if hasattr(scheduled_section, 'find_all') else []
                
                for row in match_rows:
                    try:
                        # Skip header rows
                        if isinstance(row, Tag):
                            if (hasattr(row, 'find') and 
                                (row.find('th', class_='over_header') or 
                                 row.find('tr', class_='thead'))):
                                continue
                            
                            # Look for match data
                            time_elem = row.find('td', {'data-stat': 'time'}) if hasattr(row, 'find') else None
                            home_team_elem = row.find('td', {'data-stat': 'home_team'}) if hasattr(row, 'find') else None
                            away_team_elem = row.find('td', {'data-stat': 'away_team'}) if hasattr(row, 'find') else None
                            
                            if (home_team_elem and away_team_elem and 
                                isinstance(home_team_elem, Tag) and isinstance(away_team_elem, Tag)):
                                # Safely get text content
                                home_team = home_team_elem.get_text(strip=True) if hasattr(home_team_elem, 'get_text') else ""
                                away_team = away_team_elem.get_text(strip=True) if hasattr(away_team_elem, 'get_text') else ""
                                
                                # Get match time if available
                                match_time = (time_elem.get_text(strip=True) 
                                            if time_elem and isinstance(time_elem, Tag) and hasattr(time_elem, 'get_text') 
                                            else "TBD")
                                
                                # Get league information
                                league = "Unknown League"
                                competition_elem = row.find('td', {'data-stat': 'competition'}) if hasattr(row, 'find') else None
                                if competition_elem and isinstance(competition_elem, Tag):
                                    league = competition_elem.get_text(strip=True) if hasattr(competition_elem, 'get_text') else "Unknown League"
                                
                                # Only add valid matches with proper team names
                                if (home_team and away_team and 
                                    home_team != away_team and 
                                    len(home_team) > 1 and len(away_team) > 1):
                                    # Skip placeholder or invalid team names
                                    invalid_names = ['Home', 'Away', 'Team', 'Visitor', 'Match', 'Time', '']
                                    if home_team not in invalid_names and away_team not in invalid_names:
                                        matches.append({
                                            'home_team': home_team,
                                            'away_team': away_team,
                                            'match_date': target_date.strftime('%Y-%m-%d'),
                                            'match_time': match_time,
                                            'league': league,
                                            'source': 'fbref.com'
                                        })
                    except Exception as row_error:
                        self.logger.debug(f"Error parsing row: {row_error}")
                        continue
            
            return matches
            
        except Exception as e:
            self.logger.error(f"Error parsing matches: {e}")
            return []
    
    def get_competitions(self) -> List[Dict]:
        """Get list of available competitions"""
        try:
            url = f"{self.base_url}/en/comps/"
            
            # Add a small delay to be respectful
            time.sleep(1)
            
            response = self.session.get(url, timeout=30)
            response.raise_for_status()
            
            soup = BeautifulSoup(response.content, 'html.parser')
            
            competitions = []
            # Look for competition tables
            comp_tables = soup.find_all('table', class_='stats_table')
            
            for table in comp_tables:
                if isinstance(table, Tag):
                    rows = table.find_all('tr') if hasattr(table, 'find_all') else []
                    for row in rows[1:]:  # Skip header row
                        if isinstance(row, Tag):
                            try:
                                name_elem = row.find('td', {'data-stat': 'league_name'}) if hasattr(row, 'find') else None
                                if name_elem and isinstance(name_elem, Tag):
                                    # Safely get text content
                                    comp_name = name_elem.get_text(strip=True) if hasattr(name_elem, 'get_text') else ""
                                    link_elem = name_elem.find('a') if hasattr(name_elem, 'find') else None
                                    if link_elem and isinstance(link_elem, Tag) and comp_name:
                                        # Safely get href attribute
                                        href_attrs = getattr(link_elem, 'attrs', {})
                                        href = href_attrs.get('href', '') if isinstance(href_attrs, dict) else ''
                                        comp_url = f"{self.base_url}{href}" if isinstance(href, str) and href else ''
                                        
                                        # Safely split href if it's a string
                                        href_parts = href.split('/') if isinstance(href, str) else []
                                        comp_id = href_parts[3] if len(href_parts) > 3 else "unknown"
                                        
                                        competitions.append({
                                            'id': comp_id,
                                            'name': str(comp_name),
                                            'url': comp_url
                                        })
                            except Exception as row_error:
                                self.logger.debug(f"Error parsing competition row: {row_error}")
                                continue
            
            return competitions
            
        except Exception as e:
            self.logger.error(f"Error fetching competitions: {e}")
            return []
    
    def get_competition_matches(self, competition_url: str) -> List[Dict]:
        """Get matches for a specific competition"""
        try:
            # Add a small delay to be respectful
            time.sleep(1)
            
            response = self.session.get(competition_url, timeout=30)
            response.raise_for_status()
            
            soup = BeautifulSoup(response.content, 'html.parser')
            
            # Parse matches from competition page
            today = datetime.now()
            matches = self._parse_matches(soup, today)
            
            return matches
            
        except Exception as e:
            self.logger.error(f"Error fetching competition matches: {e}")
            return []