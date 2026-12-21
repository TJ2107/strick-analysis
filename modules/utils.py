"""
Utility module for data providers with retry mechanisms, user agent rotation, and caching
"""

import random
import time
import hashlib
import os
import json
from datetime import datetime, timedelta
from functools import wraps

# List of user agents for rotation
USER_AGENTS = [
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:109.0) Gecko/20100101 Firefox/121.0',
    'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.1 Safari/605.1.15',
    'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36',
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:109.0) Gecko/20100101 Firefox/120.0',
    'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36',
    'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36',
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/118.0.0.0 Safari/537.36'
]

def get_random_user_agent():
    """Get a random user agent from the list"""
    return random.choice(USER_AGENTS)

def exponential_backoff_retry(max_retries=3, base_delay=1, max_delay=60):
    """
    Decorator for retrying functions with exponential backoff
    
    Args:
        max_retries (int): Maximum number of retry attempts
        base_delay (int): Base delay in seconds
        max_delay (int): Maximum delay in seconds
    """
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            last_exception = None
            
            for attempt in range(max_retries + 1):
                try:
                    return func(*args, **kwargs)
                except Exception as e:
                    last_exception = e
                    
                    if attempt < max_retries:
                        # Calculate delay with exponential backoff and jitter
                        delay = min(base_delay * (2 ** attempt), max_delay)
                        jitter = random.uniform(0, delay * 0.1)  # 10% jitter
                        total_delay = delay + jitter
                        
                        time.sleep(total_delay)
                    else:
                        # Max retries exceeded
                        raise last_exception
            
            return None
        return wrapper
    return decorator

class CacheManager:
    """Simple file-based cache manager"""
    
    def __init__(self, cache_dir="cache", cache_timeout_minutes=30):
        self.cache_dir = cache_dir
        self.cache_timeout = timedelta(minutes=cache_timeout_minutes)
        
        # Create cache directory if it doesn't exist
        if not os.path.exists(self.cache_dir):
            os.makedirs(self.cache_dir)
    
    def _get_cache_key(self, url):
        """Generate a cache key from URL"""
        return hashlib.md5(url.encode()).hexdigest()
    
    def _get_cache_file_path(self, cache_key):
        """Get the cache file path for a cache key"""
        return os.path.join(self.cache_dir, f"{cache_key}.json")
    
    def get_cached_data(self, url):
        """
        Get cached data for a URL if it exists and is not expired
        
        Args:
            url (str): URL to get cached data for
            
        Returns:
            dict or None: Cached data or None if not found or expired
        """
        cache_key = self._get_cache_key(url)
        cache_file = self._get_cache_file_path(cache_key)
        
        if os.path.exists(cache_file):
            try:
                with open(cache_file, 'r', encoding='utf-8') as f:
                    cached_data = json.load(f)
                
                # Check if cache is expired
                cached_time = datetime.fromisoformat(cached_data['timestamp'])
                if datetime.now() - cached_time < self.cache_timeout:
                    return cached_data['data']
                else:
                    # Remove expired cache file
                    os.remove(cache_file)
            except Exception:
                # If there's an error reading the cache, remove it
                if os.path.exists(cache_file):
                    os.remove(cache_file)
        
        return None
    
    def cache_data(self, url, data):
        """
        Cache data for a URL
        
        Args:
            url (str): URL to cache data for
            data (dict): Data to cache
        """
        cache_key = self._get_cache_key(url)
        cache_file = self._get_cache_file_path(cache_key)
        
        try:
            cached_data = {
                'timestamp': datetime.now().isoformat(),
                'url': url,
                'data': data
            }
            
            with open(cache_file, 'w', encoding='utf-8') as f:
                json.dump(cached_data, f, ensure_ascii=False, indent=2)
        except Exception as e:
            # If we can't cache, just continue without caching
            pass

# Global cache manager instance
cache_manager = CacheManager()