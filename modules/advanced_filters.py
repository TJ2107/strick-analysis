"""
Module de filtres personnalisés avancés pour Strick Analysis
Système de filtrage sophistiqué pour les analyses de matchs
"""

import logging
import re
from datetime import datetime, timedelta
from typing import Dict, List, Any, Callable, Optional
from config.settings import ANALYSIS_CONFIG


class AdvancedFilters:
    """Service de filtrage avancé pour les analyses de matchs"""
    
    def __init__(self):
        """Initialiser le service de filtres avancés"""
        self.filters = {}
        self.register_default_filters()
        logging.info("[FILTERS] Service de filtres avancés initialisé")
    
    def register_default_filters(self):
        """Enregistrer les filtres par défaut"""
        # Filtres de date
        self.register_filter("date_range", self._date_range_filter)
        self.register_filter("match_day", self._match_day_filter)
        self.register_filter("time_range", self._time_range_filter)
        
        # Filtres de ligues
        self.register_filter("league", self._league_filter)
        self.register_filter("league_level", self._league_level_filter)
        self.register_filter("league_country", self._league_country_filter)
        
        # Filtres d'équipes
        self.register_filter("team_name", self._team_name_filter)
        self.register_filter("team_form", self._team_form_filter)
        self.register_filter("team_ranking", self._team_ranking_filter)
        
        # Filtres de probabilités
        self.register_filter("under_2_5_prob", self._under_2_5_prob_filter)
        self.register_filter("over_2_5_prob", self._over_2_5_prob_filter)
        self.register_filter("btts_prob", self._btts_prob_filter)
        self.register_filter("confidence_score", self._confidence_score_filter)
        
        # Filtres de recommandations
        self.register_filter("bet_recommendation", self._bet_recommendation_filter)
        self.register_filter("bet_type", self._bet_type_filter)
        
        # Filtres personnalisés
        self.register_filter("custom_query", self._custom_query_filter)
    
    def register_filter(self, name: str, filter_func: Callable):
        """
        Enregistrer un nouveau filtre
        
        Args:
            name (str): Nom du filtre
            filter_func (function): Fonction de filtrage
        """
        self.filters[name] = filter_func
        logging.debug(f"[FILTERS] Filtre enregistré: {name}")
    
    def apply_filters(self, matches: List[Dict[str, Any]], filter_criteria: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        Appliquer des filtres aux matchs
        
        Args:
            matches (list): Liste des matchs
            filter_criteria (dict): Critères de filtrage
            
        Returns:
            list: Matchs filtrés
        """
        try:
            filtered_matches = matches.copy()
            
            # Appliquer chaque filtre
            for filter_name, filter_value in filter_criteria.items():
                if filter_name in self.filters and filter_value is not None:
                    filter_func = self.filters[filter_name]
                    filtered_matches = filter_func(filtered_matches, filter_value)
                    logging.debug(f"[FILTERS] Filtre appliqué: {filter_name} ({len(filtered_matches)} matchs restants)")
            
            return filtered_matches
            
        except Exception as e:
            logging.error(f"[FILTERS] Erreur lors de l'application des filtres: {e}")
            return matches
    
    # === Filtres de date ===
    
    def _date_range_filter(self, matches: List[Dict[str, Any]], date_range: Dict[str, str]) -> List[Dict[str, Any]]:
        """Filtrer par plage de dates"""
        try:
            start_date = datetime.fromisoformat(date_range["start"]) if date_range.get("start") else None
            end_date = datetime.fromisoformat(date_range["end"]) if date_range.get("end") else None
            
            filtered = []
            for match in matches:
                match_date_str = match.get("match_date", "")
                if not match_date_str:
                    continue
                
                try:
                    match_date = datetime.strptime(match_date_str, "%Y-%m-%d")
                    
                    if start_date and match_date < start_date:
                        continue
                    if end_date and match_date > end_date:
                        continue
                    
                    filtered.append(match)
                except ValueError:
                    # Date invalide, inclure le match
                    filtered.append(match)
            
            return filtered
        except Exception as e:
            logging.error(f"[FILTERS] Erreur filtre date_range: {e}")
            return matches
    
    def _match_day_filter(self, matches: List[Dict[str, Any]], day: str) -> List[Dict[str, Any]]:
        """Filtrer par jour de la semaine"""
        try:
            day_mapping = {
                "lundi": 0, "mardi": 1, "mercredi": 2, "jeudi": 3,
                "vendredi": 4, "samedi": 5, "dimanche": 6
            }
            
            target_day = day_mapping.get(day.lower())
            if target_day is None:
                return matches
            
            filtered = []
            for match in matches:
                match_date_str = match.get("match_date", "")
                if not match_date_str:
                    continue
                
                try:
                    match_date = datetime.strptime(match_date_str, "%Y-%m-%d")
                    if match_date.weekday() == target_day:
                        filtered.append(match)
                except ValueError:
                    # Date invalide, inclure le match
                    filtered.append(match)
            
            return filtered
        except Exception as e:
            logging.error(f"[FILTERS] Erreur filtre match_day: {e}")
            return matches
    
    def _time_range_filter(self, matches: List[Dict[str, Any]], time_range: Dict[str, str]) -> List[Dict[str, Any]]:
        """Filtrer par plage horaire"""
        try:
            start_time = datetime.strptime(time_range["start"], "%H:%M").time() if time_range.get("start") else None
            end_time = datetime.strptime(time_range["end"], "%H:%M").time() if time_range.get("end") else None
            
            filtered = []
            for match in matches:
                match_time_str = match.get("match_time", "")
                if not match_time_str or match_time_str == "TBD":
                    # Inclure les matchs sans heure si aucun filtre de temps n'est appliqué
                    if not start_time and not end_time:
                        filtered.append(match)
                    continue
                
                try:
                    match_time = datetime.strptime(match_time_str, "%H:%M").time()
                    
                    if start_time and match_time < start_time:
                        continue
                    if end_time and match_time > end_time:
                        continue
                    
                    filtered.append(match)
                except ValueError:
                    # Heure invalide, inclure le match
                    filtered.append(match)
            
            return filtered
        except Exception as e:
            logging.error(f"[FILTERS] Erreur filtre time_range: {e}")
            return matches
    
    # === Filtres de ligues ===
    
    def _league_filter(self, matches: List[Dict[str, Any]], league: str) -> List[Dict[str, Any]]:
        """Filtrer par nom de ligue"""
        if not league or league.lower() == "toutes":
            return matches
        
        filtered = []
        league_lower = league.lower()
        
        for match in matches:
            match_league = match.get("league", "")
            if match_league.lower() == league_lower:
                filtered.append(match)
        
        return filtered
    
    def _league_level_filter(self, matches: List[Dict[str, Any]], level: str) -> List[Dict[str, Any]]:
        """Filtrer par niveau de ligue"""
        level_mapping = {
            "top": ["Premier League", "La Liga", "Serie A", "Bundesliga", "Ligue 1"],
            "second": ["Championship", "LaLiga 2", "Serie B", "2. Bundesliga", "Ligue 2"],
            "european": ["Champions League", "Europa League", "UEFA Conference League"],
            "international": ["FIFA World Cup", "UEFA Euro", "Copa América"]
        }
        
        target_leagues = level_mapping.get(level.lower(), [])
        if not target_leagues:
            return matches
        
        filtered = []
        target_leagues_lower = [l.lower() for l in target_leagues]
        
        for match in matches:
            match_league = match.get("league", "")
            if match_league.lower() in target_leagues_lower:
                filtered.append(match)
        
        return filtered
    
    def _league_country_filter(self, matches: List[Dict[str, Any]], country: str) -> List[Dict[str, Any]]:
        """Filtrer par pays de ligue"""
        country_mapping = {
            "angleterre": ["Premier League", "Championship"],
            "espagne": ["La Liga", "LaLiga 2"],
            "italie": ["Serie A", "Serie B"],
            "allemagne": ["Bundesliga", "2. Bundesliga"],
            "france": ["Ligue 1", "Ligue 2"],
            "europe": ["Champions League", "Europa League", "UEFA Conference League"]
        }
        
        target_leagues = country_mapping.get(country.lower(), [])
        if not target_leagues:
            return matches
        
        filtered = []
        target_leagues_lower = [l.lower() for l in target_leagues]
        
        for match in matches:
            match_league = match.get("league", "")
            if match_league.lower() in target_leagues_lower:
                filtered.append(match)
        
        return filtered
    
    # === Filtres d'équipes ===
    
    def _team_name_filter(self, matches: List[Dict[str, Any]], team_name: str) -> List[Dict[str, Any]]:
        """Filtrer par nom d'équipe"""
        if not team_name:
            return matches
        
        filtered = []
        team_name_lower = team_name.lower()
        
        for match in matches:
            home_team = match.get("home_team", "").lower()
            away_team = match.get("away_team", "").lower()
            
            if team_name_lower in home_team or team_name_lower in away_team:
                filtered.append(match)
        
        return filtered
    
    def _team_form_filter(self, matches: List[Dict[str, Any]], form_criteria: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Filtrer par forme d'équipe"""
        try:
            min_wins = form_criteria.get("min_wins", 0)
            max_losses = form_criteria.get("max_losses", 10)
            
            filtered = []
            for match in matches:
                # Cette fonctionnalité nécessiterait des données de forme détaillées
                # Pour l'instant, on retourne tous les matchs
                filtered.append(match)
            
            return filtered
        except Exception as e:
            logging.error(f"[FILTERS] Erreur filtre team_form: {e}")
            return matches
    
    def _team_ranking_filter(self, matches: List[Dict[str, Any]], ranking_range: Dict[str, int]) -> List[Dict[str, Any]]:
        """Filtrer par classement d'équipe"""
        try:
            min_rank = ranking_range.get("min", 1)
            max_rank = ranking_range.get("max", 20)
            
            filtered = []
            for match in matches:
                # Cette fonctionnalité nécessiterait des données de classement
                # Pour l'instant, on retourne tous les matchs
                filtered.append(match)
            
            return filtered
        except Exception as e:
            logging.error(f"[FILTERS] Erreur filtre team_ranking: {e}")
            return matches
    
    # === Filtres de probabilités ===
    
    def _under_2_5_prob_filter(self, matches: List[Dict[str, Any]], prob_range: Dict[str, float]) -> List[Dict[str, Any]]:
        """Filtrer par probabilité Under 2.5"""
        try:
            min_prob = prob_range.get("min", 0.0)
            max_prob = prob_range.get("max", 1.0)
            
            filtered = []
            for match in matches:
                prob = match.get("prob_under_2_5", 0.0)
                if min_prob <= prob <= max_prob:
                    filtered.append(match)
            
            return filtered
        except Exception as e:
            logging.error(f"[FILTERS] Erreur filtre under_2_5_prob: {e}")
            return matches
    
    def _over_2_5_prob_filter(self, matches: List[Dict[str, Any]], prob_range: Dict[str, float]) -> List[Dict[str, Any]]:
        """Filtrer par probabilité Over 2.5"""
        try:
            min_prob = prob_range.get("min", 0.0)
            max_prob = prob_range.get("max", 1.0)
            
            filtered = []
            for match in matches:
                prob = match.get("prob_over_2_5", 0.0)
                if min_prob <= prob <= max_prob:
                    filtered.append(match)
            
            return filtered
        except Exception as e:
            logging.error(f"[FILTERS] Erreur filtre over_2_5_prob: {e}")
            return matches
    
    def _btts_prob_filter(self, matches: List[Dict[str, Any]], prob_range: Dict[str, float]) -> List[Dict[str, Any]]:
        """Filtrer par probabilité BTTS"""
        try:
            min_prob = prob_range.get("min", 0.0)
            max_prob = prob_range.get("max", 1.0)
            
            filtered = []
            for match in matches:
                prob = match.get("prob_btts", 0.0)
                if min_prob <= prob <= max_prob:
                    filtered.append(match)
            
            return filtered
        except Exception as e:
            logging.error(f"[FILTERS] Erreur filtre btts_prob: {e}")
            return matches
    
    def _confidence_score_filter(self, matches: List[Dict[str, Any]], score_range: Dict[str, float]) -> List[Dict[str, Any]]:
        """Filtrer par score de confiance"""
        try:
            min_score = score_range.get("min", 0.0)
            max_score = score_range.get("max", 10.0)
            
            filtered = []
            for match in matches:
                score = match.get("confidence", 0.0)
                if min_score <= score <= max_score:
                    filtered.append(match)
            
            return filtered
        except Exception as e:
            logging.error(f"[FILTERS] Erreur filtre confidence_score: {e}")
            return matches
    
    # === Filtres de recommandations ===
    
    def _bet_recommendation_filter(self, matches: List[Dict[str, Any]], recommendation: str) -> List[Dict[str, Any]]:
        """Filtrer par recommandation de pari"""
        if not recommendation or recommendation.lower() == "tous":
            return matches
        
        filtered = []
        rec_lower = recommendation.lower()
        
        for match in matches:
            bet = match.get("bet", "").lower()
            if rec_lower in bet:
                filtered.append(match)
        
        return filtered
    
    def _bet_type_filter(self, matches: List[Dict[str, Any]], bet_type: str) -> List[Dict[str, Any]]:
        """Filtrer par type de pari"""
        type_mapping = {
            "under": ["under", "u2.5", "under 2.5"],
            "over": ["over", "o2.5", "over 2.5"],
            "btts": ["btts", "both teams to score"],
            "no_bet": ["no bet", "no_bet"]
        }
        
        target_keywords = type_mapping.get(bet_type.lower(), [])
        if not target_keywords:
            return matches
        
        filtered = []
        target_keywords = [k.lower() for k in target_keywords]
        
        for match in matches:
            bet = match.get("bet", "").lower()
            if any(keyword in bet for keyword in target_keywords):
                filtered.append(match)
        
        return filtered
    
    # === Filtres personnalisés ===
    
    def _custom_query_filter(self, matches: List[Dict[str, Any]], query: str) -> List[Dict[str, Any]]:
        """Filtrer par requête personnalisée"""
        if not query:
            return matches
        
        try:
            # Parser la requête (syntaxe simplifiée)
            # Exemple: "league:Premier AND confidence:>7"
            filtered = []
            
            for match in matches:
                if self._match_custom_query(match, query):
                    filtered.append(match)
            
            return filtered
        except Exception as e:
            logging.error(f"[FILTERS] Erreur filtre custom_query: {e}")
            return matches
    
    def _match_custom_query(self, match: Dict[str, Any], query: str) -> bool:
        """Vérifier si un match correspond à une requête personnalisée"""
        try:
            # Implémentation basique pour l'instant
            query_lower = query.lower()
            
            # Recherche dans tous les champs texte
            for key, value in match.items():
                if isinstance(value, str) and query_lower in value.lower():
                    return True
            
            return False
        except Exception:
            return True  # En cas d'erreur, inclure le match
    
    # === Méthodes utilitaires ===
    
    def get_available_filters(self) -> List[str]:
        """Obtenir la liste des filtres disponibles"""
        return list(self.filters.keys())
    
    def get_filter_info(self, filter_name: str) -> Optional[Dict[str, Any]]:
        """Obtenir les informations sur un filtre spécifique"""
        # Cette méthode pourrait retourner des informations détaillées sur chaque filtre
        # Pour l'instant, on retourne une information basique
        if filter_name in self.filters:
            return {
                "name": filter_name,
                "description": f"Filtre {filter_name}",
                "type": "custom"
            }
        return None
    
    def create_filter_preset(self, name: str, criteria: Dict[str, Any]) -> bool:
        """Créer un préréglage de filtre"""
        try:
            # Sauvegarder le préréglage dans un fichier ou en mémoire
            # Pour l'instant, on le stocke en mémoire
            preset_key = f"preset_{name}"
            self.register_filter(preset_key, lambda matches, _: self.apply_filters(matches, criteria))
            return True
        except Exception as e:
            logging.error(f"[FILTERS] Erreur création préréglage: {e}")
            return False
    
    def validate_filter_criteria(self, criteria: Dict[str, Any]) -> bool:
        """Valider les critères de filtrage"""
        try:
            # Validation basique
            if not isinstance(criteria, dict):
                return False
            
            # Vérifier que les filtres existent
            for filter_name in criteria.keys():
                if filter_name not in self.filters:
                    logging.warning(f"[FILTERS] Filtre inconnu: {filter_name}")
            
            return True
        except Exception:
            return False
