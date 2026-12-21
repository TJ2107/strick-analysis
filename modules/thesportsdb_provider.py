"""
TheSportsDB Provider for Strick Analysis V.1.0
Provides football match data and team information from TheSportsDB.com
"""

import requests
import logging
from datetime import datetime, timedelta
from typing import List, Dict, Optional
import json

class TheSportsDBProvider:
    """Provider for TheSportsDB.com football data"""
    
    def __init__(self, api_key: Optional[str] = None):
        self.base_url = "https://www.thesportsdb.com/api/v1/json"
        self.base_url_v2 = "https://www.thesportsdb.com/api/v2/json"
        self.api_key = api_key
        self.logger = logging.getLogger(__name__)
        
    def get_today_matches(self) -> List[Dict]:
        """
        Fetch today's football matches from TheSportsDB
        Returns list of match dictionaries with standardized format
        """
        try:
            today = datetime.now().strftime('%Y-%m-%d')
            
            # Get fixtures for today from major leagues
            leagues = [
                "4328",  # English Premier League
                "4335",  # Spanish La Liga
                "4331",  # Italian Serie A
                "4332",  # German Bundesliga
                "4334",  # French Ligue 1
            ]
            
            all_matches = []
            for league_id in leagues:
                matches = self._get_league_fixtures(league_id, today)
                all_matches.extend(matches)
            
            if not all_matches:
                self.logger.warning("No fixtures found for today from TheSportsDB")
                return []
            
            formatted_matches = []
            for match in all_matches:
                match_data = self._format_match_data(match)
                if match_data:
                    formatted_matches.append(match_data)
            
            self.logger.info(f"Retrieved {len(formatted_matches)} matches from TheSportsDB")
            return formatted_matches
            
        except Exception as e:
            self.logger.error(f"Error fetching matches from TheSportsDB: {e}")
            return []
    
    def _get_league_fixtures(self, league_id: str, date: str) -> List[Dict]:
        """Get fixtures for a specific league and date"""
        try:
            # TheSportsDB uses different endpoints for fixtures
            # We'll try the events endpoint for the league
            url = f"{self.base_url}/3/eventsday.php"
            params = {
                'd': date,
                'l': league_id
            }
            
            response = requests.get(url, params=params, timeout=30)
            response.raise_for_status()
            
            data = response.json()
            
            if data and data.get('events'):
                return data['events']
            else:
                return []
                
        except requests.exceptions.RequestException as e:
            self.logger.error(f"Request error getting league fixtures: {e}")
            return []
        except json.JSONDecodeError as e:
            self.logger.error(f"JSON decode error: {e}")
            return []
    
    def get_team_info(self, team_name: str) -> Optional[Dict]:
        """Get team information from TheSportsDB"""
        try:
            url = f"{self.base_url}/3/searchteams.php"
            params = {'t': team_name}
            
            response = requests.get(url, params=params, timeout=30)
            response.raise_for_status()
            
            data = response.json()
            
            if data and data.get('teams') and len(data['teams']) > 0:
                return data['teams'][0]
            
            return None
            
        except Exception as e:
            self.logger.warning(f"Could not get team info for {team_name}: {e}")
            return None
    
    def _format_match_data(self, event: Dict) -> Optional[Dict]:
        """Format match data to standardized format"""
        try:
            # Extract basic match info
            home_team = event.get('strHomeTeam', 'Unknown')
            away_team = event.get('strAwayTeam', 'Unknown')
            match_date = event.get('dateEvent', '')
            match_time = event.get('strTime', '')
            league_name = event.get('strLeague', 'Unknown')
            
            # Parse match datetime
            match_datetime = None
            if match_date and match_time:
                try:
                    match_datetime = datetime.strptime(f"{match_date} {match_time}", "%Y-%m-%d %H:%M:%S")
                except ValueError:
                    try:
                        match_datetime = datetime.strptime(match_date, "%Y-%m-%d")
                    except ValueError:
                        match_datetime = None
            
            # Get team information for better analysis
            home_team_info = self.get_team_info(home_team)
            away_team_info = self.get_team_info(away_team)
            
            # Generate basic probabilities (TheSportsDB doesn't provide betting odds)
            prob_under_2_5 = self._estimate_under_probability(home_team_info, away_team_info)
            prob_btts = self._estimate_btts_probability(home_team_info, away_team_info)
            
            # Calculate confidence based on available data
            confidence = self._calculate_confidence(event, home_team_info, away_team_info)
            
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
                'source': 'TheSportsDB'
            }
            
        except Exception as e:
            self.logger.error(f"Error formatting match data: {e}")
            return None
    
    def _estimate_under_probability(self, home_info: Optional[Dict], away_info: Optional[Dict]) -> float:
        """Estimate Under 2.5 probability based on team info"""
        # Basic estimation - can be improved with historical data
        base_prob = 0.45  # Default 45% for Under 2.5
        
        # Adjust based on team information if available
        if home_info and away_info:
            # Check if teams are defensive (basic heuristic)
            home_league = home_info.get('strLeague', '')
            away_league = away_info.get('strLeague', '')
            
            # Serie A and defensive leagues tend to have more under 2.5
            if 'Serie A' in home_league or 'Serie A' in away_league:
                base_prob += 0.1
            
            # Premier League tends to have more goals
            if 'Premier League' in home_league and 'Premier League' in away_league:
                base_prob -= 0.05
        
        return min(max(base_prob, 0.1), 0.9)
    
    def _estimate_btts_probability(self, home_info: Optional[Dict], away_info: Optional[Dict]) -> float:
        """Estimate BTTS probability based on team info"""
        # Basic estimation - can be improved with historical data
        base_prob = 0.55  # Default 55% for BTTS
        
        # Adjust based on team information if available
        if home_info and away_info:
            home_league = home_info.get('strLeague', '')
            away_league = away_info.get('strLeague', '')
            
            # Premier League and attacking leagues tend to have more BTTS
            if 'Premier League' in home_league and 'Premier League' in away_league:
                base_prob += 0.1
            
            # Bundesliga also tends to be high-scoring
            if 'Bundesliga' in home_league and 'Bundesliga' in away_league:
                base_prob += 0.08
        
        return min(max(base_prob, 0.1), 0.9)
    
    def _calculate_confidence(self, event: Dict, home_info: Optional[Dict], away_info: Optional[Dict]) -> float:
        """Calculate confidence score based on available data"""
        try:
            base_confidence = 6.0  # Base confidence for TheSportsDB
            
            # Increase confidence if we have team information
            if home_info and away_info:
                base_confidence += 1.5
            
            # Increase confidence for major leagues
            league = event.get('strLeague', '')
            major_leagues = ['Premier League', 'La Liga', 'Serie A', 'Bundesliga', 'Ligue 1']
            if any(major in league for major in major_leagues):
                base_confidence += 1.0
            
            # Increase confidence if match has detailed info
            if event.get('strVenue') and event.get('strTime'):
                base_confidence += 0.5
            
            return min(base_confidence, 9.0)
            
        except Exception:
            return 6.0
    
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
        """Get enhanced team statistics using TheSportsDB data"""
        team_info = self.get_team_info(team_name)
        
        if not team_info:
            return {
                'goals_scored': 0,
                'goals_conceded': 0,
                'matches_played': 0,
                'wins': 0,
                'draws': 0,
                'losses': 0,
                'league': 'Unknown',
                'founded': 'Unknown',
                'stadium': 'Unknown'
            }
        
        return {
            'goals_scored': 0,  # Would need additional API calls for season stats
            'goals_conceded': 0,
            'matches_played': 0,
            'wins': 0,
            'draws': 0,
            'losses': 0,
            'league': team_info.get('strLeague', 'Unknown'),
            'founded': team_info.get('intFormedYear', 'Unknown'),
            'stadium': team_info.get('strStadium', 'Unknown'),
            'description': team_info.get('strDescriptionEN', ''),
            'badge': team_info.get('strBadge', ''),
            'website': team_info.get('strWebsite', '')
        }
    
    def get_h2h_stats(self, home_team: str, away_team: str) -> Dict:
        """Get head-to-head statistics (basic implementation)"""
        return {
            'total_matches': 0,
            'home_wins': 0,
            'away_wins': 0,
            'draws': 0,
            'avg_goals': 0.0,
            'source': 'TheSportsDB'
        }
    
    def lookup_events(self, event_ids: List[int]) -> List[Dict]:
        """
        Lookup specific events by their IDs
        """
        events_data = []
        
        for event_id in event_ids:
            try:
                url = f"{self.base_url}/3/lookupevent.php"
                params = {'id': event_id}
                
                response = requests.get(url, params=params, timeout=30)
                response.raise_for_status()
                
                data = response.json()
                
                if data and data.get('events'):
                    for event in data['events']:
                        date_event = event.get("dateEvent", "")
                        home_team = event.get("strHomeTeam", "")
                        away_team = event.get("strAwayTeam", "")
                        
                        events_data.append({
                            'event_id': event_id,
                            'date_event': date_event,
                            'home_team': home_team,
                            'away_team': away_team,
                            'match_info': f"{date_event}: {home_team} vs {away_team}"
                        })
                        
                        self.logger.info(f"{date_event}: {home_team} vs {away_team}")
                
            except Exception as e:
                self.logger.error(f"Error looking up event {event_id}: {e}")
                continue
        
        return events_data
    
    def get_all_leagues(self) -> Optional[Dict]:
        """
        Get all leagues using API v2 (requires API key)
        """
        if not self.api_key:
            self.logger.warning("API key required for v2 endpoints")
            return None
        
        try:
            url = f"{self.base_url_v2}/all/leagues"
            
            headers = {
                "X-API-KEY": self.api_key,
                "Content-Type": "application/json"
            }
            
            response = requests.get(url, headers=headers, timeout=30)
            
            if response.status_code == 200:
                data = response.json()
                self.logger.info("Successfully retrieved all leagues")
                return data
            else:
                self.logger.error(f"Request failed with status code: {response.status_code}")
                return None
                
        except Exception as e:
            self.logger.error(f"Error getting all leagues: {e}")
            return None
