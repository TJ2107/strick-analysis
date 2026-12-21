"""
Expanded Match Selection System for Under 2.5 Goals Analysis
Provides 5 match filtering categories: All Week, Upcoming, Today, Tomorrow, This Week
"""

import logging
from datetime import datetime, timedelta
from typing import List, Dict, Any

class ExpandedMatchSelector:
    """Handles expanded match selection with 5 categories"""
    
    def __init__(self):
        """Initialize the expanded match selector"""
        self.categories = {
            'all_week': 'Tous les matchs - 100 matchs de la semaine maximum',
            'upcoming': 'Match à venir - 1 heure avant analyse', 
            'today': "Aujourd'hui - matchs du Jour-J",
            'tomorrow': 'Demain - matchs du jour suivant',
            'this_week': 'Cette semaine - tous les matchs de la semaine'
        }
    
    def get_weekly_matches(self, data_provider, target_count=100):
        """Get 20-100 matches for the week"""
        try:
            if hasattr(data_provider, 'expand_matches'):
                return data_provider.expand_matches(target_count)
            else:
                logging.warning("[WARNING] Data provider doesn't support expansion")
                return []
        except Exception as e:
            logging.error(f"[ERROR] Weekly matches retrieval failed: {e}")
            return []
    
    def filter_upcoming_matches(self, matches, hours_ahead=1):
        """Filter matches starting within specified hours"""
        try:
            now = datetime.now()
            cutoff_time = now + timedelta(hours=hours_ahead)
            
            upcoming = []
            for match in matches:
                match_datetime = self._parse_match_datetime(match)
                if match_datetime and now <= match_datetime <= cutoff_time:
                    upcoming.append(match)
            
            logging.info(f"[UPCOMING] {len(upcoming)} matches within {hours_ahead} hour(s)")
            return upcoming
        except Exception as e:
            logging.error(f"[ERROR] Upcoming filter failed: {e}")
            return []
    
    def filter_today_matches(self, matches):
        """Filter matches for today"""
        try:
            today = datetime.now().date()
            today_matches = []
            
            for match in matches:
                match_date = self._parse_match_date(match)
                if match_date == today:
                    today_matches.append(match)
            
            logging.info(f"[TODAY] {len(today_matches)} matches for today")
            return today_matches
        except Exception as e:
            logging.error(f"[ERROR] Today filter failed: {e}")
            return []
    
    def filter_tomorrow_matches(self, matches):
        """Filter matches for tomorrow"""
        try:
            tomorrow = (datetime.now() + timedelta(days=1)).date()
            tomorrow_matches = []
            
            for match in matches:
                match_date = self._parse_match_date(match)
                if match_date == tomorrow:
                    tomorrow_matches.append(match)
            
            logging.info(f"[TOMORROW] {len(tomorrow_matches)} matches for tomorrow")
            return tomorrow_matches
        except Exception as e:
            logging.error(f"[ERROR] Tomorrow filter failed: {e}")
            return []
    
    def filter_this_week_matches(self, matches):
        """Filter matches for this week"""
        try:
            now = datetime.now()
            week_start = now - timedelta(days=now.weekday())  # Monday
            week_end = week_start + timedelta(days=6)  # Sunday
            
            week_matches = []
            
            for match in matches:
                match_date = self._parse_match_date(match)
                if match_date and week_start.date() <= match_date <= week_end.date():
                    week_matches.append(match)
            
            logging.info(f"[THIS_WEEK] {len(week_matches)} matches for this week")
            return week_matches
        except Exception as e:
            logging.error(f"[ERROR] This week filter failed: {e}")
            return []
    
    def _parse_match_datetime(self, match):
        """Parse match date and time"""
        try:
            match_date = match.get('match_date', '')
            match_time = match.get('match_time', '15:00')
            
            if not match_date or match_date == 'TBD':
                return None
            
            # Parse date
            date_parts = match_date.split('-')
            year = int(date_parts[0])
            month = int(date_parts[1])
            day = int(date_parts[2])
            
            # Parse time
            if ':' in match_time and match_time != 'TBD':
                time_parts = match_time.split(':')
                hour = int(time_parts[0])
                minute = int(time_parts[1])
            else:
                hour, minute = 15, 0
            
            return datetime(year, month, day, hour, minute)
        except Exception:
            return None
    
    def _parse_match_date(self, match):
        """Parse match date only"""
        try:
            match_date = match.get('match_date', '')
            
            if not match_date or match_date == 'TBD':
                return None
            
            date_parts = match_date.split('-')
            year = int(date_parts[0])
            month = int(date_parts[1])
            day = int(date_parts[2])
            
            return datetime(year, month, day).date()
        except Exception:
            return None