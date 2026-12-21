"""
Played Matches Filter Module
Filters out matches that have already been played or are finished
"""

from datetime import datetime, timedelta
import logging
import pandas as pd


class PlayedMatchesFilter:
    """Filter that excludes already played or finished matches"""
    
    def __init__(self):
        """Initialize the played matches filter"""
        self.current_time = datetime.now()
        
    def filter_out_played_matches(self, matches):
        """
        Filter out matches that have already been played or are finished
        
        Args:
            matches (list): List of match dictionaries
            
        Returns:
            list: Filtered list excluding played/finished matches
        """
        if not matches:
            return []
        
        upcoming_matches = []
        today = self.current_time.date()
        current_hour = self.current_time.hour
        current_minute = self.current_time.minute
        
        logging.info(f"[PLAYED_FILTER] Current time: {self.current_time.strftime('%H:%M')} on {today}")
        
        for match in matches:
            try:
                match_date = match.get('match_date', 'TBD')
                match_time = match.get('match_time', 'TBD')
                match_status = match.get('status', 'UPCOMING')  # Default to upcoming

                if str(match_status).upper() in ('FINISHED', 'FULL_TIME', 'FINAL', 'ENDED'):
                    logging.info(f"[PLAYED] Excluded finished match: {match.get('home_team')} vs {match.get('away_team')}")
                    continue
                
                # Skip matches without proper date/time
                if match_date == 'TBD' or not match_date:
                    # If date is TBD, consider it as upcoming
                    upcoming_matches.append(match)
                    continue
                
                # Parse match date
                if isinstance(match_date, str):
                    match_date_obj = datetime.strptime(match_date, '%Y-%m-%d').date()
                else:
                    match_date_obj = match_date
                
                # Check if match is in the past
                if match_date_obj < today:
                    # Match is in the past, exclude it
                    logging.info(f"[PLAYED] Excluded past match: {match.get('home_team')} vs {match.get('away_team')} on {match_date}")
                    continue
                
                # Check if match is today but has already started/finished
                if match_date_obj == today:
                    if not self._is_upcoming_match(match_time, current_hour, current_minute) or match_status == 'FINISHED':
                        # Match has already started or is finished, exclude it
                        logging.info(f"[PLAYED] Excluded finished/current match: {match.get('home_team')} vs {match.get('away_team')} at {match_time}")
                        continue
                
                # If we reach here, match is upcoming
                upcoming_matches.append(match)
                logging.info(f"[OK] Included upcoming match: {match.get('home_team')} vs {match.get('away_team')} at {match_time} on {match_date}")
                    
            except Exception as e:
                logging.warning(f"[ERROR] Error processing match: {e}")
                # In case of error, include the match to be safe
                upcoming_matches.append(match)
                continue
        
        logging.info(f"[RESULT] Filtered out {len(matches) - len(upcoming_matches)} played matches, {len(upcoming_matches)} remaining")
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
            # If time is TBD, consider it as not upcoming (already passed or unknown)
            return False
        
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
                # If time format is unclear, consider it not upcoming
                return False
                
        except Exception as e:
            logging.warning(f"[TIME_PARSE] Error parsing time '{match_time}': {e}")
            # If we can't parse time, consider it not upcoming
            return False
    
    def filter_dataframe_exclude_played(self, df):
        """
        Filter a pandas DataFrame to exclude played/finished matches
        
        Args:
            df (pandas.DataFrame): DataFrame with match data
            
        Returns:
            pandas.DataFrame: Filtered DataFrame excluding played matches
        """
        if df.empty:
            return df
        
        # Convert DataFrame to list of dictionaries
        matches = df.to_dict('records')
        
        # Filter out played matches
        upcoming_matches = self.filter_out_played_matches(matches)
        
        # Convert back to DataFrame
        if upcoming_matches:
            return pd.DataFrame(upcoming_matches)
        else:
            return pd.DataFrame()
    
    def add_played_status(self, matches):
        """
        Add played status information to matches
        
        Args:
            matches (list): List of match dictionaries
            
        Returns:
            list: Matches with added played_status field
        """
        today = self.current_time.date()
        current_hour = self.current_time.hour
        current_minute = self.current_time.minute
        
        for match in matches:
            try:
                match_date = match.get('match_date', 'TBD')
                match_time = match.get('match_time', 'TBD')
                match_status = match.get('status', 'UPCOMING')
                
                # Parse match date
                if isinstance(match_date, str) and match_date != 'TBD':
                    match_date_obj = datetime.strptime(match_date, '%Y-%m-%d').date()
                else:
                    match_date_obj = match_date if match_date != 'TBD' else None
                
                # Determine if match is played
                if match_date_obj and match_date_obj < today:
                    match['played_status'] = 'PLAYED'
                    match['status_color'] = '#888888'  # Gray for played matches
                elif match_date_obj and match_date_obj == today:
                    if not self._is_upcoming_match(match_time, current_hour, current_minute) or match_status == 'FINISHED':
                        match['played_status'] = 'PLAYED'
                        match['status_color'] = '#888888'  # Gray for played matches
                    else:
                        match['played_status'] = 'UPCOMING'
                        match['status_color'] = '#00ff88'  # Green for upcoming
                else:
                    match['played_status'] = 'UPCOMING'
                    match['status_color'] = '#00ff88'  # Green for upcoming
                    
            except Exception as e:
                match['played_status'] = 'UNKNOWN'
                match['status_color'] = '#ffaa00'  # Yellow for unknown
                
        return matches
    
    def get_summary_stats(self, matches):
        """
        Get summary statistics for played vs upcoming matches
        
        Args:
            matches (list): List of match dictionaries
            
        Returns:
            dict: Summary statistics
        """
        total_matches = len(matches)
        upcoming_matches = self.filter_out_played_matches(matches)
        played_count = total_matches - len(upcoming_matches)
        
        return {
            'total_matches': total_matches,
            'upcoming_count': len(upcoming_matches),
            'played_count': played_count,
            'played_percentage': (played_count / total_matches * 100) if total_matches > 0 else 0
        }