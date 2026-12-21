"""
ESPN API Provider for Strick Analysis V.1.0
Provides football match data from ESPN API v2 using structured JSON data
"""

import requests
import logging
from datetime import datetime, timedelta
import json
from typing import List, Dict, Optional


class ESPNAPIProvider:
    """Provider for ESPN soccer data using the ESPN API v2"""
    
    def __init__(self):
        self.logger = logging.getLogger(__name__)
        self.base_url = "https://sports.core.api.espn.com/v2/sports/soccer"
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept': 'application/json',
            'Accept-Language': 'en-US,en;q=0.5',
            'Connection': 'keep-alive'
        })
        
        # Common league IDs for ESPN API
        self.league_ids = {
            'eng.1': 'Premier League',
            'esp.1': 'La Liga',
            'ger.1': 'Bundesliga',
            'ita.1': 'Serie A',
            'fra.1': 'Ligue 1',
            'usa.1': 'MLS',
            'uefa.champions': 'Champions League',
            'uefa.europa': 'Europa League'
        }
    
    def expand_matches(self, target_count: int = 20) -> List[Dict]:
        """
        Expansion function to retrieve target number of matches from ESPN API
        
        Args:
            target_count (int): Target number of matches to retrieve
            
        Returns:
            list: List of match dictionaries with enhanced information
        """
        self.logger.info(f"[ESPN_API] Starting ESPN API match retrieval for {target_count} matches")
        
        all_matches = []
        
        try:
            # Get matches from specific leagues for better time information
            for league_id, league_name in self.league_ids.items():
                if len(all_matches) >= target_count:
                    break
                    
                league_matches = self._get_league_schedule(league_id, league_name)
                all_matches.extend(league_matches)
            
            # If we still need more matches, get active schedules
            if len(all_matches) < target_count:
                active_matches = self._get_active_schedules()
                all_matches.extend(active_matches)
            
            # Limit to target count
            final_matches = all_matches[:target_count]
            
            self.logger.info(f"[ESPN_API_SUCCESS] Retrieved {len(final_matches)} matches from ESPN API")
            return final_matches
            
        except Exception as e:
            self.logger.error(f"[ESPN_API_ERROR] ESPN API retrieval failed: {e}")
            return []
    
    def _get_league_schedule(self, league_id: str, league_name: str) -> List[Dict]:
        """
        Get schedule for a specific league from ESPN API
        
        Args:
            league_id (str): ESPN league ID
            league_name (str): Human-readable league name
            
        Returns:
            list: List of match dictionaries
        """
        try:
            self.logger.info(f"[ESPN_API_LEAGUE] Fetching {league_name} schedule from API")
            
            # Get league data
            league_url = f"{self.base_url}/leagues/{league_id}"
            league_response = self.session.get(league_url, timeout=15)
            league_response.raise_for_status()
            
            league_data = league_response.json()
            
            # Look for schedule link in league data
            schedule_url = None
            if 'links' in league_data:
                for link in league_data['links']:
                    if 'rel' in link and ('schedule' in link['rel'] or 'fixtures' in link['rel']):
                        schedule_url = link['href']
                        break
            
            # If we found a schedule URL, fetch the schedule
            if schedule_url:
                schedule_response = self.session.get(schedule_url, timeout=15)
                schedule_response.raise_for_status()
                
                schedule_data = schedule_response.json()
                
                if 'events' in schedule_data:
                    matches = self._parse_events(schedule_data['events'], league_name)
                    self.logger.info(f"[ESPN_API_PARSE] Found {len(matches)} matches in {league_name}")
                    return matches
            
            return []
            
        except requests.RequestException as e:
            self.logger.error(f"[ESPN_API_REQUEST_ERROR] Failed to fetch {league_name} schedule: {e}")
            return []
        except Exception as e:
            self.logger.error(f"[ESPN_API_PARSE_ERROR] Failed to parse {league_name} schedule: {e}")
            return []
    
    def _get_active_schedules(self) -> List[Dict]:
        """
        Get active schedules from ESPN API
        
        Returns:
            list: List of match dictionaries
        """
        try:
            self.logger.info("[ESPN_API_ACTIVE] Fetching active schedules from API")
            
            # Get active schedules
            active_url = f"{self.base_url}/schedules"
            active_response = self.session.get(active_url, timeout=15)
            active_response.raise_for_status()
            
            active_data = active_response.json()
            
            if 'events' in active_data:
                matches = self._parse_events(active_data['events'], "ESPN Soccer")
                self.logger.info(f"[ESPN_API_ACTIVE_PARSE] Found {len(matches)} matches in active schedules")
                return matches
            
            return []
            
        except requests.RequestException as e:
            self.logger.error(f"[ESPN_API_ACTIVE_ERROR] Failed to fetch active schedules: {e}")
            return []
        except Exception as e:
            self.logger.error(f"[ESPN_API_ACTIVE_PARSE_ERROR] Failed to parse active schedules: {e}")
            return []
    
    def _parse_events(self, events: List[Dict], league_name: str) -> List[Dict]:
        """
        Parse ESPN API events into match dictionaries
        
        Args:
            events (list): List of ESPN API event objects
            league_name (str): League name for the events
            
        Returns:
            list: List of match dictionaries
        """
        matches = []
        
        for event in events:
            try:
                match_data = self._parse_event(event, league_name)
                if match_data:
                    matches.append(match_data)
            except Exception as e:
                self.logger.warning(f"[ESPN_API_EVENT_PARSE] Failed to parse event: {e}")
                continue
        
        return matches
    
    def _parse_event(self, event: Dict, league_name: str) -> Optional[Dict]:
        """
        Parse a single ESPN API event into a match dictionary
        
        Args:
            event (dict): ESPN API event object
            league_name (str): League name for the event
            
        Returns:
            dict: Match data dictionary or None
        """
        try:
            # Extract basic event information
            event_id = event.get('id', '')
            event_date = event.get('date', '')
            
            # Parse date and time
            match_date = 'TBD'
            match_time = 'TBD'
            if event_date:
                try:
                    dt = datetime.fromisoformat(event_date.replace('Z', '+00:00'))
                    match_date = dt.strftime('%Y-%m-%d')
                    match_time = dt.strftime('%H:%M')
                except Exception:
                    pass
            
            # Extract competitors (teams)
            competitors = event.get('competitions', [{}])[0].get('competitors', [])
            if len(competitors) >= 2:
                home_team_data = competitors[0]
                away_team_data = competitors[1]
                
                # Determine home/away based on homeAway field
                if home_team_data.get('homeAway') == 'away':
                    home_team_data, away_team_data = away_team_data, home_team_data
                
                home_team = home_team_data.get('team', {}).get('displayName', 'Unknown Team')
                away_team = away_team_data.get('team', {}).get('displayName', 'Unknown Team')
                
                # Extract additional information
                venue = event.get('competitions', [{}])[0].get('venue', {}).get('fullName', 'Unknown Venue')
                status = event.get('status', {}).get('type', {}).get('description', 'Scheduled')
                
                return {
                    "home_team": home_team,  # HOME_UNIT
                    "away_team": away_team,  # AWAY_UNIT
                    "match_date": match_date,  # DATE_STAMP
                    "match_time": match_time,  # TIME_CODE
                    "league": league_name,  # LEAGUE_NET
                    "season": "2025-2026",  # Current season
                    "home_url": f"#espn_api_team_{home_team.replace(' ', '_').lower()}",
                    "away_url": f"#espn_api_team_{away_team.replace(' ', '_').lower()}",
                    "source": "espn_api",
                    "event_id": event_id,
                    "venue": venue,
                    "status": status
                }
            
            return None
            
        except Exception as e:
            self.logger.warning(f"[ESPN_API_EVENT_PARSE] Failed to parse event: {e}")
            return None
    
    def test_connection(self) -> bool:
        """
        Test connection to ESPN API
        
        Returns:
            bool: True if connection successful, False otherwise
        """
        try:
            response = self.session.get(self.base_url, timeout=10)
            return response.status_code == 200
        except Exception as e:
            self.logger.error(f"[ESPN_API_TEST] Connection test failed: {e}")
            return False