"""
Football-Data.org API Provider for Strick Analysis V.1.0
Provides football match data from football-data.org API
"""

import requests
import logging
from datetime import datetime, timedelta
from typing import List, Dict, Optional
import json

class FootballDataProvider:
    """Provider for football-data.org API"""
    
    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key
        self.base_url = "https://api.football-data.org/v4"
        self.headers = {
            'X-Response-Control': 'minified'
        }
        
        # Add API key to headers if provided
        if api_key:
            self.headers['X-Response-Control'] = 'minified'
        
        self.logger = logging.getLogger(__name__)
        
    def get_today_matches(self) -> List[Dict]:
        """
        Fetch today's football matches from football-data.org
        Returns list of match dictionaries with standardized format
        """
        try:
            # Get today's date
            today = datetime.now().strftime('%Y-%m-%d')
            
            # API endpoint for matches
            url = f"{self.base_url}/matches"
            params = {
                'date': today
            }
            
            response = requests.get(url, headers=self.headers, params=params, timeout=30)
            response.raise_for_status()
            
            data = response.json()
            
            if data.get('matches'):
                matches = []
                for match in data['matches']:
                    match_data = self._format_match_data(match)
                    if match_data:
                        matches.append(match_data)
                
                self.logger.info(f"Retrieved {len(matches)} matches from football-data.org")
                return matches
            else:
                self.logger.info("No matches found for today from football-data.org")
                return []
                
        except requests.exceptions.RequestException as e:
            self.logger.error(f"Request error getting matches: {e}")
            return []
        except json.JSONDecodeError as e:
            self.logger.error(f"JSON decode error: {e}")
            return []
        except Exception as e:
            self.logger.error(f"Error fetching matches from football-data.org: {e}")
            return []
    
    def _format_match_data(self, match: Dict) -> Optional[Dict]:
        """Format match data to standardized format"""
        try:
            # Extract basic match info
            home_team = match.get('homeTeam', {}).get('name', 'Unknown')
            away_team = match.get('awayTeam', {}).get('name', 'Unknown')
            
            # Parse match date and time
            match_datetime_str = match.get('utcDate')
            match_date = ""
            match_time = ""
            
            if match_datetime_str:
                try:
                    match_datetime = datetime.fromisoformat(match_datetime_str.replace('Z', '+00:00'))
                    match_date = match_datetime.strftime('%Y-%m-%d')
                    match_time = match_datetime.strftime('%H:%M')
                except ValueError:
                    pass
            
            # Get competition/league name
            league_name = match.get('competition', {}).get('name', 'Unknown League')
            
            # Get match status
            status = match.get('status', 'SCHEDULED')
            
            # Only include scheduled matches
            if status != 'SCHEDULED':
                return None
            
            return {
                'home_team': home_team,
                'away_team': away_team,
                'match_date': match_date,
                'match_time': match_time,
                'league': league_name,
                'source': 'football-data.org'
            }
            
        except Exception as e:
            self.logger.error(f"Error formatting match data: {e}")
            return None
    
    def get_competitions(self) -> List[Dict]:
        """Get list of available competitions"""
        try:
            url = f"{self.base_url}/competitions"
            response = requests.get(url, headers=self.headers, timeout=30)
            response.raise_for_status()
            
            data = response.json()
            
            competitions = []
            if data.get('competitions'):
                for comp in data['competitions']:
                    competitions.append({
                        'id': comp.get('id'),
                        'name': comp.get('name'),
                        'code': comp.get('code'),
                        'area': comp.get('area', {}).get('name', 'Unknown')
                    })
            
            return competitions
            
        except Exception as e:
            self.logger.error(f"Error fetching competitions: {e}")
            return []
    
    def get_competition_matches(self, competition_id: int) -> List[Dict]:
        """Get matches for a specific competition"""
        try:
            url = f"{self.base_url}/competitions/{competition_id}/matches"
            response = requests.get(url, headers=self.headers, timeout=30)
            response.raise_for_status()
            
            data = response.json()
            
            matches = []
            if data.get('matches'):
                for match in data['matches']:
                    match_data = self._format_match_data(match)
                    if match_data:
                        matches.append(match_data)
            
            return matches
            
        except Exception as e:
            self.logger.error(f"Error fetching competition matches: {e}")
            return []
