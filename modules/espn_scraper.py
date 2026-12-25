"""
ESPN Soccer Schedule Scraper for Strick Analysis V.1.0
Advanced scraping module to retrieve 100 matches from ESPN Soccer
"""

import requests
import logging
from bs4 import BeautifulSoup
from datetime import datetime, timedelta
import re
import time
import html
from .utils import get_random_user_agent, exponential_backoff_retry, cache_manager

class ESPNSoccerScraper:
    """Advanced ESPN Soccer schedule scraper with expansion functionality"""
    
    def __init__(self):
        """Initialize ESPN Soccer scraper"""
        self.base_url = "https://www.espn.com/soccer/schedule"
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': get_random_user_agent(),
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.5',
            'Accept-Encoding': 'gzip, deflate, br',
            'Connection': 'keep-alive',
            'Upgrade-Insecure-Requests': '1'
        })
        # Add comprehensive league URLs for better time information
        self.league_urls = {
            'Premier League': 'https://www.espn.com/soccer/schedule/_/league/eng.1',
            'La Liga': 'https://www.espn.com/soccer/schedule/_/league/esp.1',
            'Bundesliga': 'https://www.espn.com/soccer/schedule/_/league/ger.1',
            'Serie A': 'https://www.espn.com/soccer/schedule/_/league/ita.1',
            'Ligue 1': 'https://www.espn.com/soccer/schedule/_/league/fra.1',
            'MLS': 'https://www.espn.com/soccer/schedule/_/league/usa.1',
            'Champions League': 'https://www.espn.com/soccer/schedule/_/league/uefa.champions',
            'Europa League': 'https://www.espn.com/soccer/schedule/_/league/uefa.europa',
            'UEFA Conference League': 'https://www.espn.com/soccer/schedule/_/league/uefa.conference',
            'CAF Champions League': 'https://www.espn.com/soccer/schedule/_/league/caf.champions',
            'CAF Confederation Cup': 'https://www.espn.com/soccer/schedule/_/league/caf.confederation',
            'Primeira Liga': 'https://www.espn.com/soccer/schedule/_/league/por.1',
            'Süper Lig': 'https://www.espn.com/soccer/schedule/_/league/tur.1',
            'Jupiler Pro League': 'https://www.espn.com/soccer/schedule/_/league/bel.1',
            'Super League Greece': 'https://www.espn.com/soccer/schedule/_/league/gre.1',
            'Eredivisie': 'https://www.espn.com/soccer/schedule/_/league/ned.1',
            'Swiss Super League': 'https://www.espn.com/soccer/schedule/_/league/sui.1',
            'Saudi Pro League': 'https://www.espn.com/soccer/schedule/_/league/ksa.1',
            'Ukrainian Premier League': 'https://www.espn.com/soccer/schedule/_/league/ukr.1',
            'Croatian First League': 'https://www.espn.com/soccer/schedule/_/league/cro.1',
            'South African Premier Division': 'https://www.espn.com/soccer/schedule/_/league/rsa.1',
            'Bulgarian First League': 'https://www.espn.com/soccer/schedule/_/league/bul.1',
            'Ligue 2': 'https://www.espn.com/soccer/schedule/_/league/fra.2',
            'Championship': 'https://www.espn.com/soccer/schedule/_/league/eng.2',
            'Primera Division Feminine': 'https://www.espn.com/soccer/schedule/_/league/esp.f',
            'LaLiga 2': 'https://www.espn.com/soccer/schedule/_/league/esp.2',
            'Israeli Premier League': 'https://www.espn.com/soccer/schedule/_/league/isr.1',
            'Scottish Premiership': 'https://www.espn.com/soccer/schedule/_/league/sco.1',
            'Russian Premier League': 'https://www.espn.com/soccer/schedule/_/league/rus.1',
            'Danish Superliga': 'https://www.espn.com/soccer/schedule/_/league/den.1',
            'Norwegian Eliteserien': 'https://www.espn.com/soccer/schedule/_/league/nor.1',
            'Swedish Allsvenskan': 'https://www.espn.com/soccer/schedule/_/league/swe.1'
        }

    def _get_structured_api_matches(self, target_count=100, match_date=None):
        """Get football fixtures from ESPN's structured JSON scoreboard API."""
        all_matches = []

        today = datetime.now()
        if match_date:
            try:
                selected_day = datetime.strptime(match_date, '%Y-%m-%d')
                target_dates = [
                    selected_day + timedelta(days=offset)
                    for offset in (-1, 0, 1)
                ]
            except ValueError as exc:
                raise ValueError("match_date must use the YYYY-MM-DD format.") from exc
        else:
            target_dates = [today + timedelta(days=offset) for offset in range(8)]

        # ESPN can publish only a few fixtures per competition; date searches
        # remain scoped to their requested day.
        for league_name, schedule_url in self.league_urls.items():
            league_id = schedule_url.rsplit('/league/', 1)[-1]

            for target_date in target_dates:
                if len(all_matches) >= target_count:
                    break

                date_param = target_date.strftime('%Y%m%d')

                try:
                    url = (
                        f"https://site.api.espn.com/apis/site/v2/sports/soccer/"
                        f"{league_id}/scoreboard?dates={date_param}&limit=100"
                    )
                    response = self.session.get(url, timeout=15)
                    response.raise_for_status()
                    data = response.json()

                    for event in data.get('events', []):
                        competitors = event.get('competitions', [{}])[0].get('competitors', [])
                        if len(competitors) < 2:
                            continue

                        home_data = next((item for item in competitors if item.get('homeAway') == 'home'), competitors[0])
                        away_data = next((item for item in competitors if item.get('homeAway') == 'away'), competitors[1])
                        home_team = self._clean_team_name(home_data.get('team', {}).get('displayName', ''))
                        away_team = self._clean_team_name(away_data.get('team', {}).get('displayName', ''))

                        if not home_team or not away_team or home_team == away_team:
                            continue

                        event_date = event.get('date', '')
                        match_date = 'TBD'
                        match_time = 'TBD'
                        if event_date:
                            try:
                                dt = datetime.fromisoformat(event_date.replace('Z', '+00:00'))
                                match_date = dt.strftime('%Y-%m-%d')
                                match_time = dt.strftime('%H:%M')
                            except (TypeError, ValueError):
                                pass

                        venue = event.get('competitions', [{}])[0].get('venue', {}).get('fullName', 'Unknown Venue')
                        status_data = event.get('status', {}).get('type', {})
                        status_description = status_data.get('description', 'Scheduled')
                        status_name = str(status_data.get('name', '')).upper()
                        status = 'FINISHED' if status_name in ('STATUS_FINAL', 'STATUS_FULL_TIME') or status_description.lower() in ('final', 'full time') else 'UPCOMING'
                        season_year = event.get('season', {}).get('year')
                        try:
                            season_start = int(season_year)
                            season = f"{season_start}-{season_start + 1}"
                        except (TypeError, ValueError):
                            season = None
                        all_matches.append({
                            'match_id': str(event.get('id') or ''),
                            'home_team': home_team,
                            'away_team': away_team,
                            'home_team_id': str(home_data.get('team', {}).get('id') or ''),
                            'away_team_id': str(away_data.get('team', {}).get('id') or ''),
                            'match_date': match_date,
                            'match_time': match_time,
                            'kickoff_utc': event_date,
                            'league': league_name,
                            'league_id': league_id,
                            'season': season,
                            'venue': venue,
                            'tv_info': 'Unknown',
                            'status': status,
                            'source': 'ESPN',
                            'home_form': str(home_data.get('form', '')),
                            'away_form': str(away_data.get('form', '')),
                        })
                except Exception as exc:
                    logging.warning(f"[API_ERROR] Failed to retrieve {league_name} for {date_param}: {exc}")
                    continue

            if len(all_matches) >= target_count:
                break

        seen = set()
        unique_matches = []
        for match in all_matches:
            identifier = (match['home_team'].lower(), match['away_team'].lower(), match['match_date'])
            if identifier not in seen:
                seen.add(identifier)
                unique_matches.append(match)

        return unique_matches[:target_count]
        
    def expand_matches(self, target_count=100, match_date=None):
        """
        Expansion function to retrieve target number of matches from ESPN
        
        Args:
            target_count (int): Target number of matches to retrieve (default: 100)
            
        Returns:
            list: List of match dictionaries with enhanced information
        """
        logging.info(f"[EXPANSION] Starting ESPN match retrieval for {target_count} matches")
        
        all_matches = []
        
        try:
            api_matches = self._get_structured_api_matches(target_count, match_date)
            if match_date:
                return api_matches[:target_count]
            if len(api_matches) >= target_count:
                logging.info(f"[API_SUCCESS] Retrieved {len(api_matches)} structured matches from ESPN")
                return api_matches

            if api_matches:
                all_matches.extend(api_matches)
                logging.info(f"[API_PARTIAL] Retrieved {len(api_matches)} structured matches; completing with schedule pages")

            # Get matches from specific league pages for better time information
            # Process all leagues to maximize match count
            for league_name, league_url in self.league_urls.items():
                try:
                    league_matches = self._scrape_league_schedule(league_url, league_name)
                    all_matches.extend(league_matches)
                except Exception as e:
                    logging.warning(f"[LEAGUE_ERROR] Failed to scrape {league_name}, continuing with others: {e}")
                    continue
                
                # Continue processing to get maximum matches
                # Removed the break condition to process all leagues
            
            # If we still need more matches, get general schedule
            if len(all_matches) < target_count:
                # Get today's matches
                today_matches = self._scrape_espn_schedule()
                all_matches.extend(today_matches)
                
            if len(all_matches) < target_count:
                # Get tomorrow's matches if we need more
                tomorrow_matches = self._scrape_espn_schedule(days_offset=1)
                all_matches.extend(tomorrow_matches)
            
            if len(all_matches) < target_count:
                # Get day after tomorrow if still need more
                day_after_matches = self._scrape_espn_schedule(days_offset=2)
                all_matches.extend(day_after_matches)
            
            if len(all_matches) < target_count:
                # Get 3 days after tomorrow if still need more
                three_days_after_matches = self._scrape_espn_schedule(days_offset=3)
                all_matches.extend(three_days_after_matches)
            
            if len(all_matches) < target_count:
                # Get 4 days after tomorrow if still need more
                four_days_after_matches = self._scrape_espn_schedule(days_offset=4)
                all_matches.extend(four_days_after_matches)
            
            # Limit to target count and ensure quality
            final_matches = self._process_and_filter_matches(all_matches, target_count)
            
            logging.info(f"[EXPANSION_SUCCESS] Retrieved {len(final_matches)} matches from ESPN")
            return final_matches
            
        except Exception as e:
            logging.error(f"[EXPANSION_ERROR] ESPN scraping failed: {e}")
            import traceback
            logging.error(traceback.format_exc())
            return []
    
    @exponential_backoff_retry(max_retries=3, base_delay=2, max_delay=30)
    def _scrape_league_schedule(self, league_url, league_name):
        """
        Scrape a specific league schedule for better time information
        
        Args:
            league_url (str): URL of the specific league schedule
            league_name (str): Name of the league for logging
            
        Returns:
            list: List of match dictionaries
        """
        # Check cache first
        cached_data = cache_manager.get_cached_data(league_url)
        if cached_data is not None:
            logging.info(f"[LEAGUE_CACHE] Using cached data for {league_name}")
            return cached_data
        
        try:
            logging.info(f"[LEAGUE_SCRAPE] Fetching {league_name} schedule from {league_url}")
            
            # Update user agent for each request
            self.session.headers.update({'User-Agent': get_random_user_agent()})
            
            response = self.session.get(league_url, timeout=15)
            response.raise_for_status()
            
            soup = BeautifulSoup(response.content, 'html.parser')
            matches = self._parse_league_schedule(soup, league_name)
            
            # Cache the results
            cache_manager.cache_data(league_url, matches)
            
            logging.info(f"[LEAGUE_PARSE] Found {len(matches)} matches in {league_name}")
            return matches
            
        except requests.exceptions.Timeout:
            logging.error(f"[LEAGUE_TIMEOUT] Timeout fetching {league_name} schedule")
            raise
        except requests.exceptions.ConnectionError:
            logging.error(f"[LEAGUE_CONNECTION_ERROR] Connection error fetching {league_name} schedule")
            raise
        except requests.exceptions.RequestException as e:
            logging.error(f"[LEAGUE_REQUEST_ERROR] Failed to fetch {league_name} schedule: {e}")
            raise
        except Exception as e:
            logging.error(f"[LEAGUE_PARSE_ERROR] Failed to parse {league_name} schedule: {e}")
            import traceback
            logging.error(traceback.format_exc())
            raise
    
    def _parse_league_schedule(self, soup, league_name):
        """
        Parse league schedule with proper understanding of ESPN's HTML structure
        
        Args:
            soup: BeautifulSoup object
            league_name (str): Name of the league
            
        Returns:
            list: List of match dictionaries
        """
        matches = []
        
        # Find all tables with class "Table"
        tables = soup.find_all('table', class_='Table')
        
        for table in tables:
            # Get all rows except the header row
            rows = table.find_all('tr')[1:]  # Skip header
            
            for row in rows:
                try:
                    match_data = self._parse_league_row(row, league_name)
                    if match_data:
                        matches.append(match_data)
                except Exception as e:
                    logging.warning(f"[LEAGUE_PARSE] Failed to parse row: {e}")
                    continue
        
        return matches
    
    def _parse_league_row(self, row, league_name):
        """
        Parse a league schedule row with correct understanding of split team structure
        
        Args:
            row: BeautifulSoup table row element
            league_name (str): Name of the league
            
        Returns:
            dict: Match data dictionary or None
        """
        # Get all cells in the row
        cells = row.find_all('td')
        if len(cells) < 5:
            return None
        
        try:
            # First cell contains home team
            home_team_cell = cells[0].get_text(strip=True)
            
            # Second cell contains "v" and away team
            away_cell = cells[1].get_text(strip=True)
            
            # Properly separate teams
            # Handle cases like "TeamAvTeamB" or "Team A v Team B"
            if ' v ' in away_cell:
                parts = away_cell.split(' v ', 1)
                home_team = home_team_cell
                away_team = parts[1].strip() if len(parts) > 1 else away_cell
            elif ' vs ' in away_cell:
                parts = away_cell.split(' vs ', 1)
                home_team = home_team_cell
                away_team = parts[1].strip() if len(parts) > 1 else away_cell
            elif ' @ ' in away_cell:
                parts = away_cell.split(' @ ', 1)
                home_team = home_team_cell
                away_team = parts[1].strip() if len(parts) > 1 else away_cell
            elif 'v' in away_cell and away_cell.index('v') > 0:
                # Handle cases like "TeamAvTeamB" with no spaces
                parts = away_cell.split('v', 1)
                home_team = home_team_cell
                away_team = parts[1].strip() if len(parts) > 1 else away_cell
            elif 'vs' in away_cell and away_cell.index('vs') > 0:
                # Handle cases like "TeamAvsTeamB" with no spaces
                parts = away_cell.split('vs', 1)
                home_team = home_team_cell
                away_team = parts[1].strip() if len(parts) > 1 else away_cell
            else:
                # Fallback - use the original logic
                home_team = home_team_cell
                away_team = re.sub(r'^[vVsS]\s*', '', away_cell).strip()
            
            # Validate team names
            if not self._is_valid_team_name(home_team) or not self._is_valid_team_name(away_team):
                # Try alternative parsing if validation fails
                combined_text = f"{home_team_cell} {away_cell}"
                teams = self._extract_teams_from_text(combined_text)
                if len(teams) >= 2:
                    home_team = teams[0]
                    away_team = teams[1]
                else:
                    return None
            
            # Third cell contains time
            time_text = cells[2].get_text(strip=True)
            match_time = self._normalize_time(time_text)
            
            # Fourth cell contains date (if available)
            date_text = cells[3].get_text(strip=True) if len(cells) > 3 else ""
            match_date = self._parse_match_date(date_text)
            
            # If date parsing failed, use current date
            if not match_date:
                match_date = datetime.now().strftime("%Y-%m-%d")
            
            # Fifth cell contains venue information
            venue_text = cells[4].get_text(strip=True)
            venue = venue_text if venue_text and len(venue_text) > 10 else "Unknown Venue"

            home_team = self._clean_team_name(home_team)
            away_team = self._clean_team_name(away_team)

            if not self._is_valid_team_name(home_team) or not self._is_valid_team_name(away_team):
                return None
            
            # Generate current season (2025-2026)
            current_season = "2025-2026"
            
            return {
                "home_team": home_team,
                "away_team": away_team,
                "match_date": match_date,
                "match_time": match_time,
                "league": league_name,
                "season": current_season,
                "venue": venue,
                "tv_info": "Unknown",
                "home_url": f"#espn_team_{home_team.replace(' ', '_').lower()}",
                "away_url": f"#espn_team_{away_team.replace(' ', '_').lower()}",
                "source": f"espn_{league_name.lower().replace(' ', '_')}"
            }
            
        except Exception as e:
            logging.warning(f"[LEAGUE_PARSE] Failed to parse row: {e}")
            import traceback
            logging.error(traceback.format_exc())
            return None

    def _clean_team_name(self, name):
        """Remove ESPN scores, separators, HTML entities and stray text from a team name."""
        if not isinstance(name, str):
            return ""

        name = html.unescape(name)
        name = re.sub(r"\s+", " ", name).strip()

        # ESPN sometimes merges a result with the away team:
        # "1 - 5TSG Hoffenheim", "5 - 0AIK", "1 - 1IF Brommapojkarna"
        name = re.sub(r"^\d+\s*[-–]\s*\d+\s*", "", name).strip()

        # Remove a single leading score fragment with no separator.
        name = re.sub(r"^\d+\s*[-–]\s*\d+", "", name).strip()

        # Remove leading separators that can remain after DOM parsing.
        name = re.sub(r"^(?:v|vs|@)\s*", "", name, flags=re.IGNORECASE).strip()
        name = re.sub(r"^[\s\-–:]+|[\s\-–:]+$", "", name).strip()

        return name
    
    def _is_valid_team_name(self, name):
        """
        Check if a name is a valid team name
        
        Args:
            name (str): Name to check
            
        Returns:
            bool: True if valid team name
        """
        if not name or len(name) < 2:
            return False
        
        # Invalid indicators
        invalid_indicators = [
            'match', 'time', 'tv', 'location', 'tickets', 'stadium', 
            'arena', 'field', 'park', 'line:', 'o/u:', 'tbd', 'postponed',
            'odds', 'by', 'vs', 'v', '@','utc', 'score', 'live', 'preview'
        ]
        
        name_lower = name.lower()
        return not any(indicator in name_lower for indicator in invalid_indicators)
    
    def _separate_merged_teams(self, text):
        """
        Separate merged team names like "TeamAvTeamB" or "TeamAvsTeamB"
        
        Args:
            text (str): Text that may contain merged team names
            
        Returns:
            list: List of separated team names
        """
        # Handle common merged team name patterns
        patterns = [
            r'([A-Z][a-z]+(?:\s+[A-Z][a-z]+)*)v([A-Z][a-z]+(?:\s+[A-Z][a-z]+)*)',
            r'([A-Z][a-z]+(?:\s+[A-Z][a-z]+)*)vs([A-Z][a-z]+(?:\s+[A-Z][a-z]+)*)',
            r'([A-Z][a-z]+)v([A-Z][a-z]+)',
            r'([A-Z][a-z]+)vs([A-Z][a-z]+)'
        ]
        
        for pattern in patterns:
            match = re.search(pattern, text)
            if match:
                return [match.group(1), match.group(2)]
        
        return [text]
    
    def _extract_teams_from_text(self, text):
        """Extract team names from text using enhanced patterns for HOME vs AWAY"""
        # Enhanced team name patterns specifically for ESPN format
        team_patterns = [
            # ESPN typically shows "Home vs Away" or "Home @ Away"
            r'([A-Z][a-z]+(?:\s+[A-Z][a-z]+)*)\s+(?:vs?\.?|@|-|v)\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)*)',
            r'([A-Z]{2,4})\s+(?:vs?\.?|@|-|v)\s+([A-Z]{2,4})',  # Abbreviations
            # For International matches (Country vs Country)
            r'([A-Z][a-zA-Z\s]{2,20})\s+vs\s+([A-Z][a-zA-Z\s]{2,20})',
            # General pattern for two team names
            r'([A-Z][a-zA-Z\s]{2,20})\s+([A-Z][a-zA-Z\s]{2,20})',
        ]
        
        # Enhanced validation lists for better HOME/AWAY detection
        valid_teams = [
            # European National Teams
            'England', 'France', 'Germany', 'Spain', 'Italy', 'Portugal', 'Belgium', 'Netherlands',
            'Croatia', 'Serbia', 'Switzerland', 'Austria', 'Denmark', 'Norway', 'Sweden',
            # International Teams
            'Brazil', 'Argentina', 'Uruguay', 'Colombia', 'Chile', 'Peru', 'Ecuador', 'Venezuela',
            'USA', 'Mexico', 'Canada', 'Qatar', 'Syria', 'Georgia', 'Lithuania', 'North Macedonia',
            'Turkey', 'Poland', 'Luxembourg', 'Czech Republic', 'Slovakia', 'Hungary',
            # Club Teams
            'Manchester City', 'Arsenal', 'Liverpool', 'Chelsea', 'Manchester United', 'Tottenham',
            'Real Madrid', 'Barcelona', 'Atletico Madrid', 'Sevilla', 'Valencia',
            'Inter Milan', 'AC Milan', 'Juventus', 'Napoli', 'Roma', 'Lazio',
            'Bayern Munich', 'Borussia Dortmund', 'RB Leipzig', 'Bayer Leverkusen',
            'Paris Saint-Germain', 'Marseille', 'Lyon', 'Monaco'
        ]
        
        for pattern in team_patterns:
            matches = re.finditer(pattern, text)
            for match in matches:
                team1, team2 = match.group(1).strip(), match.group(2).strip()
                
                # Validate team names and ensure they're different
                if team1 != team2 and len(team1) > 2 and len(team2) > 2:
                    # Priority validation with known teams
                    if (any(valid_team in team1 for valid_team in valid_teams) or 
                        any(valid_team in team2 for valid_team in valid_teams)):
                        return [team1, team2]  # team1 = HOME, team2 = AWAY
                    
                    # Secondary validation for reasonable team names
                    elif (team1[0].isupper() and team2[0].isupper() and 
                          not any(char.isdigit() for char in team1) and 
                          not any(char.isdigit() for char in team2)):
                        return [team1, team2]
        
        # Fallback: split by common separators
        separators = [' vs ', ' v ', ' @ ', ' - ']
        for separator in separators:
            if separator in text:
                parts = text.split(separator, 1)
                if len(parts) == 2:
                    team1 = parts[0].strip()
                    team2 = parts[1].strip()
                    if (len(team1) > 2 and len(team2) > 2 and 
                        team1 != team2 and
                        not team1.isdigit() and not team2.isdigit()):
                        return [team1, team2]
        
        return []
    
    def _normalize_time(self, time_str):
        """
        Normalize time string to HH:MM format
        
        Args:
            time_str (str): Time string to normalize
            
        Returns:
            str: Normalized time string in HH:MM format
        """
        if not time_str or time_str.lower() in ['tbd', 'tba', '']:
            return "TBD"
        
        # Handle various time formats
        time_str = time_str.strip().lower()
        
        # Handle "HH:MM AM/PM" format
        if 'am' in time_str or 'pm' in time_str:
            try:
                # Remove timezone info if present
                time_str = re.sub(r'\s*[a-z]{2,3}\s*$', '', time_str)
                # Parse time
                time_obj = datetime.strptime(time_str, '%I:%M %p')
                return time_obj.strftime('%H:%M')
            except ValueError:
                pass
        
        # Handle "HH:MM" format
        if ':' in time_str:
            try:
                parts = time_str.split(':')
                if len(parts) == 2 and parts[0].isdigit() and parts[1].isdigit():
                    hour = int(parts[0])
                    minute = int(parts[1])
                    if 0 <= hour <= 23 and 0 <= minute <= 59:
                        return f"{hour:02d}:{minute:02d}"
            except Exception:
                pass
        
        return "TBD"
    
    def _parse_match_date(self, date_str):
        """
        Parse date string to YYYY-MM-DD format
        
        Args:
            date_str (str): Date string to parse
            
        Returns:
            str: Parsed date in YYYY-MM-DD format or None if parsing failed
        """
        if not date_str or date_str.lower() in ['tbd', 'tba', '']:
            return None
        
        # Common date formats
        date_formats = [
            '%Y-%m-%d',      # 2023-12-25
            '%m/%d/%Y',      # 12/25/2023
            '%d/%m/%Y',      # 25/12/2023
            '%B %d, %Y',     # December 25, 2023
            '%b %d, %Y',     # Dec 25, 2023
            '%d %B %Y',      # 25 December 2023
            '%d %b %Y',      # 25 Dec 2023
        ]
        
        # Clean the date string
        date_str = re.sub(r'\s+', ' ', date_str.strip())
        
        for fmt in date_formats:
            try:
                date_obj = datetime.strptime(date_str, fmt)
                return date_obj.strftime('%Y-%m-%d')
            except ValueError:
                continue
        
        # Handle relative dates (today, tomorrow, etc.)
        today = datetime.now()
        date_str_lower = date_str.lower()
        
        if 'today' in date_str_lower:
            return today.strftime('%Y-%m-%d')
        elif 'tomorrow' in date_str_lower:
            return (today + timedelta(days=1)).strftime('%Y-%m-%d')
        elif 'yesterday' in date_str_lower:
            return (today - timedelta(days=1)).strftime('%Y-%m-%d')
        
        return None
    
    def _normalize_league_name(self, league_name):
        """
        Normalize league name to standard format
        
        Args:
            league_name (str): League name to normalize
            
        Returns:
            str: Normalized league name
        """
        if not league_name or league_name.lower() in ['tbd', 'tba', '']:
            return "Unknown League"
        
        return league_name.strip()
    
    def _process_and_filter_matches(self, matches, target_count):
        """
        Process and filter matches to ensure quality and limit count
        
        Args:
            matches (list): List of match dictionaries
            target_count (int): Target number of matches
            
        Returns:
            list: Filtered and processed matches
        """
        # Remove duplicates based on team names and date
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
        
        # Limit to target count
        return unique_matches[:target_count]
    
    def _scrape_espn_schedule(self, days_offset=0):
        """
        Scrape ESPN schedule for a specific day
        
        Args:
            days_offset (int): Days offset from today (0 = today, 1 = tomorrow, etc.)
            
        Returns:
            list: List of match dictionaries
        """
        try:
            # Calculate target date
            target_date = datetime.now() + timedelta(days=days_offset)
            date_str = target_date.strftime("%Y-%m-%d")
            
            logging.info(f"[ESPN_SCRAPE] Fetching ESPN schedule for {date_str}")
            
            # ESPN schedule URL with date parameter
            url = f"{self.base_url}?date={date_str.replace('-', '')}"
            
            response = self.session.get(url, timeout=15)
            response.raise_for_status()
            
            soup = BeautifulSoup(response.content, 'html.parser')
            matches = self._parse_espn_schedule(soup, target_date)
            
            logging.info(f"[ESPN_PARSE] Found {len(matches)} matches for {date_str}")
            return matches
            
        except requests.exceptions.Timeout:
            logging.error("[ESPN_TIMEOUT] Timeout fetching ESPN schedule")
            return []
        except requests.exceptions.ConnectionError:
            logging.error("[ESPN_CONNECTION_ERROR] Connection error fetching ESPN schedule")
            return []
        except requests.exceptions.RequestException as e:
            logging.error(f"[ESPN_REQUEST_ERROR] Failed to fetch ESPN schedule: {e}")
            return []
        except Exception as e:
            logging.error(f"[ESPN_PARSE_ERROR] Failed to parse ESPN schedule: {e}")
            import traceback
            logging.error(traceback.format_exc())
            return []
    
    def _parse_espn_schedule(self, soup, match_date):
        """
        Parse ESPN schedule page
        
        Args:
            soup: BeautifulSoup object
            match_date: datetime object for the target date
            
        Returns:
            list: List of match dictionaries
        """
        matches = []
        
        # Try to find match elements using various selectors
        selectors = [
            '.Table__TR',  # ESPN's table rows
            '.match-container',
            '.game-item',
            '.fixture-item'
        ]
        
        match_elements = []
        
        for selector in selectors:
            elements = soup.select(selector)
            if elements:
                match_elements.extend(elements)
                logging.info(f"[ESPN_PARSE] Found {len(elements)} elements with selector: {selector}")
        
        # Process each match element
        for i, element in enumerate(match_elements[:50]):  # Increased limit to first 50 elements
            try:
                match_data = self._extract_match_data(element, match_date)
                if match_data:
                    matches.append(match_data)
                    logging.debug(f"[ESPN_PARSE] Extracted match: {match_data['home_team']} vs {match_data['away_team']}")
            except Exception as e:
                logging.warning(f"[ESPN_PARSE] Failed to process element {i}: {e}")
                continue
        
        return matches
    
    def _extract_match_data(self, element, match_date):
        """
        Extract match data from a schedule element
        
        Args:
            element: BeautifulSoup element
            match_date: datetime object for the match date
            
        Returns:
            dict: Match data dictionary or None
        """
        try:
            # Look for team names with enhanced detection
            team_selectors = [
                '.team-name',
                '.Table__TD:first-child',
                '.home-team',
                '.away-team',
                '[data-testid="team-name"]'
            ]
            
            teams = []
            for selector in team_selectors:
                team_elements = element.select(selector)
                for team_element in team_elements:
                    team_name = team_element.get_text(strip=True)
                    if team_name and self._is_valid_team_name(team_name):
                        teams.append(team_name)
                        if len(teams) >= 2:
                            break
                if len(teams) >= 2:
                    break
            
            # If we still don't have teams, try alternative approach
            if len(teams) < 2:
                # Get all text from the element and try to extract teams
                element_text = element.get_text(strip=True)
                extracted_teams = self._extract_teams_from_text(element_text)
                if len(extracted_teams) >= 2:
                    teams = extracted_teams[:2]
            
            if len(teams) >= 2:
                home_team = teams[0]
                away_team = teams[1]
                home_team = self._clean_team_name(home_team)
                away_team = self._clean_team_name(away_team)
                
                # Validate that we have real team names (not stadiums, times, etc.)
                if (home_team and away_team and home_team != away_team and
                    self._is_valid_team_name(home_team) and 
                    self._is_valid_team_name(away_team)):
                    
                    # Look for time with enhanced detection
                    time_selectors = [
                        '.game-time',
                        '.time',
                        '[data-testid="game-time"]',
                        '.Table__TD'
                    ]
                    
                    match_time = "TBD"
                    for selector in time_selectors:
                        time_element = element.select_one(selector)
                        if time_element:
                            time_text = time_element.get_text(strip=True)
                            if self._is_time_format(time_text):
                                match_time = self._normalize_time(time_text)
                                break
                    
                    # Look for date with enhanced detection
                    date_selectors = [
                        '.date',
                        '[data-testid="game-date"]',
                        '.Table__TD:nth-child(4)'  # Date is often in the 4th column
                    ]
                    
                    actual_match_date = match_date.strftime("%Y-%m-%d")  # Default to provided date
                    for selector in date_selectors:
                        date_element = element.select_one(selector)
                        if date_element:
                            date_text = date_element.get_text(strip=True)
                            parsed_date = self._parse_match_date(date_text)
                            if parsed_date:
                                actual_match_date = parsed_date
                                break
                    
                    # Look for league/competition with enhanced detection
                    league_selectors = [
                        '.league',
                        '.competition',
                        '.tournament',
                        '[data-testid="league-name"]',
                        '.Table__TR .Table__TD:first-child'
                    ]
                    
                    league = "Unknown League"
                    for selector in league_selectors:
                        league_element = element.select_one(selector)
                        if league_element:
                            league_text = league_element.get_text(strip=True)
                            if league_text and len(league_text) > 2:
                                league = league_text
                                break
                    
                    # Generate current season (2025-2026)
                    current_season = "2025-2026"
                    
                    # Look for additional information like venue and TV info
                    venue = "Unknown Venue"
                    tv_info = "Unknown"
                    
                    # Try to extract venue information
                    location_selectors = [
                        '.location',
                        '[data-testid="location"]'
                    ]
                    
                    for selector in location_selectors:
                        location_element = element.select_one(selector)
                        if location_element:
                            venue_text = location_element.get_text(strip=True)
                            if venue_text and len(venue_text) > 5:
                                venue = venue_text
                                break
                    
                    # Try to extract TV information
                    tv_selectors = [
                        '.TV',
                        '[data-testid="tv"]'
                    ]
                    
                    for selector in tv_selectors:
                        tv_element = element.select_one(selector)
                        if tv_element:
                            tv_text = tv_element.get_text(strip=True)
                            if tv_text and len(tv_text) > 1:
                                tv_info = tv_text
                                break
                    
                    return {
                        "home_team": home_team,  # HOME_UNIT - Always first team from ESPN
                        "away_team": away_team,  # AWAY_UNIT - Always second team from ESPN
                        "match_date": actual_match_date,  # DATE_STAMP - Actual parsed date
                        "match_time": match_time,  # TIME_CODE
                        "league": self._normalize_league_name(league),  # LEAGUE_NET
                        "season": current_season,  # Current season 2025-2026
                        "home_url": f"#espn_team_{home_team.replace(' ', '_').lower()}",
                        "away_url": f"#espn_team_{away_team.replace(' ', '_').lower()}",
                        "source": "espn_expansion",
                        "venue": venue,  # Additional venue information
                        "tv_info": tv_info   # Additional TV broadcast information
                    }
        
        except Exception as e:
            logging.warning(f"[ESPN_DATA_EXTRACT] Failed to extract match data: {e}")
            import traceback
            logging.error(traceback.format_exc())
        
        return None
    
    def _is_time_format(self, text):
        """
        Check if text is in a valid time format
        
        Args:
            text (str): Text to check
            
        Returns:
            bool: True if text is in a valid time format
        """
        if not text:
            return False
        
        # Common time patterns
        time_patterns = [
            r'^\d{1,2}:\d{2}\s*(?:AM|PM)$',  # 12-hour format
            r'^\d{1,2}:\d{2}$',               # 24-hour format
            r'^\d{4}$',                       # Military time (e.g., 1400)
        ]
        
        for pattern in time_patterns:
            if re.match(pattern, text.strip(), re.IGNORECASE):
                return True
        
        return False
