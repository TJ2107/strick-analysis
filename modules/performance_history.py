"""
Module d'historique des performances pour Strick Analysis
Suivi des performances des équipes au fil du temps
"""

import logging
import json
import os
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional
from config.settings import BASE_DIR


class PerformanceHistory:
    """Service de suivi de l'historique des performances des équipes"""
    
    def __init__(self):
        """Initialiser le service d'historique des performances"""
        self.history_file = BASE_DIR / "data" / "performance_history.json"
        self.ensure_history_file()
        logging.info("[PERFORMANCE] Service d'historique des performances initialisé")
    
    def ensure_history_file(self):
        """S'assurer que le fichier d'historique existe"""
        if not self.history_file.exists():
            # Créer le répertoire data s'il n'existe pas
            data_dir = self.history_file.parent
            data_dir.mkdir(exist_ok=True)
            
            # Créer un fichier d'historique vide
            empty_data = {
                "teams": {},
                "last_updated": datetime.now().isoformat()
            }
            with open(self.history_file, 'w', encoding='utf-8') as f:
                json.dump(empty_data, f, indent=2, ensure_ascii=False)
    
    def record_match_result(self, team_name: str, match_result: Dict[str, Any]):
        """
        Enregistrer le résultat d'un match pour une équipe
        
        Args:
            team_name (str): Nom de l'équipe
            match_result (dict): Résultat du match avec détails
        """
        try:
            # Lire les données existantes
            with open(self.history_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            # Initialiser l'équipe si elle n'existe pas
            if team_name not in data["teams"]:
                data["teams"][team_name] = {
                    "name": team_name,
                    "matches": [],
                    "statistics": {
                        "total_matches": 0,
                        "wins": 0,
                        "draws": 0,
                        "losses": 0,
                        "goals_scored": 0,
                        "goals_conceded": 0,
                        "clean_sheets": 0,
                        "failed_to_score": 0
                    },
                    "form_trend": [],
                    "performance_metrics": {}
                }
            
            # Ajouter le match à l'historique
            team_data = data["teams"][team_name]
            team_data["matches"].append(match_result)
            
            # Mettre à jour les statistiques
            self._update_team_statistics(team_data, match_result)
            
            # Mettre à jour la tendance de forme (10 derniers matchs)
            self._update_form_trend(team_data)
            
            # Mettre à jour les métriques de performance
            self._update_performance_metrics(team_data)
            
            # Mettre à jour la date de dernière mise à jour
            data["last_updated"] = datetime.now().isoformat()
            
            # Sauvegarder les données mises à jour
            with open(self.history_file, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
            
            logging.info(f"[PERFORMANCE] Résultat enregistré pour {team_name}")
            
        except Exception as e:
            logging.error(f"[PERFORMANCE] Erreur lors de l'enregistrement du résultat: {e}")
    
    def _update_team_statistics(self, team_data: Dict[str, Any], match_result: Dict[str, Any]):
        """
        Mettre à jour les statistiques globales de l'équipe
        
        Args:
            team_data (dict): Données de l'équipe
            match_result (dict): Résultat du match
        """
        stats = team_data["statistics"]
        
        # Incrémenter le nombre total de matchs
        stats["total_matches"] += 1
        
        # Mettre à jour les résultats (victoires, nuls, défaites)
        result = match_result.get("result", "").upper()
        if result == "W":
            stats["wins"] += 1
        elif result == "D":
            stats["draws"] += 1
        elif result == "L":
            stats["losses"] += 1
        
        # Mettre à jour les buts
        goals_scored = match_result.get("goals_scored", 0)
        goals_conceded = match_result.get("goals_conceded", 0)
        
        stats["goals_scored"] += goals_scored
        stats["goals_conceded"] += goals_conceded
        
        # Mettre à jour les clean sheets et échecs de marquer
        if goals_conceded == 0:
            stats["clean_sheets"] += 1
        if goals_scored == 0:
            stats["failed_to_score"] += 1
    
    def _update_form_trend(self, team_data: Dict[str, Any]):
        """
        Mettre à jour la tendance de forme de l'équipe (10 derniers matchs)
        
        Args:
            team_data (dict): Données de l'équipe
        """
        # Garder seulement les 10 derniers matchs
        recent_matches = team_data["matches"][-10:]
        
        # Calculer les points de forme (W=3, D=1, L=0)
        form_points = []
        for match in recent_matches:
            result = match.get("result", "").upper()
            if result == "W":
                form_points.append(3)
            elif result == "D":
                form_points.append(1)
            elif result == "L":
                form_points.append(0)
        
        # Calculer la tendance (moyenne mobile sur 3 matchs)
        trend = []
        for i in range(len(form_points)):
            if i >= 2:
                avg = sum(form_points[i-2:i+1]) / 3
                trend.append(round(avg, 2))
            else:
                trend.append(None)
        
        team_data["form_trend"] = trend
    
    def _update_performance_metrics(self, team_data: Dict[str, Any]):
        """
        Mettre à jour les métriques de performance avancées
        
        Args:
            team_data (dict): Données de l'équipe
        """
        stats = team_data["statistics"]
        total_matches = stats["total_matches"]
        
        if total_matches > 0:
            # Calculer les métriques avancées
            win_rate = (stats["wins"] / total_matches) * 100 if total_matches > 0 else 0
            goal_difference = stats["goals_scored"] - stats["goals_conceded"]
            goals_per_match = stats["goals_scored"] / total_matches if total_matches > 0 else 0
            conceded_per_match = stats["goals_conceded"] / total_matches if total_matches > 0 else 0
            clean_sheet_rate = (stats["clean_sheets"] / total_matches) * 100 if total_matches > 0 else 0
            scoring_rate = ((total_matches - stats["failed_to_score"]) / total_matches) * 100 if total_matches > 0 else 0
            
            team_data["performance_metrics"] = {
                "win_rate": round(win_rate, 2),
                "goal_difference": goal_difference,
                "goals_per_match": round(goals_per_match, 2),
                "conceded_per_match": round(conceded_per_match, 2),
                "clean_sheet_rate": round(clean_sheet_rate, 2),
                "scoring_rate": round(scoring_rate, 2),
                "form_streak": self._calculate_form_streak(team_data["matches"])
            }
    
    def _calculate_form_streak(self, matches: List[Dict[str, Any]]) -> str:
        """
        Calculer la série de forme actuelle
        
        Args:
            matches (list): Liste des matchs
            
        Returns:
            str: Description de la série de forme
        """
        if not matches:
            return "Aucune donnée"
        
        last_result = matches[-1].get("result", "").upper()
        streak_count = 1
        
        # Compter les résultats consécutifs
        for i in range(len(matches) - 2, -1, -1):
            result = matches[i].get("result", "").upper()
            if result == last_result:
                streak_count += 1
            else:
                break
        
        result_text = {
            "W": "victoires",
            "D": "nuls",
            "L": "défaites"
        }
        
        return f"{streak_count} {result_text.get(last_result, 'matchs')} consécutifs"
    
    def get_team_history(self, team_name: str) -> Optional[Dict[str, Any]]:
        """
        Récupérer l'historique complet d'une équipe
        
        Args:
            team_name (str): Nom de l'équipe
            
        Returns:
            dict: Historique de l'équipe ou None si non trouvé
        """
        try:
            with open(self.history_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            return data["teams"].get(team_name)
        except Exception as e:
            logging.error(f"[PERFORMANCE] Erreur lors de la récupération de l'historique: {e}")
            return None
    
    def get_team_statistics(self, team_name: str) -> Optional[Dict[str, Any]]:
        """
        Récupérer uniquement les statistiques d'une équipe
        
        Args:
            team_name (str): Nom de l'équipe
            
        Returns:
            dict: Statistiques de l'équipe ou None si non trouvé
        """
        team_data = self.get_team_history(team_name)
        if team_data:
            return team_data["statistics"]
        return None
    
    def get_recent_form(self, team_name: str, days: int = 30) -> List[Dict[str, Any]]:
        """
        Récupérer les matchs récents d'une équipe
        
        Args:
            team_name (str): Nom de l'équipe
            days (int): Nombre de jours à considérer
            
        Returns:
            list: Matchs récents de l'équipe
        """
        try:
            team_data = self.get_team_history(team_name)
            if not team_data:
                return []
            
            # Calculer la date de cutoff
            cutoff_date = datetime.now() - timedelta(days=days)
            
            # Filtrer les matchs récents
            recent_matches = []
            for match in team_data["matches"]:
                match_date_str = match.get("date", "")
                try:
                    match_date = datetime.fromisoformat(match_date_str.replace('Z', '+00:00'))
                    if match_date >= cutoff_date:
                        recent_matches.append(match)
                except ValueError:
                    # Si la date n'est pas valide, inclure le match
                    recent_matches.append(match)
            
            return recent_matches
        except Exception as e:
            logging.error(f"[PERFORMANCE] Erreur lors de la récupération de la forme récente: {e}")
            return []
    
    def generate_performance_report(self, team_name: str) -> str:
        """
        Générer un rapport de performance formaté pour une équipe
        
        Args:
            team_name (str): Nom de l'équipe
            
        Returns:
            str: Rapport de performance formaté
        """
        team_data = self.get_team_history(team_name)
        if not team_data:
            return f"Aucune donnée disponible pour {team_name}"
        
        stats = team_data["statistics"]
        metrics = team_data["performance_metrics"]
        
        report = []
        report.append("=" * 60)
        report.append(f"📈 RAPPORT DE PERFORMANCE - {team_name.upper()}")
        report.append("=" * 60)
        report.append(f"Dernière mise à jour: {team_data.get('last_updated', 'Inconnue')}")
        report.append("")
        
        # Statistiques de base
        report.append("📊 STATISTIQUES GLOBALES")
        report.append("-" * 30)
        report.append(f"Matchs joués: {stats['total_matches']}")
        report.append(f"Victoires: {stats['wins']} ({metrics.get('win_rate', 0):.1f}%)")
        report.append(f"Nuls: {stats['draws']}")
        report.append(f"Défaites: {stats['losses']}")
        report.append(f"Différence de buts: {metrics.get('goal_difference', 0)}")
        report.append("")
        
        # Statistiques offensives
        report.append("⚽ STATISTIQUES OFFENSIVES")
        report.append("-" * 30)
        report.append(f"Buts marqués: {stats['goals_scored']}")
        report.append(f"Moyenne buts/match: {metrics.get('goals_per_match', 0):.2f}")
        report.append(f"Taux de marquage: {metrics.get('scoring_rate', 0):.1f}%")
        report.append("")
        
        # Statistiques défensives
        report.append("🛡️  STATISTIQUES DÉFENSIVES")
        report.append("-" * 30)
        report.append(f"Buts encaissés: {stats['goals_conceded']}")
        report.append(f"Moyenne encaissée/match: {metrics.get('conceded_per_match', 0):.2f}")
        report.append(f"Clean sheets: {stats['clean_sheets']} ({metrics.get('clean_sheet_rate', 0):.1f}%)")
        report.append("")
        
        # Tendance actuelle
        report.append("🔥 TENDANCE ACTUELLE")
        report.append("-" * 30)
        if "form_streak" in metrics:
            report.append(f"Série actuelle: {metrics['form_streak']}")
        
        # Afficher la tendance de forme si disponible
        if team_data["form_trend"]:
            recent_trend = team_data["form_trend"][-5:]  # 5 dernières tendances
            trend_str = " → ".join([f"{t:.1f}" if t is not None else "-" for t in recent_trend])
            report.append(f"Tendance récente: {trend_str}")
        
        report.append("=" * 60)
        
        return "\n".join(report)
    
    def compare_teams_performance(self, team1_name: str, team2_name: str) -> str:
        """
        Comparer les performances de deux équipes
        
        Args:
            team1_name (str): Nom de la première équipe
            team2_name (str): Nom de la deuxième équipe
            
        Returns:
            str: Comparaison formatée
        """
        team1_data = self.get_team_history(team1_name)
        team2_data = self.get_team_history(team2_name)
        
        if not team1_data or not team2_data:
            return "Données insuffisantes pour la comparaison"
        
        report = []
        report.append("=" * 70)
        report.append(f"🆚 COMPARAISON DE PERFORMANCE")
        report.append("=" * 70)
        report.append(f"{team1_name} vs {team2_name}")
        report.append("")
        
        # Comparaison des statistiques clés
        stats1 = team1_data["statistics"]
        stats2 = team2_data["statistics"]
        metrics1 = team1_data["performance_metrics"]
        metrics2 = team2_data["performance_metrics"]
        
        comparisons = [
            ("Matchs joués", stats1["total_matches"], stats2["total_matches"]),
            ("Victoires", stats1["wins"], stats2["wins"]),
            ("Taux de victoire", metrics1.get("win_rate", 0), metrics2.get("win_rate", 0)),
            ("Différence de buts", metrics1.get("goal_difference", 0), metrics2.get("goal_difference", 0)),
            ("Buts/match", metrics1.get("goals_per_match", 0), metrics2.get("goals_per_match", 0)),
            ("Clean sheets", stats1["clean_sheets"], stats2["clean_sheets"]),
        ]
        
        report.append("📊 COMPARAISON DÉTAILLÉE")
        report.append("-" * 50)
        report.append(f"{'Statistique':<25} {team1_name:<15} {team2_name:<15}")
        report.append("-" * 50)
        
        for stat_name, val1, val2 in comparisons:
            # Déterminer le leader
            if val1 > val2:
                leader_indicator1 = " 🏆"
                leader_indicator2 = ""
            elif val2 > val1:
                leader_indicator1 = ""
                leader_indicator2 = " 🏆"
            else:
                leader_indicator1 = " ⚖️"
                leader_indicator2 = " ⚖️"
            
            report.append(f"{stat_name:<25} {val1:<15.1f}{leader_indicator1} {val2:<15.1f}{leader_indicator2}")
        
        report.append("=" * 70)
        
        return "\n".join(report)
    
    def clear_history(self, team_name: Optional[str] = None):
        """
        Effacer l'historique (d'une équipe spécifique ou tout l'historique)
        
        Args:
            team_name (str, optional): Nom de l'équipe spécifique à effacer
        """
        try:
            if team_name:
                # Effacer l'historique d'une équipe spécifique
                with open(self.history_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                
                if team_name in data["teams"]:
                    del data["teams"][team_name]
                    data["last_updated"] = datetime.now().isoformat()
                    
                    with open(self.history_file, 'w', encoding='utf-8') as f:
                        json.dump(data, f, indent=2, ensure_ascii=False)
                    
                    logging.info(f"[PERFORMANCE] Historique effacé pour {team_name}")
                else:
                    logging.warning(f"[PERFORMANCE] Équipe {team_name} non trouvée")
            else:
                # Effacer tout l'historique
                empty_data = {
                    "teams": {},
                    "last_updated": datetime.now().isoformat()
                }
                with open(self.history_file, 'w', encoding='utf-8') as f:
                    json.dump(empty_data, f, indent=2, ensure_ascii=False)
                
                logging.info("[PERFORMANCE] Historique complet effacé")
                
        except Exception as e:
            logging.error(f"[PERFORMANCE] Erreur lors de l'effacement de l'historique: {e}")
