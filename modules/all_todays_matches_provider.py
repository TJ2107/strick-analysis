"""
All Today's Matches Provider for Strick Analysis V.1.0
Provides all football matches for today from all sources, excluding only blocked leagues
"""

import logging
from datetime import datetime
from .real_data_provider import RealDataProvider
from .analyzer import MatchAnalyzer

class AllTodaysMatchesProvider:
    """Provider for all today's football matches, excluding only blocked leagues"""
    
    def __init__(self):
        self.data_provider = RealDataProvider()
        self.analyzer = MatchAnalyzer()
        
    def get_all_todays_matches(self):
        """
        Get all today's matches from all sources, excluding only blocked leagues
        
        Returns:
            list: List of all today's match dictionaries with standardized format
        """
        try:
            logging.info("[ALL_TODAYS_MATCHES] Starting retrieval of all today's matches")
            
            # Get matches from all sources (ESPN expansion)
            all_matches = self.data_provider.expand_matches(100)
            
            if not all_matches:
                logging.warning("[ALL_TODAYS_MATCHES] No matches found from data providers")
                return []
            
            logging.info(f"[ALL_TODAYS_MATCHES] Retrieved {len(all_matches)} matches from all sources")
            
            # Filter out only blocked leagues (like NCAA)
            filtered_matches = self._filter_blocked_leagues(all_matches)
            
            if len(filtered_matches) < len(all_matches):
                blocked_count = len(all_matches) - len(filtered_matches)
                logging.info(f"[ALL_TODAYS_MATCHES] Filtered out {blocked_count} matches from blocked leagues")
            
            # Add today's date to matches that don't have it
            today = datetime.now().strftime('%Y-%m-%d')
            for match in filtered_matches:
                if 'match_date' not in match or not match['match_date']:
                    match['match_date'] = today
            
            logging.info(f"[ALL_TODAYS_MATCHES] Final count: {len(filtered_matches)} matches")
            return filtered_matches
            
        except Exception as e:
            logging.error(f"[ALL_TODAYS_MATCHES] Error retrieving all today's matches: {e}")
            import traceback
            logging.error(traceback.format_exc())
            return []
    
    def _filter_blocked_leagues(self, matches):
        """
        Filter out only blocked leagues from matches
        
        Args:
            matches (list): List of match dictionaries
            
        Returns:
            list: Filtered matches with blocked leagues removed
        """
        try:
            filtered_matches = []
            
            for match in matches:
                league = match.get('league', 'Unknown')
                
                # Check if league is blocked using the analyzer's method
                if not self.analyzer._is_blocked_league(league):
                    filtered_matches.append(match)
                else:
                    logging.info(f"[ALL_TODAYS_MATCHES] Blocked match: {match.get('home_team')} vs {match.get('away_team')} - {league}")
            
            return filtered_matches
            
        except Exception as e:
            logging.error(f"[ALL_TODAYS_MATCHES] Error filtering blocked leagues: {e}")
            # If filtering fails, return all matches
            return matches
    
    def get_matches_summary(self, matches):
        """
        Get summary statistics for matches
        
        Args:
            matches (list): List of match dictionaries
            
        Returns:
            dict: Summary statistics
        """
        try:
            if not matches:
                return {
                    'total_matches': 0,
                    'unique_leagues': 0,
                    'leagues': []
                }
            
            # Get unique leagues
            leagues = list(set(match.get('league', 'Unknown') for match in matches))
            
            return {
                'total_matches': len(matches),
                'unique_leagues': len(leagues),
                'leagues': leagues
            }
            
        except Exception as e:
            logging.error(f"[ALL_TODAYS_MATCHES] Error generating summary: {e}")
            return {
                'total_matches': len(matches) if matches else 0,
                'unique_leagues': 0,
                'leagues': []
            }