"""Application modules, loaded on demand."""

from __future__ import annotations

from importlib import import_module
from typing import TYPE_CHECKING, Any


_EXPORTS = {
    "AllSportsAPIProvider": "allsportsapi_provider",
    "FBRefProvider": "fbref_provider",
    "FlashScoreProvider": "flashscore_provider",
    "FootballDataProvider": "football_data_provider",
    "SportmonksProvider": "sportmonks_provider",
    "TheSportsDBProvider": "thesportsdb_provider",
    "MaxifootProvider": "maxifoot_provider",
    "RuedesjoueursProvider": "ruedesjoueurs_provider",
    "FootystatsProvider": "footystats_provider",
    "BetminesProvider": "betmines_provider",
    "MatchAnalyzer": "analyzer",
    "EmailService": "email_service",
    "ESPNSoccerScraper": "espn_scraper",
    "ExpandedMatchSelector": "expanded_match_selector",
    "StrickAnalysisGUI": "gui",
    "RealDataProvider": "real_data_provider",
    "FootballScraper": "scraper",
    "SportsAnalysisScraper": "sports_scrapers",
    "UpcomingMatchFilter": "upcoming_match_filter",
}

__all__ = list(_EXPORTS)


def __getattr__(name: str) -> Any:
    module_name = _EXPORTS.get(name)
    if module_name is None:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")

    value = getattr(import_module(f".{module_name}", __name__), name)
    globals()[name] = value
    return value


def __dir__() -> list[str]:
    return sorted((*globals(), *_EXPORTS))


if TYPE_CHECKING:
    from .allsportsapi_provider import AllSportsAPIProvider
    from .analyzer import MatchAnalyzer
    from .betmines_provider import BetminesProvider
    from .email_service import EmailService
    from .espn_scraper import ESPNSoccerScraper
    from .expanded_match_selector import ExpandedMatchSelector
    from .fbref_provider import FBRefProvider
    from .flashscore_provider import FlashScoreProvider
    from .football_data_provider import FootballDataProvider
    from .footystats_provider import FootystatsProvider
    from .gui import StrickAnalysisGUI
    from .maxifoot_provider import MaxifootProvider
    from .real_data_provider import RealDataProvider
    from .ruedesjoueurs_provider import RuedesjoueursProvider
    from .scraper import FootballScraper
    from .sportmonks_provider import SportmonksProvider
    from .sports_scrapers import SportsAnalysisScraper
    from .thesportsdb_provider import TheSportsDBProvider
    from .upcoming_match_filter import UpcomingMatchFilter
