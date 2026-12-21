"""
SoccersAPI Provider for Strick Analysis V.1.0
Provides football match data from livescore.soccersapi.com widget and API
"""

import requests
import logging
import json
from datetime import datetime
from typing import List, Dict, Optional
from .utils import exponential_backoff_retry

class SoccersAPIProvider:
    """Provider for SoccersAPI live score data using widget integration and API"""
    
    def __init__(self, api_key: Optional[str] = None, user: Optional[str] = None):
        self.logger = logging.getLogger(__name__)
        self.api_key = api_key or "c51a8e98189a829804619ea01150eba2"  # Using provided API key
        self.user = user or "cyber.kan587"  # Using provided user
        self.base_url = "https://livescore.soccersapi.com"
        self.api_base_url = "https://api.soccersapi.com/v2.2"  # API endpoint
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept': 'application/json, text/html, */*',
            'Accept-Language': 'en-US,en;q=0.5',
            'Connection': 'keep-alive',
            'Referer': 'https://livescore.soccersapi.com/'
        })
        
        # Map league names to standardized names
        self.league_mapping = {
            'premier league': 'Premier League',
            'la liga': 'La Liga',
            'bundesliga': 'Bundesliga',
            'serie a': 'Serie A',
            'ligue 1': 'Ligue 1',
            'champions league': 'Champions League',
            'europa league': 'Europa League',
            'copa del rey': 'Copa del Rey',
            'fa cup': 'FA Cup',
            'league cup': 'League Cup',
            'mls': 'MLS',
            'brasileirao': 'Brasileirão',
            'liga mx': 'Liga MX',
            'eredivisie': 'Eredivisie',
            'primeira liga': 'Primeira Liga',
            'super league': 'Super League',
            'premier league 2': 'Premier League 2',
            'championship': 'Championship',
            'league one': 'League One',
            'league two': 'League Two'
        }
    
    @exponential_backoff_retry(max_retries=3, base_delay=1, max_delay=10)
    def get_live_matches(self) -> List[Dict]:
        """
        Get live matches from SoccersAPI widget
        
        Returns:
            list: List of live match dictionaries
        """
        try:
            self.logger.info("[SOCCERSAPI] Fetching live matches from widget")
            
            # Try to get data from the widget endpoint
            widget_url = f"{self.base_url}/livescore-widget"
            
            # First, try to get the widget page
            response = self.session.get(widget_url, timeout=15)
            response.raise_for_status()
            
            # Parse the HTML content to extract JSON data
            content = response.text
            
            # Try to extract JSON data from the widget
            matches = self._extract_matches_from_widget(content)
            
            if matches:
                self.logger.info(f"[SOCCERSAPI_SUCCESS] Retrieved {len(matches)} live matches")
                return matches
            else:
                self.logger.warning("[SOCCERSAPI_WARNING] No matches found in widget")
                return []
                
        except requests.RequestException as e:
            self.logger.error(f"[SOCCERSAPI_ERROR] Request failed: {e}")
            return []
        except Exception as e:
            self.logger.error(f"[SOCCERSAPI_ERROR] Failed to parse widget data: {e}")
            return []
    
    @exponential_backoff_retry(max_retries=3, base_delay=1, max_delay=10)
    def get_todays_matches(self) -> List[Dict]:
        """
        Get today's matches from SoccersAPI API
        
        Returns:
            list: List of today's match dictionaries
        """
        try:
            self.logger.info("[SOCCERSAPI_API] Fetching today's matches from API")
            
            # Build API URL with authentication
            api_url = f"{self.api_base_url}/livescore/?user={self.user}&token={self.api_key}&t=match"
            
            # Make API request
            response = self.session.get(api_url, timeout=15)
            response.raise_for_status()
            
            # Parse JSON response
            data = response.json()
            
            # Extract matches from API response
            matches = self._parse_api_matches(data)
            
            if matches:
                self.logger.info(f"[SOCCERSAPI_API_SUCCESS] Retrieved {len(matches)} today's matches")
                return matches
            else:
                self.logger.warning("[SOCCERSAPI_API_WARNING] No matches found in API response")
                return []
                
        except requests.RequestException as e:
            self.logger.error(f"[SOCCERSAPI_API_ERROR] API request failed: {e}")
            return []
        except Exception as e:
            self.logger.error(f"[SOCCERSAPI_API_ERROR] Failed to parse API data: {e}")
            return []
    
    def _parse_api_matches(self, data: Dict) -> List[Dict]:
        """
        Parse API response data into match format
        
        Args:
            data (dict): API response data
            
        Returns:
            list: List of match dictionaries
        """
        matches = []
        
        try:
            # Check if response is successful
            if data.get('success', False) and 'data' in data:
                matches_data = data['data']
                
                # Handle different data structures
                if isinstance(matches_data, list):
                    # List of matches
                    for item in matches_data:
                        match = self._parse_api_match_item(item)
                        if match:
                            matches.append(match)
                elif isinstance(matches_data, dict):
                    # Check if it's a paginated response
                    if 'matches' in matches_data and isinstance(matches_data['matches'], list):
                        for item in matches_data['matches']:
                            match = self._parse_api_match_item(item)
                            if match:
                                matches.append(match)
                    else:
                        # Single match
                        match = self._parse_api_match_item(matches_data)
                        if match:
                            matches.append(match)
            
        except Exception as e:
            self.logger.warning(f"[SOCCERSAPI_API_PARSE_ERROR] Error parsing API matches: {e}")
        
        return matches
    
    def _parse_api_match_item(self, item: Dict) -> Optional[Dict]:
        """
        Parse a single match item from API data
        
        Args:
            item (dict): Single match data from API
            
        Returns:
            dict: Match dictionary or None
        """
        try:
            # Extract team names
            home_team = item.get('home', {}).get('name', '') if isinstance(item.get('home'), dict) else str(item.get('home', ''))
            away_team = item.get('away', {}).get('name', '') if isinstance(item.get('away'), dict) else str(item.get('away', ''))
            
            if not home_team or not away_team:
                return None
            
            # Extract league information
            league = self._extract_api_league_name(item)
            
            # Extract date and time
            match_date, match_time = self._extract_api_datetime(item)
            
            # Extract additional information
            status = item.get('status', 'Scheduled')
            venue = item.get('venue', item.get('stadium', 'Unknown Venue'))
            
            # Extract match ID if available
            match_id = item.get('id', item.get('match_id', ''))
            
            return {
                "home_team": home_team,  # HOME_UNIT
                "away_team": away_team,  # AWAY_UNIT
                "match_date": match_date,  # DATE_STAMP
                "match_time": match_time,  # TIME_CODE
                "league": league,  # LEAGUE_NET
                "season": "2025-2026",  # Current season
                "home_url": f"#soccersapi_team_{home_team.replace(' ', '_').lower()}",
                "away_url": f"#soccersapi_team_{away_team.replace(' ', '_').lower()}",
                "source": "soccersapi_api",
                "status": status,
                "venue": venue,
                "match_id": match_id
            }
            
        except Exception as e:
            self.logger.warning(f"[SOCCERSAPI_API_PARSE_ITEM_ERROR] Error parsing API match item: {e}")
            return None
    
    def _extract_api_league_name(self, item: Dict) -> str:
        """
        Extract and normalize league name from API data
        
        Args:
            item (dict): Match data item
            
        Returns:
            str: Normalized league name
        """
        # Try different possible keys for league information
        league_keys = ['league', 'competition', 'tournament', 'league_name', 'competition_name']
        league_data = {}
        
        for key in league_keys:
            if key in item:
                league_data = item[key]
                break
        
        # Handle different league data structures
        if isinstance(league_data, dict):
            league_name = league_data.get('name', league_data.get('title', ''))
        elif isinstance(league_data, str):
            league_name = league_data
        else:
            league_name = str(league_data)
        
        if league_name:
            # Normalize the league name
            normalized = self._normalize_league_name(league_name)
            return normalized
        
        return "Unknown League"
    
    def _extract_api_datetime(self, item: Dict) -> tuple:
        """
        Extract date and time from API match item
        
        Args:
            item (dict): Match data item
            
        Returns:
            tuple: (match_date, match_time)
        """
        # Try to get date/time information
        date_keys = ['date', 'datetime', 'time', 'kickoff', 'start_time', 'match_date', 'match_time']
        date_value = None
        
        for key in date_keys:
            if key in item:
                date_value = item[key]
                if date_value:
                    break
        
        if date_value:
            try:
                # Handle different date formats
                if isinstance(date_value, str):
                    # Try to parse ISO format
                    if 'T' in date_value:
                        dt = datetime.fromisoformat(date_value.replace('Z', '+00:00'))
                    else:
                        # Try other common formats
                        from dateutil import parser
                        dt = parser.parse(date_value)
                    
                    match_date = dt.strftime('%Y-%m-%d')
                    match_time = dt.strftime('%H:%M')
                    return match_date, match_time
                elif isinstance(date_value, (int, float)):
                    # Unix timestamp
                    dt = datetime.fromtimestamp(date_value)
                    match_date = dt.strftime('%Y-%m-%d')
                    match_time = dt.strftime('%H:%M')
                    return match_date, match_time
            except Exception:
                pass
        
        # Default values
        return 'TBD', 'TBD'
    
    def _extract_matches_from_widget(self, content: str) -> List[Dict]:
        """
        Extract match data from widget HTML content
        
        Args:
            content (str): HTML content from widget
            
        Returns:
            list: List of match dictionaries
        """
        matches = []
        
        try:
            # Try to find JSON data in the content
            import re
            
            # Look for common JSON patterns in the widget
            json_patterns = [
                r'var\s+data\s*=\s*({.*?});',
                r'window\.data\s*=\s*({.*?});',
                r'JSON\.parse\(["\'](.+?)["\']\)',
                r'<script[^>]*>\s*[^<]*({[^{]*"matches"[^}]*})[^<]*\s*</script>'
            ]
            
            for pattern in json_patterns:
                matches_data = re.findall(pattern, content, re.DOTALL | re.IGNORECASE)
                if matches_data:
                    for match_data in matches_data:
                        try:
                            # Try to parse as JSON
                            if isinstance(match_data, str):
                                data = json.loads(match_data)
                            else:
                                data = match_data
                            
                            # Extract matches from the data
                            extracted = self._parse_widget_data(data)
                            matches.extend(extracted)
                            if extracted:
                                break
                        except json.JSONDecodeError:
                            continue
                    if matches:
                        break
            
            # If no JSON found, try to parse HTML elements
            if not matches:
                matches = self._parse_widget_html(content)
                
        except Exception as e:
            self.logger.warning(f"[SOCCERSAPI_PARSE_ERROR] Error extracting matches: {e}")
        
        return matches
    
    def _parse_widget_data(self, data: Dict) -> List[Dict]:
        """
        Parse widget JSON data into match format
        
        Args:
            data (dict): JSON data from widget
            
        Returns:
            list: List of match dictionaries
        """
        matches = []
        
        try:
            # Handle different possible data structures
            matches_data = []
            
            # Check common locations for matches data
            if 'matches' in data:
                matches_data = data['matches']
            elif 'games' in data:
                matches_data = data['games']
            elif 'events' in data:
                matches_data = data['events']
            elif isinstance(data, list):
                matches_data = data
            elif 'data' in data and isinstance(data['data'], list):
                matches_data = data['data']
            
            # Process each match
            for item in matches_data:
                if isinstance(item, dict):
                    match = self._parse_match_item(item)
                    if match:
                        matches.append(match)
                        
        except Exception as e:
            self.logger.warning(f"[SOCCERSAPI_PARSE_DATA_ERROR] Error parsing widget data: {e}")
        
        return matches
    
    def _parse_match_item(self, item: Dict) -> Optional[Dict]:
        """
        Parse a single match item from widget data
        
        Args:
            item (dict): Single match data
            
        Returns:
            dict: Match dictionary or None
        """
        try:
            # Extract team names
            home_team = self._extract_team_name(item, 'home')
            away_team = self._extract_team_name(item, 'away')
            
            if not home_team or not away_team:
                return None
            
            # Extract league information
            league = self._extract_league_name(item)
            
            # Extract date and time
            match_date, match_time = self._extract_datetime(item)
            
            # Extract additional information
            status = item.get('status', 'Scheduled')
            venue = item.get('venue', 'Unknown Venue')
            
            return {
                "home_team": home_team,  # HOME_UNIT
                "away_team": away_team,  # AWAY_UNIT
                "match_date": match_date,  # DATE_STAMP
                "match_time": match_time,  # TIME_CODE
                "league": league,  # LEAGUE_NET
                "season": "2025-2026",  # Current season
                "home_url": f"#soccersapi_team_{home_team.replace(' ', '_').lower()}",
                "away_url": f"#soccersapi_team_{away_team.replace(' ', '_').lower()}",
                "source": "soccersapi",
                "status": status,
                "venue": venue
            }
            
        except Exception as e:
            self.logger.warning(f"[SOCCERSAPI_PARSE_ITEM_ERROR] Error parsing match item: {e}")
            return None
    
    def _extract_team_name(self, item: Dict, team_type: str) -> str:
        """
        Extract team name from match item
        
        Args:
            item (dict): Match data item
            team_type (str): 'home' or 'away'
            
        Returns:
            str: Team name
        """
        # Try different possible keys for team names
        team_keys = [
            f'{team_type}_team',
            f'{team_type}Team',
            f'{team_type}_name',
            f'{team_type}Name',
            team_type,
            f'team_{team_type}',
        ]
        
        for key in team_keys:
            if key in item:
                team_name = str(item[key]).strip()
                if team_name and team_name.lower() not in ['tbd', 'unknown', '']:
                    return team_name
        
        return ""
    
    def _extract_league_name(self, item: Dict) -> str:
        """
        Extract and normalize league name
        
        Args:
            item (dict): Match data item
            
        Returns:
            str: Normalized league name
        """
        league_keys = ['league', 'competition', 'tournament', 'league_name', 'competition_name']
        
        for key in league_keys:
            if key in item:
                league_name = str(item[key]).strip()
                if league_name:
                    # Normalize the league name
                    normalized = self._normalize_league_name(league_name)
                    return normalized
        
        return "Unknown League"
    
    def _normalize_league_name(self, league_name: str) -> str:
        """
        Normalize league name to standard format
        
        Args:
            league_name (str): Original league name
            
        Returns:
            str: Normalized league name
        """
        league_lower = league_name.lower().strip()
        
        # Check if we have a mapping for this league
        for key, value in self.league_mapping.items():
            if key in league_lower:
                return value
        
        # If no mapping found, return original name capitalized
        return league_name.title()
    
    def _extract_datetime(self, item: Dict) -> tuple:
        """
        Extract date and time from match item
        
        Args:
            item (dict): Match data item
            
        Returns:
            tuple: (match_date, match_time)
        """
        # Try to get date/time information
        date_keys = ['date', 'datetime', 'time', 'kickoff', 'start_time']
        date_value = None
        
        for key in date_keys:
            if key in item:
                date_value = item[key]
                if date_value:
                    break
        
        if date_value:
            try:
                # Handle different date formats
                if isinstance(date_value, str):
                    # Try to parse ISO format
                    if 'T' in date_value:
                        dt = datetime.fromisoformat(date_value.replace('Z', '+00:00'))
                    else:
                        # Try other common formats
                        from dateutil import parser
                        dt = parser.parse(date_value)
                    
                    match_date = dt.strftime('%Y-%m-%d')
                    match_time = dt.strftime('%H:%M')
                    return match_date, match_time
                elif isinstance(date_value, (int, float)):
                    # Unix timestamp
                    dt = datetime.fromtimestamp(date_value)
                    match_date = dt.strftime('%Y-%m-%d')
                    match_time = dt.strftime('%H:%M')
                    return match_date, match_time
            except Exception:
                pass
        
        # Default values
        return 'TBD', 'TBD'
    
    def _parse_widget_html(self, content: str) -> List[Dict]:
        """
        Parse widget HTML content to extract matches
        
        Args:
            content (str): HTML content from widget
            
        Returns:
            list: List of match dictionaries
        """
        matches = []
        
        try:
            from bs4 import BeautifulSoup
            
            soup = BeautifulSoup(content, 'html.parser')
            
            # Look for common match elements in the widget
            match_elements = soup.find_all(['div', 'tr', 'li'], class_=lambda x: x is not None and any(keyword in x.lower() for keyword in ['match', 'game', 'fixture']))
            
            for element in match_elements:
                try:
                    match = self._parse_html_match_element(element)
                    if match:
                        matches.append(match)
                except Exception:
                    continue
                    
        except Exception as e:
            self.logger.warning(f"[SOCCERSAPI_PARSE_HTML_ERROR] Error parsing HTML: {e}")
        
        return matches
    
    def _parse_html_match_element(self, element) -> Optional[Dict]:
        """
        Parse a single HTML element containing match information
        
        Args:
            element: BeautifulSoup element
            
        Returns:
            dict: Match dictionary or None
        """
        try:
            # Extract team names from common HTML structures
            home_team = ""
            away_team = ""
            
            # Try to find team names in the element
            team_elements = element.find_all(['span', 'div', 'td'], class_=lambda x: x is not None and 'team' in x.lower())
            
            if len(team_elements) >= 2:
                home_team = team_elements[0].get_text().strip()
                away_team = team_elements[1].get_text().strip()
            else:
                # Try to find team names by text content
                text_elements = element.find_all(text=True)
                team_texts = [text.strip() for text in text_elements if text.strip() and len(text.strip()) > 2]
                
                if len(team_texts) >= 2:
                    # Assume first two non-empty texts are team names
                    home_team = team_texts[0]
                    away_team = team_texts[1]
            
            if not home_team or not away_team:
                return None
            
            # Extract league if possible
            league = "Unknown League"
            
            # Extract date/time if possible
            match_date = "TBD"
            match_time = "TBD"
            
            return {
                "home_team": home_team,
                "away_team": away_team,
                "match_date": match_date,
                "match_time": match_time,
                "league": league,
                "season": "2025-2026",
                "home_url": f"#soccersapi_team_{home_team.replace(' ', '_').lower()}",
                "away_url": f"#soccersapi_team_{away_team.replace(' ', '_').lower()}",
                "source": "soccersapi",
                "status": "Scheduled"
            }
            
        except Exception as e:
            self.logger.warning(f"[SOCCERSAPI_PARSE_HTML_ELEMENT_ERROR] Error parsing HTML element: {e}")
            return None
    
    def test_connection(self) -> bool:
        """
        Test connection to SoccersAPI widget
        
        Returns:
            bool: True if connection successful, False otherwise
        """
        try:
            widget_url = f"{self.base_url}/livescore-widget"
            response = self.session.get(widget_url, timeout=10)
            return response.status_code == 200
        except Exception as e:
            self.logger.error(f"[SOCCERSAPI_TEST_ERROR] Connection test failed: {e}")
            return False