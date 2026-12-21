"""
All Matches Filter Module
Replaces upcoming match filter to include all matches, not just upcoming ones
"""

from datetime import datetime
import logging
import pandas as pd


class AllMatchesFilter:
    """Filter that includes all matches, not just upcoming ones"""
    
    def __init__(self):
        """Initialize the all matches filter"""
        self.current_time = datetime.now()
        
    def filter_all_matches(self, matches):
        """
        Include all matches without filtering by time
        This replaces the previous upcoming matches only filter
        
        Args:
            matches (list): List of match dictionaries
            
        Returns:
            list: Unfiltered list containing all matches
        """
        if not matches:
            return []
        
        logging.info(f"[ALL_MATCHES_FILTER] Including all {len(matches)} matches without time filtering")
        
        # Simply return all matches without any time-based filtering
        return matches
    
    def filter_dataframe_all(self, df):
        """
        Include all matches in a pandas DataFrame without filtering
        
        Args:
            df (pandas.DataFrame): DataFrame with match data
            
        Returns:
            pandas.DataFrame: Unfiltered DataFrame with all matches
        """
        if df.empty:
            return df
        
        logging.info(f"[ALL_MATCHES_DF_FILTER] Including all {len(df)} matches in DataFrame")
        
        # Simply return the DataFrame without filtering
        return df
    
    def add_time_status(self, matches):
        """
        Add time status information to all matches (without filtering)
        
        Args:
            matches (list): List of match dictionaries
            
        Returns:
            list: Matches with added time_status field
        """
        for match in matches:
            try:
                match_time = match.get('match_time', 'TBD')
                # All matches get the same status since we're not filtering
                match['time_status'] = 'ALL_MATCHES_INCLUDED'
                match['status_color'] = '#00aaff'  # Blue for all matches included
                    
            except Exception as e:
                match['time_status'] = 'UNKNOWN'
                match['status_color'] = '#ffaa00'  # Yellow for unknown
                
        return matches
    
    def get_summary_stats(self, matches):
        """
        Get summary statistics for all matches
        
        Args:
            matches (list): List of match dictionaries
            
        Returns:
            dict: Summary statistics
        """
        total_matches = len(matches)
        
        return {
            'total_matches': total_matches,
            'filter_status': 'ALL_MATCHES_INCLUDED',
            'timestamp': self.current_time.strftime('%Y-%m-%d %H:%M:%S')
        }