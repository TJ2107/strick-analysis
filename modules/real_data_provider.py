"""
Real-time data provider for football matches
Provides multiple sources for match data
"""

import requests
import json
import logging
import os
from datetime import datetime, timedelta
import random
from config.settings import API_CONFIG
from .espn_scraper import ESPNSoccerScraper
from .ruedesjoueurs_provider import RuedesjoueursProvider
from .betmines_provider import BetminesProvider
from .jogosdehoje_provider import JogosDeHojeProvider
from .whoscored_provider import WhoScoredProvider
from .meritpredict_provider import MeritPredictProvider
from .bsmsummit_provider import BSMSummitProvider
from .soccersapi_provider import SoccersAPIProvider  # Added SoccersAPI provider
from .utils import exponential_backoff_retry
from .played_matches_filter import PlayedMatchesFilter

class RealDataProvider:
    """Provides real football match data from multiple sources"""
    
    def __init__(self):
        # Initialize only ESPN data source
        try:
            from .espn_scraper import ESPNSoccerScraper
            self.espn_scraper = ESPNSoccerScraper()
            logging.info("[OK] ESPN Soccer scraper initialisé")
        except Exception as e:
            logging.warning(f"[WARNING] Erreur initialisation ESPN scraper: {e}")
            self.espn_scraper = None
        
        # Disable all other data sources
        self.ruedesjoueurs_provider = None
        self.betmines_provider = None
        self.jogosdehoje_provider = None
        self.whoscored_provider = None
        self.meritpredict_provider = None
        self.bsmsummit_provider = None
        self.soccersapi_provider = None
        
        # Updated priority order with only ESPN source
        self.sources = [
            self._get_from_espn_expansion
            # All other sources disabled
        ]
    
    @exponential_backoff_retry(max_retries=2, base_delay=1, max_delay=10)
    def get_todays_matches(self):
        """Get today's matches from ESPN source only"""
        all_matches = []
        
        # Only use ESPN source
        try:
            matches = self._get_from_espn_expansion()
            if matches and isinstance(matches, list):
                # Filter valid matches
                valid_matches = [match for match in matches if self._is_valid_match(match)]
                if valid_matches:
                    logging.info(f"✅ {len(valid_matches)} matchs récupérés depuis ESPN")
                    all_matches.extend(valid_matches)
        except Exception as e:
            logging.warning(f"Erreur source ESPN: {e}")
            import traceback
            logging.error(traceback.format_exc())
        
        # Remove duplicates
        unique_matches = self._remove_duplicate_matches(all_matches)
        # Always return only matches that have not been played.
        return PlayedMatchesFilter().filter_out_played_matches(unique_matches)
    
    @exponential_backoff_retry(max_retries=2, base_delay=1, max_delay=10)
    def expand_matches(self, target_count=100, match_date=None):
        """Expansion function to get target number of matches from ESPN source only"""
        all_matches = []
        
        # Try to get matches only from ESPN source
        try:
            matches = self._get_from_espn_expansion(target_count, match_date)
            if matches and isinstance(matches, list):
                # Filter out invalid matches
                valid_matches = [match for match in matches if self._is_valid_match(match)]
                if valid_matches:
                    all_matches.extend(valid_matches)
                    logging.info(f"[EXPAND] Retrieved {len(valid_matches)} matches from ESPN")
            else:
                logging.info("[EXPAND_EMPTY] No valid matches found via ESPN")
        except Exception as e:
            logging.warning(f"[EXPAND_ERROR] Source ESPN failed: {e}")
            import traceback
            logging.error(traceback.format_exc())
        
        # Remove duplicates based on team names and date
        unique_matches = self._remove_duplicate_matches(all_matches)
        
        # Limit to target count
        final_matches = unique_matches[:target_count]
        
        logging.info(f"[EXPAND] Final count: {len(final_matches)} matches from {len(all_matches)} total")
        return final_matches
    
    def _is_valid_match(self, match):
        """Validate if a match object is valid"""
        if not isinstance(match, dict):
            return False

        if self.espn_scraper:
            match['home_team'] = self.espn_scraper._clean_team_name(str(match.get('home_team', '')))
            match['away_team'] = self.espn_scraper._clean_team_name(str(match.get('away_team', '')))
            
        required_fields = ['home_team', 'away_team']
        for field in required_fields:
            if field not in match or not match[field] or not isinstance(match[field], str):
                return False
                
        # Check team names
        home_team = match['home_team'].strip()
        away_team = match['away_team'].strip()
        
        if not home_team or not away_team or home_team == away_team:
            return False
            
        # Check if team names are valid
        if (len(home_team) < 2 or len(away_team) < 2 or 
            len(home_team) > 50 or len(away_team) > 50):
            return False
            
        # Check if team names are not just numbers
        if home_team.isdigit() or away_team.isdigit():
            return False
            
        # Additional validation to filter out invalid data
        invalid_indicators = [
            'match', 'time', 'tv', 'location', 'tickets', 'stadium', 
            'arena', 'field', 'park', 'line:', 'o/u:', 'tbd', 'postponed',
            'odds', 'by', 'vs', 'v', '@','utc', 'score', 'live', 'preview',
            'ad', 'loading', 'publicité', 'cookie', 'settings'
        ]
        
        home_team_lower = home_team.lower()
        away_team_lower = away_team.lower()
        
        for indicator in invalid_indicators:
            if (indicator in home_team_lower or indicator in away_team_lower):
                return False
            
        return True
    
    def _remove_duplicate_matches(self, matches):
        """Remove duplicate matches based on team names and date"""
        seen = set()
        unique_matches = []
        
        for match in matches:
            try:
                # Create a unique identifier for the match
                home_team = match.get('home_team', '').strip().lower()
                away_team = match.get('away_team', '').strip().lower()
                match_date = match.get('match_date', '').strip()
                
                # Use a tuple as the identifier
                identifier = (home_team, away_team, match_date)
                
                if identifier not in seen:
                    seen.add(identifier)
                    unique_matches.append(match)
            except Exception as e:
                logging.warning(f"Error processing match for deduplication: {e}")
                continue
        
        return unique_matches
    
    def _get_from_espn_expansion(self, target_count=100, match_date=None):
        """Get matches from ESPN using expansion function"""
        if not self.espn_scraper:
            return []
        
        try:
            matches = self.espn_scraper.expand_matches(target_count, match_date)
            if matches and isinstance(matches, list):
                logging.info(f"[EXPANSION_SUCCESS] {len(matches)} matches retrieved from ESPN")
                # Validate matches
                valid_matches = [match for match in matches if self._is_valid_match(match)]
                return valid_matches
            else:
                logging.info("[EXPANSION_EMPTY] No matches found via ESPN expansion")
                return []
        except Exception as e:
            logging.error(f"[EXPANSION_ERROR] ESPN expansion failed: {e}")
            import traceback
            logging.error(traceback.format_exc())
            return []
    
    # Disable all other data sources
    def _get_from_ruedesjoueurs(self):
        """Disabled - Get matches from Ruedesjoueurs"""
        return []
    
    def _get_from_betmines(self):
        """Disabled - Get matches from Betmines"""
        return []
    
    def _get_from_espn(self):
        """Scrape matches from ESPN (simplified)"""
        return []
    
    def _get_from_jogosdehoje(self):
        """Disabled - Get matches from JogosDeHoje"""
        return []
    
    def _get_from_whoscored(self):
        """Disabled - Get matches from WhoScored"""
        return []
    
    def _get_from_meritpredict(self):
        """Disabled - Get matches from MeritPredict"""
        return []
    
    def _get_from_bsmsummit(self):
        """Disabled - Get matches from BSMSummit"""
        return []
    
    def _get_from_soccersapi(self):
        """Disabled - Get matches from SoccersAPI"""
        return []
    
    def _generate_realistic_matches(self):
        """Generate realistic football matches for today"""
        # Even disable generated matches
        return []
    
    def _get_team_league(self, team_name):
        """Get league name for a team"""
        premier_league = ["Manchester City", "Arsenal", "Liverpool", "Chelsea", "Newcastle",
                         "Manchester United", "Tottenham", "Brighton", "Aston Villa", "West Ham",
                         "Crystal Palace", "Fulham", "Wolves", "Everton", "Brentford",
                         "Nottingham Forest", "Luton Town", "Burnley", "Sheffield United", "Bournemouth"]
        
        la_liga = ["Real Madrid", "Barcelona", "Atletico Madrid", "Real Sociedad", "Villarreal",
                  "Real Betis", "Athletic Bilbao", "Valencia", "Sevilla", "Getafe"]
        
        serie_a = ["Inter Milan", "AC Milan", "Juventus", "Napoli", "Roma",
                  "Lazio", "Atalanta", "Fiorentina", "Bologna", "Torino"]
        
        if team_name in premier_league:
            return "Premier League"
        elif team_name in la_liga:
            return "La Liga"
        elif team_name in serie_a:
            return "Serie A"
        else:
            return "Football League"
    
    def get_team_stats_realistic(self, team_name):
        """Generate realistic team statistics"""
        # Base stats with some randomization
        base_stats = {
            "avg_goals_scored": random.uniform(1.2, 2.8),
            "avg_goals_conceded": random.uniform(0.8, 2.2),
            "xG": random.uniform(1.0, 2.5),
            "possession": random.uniform(35, 70),
            "shots_on_target": random.uniform(3, 8),
            "fouls": random.uniform(8, 18),
            "form": self._generate_form()
        }
        
        # Adjust for team quality (simplified)
        top_teams = ["Manchester City", "Arsenal", "Liverpool", "Real Madrid", "Barcelona", "Inter Milan"]
        if team_name in top_teams:
            base_stats["avg_goals_scored"] *= 1.3
            base_stats["avg_goals_conceded"] *= 0.7
            base_stats["xG"] *= 1.2
            base_stats["possession"] *= 1.2
        
        # Add prefixed keys for ML models
        ml_stats = {
            "home_avg_goals_scored": base_stats["avg_goals_scored"],
            "home_avg_goals_conceded": base_stats["avg_goals_conceded"],
            "home_xG": base_stats["xG"],
            "home_possession": base_stats["possession"],
            "home_shots_on_target": base_stats["shots_on_target"],
            "home_fouls": base_stats["fouls"],
            "away_avg_goals_scored": base_stats["avg_goals_scored"],
            "away_avg_goals_conceded": base_stats["avg_goals_conceded"],
            "away_xG": base_stats["xG"],
            "away_possession": base_stats["possession"],
            "away_shots_on_target": base_stats["shots_on_target"],
            "away_fouls": base_stats["fouls"]
        }
        
        # Merge dictionaries
        base_stats.update(ml_stats)
        
        return base_stats
    
    def _generate_form(self):
        """Generate realistic team form (last 10 games)"""
        results = ['W', 'D', 'L']
        weights = [0.4, 0.3, 0.3]  # 40% win, 30% draw, 30% loss
        
        form = []
        for _ in range(10):
            result = random.choices(results, weights=weights)[0]
            form.append(result)
        
        return ''.join(form)