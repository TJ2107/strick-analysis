"""
Module d'analyse comparative des équipes pour Strick Analysis
Comparaison détaillée des performances entre deux équipes
"""

import logging
import pandas as pd
from typing import Dict, List, Any, Tuple
from datetime import datetime
from .analyzer import MatchAnalyzer


class TeamComparator:
    """Service de comparaison détaillée des équipes"""
    
    def __init__(self):
        """Initialiser le comparateur d'équipes"""
        self.analyzer = MatchAnalyzer()
        logging.info("[COMPARATOR] Comparateur d'équipes initialisé")
    
    def compare_teams(self, team1_name: str, team2_name: str, data_provider=None) -> Dict[str, Any]:
        """
        Comparer deux équipes en détail
        
        Args:
            team1_name (str): Nom de la première équipe
            team2_name (str): Nom de la deuxième équipe
            data_provider: Fournisseur de données pour les statistiques
            
        Returns:
            dict: Résultats de comparaison détaillée
        """
        try:
            # Récupérer les statistiques des équipes
            team1_stats = self._get_team_stats(team1_name, data_provider)
            team2_stats = self._get_team_stats(team2_name, data_provider)
            
            # Effectuer la comparaison détaillée
            comparison = self._perform_detailed_comparison(team1_stats, team2_stats, team1_name, team2_name)
            
            # Ajouter des analyses prédictives
            predictive_analysis = self._generate_predictive_analysis(team1_stats, team2_stats)
            
            # Combiner les résultats
            result = {
                "teams": {
                    "team1": {"name": team1_name, "stats": team1_stats},
                    "team2": {"name": team2_name, "stats": team2_stats}
                },
                "comparison": comparison,
                "predictive_analysis": predictive_analysis,
                "generated_at": datetime.now().isoformat()
            }
            
            return result
            
        except Exception as e:
            logging.error(f"[COMPARATOR] Erreur lors de la comparaison des équipes: {e}")
            return {"error": str(e)}
    
    def _get_team_stats(self, team_name: str, data_provider=None) -> Dict[str, Any]:
        """
        Récupérer les statistiques d'une équipe
        
        Args:
            team_name (str): Nom de l'équipe
            data_provider: Fournisseur de données
            
        Returns:
            dict: Statistiques de l'équipe
        """
        if data_provider:
            return data_provider.get_team_stats_realistic(team_name)
        else:
            # Générer des statistiques réalistes par défaut
            return self._generate_default_stats(team_name)
    
    def _generate_default_stats(self, team_name: str) -> Dict[str, Any]:
        """
        Générer des statistiques par défaut pour une équipe
        
        Args:
            team_name (str): Nom de l'équipe
            
        Returns:
            dict: Statistiques générées
        """
        import random
        
        # Base stats with some randomization
        base_stats = {
            "avg_goals_scored": random.uniform(1.2, 2.8),
            "avg_goals_conceded": random.uniform(0.8, 2.2),
            "xG": random.uniform(1.0, 2.5),
            "possession": random.uniform(35, 70),
            "shots_on_target": random.uniform(3, 8),
            "fouls": random.uniform(8, 18),
            "form": self._generate_form()
        }
        
        # Add prefixed keys for ML models
        ml_stats = {
            "home_avg_goals_scored": base_stats["avg_goals_scored"],
            "home_avg_goals_conceded": base_stats["avg_goals_conceded"],
            "home_xG": base_stats["xG"],
            "home_possession": base_stats["possession"],
            "home_shots_on_target": base_stats["shots_on_target"],
            "home_fouls": base_stats["fouls"],
            "away_avg_goals_scored": base_stats["avg_goals_scored"],
            "away_avg_goals_conceded": base_stats["avg_goals_conceded"],
            "away_xG": base_stats["xG"],
            "away_possession": base_stats["possession"],
            "away_shots_on_target": base_stats["shots_on_target"],
            "away_fouls": base_stats["fouls"]
        }
        
        # Merge dictionaries
        base_stats.update(ml_stats)
        
        return base_stats
    
    def _generate_form(self) -> str:
        """Générer une forme d'équipe réaliste"""
        import random
        results = ['W', 'D', 'L']
        weights = [0.4, 0.3, 0.3]
        
        form = []
        for _ in range(10):
            result = random.choices(results, weights=weights)[0]
            form.append(result)
        
        return ''.join(form)
    
    def _perform_detailed_comparison(self, team1_stats: Dict[str, Any], team2_stats: Dict[str, Any], 
                                   team1_name: str, team2_name: str) -> Dict[str, Any]:
        """
        Effectuer une comparaison détaillée des statistiques
        
        Args:
            team1_stats (dict): Statistiques de la première équipe
            team2_stats (dict): Statistiques de la deuxième équipe
            team1_name (str): Nom de la première équipe
            team2_name (str): Nom de la deuxième équipe
            
        Returns:
            dict: Résultats de comparaison
        """
        comparison = {
            "goals_scored": self._compare_stat(
                team1_stats.get("avg_goals_scored", 0),
                team2_stats.get("avg_goals_scored", 0),
                team1_name, team2_name, "Buts marqués/match"
            ),
            "goals_conceded": self._compare_stat(
                team1_stats.get("avg_goals_conceded", 0),
                team2_stats.get("avg_goals_conceded", 0),
                team1_name, team2_name, "Buts encaissés/match"
            ),
            "possession": self._compare_stat(
                team1_stats.get("possession", 0),
                team2_stats.get("possession", 0),
                team1_name, team2_name, "Possession (%)"
            ),
            "shots_on_target": self._compare_stat(
                team1_stats.get("shots_on_target", 0),
                team2_stats.get("shots_on_target", 0),
                team1_name, team2_name, "Tirs cadrés/match"
            ),
            "form": self._compare_form(
                team1_stats.get("form", ""),
                team2_stats.get("form", ""),
                team1_name, team2_name
            )
        }
        
        return comparison
    
    def _compare_stat(self, stat1: float, stat2: float, team1_name: str, team2_name: str, 
                     stat_name: str) -> Dict[str, Any]:
        """
        Comparer une statistique spécifique entre deux équipes
        
        Args:
            stat1 (float): Valeur de la statistique pour l'équipe 1
            stat2 (float): Valeur de la statistique pour l'équipe 2
            team1_name (str): Nom de la première équipe
            team2_name (str): Nom de la deuxième équipe
            stat_name (str): Nom de la statistique
            
        Returns:
            dict: Résultats de comparaison
        """
        difference = stat1 - stat2
        percentage_diff = ((stat1 - stat2) / ((stat1 + stat2) / 2) * 100) if (stat1 + stat2) > 0 else 0
        
        # Déterminer le leader
        if difference > 0:
            leader = team1_name
            leader_value = stat1
            follower_value = stat2
        elif difference < 0:
            leader = team2_name
            leader_value = stat2
            follower_value = stat1
        else:
            leader = "Égalité"
            leader_value = stat1
            follower_value = stat2
        
        return {
            "stat_name": stat_name,
            "team1_value": round(stat1, 2),
            "team2_value": round(stat2, 2),
            "difference": round(difference, 2),
            "percentage_difference": round(percentage_diff, 1),
            "leader": leader,
            "leader_value": round(leader_value, 2),
            "follower_value": round(follower_value, 2)
        }
    
    def _compare_form(self, form1: str, form2: str, team1_name: str, team2_name: str) -> Dict[str, Any]:
        """
        Comparer la forme récente des équipes
        
        Args:
            form1 (str): Forme de l'équipe 1
            form2 (str): Forme de l'équipe 2
            team1_name (str): Nom de la première équipe
            team2_name (str): Nom de la deuxième équipe
            
        Returns:
            dict: Résultats de comparaison de la forme
        """
        # Calculer les points de forme (W=3, D=1, L=0)
        def calculate_form_points(form_str):
            points = 0
            for result in form_str:
                if result == 'W':
                    points += 3
                elif result == 'D':
                    points += 1
            return points
        
        points1 = calculate_form_points(form1)
        points2 = calculate_form_points(form2)
        
        # Déterminer le leader en forme
        if points1 > points2:
            leader = team1_name
            leader_points = points1
            follower_points = points2
        elif points2 > points1:
            leader = team2_name
            leader_points = points2
            follower_points = points1
        else:
            leader = "Égalité"
            leader_points = points1
            follower_points = points2
        
        return {
            "stat_name": "Forme récente (10 derniers matchs)",
            "team1_value": form1,
            "team2_value": form2,
            "team1_points": points1,
            "team2_points": points2,
            "leader": leader,
            "leader_points": leader_points,
            "follower_points": follower_points
        }
    
    def _generate_predictive_analysis(self, team1_stats: Dict[str, Any], team2_stats: Dict[str, Any]) -> Dict[str, Any]:
        """
        Générer une analyse prédictive basée sur les statistiques
        
        Args:
            team1_stats (dict): Statistiques de la première équipe
            team2_stats (dict): Statistiques de la deuxième équipe
            
        Returns:
            dict: Analyse prédictive
        """
        # Simuler une analyse de match
        prob_under, prob_over, prob_btts, confidence, bet = self.analyzer.analyze_match(
            team1_stats, team2_stats, 1.5, 1.2  # Valeurs H2H simulées
        )
        
        # Déterminer le favori
        goals1 = team1_stats.get("avg_goals_scored", 0) - team1_stats.get("avg_goals_conceded", 0)
        goals2 = team2_stats.get("avg_goals_scored", 0) - team2_stats.get("avg_goals_conceded", 0)
        
        if goals1 > goals2:
            favorite = "team1"
            favorite_advantage = round(goals1 - goals2, 2)
        elif goals2 > goals1:
            favorite = "team2"
            favorite_advantage = round(goals2 - goals1, 2)
        else:
            favorite = "draw"
            favorite_advantage = 0
        
        return {
            "prob_under_2_5": round(prob_under, 2),
            "prob_over_2_5": round(prob_over, 2),
            "prob_btts": round(prob_btts, 2),
            "confidence": round(confidence, 1),
            "recommended_bet": bet,
            "favorite": favorite,
            "favorite_advantage": favorite_advantage
        }
    
    def generate_comparison_report(self, comparison_result: Dict[str, Any]) -> str:
        """
        Générer un rapport de comparaison formaté
        
        Args:
            comparison_result (dict): Résultats de comparaison
            
        Returns:
            str: Rapport formaté
        """
        if "error" in comparison_result:
            return f"Erreur: {comparison_result['error']}"
        
        teams = comparison_result["teams"]
        comparison = comparison_result["comparison"]
        predictive = comparison_result["predictive_analysis"]
        
        team1_name = teams["team1"]["name"]
        team2_name = teams["team2"]["name"]
        
        report = []
        report.append("=" * 80)
        report.append("📈 ANALYSE COMPARATIVE DÉTAILLÉE")
        report.append("=" * 80)
        report.append(f"🆚 {team1_name} vs {team2_name}")
        report.append(f"🕐 Généré le: {comparison_result['generated_at']}")
        report.append("")
        
        # Section statistiques
        report.append("📊 STATISTIQUES COMPARATIVES")
        report.append("-" * 50)
        
        for stat_key, stat_data in comparison.items():
            report.append(f"{stat_data['stat_name']}:")
            report.append(f"  {team1_name}: {stat_data['team1_value']}")
            report.append(f"  {team2_name}: {stat_data['team2_value']}")
            if stat_data['leader'] != "Égalité":
                report.append(f"  🏆 Leader: {stat_data['leader']} (+{abs(stat_data['difference'])})")
            else:
                report.append(f"  ⚖️  Égalité")
            report.append("")
        
        # Section analyse prédictive
        report.append("🔮 ANALYSE PRÉDICTIVE")
        report.append("-" * 50)
        report.append(f"Probabilité Under 2.5 buts: {predictive['prob_under_2_5']:.1%}")
        report.append(f"Probabilité Over 2.5 buts: {predictive['prob_over_2_5']:.1%}")
        report.append(f"Probabilité BTTS: {predictive['prob_btts']:.1%}")
        report.append(f"Confiance de l'analyse: {predictive['confidence']}/10")
        report.append(f"Recommandation de pari: {predictive['recommended_bet']}")
        
        if predictive['favorite'] == "team1":
            report.append(f"🏆 Favori: {team1_name} (avantage: +{predictive['favorite_advantage']})")
        elif predictive['favorite'] == "team2":
            report.append(f"🏆 Favori: {team2_name} (avantage: +{predictive['favorite_advantage']})")
        else:
            report.append("⚖️  Match très équilibré")
        
        report.append("=" * 80)
        
        return "\n".join(report)
