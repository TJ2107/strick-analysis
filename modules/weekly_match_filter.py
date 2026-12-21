"""
Weekly Match Filter Module
Filters matches to show only upcoming matches for the entire week, excluding current or past matches
"""

from datetime import datetime, timedelta
import logging
import pandas as pd


class WeeklyMatchFilter:
    """Filter for upcoming matches for the entire week"""
    
    def __init__(self):
        """Initialize the weekly match filter"""
        self.current_time = datetime.now()
        self.week_end = self.current_time.date() + timedelta(days=7)
        
    def filter_weekly_matches(self, matches):
        """
        Filter matches to show only upcoming matches for the entire week
        
        Args:
            matches (list): List of match dictionaries
            
        Returns:
            list: Filtered list containing only upcoming matches for the week
        """
        if not matches:
            return []
        
        weekly_matches = []
        today = self.current_time.date()
        current_hour = self.current_time.hour
        current_minute = self.current_time.minute
        
        logging.info(f"[WEEKLY_FILTER] Current time: {self.current_time.strftime('%H:%M')} on {today}")
        logging.info(f"[WEEKLY_FILTER] Week end date: {self.week_end}")
        
        for match in matches:
            try:
                match_date = match.get('match_date', 'TBD')
                match_time = match.get('match_time', 'TBD')
                
                # Skip matches without proper date/time
                if match_date == 'TBD' or not match_date:
                    continue
                
                # Parse match date
                if isinstance(match_date, str):
                    match_date_obj = datetime.strptime(match_date, '%Y-%m-%d').date()
                else:
                    match_date_obj = match_date
                
                # Only include matches within the week range (today to 7 days ahead)
                if not (today <= match_date_obj <= self.week_end):
                    continue
                
                # For today's matches, check if match time is in the future
                if match_date_obj == today:
                    if self._is_upcoming_match(match_time, current_hour, current_minute):
                        weekly_matches.append(match)
                        logging.info(f"[OK] Added: {match.get('home_team')} vs {match.get('away_team')} at {match_time} on {match_date}")
                    else:
                        logging.info(f"[FALLBACK] Excluded: {match.get('home_team')} vs {match.get('away_team')} at {match_time} (already started)")
                else:
                    # For future dates within the week, include all matches
                    weekly_matches.append(match)
                    logging.info(f"[OK] Added: {match.get('home_team')} vs {match.get('away_team')} at {match_time} on {match_date}")
                    
            except Exception as e:
                logging.warning(f"[ERROR] Error processing match: {e}")
                continue
        
        logging.info(f"[ANALYSIS] Filtered {len(weekly_matches)} weekly matches from {len(matches)} total")
        return weekly_matches
    
    def _is_upcoming_match(self, match_time, current_hour, current_minute):
        """
        Check if a match is upcoming (in the future)
        
        Args:
            match_time (str): Match time string
            current_hour (int): Current hour
            current_minute (int): Current minute
            
        Returns:
            bool: True if match is upcoming, False otherwise
        """
        if match_time == 'TBD' or not match_time:
            # If time is TBD, consider it upcoming
            return True
        
        try:
            # Handle different time formats
            if ':' in match_time:
                # Extract hour and minute from time like "15:30"
                time_parts = match_time.split(':')
                match_hour = int(time_parts[0])
                match_minute = int(time_parts[1]) if len(time_parts) > 1 else 0
                
                # Create time objects for comparison
                current_total_minutes = current_hour * 60 + current_minute
                match_total_minutes = match_hour * 60 + match_minute
                
                # Add buffer time (consider match upcoming if within 15 minutes)
                buffer_minutes = 15
                
                # Match is upcoming if it's more than buffer time in the future
                return match_total_minutes > (current_total_minutes + buffer_minutes)
            
            else:
                # If time format is unclear, consider it upcoming
                return True
                
        except Exception as e:
            logging.warning(f"[TIME_PARSE] Error parsing time '{match_time}': {e}")
            # If we can't parse time, consider it upcoming to be safe
            return True
    
    def filter_dataframe_weekly(self, df):
        """
        Filter a pandas DataFrame to show only upcoming matches for the week
        
        Args:
            df (pandas.DataFrame): DataFrame with match data
            
        Returns:
            pandas.DataFrame: Filtered DataFrame with weekly matches only
        """
        if df.empty:
            return df
        
        # Convert DataFrame to list of dictionaries
        matches = df.to_dict('records')
        
        # Filter weekly matches
        weekly_matches = self.filter_weekly_matches(matches)
        
        # Convert back to DataFrame
        if weekly_matches:
            return pd.DataFrame(weekly_matches)
        else:
            return pd.DataFrame()
    
    def add_time_status(self, matches):
        """
        Add time status information to matches
        
        Args:
            matches (list): List of match dictionaries
            
        Returns:
            list: Matches with added time_status field
        """
        today = self.current_time.date()
        
        for match in matches:
            try:
                match_date = match.get('match_date', 'TBD')
                match_time = match.get('match_time', 'TBD')
                
                # Parse match date
                if isinstance(match_date, str):
                    match_date_obj = datetime.strptime(match_date, '%Y-%m-%d').date()
                else:
                    match_date_obj = match_date
                
                # Check if match is within the week range
                if today <= match_date_obj <= self.week_end:
                    # For today's matches, check if match time is in the future
                    if match_date_obj == self.current_time.date():
                        current_hour = self.current_time.hour
                        current_minute = self.current_time.minute
                        if self._is_upcoming_match(match_time, current_hour, current_minute):
                            match['time_status'] = 'UPCOMING_TODAY'
                            match['status_color'] = '#00ff88'  # Green for upcoming today
                        else:
                            match['time_status'] = 'PAST/CURRENT'
                            match['status_color'] = '#ff4444'  # Red for past/current
                    else:
                        # Future matches within the week
                        match['time_status'] = 'UPCOMING_WEEK'
                        match['status_color'] = '#0088ff'  # Blue for upcoming this week
                else:
                    match['time_status'] = 'OUT_OF_RANGE'
                    match['status_color'] = '#888888'  # Gray for out of range
                    
            except Exception as e:
                match['time_status'] = 'UNKNOWN'
                match['status_color'] = '#ffaa00'  # Yellow for unknown
                
        return matches
    
    def get_next_match_time(self, matches):
        """
        Get the time of the next upcoming match
        
        Args:
            matches (list): List of match dictionaries
            
        Returns:
            str: Time of next match or None
        """
        weekly_matches = self.filter_weekly_matches(matches)
        
        if not weekly_matches:
            return None
        
        # Sort by date and time and return the earliest
        try:
            sorted_matches = sorted(weekly_matches, key=lambda x: (x.get('match_date', '9999-12-31'), x.get('match_time', 'ZZZ')))
            next_match = sorted_matches[0]
            return f"{next_match.get('match_date')} {next_match.get('match_time')}"
        except Exception as e:
            logging.error(f"[NEXT_MATCH] Error getting next match: {e}")
            if weekly_matches:
                return f"{weekly_matches[0].get('match_date')} {weekly_matches[0].get('match_time')}"
            return None
    
    def get_summary_stats(self, matches):
        """
        Get summary statistics for weekly vs total matches
        
        Args:
            matches (list): List of match dictionaries
            
        Returns:
            dict: Summary statistics
        """
        total_matches = len(matches)
        weekly_matches = self.filter_weekly_matches(matches)
        weekly_count = len(weekly_matches)
        
        # Count today's matches separately
        today = self.current_time.date()
        today_matches = [
            match for match in weekly_matches 
            if match.get('match_date') == today.strftime('%Y-%m-%d')
        ]
        today_count = len(today_matches)
        
        return {
            'total_matches': total_matches,
            'weekly_count': weekly_count,
            'today_count': today_count,
            'future_count': weekly_count - today_count,
            'past_current_count': total_matches - weekly_count,
            'weekly_percentage': (weekly_count / total_matches * 100) if total_matches > 0 else 0,
            'next_match_time': self.get_next_match_time(matches)
        }