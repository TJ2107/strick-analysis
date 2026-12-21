"""
Upcoming Match Filter Module
Filters matches to show only upcoming matches of the day, excluding current or past matches
"""

from datetime import datetime, timedelta
import logging
import pandas as pd


class UpcomingMatchFilter:
    """Filter for upcoming matches only"""
    
    def __init__(self):
        """Initialize the upcoming match filter"""
        self.current_time = datetime.now()
        
    def filter_upcoming_matches(self, matches):
        """
        Filter matches to show only upcoming matches of the day
        
        Args:
            matches (list): List of match dictionaries
            
        Returns:
            list: Filtered list containing only upcoming matches
        """
        if not matches:
            return []
        
        upcoming_matches = []
        today = self.current_time.date()
        current_hour = self.current_time.hour
        current_minute = self.current_time.minute
        
        logging.info(f"[UPCOMING_FILTER] Current time: {self.current_time.strftime('%H:%M')} on {today}")
        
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
                
                # Only include today's matches
                if match_date_obj != today:
                    continue
                
                # Check if match time is in the future
                if self._is_upcoming_match(match_time, current_hour, current_minute):
                    upcoming_matches.append(match)
                    logging.info(f"[OK] Added: {match.get('home_team')} vs {match.get('away_team')} at {match_time}")
                else:
                    logging.info(f"[FALLBACK] Excluded: {match.get('home_team')} vs {match.get('away_team')} at {match_time}")
                    
            except Exception as e:
                logging.warning(f"[ERROR] Error processing match: {e}")
                continue
        
        logging.info(f"[ANALYSIS] Filtered {len(upcoming_matches)} upcoming matches from {len(matches)} total")
        return upcoming_matches
    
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
    
    def filter_dataframe_upcoming(self, df):
        """
        Filter a pandas DataFrame to show only upcoming matches
        
        Args:
            df (pandas.DataFrame): DataFrame with match data
            
        Returns:
            pandas.DataFrame: Filtered DataFrame with upcoming matches only
        """
        if df.empty:
            return df
        
        # Convert DataFrame to list of dictionaries
        matches = df.to_dict('records')
        
        # Filter upcoming matches
        upcoming_matches = self.filter_upcoming_matches(matches)
        
        # Convert back to DataFrame
        if upcoming_matches:
            return pd.DataFrame(upcoming_matches)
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
        for match in matches:
            try:
                match_time = match.get('match_time', 'TBD')
                current_hour = self.current_time.hour
                current_minute = self.current_time.minute
                
                if self._is_upcoming_match(match_time, current_hour, current_minute):
                    match['time_status'] = 'UPCOMING'
                    match['status_color'] = '#00ff88'  # Green for upcoming
                else:
                    match['time_status'] = 'PAST/CURRENT'
                    match['status_color'] = '#ff4444'  # Red for past/current
                    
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
        upcoming_matches = self.filter_upcoming_matches(matches)
        
        if not upcoming_matches:
            return None
        
        # Sort by time and return the earliest
        try:
            sorted_matches = sorted(upcoming_matches, key=lambda x: x.get('match_time', 'ZZZ'))
            return sorted_matches[0].get('match_time', 'TBD')
        except Exception:
            return upcoming_matches[0].get('match_time', 'TBD')
    
    def get_summary_stats(self, matches):
        """
        Get summary statistics for upcoming vs total matches
        
        Args:
            matches (list): List of match dictionaries
            
        Returns:
            dict: Summary statistics
        """
        total_matches = len(matches)
        upcoming_matches = self.filter_upcoming_matches(matches)
        upcoming_count = len(upcoming_matches)
        
        return {
            'total_matches': total_matches,
            'upcoming_count': upcoming_count,
            'past_current_count': total_matches - upcoming_count,
            'upcoming_percentage': (upcoming_count / total_matches * 100) if total_matches > 0 else 0,
            'next_match_time': self.get_next_match_time(matches)
        }