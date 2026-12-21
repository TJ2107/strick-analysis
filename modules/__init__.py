# Modules package

# Import all providers for easy access
from .allsportsapi_provider import AllSportsAPIProvider
from .fbref_provider import FBRefProvider
from .flashscore_provider import FlashScoreProvider
from .football_data_provider import FootballDataProvider
from .sportmonks_provider import SportmonksProvider
from .thesportsdb_provider import TheSportsDBProvider
from .maxifoot_provider import MaxifootProvider
from .ruedesjoueurs_provider import RuedesjoueursProvider
from .footystats_provider import FootystatsProvider
from .betmines_provider import BetminesProvider

# Import other modules
from .analyzer import MatchAnalyzer
from .email_service import EmailService
from .espn_scraper import ESPNSoccerScraper
from .expanded_match_selector import ExpandedMatchSelector
from .gui import StrickAnalysisGUI
from .real_data_provider import RealDataProvider
from .scraper import FootballScraper
from .sports_scrapers import SportsAnalysisScraper
from .upcoming_match_filter import UpcomingMatchFilter