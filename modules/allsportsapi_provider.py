"""
AllSportsAPI Provider for Strick Analysis V.1.0
Provides real football match data and probabilities from AllSportsAPI.com
"""

import requests
import logging
from datetime import datetime, timedelta
from typing import List, Dict, Optional
import json

class AllSportsAPIProvider:
    """Provider for AllSportsAPI.com football data"""
    
    def __init__(self, api_key: str):
        self.api_key = api_key
        self.base_url = "https://apiv2.allsportsapi.com/football"
        self.logger = logging.getLogger(__name__)
        
    def get_today_matches(self) -> List[Dict]:
        """
        Fetch today's football matches from AllSportsAPI
        Returns list of match dictionaries with standardized format
        """
        try:
            today = datetime.now().strftime('%Y-%m-%d')
            
            # Get fixtures for today
            fixtures = self._get_fixtures(from_date=today, to_date=today)
            
            if not fixtures:
                self.logger.warning("No fixtures found for today from AllSportsAPI")
                return []
            
            matches = []
            for fixture in fixtures:
                # Get probabilities for this match if available
                probabilities = self._get_match_probabilities(fixture.get('event_key'))
                
                match_data = self._format_match_data(fixture, probabilities)
                if match_data:
                    matches.append(match_data)
            
            self.logger.info(f"Retrieved {len(matches)} matches from AllSportsAPI")
            return matches
            
        except Exception as e:
            self.logger.error(f"Error fetching matches from AllSportsAPI: {e}")
            return []
    
    def _get_fixtures(self, from_date: str, to_date: str) -> List[Dict]:
        """Get fixtures from AllSportsAPI"""
        try:
            params = {
                'met': 'Fixtures',
                'APIkey': self.api_key,
                'from': from_date,
                'to': to_date
            }
            
            response = requests.get(self.base_url, params=params, timeout=30)
            response.raise_for_status()
            
            data = response.json()
            
            if data.get('success') == 1:
                return data.get('result', [])
            else:
                self.logger.error(f"AllSportsAPI error: {data}")
                return []
                
        except requests.exceptions.RequestException as e:
            self.logger.error(f"Request error getting fixtures: {e}")
            return []
        except json.JSONDecodeError as e:
            self.logger.error(f"JSON decode error: {e}")
            return []
    
    def _get_match_probabilities(self, event_key: str) -> Optional[Dict]:
        """Get match probabilities from AllSportsAPI"""
        try:
            if not event_key:
                return None
                
            params = {
                'met': 'Probabilities',
                'APIkey': self.api_key,
                'matchId': event_key
            }
            
            response = requests.get(self.base_url, params=params, timeout=30)
            response.raise_for_status()
            
            data = response.json()
            
            if data.get('success') == 1 and data.get('result'):
                return data['result'][0] if isinstance(data['result'], list) else data['result']
            
            return None
            
        except Exception as e:
            self.logger.warning(f"Could not get probabilities for match {event_key}: {e}")
            return None
    
    def _format_match_data(self, fixture: Dict, probabilities: Optional[Dict] = None) -> Optional[Dict]:
        """Format match data to standardized format"""
        try:
            # Extract basic match info
            home_team = fixture.get('event_home_team', 'Unknown')
            away_team = fixture.get('event_away_team', 'Unknown')
            match_date = fixture.get('event_date', '')
            match_time = fixture.get('event_time', '')
            league_name = fixture.get('league_name', 'Unknown')
            
            # Parse match datetime
            match_datetime = None
            if match_date and match_time:
                try:
                    match_datetime = datetime.strptime(f"{match_date} {match_time}", "%Y-%m-%d %H:%M")
                except ValueError:
                    match_datetime = datetime.strptime(match_date, "%Y-%m-%d")
            
            # Extract probabilities if available
            prob_under_2_5 = 0.0
            prob_btts = 0.0
            confidence = 5.0  # Default confidence
            
            if probabilities:
                # AllSportsAPI provides probabilities as percentages
                prob_under_2_5 = float(probabilities.get('event_U', 0)) / 100.0
                prob_btts = float(probabilities.get('event_bts', 0)) / 100.0
                
                # Calculate confidence based on available data quality
                confidence = self._calculate_confidence(probabilities)
            
            # Determine recommended bet
            bet_recommendation = "BTTS" if prob_btts > 0.5 else "Under 2.5"
            
            # Format time factor
            time_factor = self._get_time_factor(match_datetime)
            
            return {
                'home_team': home_team,
                'away_team': away_team,
                'match_date': match_date,
                'match_time': match_time,
                'match_day': match_datetime.strftime('%A %d %B %Y') if match_datetime else 'TBD',
                'league': league_name,
                'prob_under_2_5': prob_under_2_5,
                'prob_btts': prob_btts,
                'confidence': confidence,
                'bet': bet_recommendation,
                'time_factor': time_factor,
                'source': 'AllSportsAPI'
            }
            
        except Exception as e:
            self.logger.error(f"Error formatting match data: {e}")
            return None
    
    def _calculate_confidence(self, probabilities: Dict) -> float:
        """Calculate confidence score based on available probability data"""
        try:
            # Check how many probability fields are available
            prob_fields = ['event_HW', 'event_D', 'event_AW', 'event_O', 'event_U', 'event_bts']
            available_probs = sum(1 for field in prob_fields if probabilities.get(field))
            
            # Base confidence on data completeness
            base_confidence = min(available_probs * 1.5, 8.0)
            
            # Adjust based on probability values (more extreme values = higher confidence)
            btts_prob = float(probabilities.get('event_bts', 50))
            under_prob = float(probabilities.get('event_U', 50))
            
            # Higher confidence for more extreme probabilities
            prob_factor = abs(btts_prob - 50) / 50 + abs(under_prob - 50) / 50
            
            final_confidence = min(base_confidence + prob_factor, 9.5)
            return round(final_confidence, 1)
            
        except Exception:
            return 5.0
    
    def _get_time_factor(self, match_datetime: Optional[datetime]) -> str:
        """Get time factor description for the match"""
        if not match_datetime:
            return "Heure inconnue"
        
        hour = match_datetime.hour
        
        if 6 <= hour < 12:
            return "Matin - Match matinal"
        elif 12 <= hour < 18:
            return "Après-midi - Match classique"
        elif 18 <= hour <= 23:
            return "Soirée - Match en prime time"
        else:
            return "Nuit - Match tardif"
    
    def get_team_stats(self, team_name: str) -> Dict:
        """Get team statistics (placeholder for future implementation)"""
        return {
            'goals_scored': 0,
            'goals_conceded': 0,
            'matches_played': 0,
            'wins': 0,
            'draws': 0,
            'losses': 0
        }
    
    def get_h2h_stats(self, home_team: str, away_team: str) -> Dict:
        """Get head-to-head statistics (placeholder for future implementation)"""
        return {
            'total_matches': 0,
            'home_wins': 0,
            'away_wins': 0,
            'draws': 0,
            'avg_goals': 0.0
        }
