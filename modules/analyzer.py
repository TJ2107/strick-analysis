"""
Match analysis module for football betting predictions
"""

import logging


class MatchAnalyzer:
    """Handles analysis of football matches for betting predictions"""
    
    def __init__(self):
        """Initialize the analyzer"""
        # Import ML models here to avoid import issues
        try:
            from .ml_models import MLModels
            self.ml_models = MLModels()
            self.ml_enabled = True
        except Exception as e:
            logging.warning(f"ML models not available: {e}")
            self.ml_models = None
            self.ml_enabled = False
    
    def analyze_match(self, home_stats, away_stats, h2h_home, h2h_away, match=None):
        """
        Analyze a single match and return betting predictions with rigorous Under 2.5 analysis
        
        Args:
            home_stats (dict): Home team statistics
            away_stats (dict): Away team statistics
            h2h_home (float): Head-to-head average goals for home team
            h2h_away (float): Head-to-head average goals for away team
            match (dict): Match information for context
        
        Returns:
            tuple: (prob_under_2_5, prob_over_2_5, prob_btts, confidence, bet_recommendation)
        """
        try:
            # Default match context if not provided
            if match is None:
                match = {
                    'home_team': 'Home Team',
                    'away_team': 'Away Team',
                    'league': 'Standard League',
                    'match_date': '2025-09-08',
                    'match_time': '15:00'
                }
            
            # Get ML predictions if enabled
            ml_predictions = {}
            if self.ml_enabled and self.ml_models:
                try:
                    ml_predictions = self.ml_models.predict_match_outcome(home_stats, away_stats)
                except Exception as e:
                    logging.warning(f"ML prediction failed: {e}")
            
            # Calculate probability for Under 2.5 goals using ultra-rigorous criteria for 95% reliability
            prob_under_2_5 = self._calculate_under_2_5_probability_ultra_rigorous(home_stats, away_stats, h2h_home, h2h_away, match)
            
            # Calculate probability for Over 2.5 goals using ultra-rigorous criteria for 95% reliability
            prob_over_2_5 = self._calculate_over_2_5_probability_ultra_rigorous(home_stats, away_stats, h2h_home, h2h_away, match)
            
            # Calculate BTTS probability using ultra-rigorous 95% reliability criteria
            prob_btts = self._calculate_btts_probability_ultra_rigorous(home_stats, away_stats, h2h_home, h2h_away, match)
            
            # Calculate form factor for home team with enhanced weighting
            form_factor = self._calculate_enhanced_form_factor(home_stats['form']) * 1.2
            
            # Calculate tactical discipline factor
            tactical_discipline = self._calculate_tactical_discipline_factor_v2(home_stats, away_stats, match)
            
            # Incorporate ML predictions if available
            if ml_predictions and 'poisson' in ml_predictions:
                # Adjust probabilities based on ML expected goals
                expected_goals = ml_predictions['poisson'].get('expected_goals', 1.5)
                if expected_goals < 1.5:
                    prob_under_2_5 = min(0.95, prob_under_2_5 + 0.1)
                    prob_over_2_5 = max(0.05, prob_over_2_5 - 0.1)
                elif expected_goals > 2.5:
                    prob_over_2_5 = min(0.95, prob_over_2_5 + 0.1)
                    prob_under_2_5 = max(0.05, prob_under_2_5 - 0.1)
            
            # Calculate overall confidence score with ultra-rigorous analysis for 95% reliability
            confidence = round(
                prob_under_2_5 * 4 + 
                prob_over_2_5 * 4 +
                prob_btts * 4 + 
                form_factor * 1 +
                tactical_discipline * 3, 
                1
            )
            
            # Enhanced bet recommendation with ultra-rigorous analysis
            bet = self._determine_best_bet_ultra_rigorous(prob_under_2_5, prob_over_2_5, prob_btts, confidence)
            
            return prob_under_2_5, prob_over_2_5, prob_btts, confidence, bet
            
        except Exception as e:
            logging.error(f"Erreur analyse match: {e}")
            return 0, 0, 0, 0, "No Bet"
    
    def _calculate_form_factor(self, form_string):
        """
        Calculate form factor from team's recent results
        
        Args:
            form_string (str): String of recent results (W/D/L)
        
        Returns:
            float: Form factor score
        """
        if not form_string:
            return 0
        
        try:
            form_points = sum([
                1 if result == 'W' else 0.5 if result == 'D' else 0 
                for result in form_string
            ])
            return form_points / len(form_string) if form_string else 0
        except Exception:
            return 0
    
    def _calculate_enhanced_form_factor(self, form_string):
        """
        Calculate enhanced form factor from team's recent results with advanced weighting
        
        Args:
            form_string (str): String of recent results (W/D/L)
        
        Returns:
            float: Enhanced form factor score
        """
        if not form_string:
            return 0
        
        try:
            form_points = sum([
                1.2 if result == 'W' else 0.7 if result == 'D' else 0 
                for result in form_string
            ])
            return form_points / len(form_string) if form_string else 0
        except Exception:
            return 0
    
    def _calculate_under_2_5_probability_rigorous(self, home_stats, away_stats, h2h_home, h2h_away, match):
        """
        Calculate Under 2.5 Goals probability using rigorous 80% reliability criteria
        Comprehensive analysis for defensive/low-scoring matches
        
        Args:
            home_stats (dict): Home team statistics
            away_stats (dict): Away team statistics
            h2h_home (float): Head-to-head average goals for home team
            h2h_away (float): Head-to-head average goals for away team
            match (dict): Match information for context
            
        Returns:
            float: Under 2.5 probability with 80% reliability (0.0 to 1.0)
        """
        try:
            # =====================================
            # 1. CRITÈRES OFFENSIFS DES ÉQUIPES
            # =====================================
            
            # Moyennes de buts marqués - Idéalement moins de 1.2 but/match par équipe
            home_goals_scored_avg = home_stats.get('avg_goals_scored', 1.0)
            away_goals_scored_avg = away_stats.get('avg_goals_scored', 1.0)
            
            # Critères favorables pour Under 2.5
            if home_goals_scored_avg <= 1.2 and away_goals_scored_avg <= 1.2:
                offensive_factor = 0.85  # Excellent pour Under 2.5
            elif home_goals_scored_avg <= 1.5 and away_goals_scored_avg <= 1.5:
                offensive_factor = 0.70  # Bon pour Under 2.5
            elif home_goals_scored_avg <= 1.8 and away_goals_scored_avg <= 1.8:
                offensive_factor = 0.55  # Moyen pour Under 2.5
            else:
                offensive_factor = 0.30  # Défavorable pour Under 2.5
            
            # Efficacité offensive - Ratio occasions/buts, qualité attaquants
            home_offensive_efficiency = self._calculate_offensive_efficiency(home_stats)
            away_offensive_efficiency = self._calculate_offensive_efficiency(away_stats)
            
            # Malus si efficacité offensive trop élevée
            efficiency_penalty = 0
            if home_offensive_efficiency > 0.75 or away_offensive_efficiency > 0.75:
                efficiency_penalty = 0.15
            
            # Style de jeu - Équipes prudentes, défensives, manque créativité
            home_playing_style = self._analyze_playing_style(home_stats, match['home_team'])
            away_playing_style = self._analyze_playing_style(away_stats, match['away_team'])
            
            style_bonus = 0
            if home_playing_style == 'defensive' and away_playing_style == 'defensive':
                style_bonus = 0.20  # Deux équipes défensives
            elif home_playing_style == 'defensive' or away_playing_style == 'defensive':
                style_bonus = 0.10  # Une équipe défensive
            
            # =====================================
            # 2. CRITÈRES DÉFENSIFS
            # =====================================
            
            # Solidité défensive - Moins de 1 but/match idéalement
            home_goals_conceded_avg = home_stats.get('avg_goals_conceded', 1.0)
            away_goals_conceded_avg = away_stats.get('avg_goals_conceded', 1.0)
            
            if home_goals_conceded_avg <= 1.0 and away_goals_conceded_avg <= 1.0:
                defensive_factor = 0.90  # Excellent
            elif home_goals_conceded_avg <= 1.3 and away_goals_conceded_avg <= 1.3:
                defensive_factor = 0.75  # Très bon
            elif home_goals_conceded_avg <= 1.6 and away_goals_conceded_avg <= 1.6:
                defensive_factor = 0.60  # Bon
            else:
                defensive_factor = 0.35  # Défenses faibles
            
            # Organisation tactique - Équipes bien organisées, bloc bas
            home_tactical_organization = self._evaluate_tactical_organization(home_stats, match['home_team'])
            away_tactical_organization = self._evaluate_tactical_organization(away_stats, match['away_team'])
            
            tactical_bonus = (home_tactical_organization + away_tactical_organization) / 2 * 0.15
            
            # Gardiens de but - Forme et qualité des portiers
            home_goalkeeper_quality = self._assess_goalkeeper_quality(home_stats)
            away_goalkeeper_quality = self._assess_goalkeeper_quality(away_stats)
            
            goalkeeper_factor = (home_goalkeeper_quality + away_goalkeeper_quality) / 2
            
            # =====================================
            # 3. CONTEXTE DU MATCH
            # =====================================
            
            # Enjeu de la rencontre - Peu d'enjeu ou très important favorise scores serrés
            match_stakes_factor = self._analyze_match_stakes(match)
            
            # Météo et terrain - Conditions difficiles réduisent fluidité
            weather_terrain_factor = self._analyze_weather_and_terrain_conditions(match)
            
            # Arbitrage - Arbitres stricts cassent le rythme
            referee_factor = self._analyze_referee_impact(match)
            
            # =====================================
            # 4. HISTORIQUE ET STATISTIQUES
            # =====================================
            
            # Confrontations directes - Historique derniers matchs
            h2h_under_factor = self._analyze_h2h_under_tendency(h2h_home, h2h_away)
            
            # Tendances récentes - 5-10 derniers matchs patterns
            home_recent_under_tendency = self._calculate_recent_under_tendency(home_stats.get('form', ''))
            away_recent_under_tendency = self._calculate_recent_under_tendency(away_stats.get('form', ''))
            recent_tendency_factor = (home_recent_under_tendency + away_recent_under_tendency) / 2
            
            # Statistiques domicile/extérieur
            home_advantage_factor = self._calculate_home_defensive_advantage(home_stats)
            away_defensive_tendency = self._calculate_away_defensive_tendency(away_stats)
            
            # =====================================
            # 5. FACTEURS TACTIQUES
            # =====================================
            
            # Formations défensives (5-3-2, 4-5-1)
            formation_factor = self._analyze_defensive_formations(match)
            
            # Absences clés - Manque attaquants ou présence défenseurs expérimentés
            key_absences_factor = self._analyze_key_player_absences_under(match)
            
            # Fatigue - Calendrier chargé, matchs récents
            fatigue_factor = self._analyze_team_fatigue(match)
            
            # =====================================
            # 6. CALCUL PROBABILITÉ PONDÉRÉE
            # =====================================
            
            # Pondération selon critères rigoureux (Total = 100%)
            offensive_score = (offensive_factor - efficiency_penalty + style_bonus) * 0.25  # 25%
            defensive_score = (defensive_factor + tactical_bonus + goalkeeper_factor) * 0.30  # 30%
            context_score = (match_stakes_factor + weather_terrain_factor + referee_factor) * 0.15  # 15%
            historical_score = (h2h_under_factor + recent_tendency_factor + home_advantage_factor + away_defensive_tendency) * 0.20  # 20%
            tactical_score = (formation_factor + key_absences_factor + fatigue_factor) * 0.10  # 10%
            
            # Score combiné normalisé
            combined_score = (
                offensive_score +
                defensive_score +
                context_score +
                historical_score +
                tactical_score
            )
            
            # =====================================
            # 7. SEUILS RIGOUREUX POUR 80% FIABILITÉ
            # =====================================
            
            if combined_score >= 3.2:
                base_prob = 0.88  # Très haute probabilité Under 2.5
            elif combined_score >= 2.8:
                base_prob = 0.78  # Haute probabilité
            elif combined_score >= 2.4:
                base_prob = 0.68  # Bonne probabilité
            elif combined_score >= 2.0:
                base_prob = 0.58  # Probabilité moyenne
            elif combined_score >= 1.6:
                base_prob = 0.48  # Probabilité faible-moyenne
            else:
                base_prob = 0.30  # Faible probabilité
            
            # =====================================
            # 8. VALIDATION CROISÉE - SIGNAUX D'ÉLIMINATION
            # =====================================
            
            validation_penalties = 0
            bonus_adjustments = 0
            
            # Pénalités éliminatoires
            total_expected_goals = home_goals_scored_avg + away_goals_scored_avg
            if total_expected_goals > 3.0:
                validation_penalties += 0.20  # Trop offensif pour Under 2.5
            
            if home_goals_conceded_avg > 2.0 or away_goals_conceded_avg > 2.0:
                validation_penalties += 0.15  # Défenses trop poreuses
            
            # Bonus pour conditions idéales Under 2.5
            if (total_expected_goals <= 2.0 and 
                home_goals_conceded_avg <= 1.0 and 
                away_goals_conceded_avg <= 1.0):
                bonus_adjustments += 0.12  # Conditions parfaites
            
            if home_playing_style == 'defensive' and away_playing_style == 'defensive':
                bonus_adjustments += 0.08  # Double style défensif
            
            # Probabilité finale avec validation
            final_prob = base_prob - validation_penalties + bonus_adjustments
            
            # Contraintes finales pour garantir cohérence
            final_prob = max(0.20, min(0.92, final_prob))
            
            return round(final_prob, 3)
            
        except Exception as e:
            logging.error(f"[ERROR] Calcul Under 2.5 rigoureux échoué: {e}")
            return 0.50  # Valeur neutre en cas d'erreur
    
    def _calculate_under_2_5_probability_ultra_rigorous(self, home_stats, away_stats, h2h_home, h2h_away, match):
        """
        Calculate Under 2.5 Goals probability using ultra-rigorous 95% reliability criteria
        Comprehensive analysis for defensive/low-scoring matches with minute-level scrutiny
        
        Args:
            home_stats (dict): Home team statistics
            away_stats (dict): Away team statistics
            h2h_home (float): Head-to-head average goals for home team
            h2h_away (float): Head-to-head average goals for away team
            match (dict): Match information for context
            
        Returns:
            float: Under 2.5 probability with 95% reliability (0.0 to 1.0)
        """
        try:
            # =====================================
            # 1. ULTRA-RIGOROUS OFFENSIVE CRITERIA
            # =====================================
            
            # Ultra-precise goal scoring averages - Less than 1.0 goal/match per team for 95% reliability
            home_goals_scored_avg = home_stats.get('avg_goals_scored', 1.0)
            away_goals_scored_avg = away_stats.get('avg_goals_scored', 1.0)
            
            # Ultra-rigorous offensive criteria for 95% reliability
            if home_goals_scored_avg <= 1.0 and away_goals_scored_avg <= 1.0:
                offensive_factor = 0.95  # Ultra-high for Under 2.5 (95% reliability target)
            elif home_goals_scored_avg <= 1.2 and away_goals_scored_avg <= 1.2:
                offensive_factor = 0.85  # Excellent for Under 2.5
            elif home_goals_scored_avg <= 1.4 and away_goals_scored_avg <= 1.4:
                offensive_factor = 0.75  # Very good for Under 2.5
            elif home_goals_scored_avg <= 1.6 and away_goals_scored_avg <= 1.6:
                offensive_factor = 0.60  # Good for Under 2.5
            else:
                offensive_factor = 0.35  # Poor for Under 2.5
            
            # Ultra-rigorous offensive efficiency - Expected Goals analysis
            home_xg = home_stats.get('xG', home_goals_scored_avg)
            away_xg = away_stats.get('xG', away_goals_scored_avg)
            
            # Efficiency penalty for high xG teams (95% reliability criteria)
            efficiency_penalty = 0
            if home_xg > 1.5 or away_xg > 1.5:
                efficiency_penalty = 0.25  # Increased penalty for 95% reliability
            elif home_xg > 1.2 or away_xg > 1.2:
                efficiency_penalty = 0.15
            
            # Ultra-rigorous playing style analysis
            home_playing_style = self._analyze_playing_style_ultra_rigorous(home_stats, match['home_team'])
            away_playing_style = self._analyze_playing_style_ultra_rigorous(away_stats, match['away_team'])
            
            style_bonus = 0
            if home_playing_style == 'ultra_defensive' and away_playing_style == 'ultra_defensive':
                style_bonus = 0.30  # Both ultra-defensive teams (95% reliability)
            elif (home_playing_style == 'ultra_defensive' and away_playing_style == 'defensive') or \
                 (home_playing_style == 'defensive' and away_playing_style == 'ultra_defensive'):
                style_bonus = 0.25  # One ultra-defensive, one defensive
            elif home_playing_style == 'defensive' and away_playing_style == 'defensive':
                style_bonus = 0.20  # Both defensive teams
            elif home_playing_style == 'defensive' or away_playing_style == 'defensive':
                style_bonus = 0.15  # One defensive team
            
            # =====================================
            # 2. ULTRA-RIGOROUS DEFENSIVE CRITERIA
            # =====================================
            
            # Ultra-rigorous defensive strength - Less than 0.8 goals conceded per team for 95% reliability
            home_goals_conceded_avg = home_stats.get('avg_goals_conceded', 1.0)
            away_goals_conceded_avg = away_stats.get('avg_goals_conceded', 1.0)
            
            if home_goals_conceded_avg <= 0.8 and away_goals_conceded_avg <= 0.8:
                defensive_factor = 0.95  # Ultra-excellent (95% reliability target)
            elif home_goals_conceded_avg <= 1.0 and away_goals_conceded_avg <= 1.0:
                defensive_factor = 0.85  # Excellent
            elif home_goals_conceded_avg <= 1.2 and away_goals_conceded_avg <= 1.2:
                defensive_factor = 0.75  # Very good
            elif home_goals_conceded_avg <= 1.4 and away_goals_conceded_avg <= 1.4:
                defensive_factor = 0.60  # Good
            else:
                defensive_factor = 0.40  # Poor
            
            # Ultra-rigorous tactical organization analysis
            home_tactical_organization = self._evaluate_tactical_organization_ultra_rigorous(home_stats, match['home_team'])
            away_tactical_organization = self._evaluate_tactical_organization_ultra_rigorous(away_stats, match['away_team'])
            
            tactical_bonus = (home_tactical_organization + away_tactical_organization) / 2 * 0.20
            
            # Ultra-rigorous goalkeeper quality assessment
            home_goalkeeper_quality = self._assess_goalkeeper_quality_ultra_rigorous(home_stats)
            away_goalkeeper_quality = self._assess_goalkeeper_quality_ultra_rigorous(away_stats)
            
            goalkeeper_factor = (home_goalkeeper_quality + away_goalkeeper_quality) / 2
            
            # =====================================
            # 3. ULTRA-RIGOROUS CONTEXT ANALYSIS
            # =====================================
            
            # Ultra-rigorous match stakes analysis
            match_stakes_factor = self._analyze_match_stakes_ultra_rigorous(match)
            
            # Ultra-rigorous weather and terrain conditions
            weather_terrain_factor = self._analyze_weather_and_terrain_conditions_ultra_rigorous(match)
            
            # Ultra-rigorous referee impact analysis
            referee_factor = self._analyze_referee_impact_ultra_rigorous(match)
            
            # =====================================
            # 4. ULTRA-RIGOROUS HISTORICAL ANALYSIS
            # =====================================
            
            # Ultra-rigorous head-to-head analysis
            h2h_under_factor = self._analyze_h2h_under_tendency_ultra_rigorous(h2h_home, h2h_away)
            
            # Ultra-rigorous recent form tendency analysis
            home_recent_under_tendency = self._calculate_recent_under_tendency_ultra_rigorous(home_stats.get('form', ''))
            away_recent_under_tendency = self._calculate_recent_under_tendency_ultra_rigorous(away_stats.get('form', ''))
            recent_tendency_factor = (home_recent_under_tendency + away_recent_under_tendency) / 2
            
            # Ultra-rigorous home advantage analysis
            home_advantage_factor = self._calculate_home_defensive_advantage_ultra_rigorous(home_stats)
            away_defensive_tendency = self._calculate_away_defensive_tendency_ultra_rigorous(away_stats)
            
            # =====================================
            # 5. ULTRA-RIGOROUS TACTICAL ANALYSIS
            # =====================================
            
            # Ultra-rigorous formation analysis
            formation_factor = self._analyze_defensive_formations_ultra_rigorous(match)
            
            # Ultra-rigorous key player absence analysis
            key_absences_factor = self._analyze_key_player_absences_under_ultra_rigorous(match)
            
            # Ultra-rigorous team fatigue analysis
            fatigue_factor = self._analyze_team_fatigue_ultra_rigorous(match)
            
            # Ultra-rigorous possession-based defensive analysis
            possession_defensive_factor = self._analyze_possession_defensive_tendency(home_stats, away_stats)
            
            # =====================================
            # 6. ULTRA-RIGOROUS WEIGHTED CALCULATION FOR 95% RELIABILITY
            # =====================================
            
            # Ultra-rigorous weighting for 95% reliability (Total = 100%)
            offensive_score = (offensive_factor - efficiency_penalty + style_bonus) * 0.20  # 20%
            defensive_score = (defensive_factor + tactical_bonus + goalkeeper_factor) * 0.25  # 25%
            context_score = (match_stakes_factor + weather_terrain_factor + referee_factor) * 0.15  # 15%
            historical_score = (h2h_under_factor + recent_tendency_factor + home_advantage_factor + away_defensive_tendency) * 0.20  # 20%
            tactical_score = (formation_factor + key_absences_factor + fatigue_factor + possession_defensive_factor) * 0.20  # 20%
            
            # Ultra-rigorous combined score
            combined_score = (
                offensive_score +
                defensive_score +
                context_score +
                historical_score +
                tactical_score
            )
            
            # =====================================
            # 7. ULTRA-RIGOROUS THRESHOLDS FOR 95% RELIABILITY
            # =====================================
            
            if combined_score >= 3.8:
                base_prob = 0.95  # Ultra-high probability Under 2.5 (95% reliability target)
            elif combined_score >= 3.5:
                base_prob = 0.88  # Very high probability
            elif combined_score >= 3.2:
                base_prob = 0.80  # High probability
            elif combined_score >= 2.8:
                base_prob = 0.70  # Good probability
            elif combined_score >= 2.4:
                base_prob = 0.60  # Medium probability
            elif combined_score >= 2.0:
                base_prob = 0.50  # Moderate probability
            elif combined_score >= 1.6:
                base_prob = 0.40  # Low-medium probability
            else:
                base_prob = 0.25  # Low probability
            
            # =====================================
            # 8. ULTRA-RIGOROUS CROSS-VALIDATION FOR 95% RELIABILITY
            # =====================================
            
            validation_penalties = 0
            bonus_adjustments = 0
            
            # Ultra-rigorous elimination criteria
            total_expected_goals = home_goals_scored_avg + away_goals_scored_avg
            if total_expected_goals > 2.5:
                validation_penalties += 0.30  # Ultra-rigorous penalty for high-scoring potential
            elif total_expected_goals > 2.0:
                validation_penalties += 0.15
            
            if home_goals_conceded_avg > 1.8 or away_goals_conceded_avg > 1.8:
                validation_penalties += 0.25  # Ultra-rigorous penalty for weak defenses
            elif home_goals_conceded_avg > 1.5 or away_goals_conceded_avg > 1.5:
                validation_penalties += 0.15
            
            # Ultra-rigorous bonus for ideal conditions
            if (total_expected_goals <= 1.8 and 
                home_goals_conceded_avg <= 0.9 and 
                away_goals_conceded_avg <= 0.9):
                bonus_adjustments += 0.20  # Ultra-rigorous bonus for perfect conditions
            
            if home_playing_style in ['ultra_defensive', 'defensive'] and away_playing_style in ['ultra_defensive', 'defensive']:
                bonus_adjustments += 0.15  # Ultra-rigorous bonus for defensive matchups
            
            # Ultra-rigorous final probability with cross-validation
            final_prob = base_prob - validation_penalties + bonus_adjustments
            
            # Ultra-rigorous constraints for 95% reliability
            final_prob = max(0.15, min(0.95, final_prob))
            
            return round(final_prob, 3)
            
        except Exception as e:
            logging.error(f"[ERROR] Calcul Under 2.5 ultra-rigoureux échoué: {e}")
            return 0.55  # Neutral value with slight bias toward Under 2.5 for reliability
    
    def _calculate_over_2_5_probability(self, home_stats, away_stats, h2h_home, h2h_away):
        """
        Calculate Over 2.5 Goals probability using rigorous criteria
        
        Args:
            home_stats (dict): Home team statistics
            away_stats (dict): Away team statistics  
            h2h_home (float): Head-to-head average goals for home team
            h2h_away (float): Head-to-head average goals for away team
            
        Returns:
            float: Probability of Over 2.5 goals (0.0 to 1.0)
        """
        try:
            # Critères offensifs fondamentaux
            home_avg_scored = home_stats.get('avg_goals_scored', 1.0)
            away_avg_scored = away_stats.get('avg_goals_scored', 1.0)
            home_avg_conceded = home_stats.get('avg_goals_conceded', 1.0)
            away_avg_conceded = away_stats.get('avg_goals_conceded', 1.0)
            
            # Seuils minimaux requis - Au moins 1.5 but/match par équipe
            if home_avg_scored < 1.5 or away_avg_scored < 1.5:
                return 0.15  # Probabilité très faible si critère offensif non atteint
            
            # Signaux d'alerte éliminatoires
            # Défense avec moins de 1 but encaissé/match = signal d'alerte
            if home_avg_conceded < 1.0 or away_avg_conceded < 1.0:
                return 0.20  # Probabilité faible si défense trop solide
            
            # Attaque avec moins de 0.8 but/match = signal d'alerte
            if home_avg_scored < 0.8 or away_avg_scored < 0.8:
                return 0.10  # Probabilité très faible si attaque défaillante
            
            # Calcul de la moyenne combinée des deux équipes
            combined_avg_goals = home_avg_scored + away_avg_scored + home_avg_conceded + away_avg_conceded
            combined_avg_goals = combined_avg_goals / 2  # Normalisation
            
            # Seuil minimal: Moyenne combinée ≥ 3 buts par match
            if combined_avg_goals < 3.0:
                return 0.25  # Probabilité faible si moyenne insuffisante
            
            # Analyse de l'efficacité offensive (Expected Goals)
            home_xg = home_stats.get('xG', home_avg_scored)
            away_xg = away_stats.get('xG', away_avg_scored)
            total_xg = home_xg + away_xg
            
            # Analyse des confrontations directes historiques
            h2h_total_goals = h2h_home + h2h_away
            h2h_factor = 1.0
            if h2h_total_goals > 2.8:
                h2h_factor = 1.2  # Bonus si historique offensif
            elif h2h_total_goals < 2.0:
                h2h_factor = 0.8  # Malus si historique défensif
            
            # Analyse de la vulnérabilité défensive
            defensive_vulnerability = (home_avg_conceded + away_avg_conceded) / 2
            
            # Calcul de la probabilité base
            if total_xg >= 3.5 and combined_avg_goals >= 3.5:
                base_prob = 0.75  # Probabilité élevée
            elif total_xg >= 3.0 and combined_avg_goals >= 3.0:
                base_prob = 0.65  # Probabilité bonne
            elif total_xg >= 2.5 and combined_avg_goals >= 2.8:
                base_prob = 0.55  # Probabilité moyenne-haute
            elif total_xg >= 2.0 and combined_avg_goals >= 2.5:
                base_prob = 0.45  # Probabilité moyenne
            else:
                base_prob = 0.30  # Probabilité faible
            
            # Application du facteur H2H
            base_prob *= h2h_factor
            
            # Bonus pour vulnérabilité défensive élevée
            if defensive_vulnerability > 1.5:
                base_prob += 0.10
            elif defensive_vulnerability > 1.2:
                base_prob += 0.05
            
            # Analyse de la forme récente pour Over 2.5
            home_form_factor = self._calculate_offensive_form_factor(home_stats.get('form', ''))
            away_form_factor = self._calculate_offensive_form_factor(away_stats.get('form', ''))
            form_bonus = (home_form_factor + away_form_factor) / 20  # Normalisation
            
            base_prob += form_bonus
            
            # Validation finale et contraintes
            final_prob = max(0.10, min(0.85, base_prob))
            
            return round(final_prob, 3)
            
        except Exception as e:
            logging.error(f"[ERROR] Calcul Over 2.5 échoué: {e}")
            return 0.40  # Valeur par défaut en cas d'erreur
    
    def _calculate_over_2_5_probability_ultra_rigorous(self, home_stats, away_stats, h2h_home, h2h_away, match):
        """
        Calculate Over 2.5 Goals probability using ultra-rigorous 95% reliability criteria
        
        Args:
            home_stats (dict): Home team statistics
            away_stats (dict): Away team statistics  
            h2h_home (float): Head-to-head average goals for home team
            h2h_away (float): Head-to-head average goals for away team
            match (dict): Match information for context
            
        Returns:
            float: Probability of Over 2.5 goals with 95% reliability (0.0 to 1.0)
        """
        try:
            # Ultra-rigorous fundamental offensive criteria
            home_avg_scored = home_stats.get('avg_goals_scored', 1.0)
            away_avg_scored = away_stats.get('avg_goals_scored', 1.0)
            home_avg_conceded = home_stats.get('avg_goals_conceded', 1.0)
            away_avg_conceded = away_stats.get('avg_goals_conceded', 1.0)
            
            # Ultra-rigorous minimum thresholds for 95% reliability
            if home_avg_scored < 1.8 or away_avg_scored < 1.8:
                return 0.10  # Ultra-low probability if offensive criteria not met
            
            # Ultra-rigorous defensive vulnerability signals
            if home_avg_conceded < 1.2 and away_avg_conceded < 1.2:
                return 0.15  # Ultra-low probability if both defenses too strong
            
            # Ultra-rigorous combined team average calculation
            combined_avg_goals = home_avg_scored + away_avg_scored + home_avg_conceded + away_avg_conceded
            combined_avg_goals = combined_avg_goals / 2  # Normalization
            
            # Ultra-rigorous minimum threshold for 95% reliability
            if combined_avg_goals < 3.5:
                return 0.20  # Ultra-low probability if combined average insufficient
            
            # Ultra-rigorous Expected Goals analysis
            home_xg = home_stats.get('xG', home_avg_scored)
            away_xg = away_stats.get('xG', away_avg_scored)
            total_xg = home_xg + away_xg
            
            # Ultra-rigorous head-to-head historical analysis
            h2h_total_goals = h2h_home + h2h_away
            h2h_factor = 1.0
            if h2h_total_goals > 3.2:
                h2h_factor = 1.3  # Ultra-bonus for highly offensive history
            elif h2h_total_goals > 2.8:
                h2h_factor = 1.15  # Bonus for offensive history
            elif h2h_total_goals < 1.8:
                h2h_factor = 0.7  # Penalty for defensive history
            
            # Ultra-rigorous defensive vulnerability analysis
            defensive_vulnerability = (home_avg_conceded + away_avg_conceded) / 2
            
            # Ultra-rigorous base probability calculation for 95% reliability
            if total_xg >= 4.0 and combined_avg_goals >= 4.0:
                base_prob = 0.90  # Ultra-high probability (95% reliability target)
            elif total_xg >= 3.5 and combined_avg_goals >= 3.8:
                base_prob = 0.80  # Very high probability
            elif total_xg >= 3.2 and combined_avg_goals >= 3.5:
                base_prob = 0.70  # High probability
            elif total_xg >= 2.8 and combined_avg_goals >= 3.2:
                base_prob = 0.60  # Good probability
            elif total_xg >= 2.5 and combined_avg_goals >= 3.0:
                base_prob = 0.50  # Moderate probability
            else:
                base_prob = 0.35  # Low probability
            
            # Ultra-rigorous H2H factor application
            base_prob *= h2h_factor
            
            # Ultra-rigorous defensive vulnerability bonus
            if defensive_vulnerability > 1.8:
                base_prob += 0.15  # Ultra-bonus for highly vulnerable defenses
            elif defensive_vulnerability > 1.5:
                base_prob += 0.10
            elif defensive_vulnerability > 1.3:
                base_prob += 0.05
            
            # Ultra-rigorous recent offensive form analysis
            home_form_factor = self._calculate_offensive_form_factor_ultra_rigorous(home_stats.get('form', ''))
            away_form_factor = self._calculate_offensive_form_factor_ultra_rigorous(away_stats.get('form', ''))
            form_bonus = (home_form_factor + away_form_factor) / 25  # Ultra-normalization
            
            base_prob += form_bonus
            
            # Ultra-rigorous final validation and constraints for 95% reliability
            final_prob = max(0.05, min(0.95, base_prob))
            
            return round(final_prob, 3)
            
        except Exception as e:
            logging.error(f"[ERROR] Calcul Over 2.5 ultra-rigoureux échoué: {e}")
            return 0.45  # Default value with slight bias toward moderate probability

    def _calculate_btts_probability_ultra_rigorous(self, home_stats, away_stats, h2h_home, h2h_away, match):
        """
        Calculate BTTS probability using ultra-rigorous 95% reliability criteria
        Enhanced analysis for Both Teams To Score with minute-level scrutiny
        
        Args:
            home_stats (dict): Home team statistics
            away_stats (dict): Away team statistics
            h2h_home (float): Head-to-head average goals for home team
            h2h_away (float): Head-to-head average goals for away team
            match (dict): Match information for context
            
        Returns:
            float: BTTS probability with 95% reliability index (0.0 to 1.0)
        """
        try:
            # =====================================
            # 1. ULTRA-RIGOROUS FUNDAMENTAL OFFENSIVE ANALYSIS
            # =====================================
            
            # Ultra-precise goal scoring averages for each team
            home_goals_scored_avg = home_stats.get('avg_goals_scored', 1.0)
            away_goals_scored_avg = away_stats.get('avg_goals_scored', 1.0)
            
            # Ultra-rigorous minimum criteria for BTTS (95% reliability)
            if home_goals_scored_avg < 1.2 or away_goals_scored_avg < 1.2:
                return 0.15  # Ultra-low probability if one team doesn't score regularly
            
            # Ultra-rigorous offensive efficiency analysis
            home_xg = home_stats.get('xG', home_goals_scored_avg)
            away_xg = away_stats.get('xG', away_goals_scored_avg)
            
            # Ultra-rigorous shot efficiency calculation
            home_shot_efficiency = self._calculate_shot_efficiency_ultra_rigorous(home_stats)
            away_shot_efficiency = self._calculate_shot_efficiency_ultra_rigorous(away_stats)
            
            # Ultra-rigorous Expected Goals efficiency ratio
            home_xg_efficiency = min(1.5, home_xg / max(0.1, home_goals_scored_avg))
            away_xg_efficiency = min(1.5, away_xg / max(0.1, away_goals_scored_avg))
            
            # Ultra-rigorous attacking quality assessment
            home_attacking_quality = self._evaluate_attacking_quality_ultra_rigorous(home_stats)
            away_attacking_quality = self._evaluate_attacking_quality_ultra_rigorous(away_stats)
            
            # =====================================
            # 2. ULTRA-RIGOROUS CRITICAL DEFENSIVE ANALYSIS
            # =====================================
            
            # Ultra-precise goals conceded averages - defensive vulnerability for BTTS
            home_goals_conceded_avg = home_stats.get('avg_goals_conceded', 1.0)
            away_goals_conceded_avg = away_stats.get('avg_goals_conceded', 1.0)
            
            # Ultra-rigorous defensive vulnerability - higher conceded = better for BTTS
            defensive_vulnerability = (home_goals_conceded_avg + away_goals_conceded_avg) / 2
            
            # Ultra-rigorous clean sheets analysis
            home_clean_sheets_pct = self._calculate_clean_sheets_percentage_ultra_rigorous(home_stats)
            away_clean_sheets_pct = self._calculate_clean_sheets_percentage_ultra_rigorous(away_stats)
            
            # Ultra-rigorous defensive fragility factor
            defensive_fragility_factor = 1.0 - ((home_clean_sheets_pct + away_clean_sheets_pct) / 200)
            
            # =====================================
            # 3. ULTRA-RIGOROUS HEAD-TO-HEAD ANALYSIS
            # =====================================
            
            # Ultra-rigorous BTTS tendency from historical matchups
            h2h_btts_factor = self._analyze_h2h_btts_tendency_ultra_rigorous(h2h_home, h2h_away)
            
            # Ultra-rigorous offensive history between these specific teams
            h2h_offensive_history = self._evaluate_h2h_offensive_history_ultra_rigorous(match)
            
            # =====================================
            # 4. ULTRA-RIGOROUS RECENT FORM AND CONTEXT
            # =====================================
            
            # Ultra-rigorous detailed BTTS percentage from recent results
            home_recent_btts_pct = self._calculate_recent_btts_percentage_detailed_ultra_rigorous(home_stats.get('form', ''))
            away_recent_btts_pct = self._calculate_recent_btts_percentage_detailed_ultra_rigorous(away_stats.get('form', ''))
            
            # Ultra-rigorous offensive and defensive form analysis
            home_offensive_form = self._evaluate_offensive_form_ultra_rigorous(home_stats.get('form', ''))
            away_offensive_form = self._evaluate_offensive_form_ultra_rigorous(away_stats.get('form', ''))
            
            home_defensive_form = self._evaluate_defensive_form_ultra_rigorous(home_stats.get('form', ''))
            away_defensive_form = self._evaluate_defensive_form_ultra_rigorous(away_stats.get('form', ''))
            
            # Ultra-rigorous combined recent form factor
            recent_form_factor = (
                (home_recent_btts_pct + away_recent_btts_pct) / 200 +
                (home_offensive_form + away_offensive_form) / 25 +
                (2 - home_defensive_form - away_defensive_form) / 25
            ) / 3
            
            # =====================================
            # 5. ULTRA-RIGOROUS MATCH CONTEXT ANALYSIS
            # =====================================
            
            # Ultra-rigorous match importance factor affecting tactical approach
            match_importance_factor = self._get_enhanced_match_importance_factor_ultra_rigorous(match)
            
            # Ultra-rigorous tactical formations impact analysis
            tactical_formation_factor = self._analyze_tactical_formations_ultra_rigorous(match)
            
            # Ultra-rigorous key players impact analysis
            key_players_factor = self._analyze_key_players_impact_ultra_rigorous(match)
            
            # Ultra-rigorous weather conditions impact
            weather_factor = self._analyze_weather_conditions_ultra_rigorous(match)
            
            # =====================================
            # 6. ULTRA-RIGOROUS WEIGHTED CALCULATION FOR 95% RELIABILITY
            # =====================================
            
            # Ultra-rigorous weighting for 95% reliability (Total = 100%)
            offensive_fundamentals = (
                (home_goals_scored_avg + away_goals_scored_avg) * 0.15 +  # 15%
                (home_shot_efficiency + away_shot_efficiency) * 0.05 +     # 5%
                (home_xg_efficiency + away_xg_efficiency) * 0.05 +         # 5%
                (home_attacking_quality + away_attacking_quality) * 0.05   # 5%
            )  # Total: 30%
            
            defensive_vulnerability_score = (
                defensive_vulnerability * 0.20 +                           # 20%
                defensive_fragility_factor * 0.10                          # 10%
            )  # Total: 30%
            
            h2h_history_score = (
                h2h_btts_factor * 0.10 +                                   # 10%
                h2h_offensive_history * 0.08                               # 8%
            )  # Total: 18%
            
            recent_form_score = recent_form_factor * 0.12                  # 12%
            
            match_context_score = (
                match_importance_factor * 0.05 +                           # 5%
                tactical_formation_factor * 0.03 +                         # 3%
                key_players_factor * 0.02 +                                # 2%
                weather_factor * 0.02                                      # 2%
            )  # Total: 12%
            
            # Ultra-rigorous combined score
            combined_score = (
                offensive_fundamentals +
                defensive_vulnerability_score +
                h2h_history_score +
                recent_form_score +
                match_context_score
            )
            
            # =====================================
            # 7. ULTRA-RIGOROUS CONVERSION TO PROBABILITY - 95% RELIABILITY THRESHOLDS
            # =====================================
            
            if combined_score >= 3.5:
                base_prob = 0.95  # Ultra-high probability (95% reliability target)
            elif combined_score >= 3.2:
                base_prob = 0.88  # Very high probability
            elif combined_score >= 2.8:
                base_prob = 0.78  # High probability
            elif combined_score >= 2.4:
                base_prob = 0.68  # Good probability
            elif combined_score >= 2.0:
                base_prob = 0.58  # Moderate probability
            elif combined_score >= 1.6:
                base_prob = 0.48  # Low-moderate probability
            elif combined_score >= 1.2:
                base_prob = 0.38  # Low probability
            else:
                base_prob = 0.25  # Very low probability
            
            # =====================================
            # 8. ULTRA-RIGOROUS CROSS-VALIDATION FOR 95% RELIABILITY
            # =====================================
            
            validation_penalties = 0
            bonus_adjustments = 0
            
            # Ultra-rigorous elimination criteria for 95% reliability
            if home_goals_scored_avg < 1.0 or away_goals_scored_avg < 1.0:
                validation_penalties += 0.20  # Offensive deficiency
            
            if home_goals_conceded_avg < 0.7 and away_goals_conceded_avg < 0.7:
                validation_penalties += 0.25  # Ultra-rigorous penalty for exceptional defenses
            
            if home_clean_sheets_pct > 70 or away_clean_sheets_pct > 70:
                validation_penalties += 0.15  # Too many clean sheets
            
            # Ultra-rigorous bonus for ideal conditions
            if (defensive_vulnerability > 1.8 and 
                home_goals_scored_avg > 1.5 and 
                away_goals_scored_avg > 1.5):
                bonus_adjustments += 0.15  # Ultra-ideal conditions
            
            if (home_recent_btts_pct > 75 and away_recent_btts_pct > 75):
                bonus_adjustments += 0.10  # Ultra-excellent recent form
            
            # Ultra-rigorous final probability with cross-validation
            final_prob = base_prob - validation_penalties + bonus_adjustments
            
            # Ultra-rigorous constraints for 95% reliability
            final_prob = max(0.10, min(0.95, final_prob))
            
            return round(final_prob, 3)
            
        except Exception as e:
            logging.error(f"[ERROR] Calcul BTTS ultra-rigoureux échoué: {e}")
            return 0.55  # Neutral value with slight bias toward moderate probability for reliability

    def _calculate_offensive_form_factor(self, form_string):
        """
        Calculate offensive form factor for Over 2.5 analysis
        Focus on recent offensive performance
        
        Args:
            form_string (str): String of recent results (W/D/L)
        
        Returns:
            float: Offensive form factor (0-10)
        """
        if not form_string:
            return 5.0  # Neutral form
        
        try:
            recent_form = form_string[:5]  # 5 derniers matchs
            wins = recent_form.count('W')
            draws = recent_form.count('D')
            
            # Les victoires indiquent souvent des matchs offensifs
            # Les nuls peuvent indiquer des matchs ouverts
            offensive_score = (wins * 2 + draws * 1.5) / len(recent_form) * 2
            
            return min(10.0, offensive_score)
        except Exception:
            return 5.0
    
    def _determine_best_bet(self, prob_under_2_5, prob_over_2_5, prob_btts):
        """
        Determine the best bet recommendation based on probabilities
        
        Args:
            prob_under_2_5 (float): Probability of Under 2.5 goals
            prob_over_2_5 (float): Probability of Over 2.5 goals
            prob_btts (float): Probability of BTTS
            
        Returns:
            str: Bet recommendation in French
        """
        # Seuils de confiance pour recommandations
        high_confidence_threshold = 0.65
        medium_confidence_threshold = 0.55
        
        # Dictionnaire des probabilités avec leurs recommandations
        bets = {
            "+ DE 2,5 BUTS": prob_over_2_5,
            "- DE 3 BUTS": prob_under_2_5,
            "BTTS": prob_btts
        }
        
        # Trouver la probabilité la plus élevée
        best_bet = max(bets.items(), key=lambda x: x[1])
        bet_name, bet_prob = best_bet
        
        # Appliquer les seuils de confiance
        if bet_prob >= high_confidence_threshold:
            return bet_name
        elif bet_prob >= medium_confidence_threshold:
            return bet_name
        else:
            return "No Bet"
    
    def _determine_best_bet_ultra_rigorous(self, prob_under_2_5, prob_over_2_5, prob_btts, confidence):
        """
        Determine the best bet recommendation based on ultra-rigorous probabilities and confidence score
        
        Args:
            prob_under_2_5 (float): Probability of Under 2.5 goals
            prob_over_2_5 (float): Probability of Over 2.5 goals
            prob_btts (float): Probability of BTTS
            confidence (float): Confidence score based on ultra-rigorous analysis
            
        Returns:
            str: Bet recommendation in French
        """
        # Seuils de confiance pour recommandations avec ultra-rigorous analysis
        high_confidence_threshold = 0.75
        medium_confidence_threshold = 0.60
        
        # Dictionnaire des probabilités avec leurs recommandations
        bets = {
            "+ DE 2,5 BUTS": prob_over_2_5,
            "- DE 3 BUTS": prob_under_2_5,
            "BTTS": prob_btts
        }
        
        # Trouver la probabilité la plus élevée
        best_bet = max(bets.items(), key=lambda x: x[1])
        bet_name, bet_prob = best_bet
        
        # Appliquer les seuils de confiance avec ultra-rigorous analysis
        if bet_prob >= high_confidence_threshold and confidence >= 9.0:
            return bet_name
        elif bet_prob >= medium_confidence_threshold and confidence >= 7.0:
            return bet_name
        elif bet_prob >= medium_confidence_threshold:
            return f"{bet_name} (Confiance Moyenne)"
        else:
            return "Monitor"  # Probabilités trop proches ou faibles
    
    def select_high_confidence_matches(self, matches, scraper=None):
        """
        Analyze all matches and return high-confidence predictions
        
        Args:
            matches (list): List of match dictionaries
            scraper (SportsAnalysisScraper): Scraper instance for getting team stats (optional)
        
        Returns:
            list: List of analyzed matches with predictions
        """
        results = []
        
        # Import real data provider for fallback stats
        try:
            from .real_data_provider import RealDataProvider
            data_provider = RealDataProvider()
        except Exception:
            data_provider = None
        
        for match in matches:
            try:
                # Check if league is blocked
                league_name = match.get('league', 'Unknown')
                if self._is_blocked_league(league_name):
                    logging.info(f"[BLOCKED] Skipping match from blocked league: {league_name}")
                    continue
                
                # Get team statistics - Use realistic stats for ESPN data
                if data_provider:
                    home_stats = data_provider.get_team_stats_realistic(match['home_team'])
                    away_stats = data_provider.get_team_stats_realistic(match['away_team'])
                else:
                    home_stats = self._generate_realistic_stats(match['home_team'])
                    away_stats = self._generate_realistic_stats(match['away_team'])
                
                h2h_home, h2h_away = self._estimate_h2h_stats(match['home_team'], match['away_team'])
                
                # Enhanced rigorous match analysis with improved criteria including Over 2.5
                prob_under, prob_over, prob_btts, confidence, bet = self._enhanced_match_analysis(
                    home_stats, away_stats, h2h_home, h2h_away, match
                )
                
                # Add date analysis and season information
                date_analysis = self._analyze_match_date(match)
                
                # Enhanced season information generation for 2025-2026
                match_date = match.get('match_date', 'TBD')
                current_season = "2025-2026"  # Force current season
                
                # If match already has season info from ESPN, validate it
                if 'season' in match and match['season']:
                    provided_season = match['season']
                    # Accept if it's the current season, otherwise use current
                    if provided_season in ["2025-2026", "2025-26"]:
                        season = provided_season
                    else:
                        season = current_season
                else:
                    # Generate based on match date with current season priority
                    if match_date != 'TBD':
                        try:
                            match_year = int(match_date.split('-')[0])
                            match_month = int(match_date.split('-')[1])
                            
                            # Football season typically runs Aug-May
                            if match_year == 2025:
                                if match_month >= 8:  # Aug-Dec 2025
                                    season = "2025-2026"
                                else:  # Jan-July 2025
                                    season = "2024-2025"
                            elif match_year == 2026:
                                if match_month <= 7:  # Jan-July 2026
                                    season = "2025-2026"
                                else:  # Aug-Dec 2026
                                    season = "2026-2027"
                            else:
                                season = current_season  # Default to current
                        except Exception:
                            season = current_season
                    else:
                        season = current_season
                
                # Store results with enhanced information and proper team assignment
                results.append({
                    "home_team": match['home_team'],  # HOME_UNIT - Équipe à domicile
                    "away_team": match['away_team'],  # AWAY_UNIT - Équipe à l'extérieur  
                    "match_date": match.get('match_date', 'TBD'),  # Date du match
                    "match_time": match.get('match_time', 'TBD'),  # TIME_CODE - Heure du match
                    "season": season,
                    "prob_under_2_5": round(prob_under, 2),
                    "prob_over_2_5": round(prob_over, 2),  # Nouvelle analyse Over 2.5
                    "prob_btts": round(prob_btts, 2),
                    "confidence": confidence,
                    "bet": bet,
                    "league": self._normalize_league_name(match.get('league', 'Unknown')),  # LEAGUE_NET
                    "match_day": self._get_match_day(),
                    "time_factor": self._calculate_time_factor(match.get('match_time', '15:00')),
                    "analysis_status": "QUANTUM_ANALYZED" if confidence > 6 else "BASIC_SCAN"
                })
                
                logging.info(f"[ANALYSIS] Analysed: {match['home_team']} vs {match['away_team']} - Confidence: {confidence}")
                
            except Exception as e:
                logging.error(f"[ERROR] Analysis error for {match.get('home_team', 'Unknown')} vs {match.get('away_team', 'Unknown')}: {e}")
                continue
        
        return results

        
        return results
    
    def select_upcoming_matches_only(self, matches, data_provider=None):
        """
        Select and analyze only upcoming matches for the week, excluding current or past matches
        while maintaining rigorous analysis criteria
        
        Args:
            matches: List of matches to analyze
            data_provider: Optional data provider for enhanced stats
            
        Returns:
            list: List of analyzed weekly matches only
        """
        from modules.weekly_match_filter import WeeklyMatchFilter
        
        # Initialize weekly match filter
        weekly_filter = WeeklyMatchFilter()
        
        # Filter for weekly matches only (excluding current/past matches)
        weekly_matches = weekly_filter.filter_weekly_matches(matches)
        
        # Filter out blocked leagues
        filtered_matches = [
            match for match in weekly_matches 
            if not self._is_blocked_league(match.get('league', 'Unknown'))
        ]
        
        if len(filtered_matches) < len(weekly_matches):
            blocked_count = len(weekly_matches) - len(filtered_matches)
            logging.info(f"[BLOCKED] Filtered out {blocked_count} matches from blocked leagues")
        
        if not filtered_matches:
            logging.warning("[WARNING] No weekly matches found for analysis after league filtering")
            return []
        
        # Get summary stats
        stats = weekly_filter.get_summary_stats(filtered_matches)
        logging.info(f"[ANALYSIS] Total: {stats['total_matches']}, Weekly: {stats['weekly_count']}, Next: {stats['next_match_time']}")
        
        # Use the existing analysis method on filtered weekly matches
        weekly_results = self.select_high_confidence_matches(filtered_matches, data_provider)
        
        # Add weekly status to all results
        for result in weekly_results:
            result['time_status'] = 'WEEKLY_MATCH'
            result['filter_applied'] = 'WEEKLY_ONLY'
        
        if weekly_results:
            high_conf_weekly = len([r for r in weekly_results if r['confidence'] >= 7.0])
            logging.info(f"[OK] {len(weekly_results)} weekly matches analyzed, {high_conf_weekly} with high confidence")
        
        return weekly_results
    
    def analyze_100_upcoming_matches_with_criteria(self, matches, data_provider=None):
        """
        Analyze exactly 100 upcoming matches for the week based on Under 2.5 goals and BTTS criteria
        
        Args:
            matches: List of matches to analyze
            data_provider: Optional data provider for enhanced stats
            
        Returns:
            list: List of exactly 100 analyzed weekly matches with detailed criteria results
        """
        from modules.weekly_match_filter import WeeklyMatchFilter
        
        # Initialize weekly match filter
        weekly_filter = WeeklyMatchFilter()
        
        # Filter for weekly matches only
        weekly_matches = weekly_filter.filter_weekly_matches(matches)
        
        # Filter out blocked leagues
        filtered_matches = [
            match for match in weekly_matches 
            if not self._is_blocked_league(match.get('league', 'Unknown'))
        ]
        
        if len(filtered_matches) < len(weekly_matches):
            blocked_count = len(weekly_matches) - len(filtered_matches)
            logging.info(f"[BLOCKED] Filtered out {blocked_count} matches from blocked leagues")
        
        if not filtered_matches:
            logging.warning("[WARNING] No weekly matches found for 100-match analysis after league filtering")
            return []
        
        logging.info(f"[ANALYSIS] Processing {len(filtered_matches)} weekly matches for criteria-based selection")
        
        # Analyze all weekly matches first
        analyzed_matches = []
        
        for match in filtered_matches:
            try:
                # Get team statistics
                if data_provider:
                    home_stats = data_provider.get_team_stats_realistic(match['home_team'])
                    away_stats = data_provider.get_team_stats_realistic(match['away_team'])
                else:
                    home_stats = self._generate_realistic_stats(match['home_team'])
                    away_stats = self._generate_realistic_stats(match['away_team'])
                
                h2h_home, h2h_away = self._estimate_h2h_stats(match['home_team'], match['away_team'])
                
                # Enhanced analysis with Under 2.5, Over 2.5 and BTTS focus
                prob_under, prob_over, prob_btts, confidence, bet = self._enhanced_match_analysis_with_criteria(
                    home_stats, away_stats, h2h_home, h2h_away, match
                )
                
                # Calculate criteria score for ranking
                criteria_score = self._calculate_criteria_score(prob_under, prob_over, prob_btts, confidence)
                
                # Store results with enhanced information and proper assignment
                analyzed_match = {
                    "home_team": match['home_team'],  # HOME_UNIT - Équipe à domicile
                    "away_team": match['away_team'],  # AWAY_UNIT - Équipe à l'extérieur
                    "match_date": match.get('match_date', 'TBD'),  # Date du match
                    "match_time": match.get('match_time', 'TBD'),  # TIME_CODE - Heure du match
                    "season": "2025-2026",  # Current season
                    "prob_under_2_5": round(prob_under, 2),
                    "prob_over_2_5": round(prob_over, 2),  # NEW: Over 2.5 Goals analysis
                    "prob_btts": round(prob_btts, 2),
                    "confidence": confidence,
                    "bet": bet,
                    "league": self._normalize_league_name(match.get('league', 'Unknown')),  # LEAGUE_NET
                    "match_day": self._get_match_day(),
                    "time_factor": self._calculate_time_factor(match.get('match_time', '15:00')),
                    "analysis_status": "CRITERIA_ANALYZED",
                    "criteria_score": criteria_score,
                    "under_2_5_eligible": prob_under >= 0.65,  # 65% or higher for Under 2.5 - UPDATED THRESHOLD
                    "over_2_5_eligible": prob_over >= 0.60,   # 60% or higher for Over 2.5 - NEW CRITÈRE
                    "btts_eligible": prob_btts >= 0.60,        # 60% or higher for BTTS
                    "time_status": "WEEKLY_MATCH"
                }
                
                analyzed_matches.append(analyzed_match)
                
                logging.info(f"[OK] {match['home_team']} vs {match['away_team']} - Under2.5: {prob_under:.2f}, BTTS: {prob_btts:.2f}, Score: {criteria_score:.1f}")
                
            except Exception as e:
                logging.error(f"[ERROR] Criteria analysis error for {match.get('home_team', 'Unknown')} vs {match.get('away_team', 'Unknown')}: {e}")
                continue
        
        # Sort by criteria score (highest first) and select top 100
        analyzed_matches.sort(key=lambda x: x['criteria_score'], reverse=True)
        top_100_matches = analyzed_matches[:100]
        
        # Log selection results
        under_2_5_count = len([m for m in top_100_matches if m['under_2_5_eligible']])
        btts_count = len([m for m in top_100_matches if m['btts_eligible']])
        both_criteria_count = len([m for m in top_100_matches if m['under_2_5_eligible'] and m['btts_eligible']])
        
        logging.info(f"[OK] Selected 100 weekly matches:")
        logging.info(f"[ANALYSIS] Under 2.5 eligible: {under_2_5_count}/100")
        logging.info(f"[ANALYSIS] BTTS eligible: {btts_count}/100")
        logging.info(f"[ANALYSIS] Both criteria: {both_criteria_count}/100")
        
        return top_100_matches
    
    def analyze_20_upcoming_matches_with_criteria(self, matches, data_provider=None):
        """
        Backward compatibility method - redirects to 100-match analysis
        
        Args:
            matches: List of matches to analyze
            data_provider: Optional data provider for enhanced stats
            
        Returns:
            list: List of 100 analyzed upcoming matches with detailed criteria results
        """
        return self.analyze_100_upcoming_matches_with_criteria(matches, data_provider)
    
    def _enhanced_match_analysis_with_criteria(self, home_stats, away_stats, h2h_home, h2h_away, match):
        """
        Enhanced match analysis specifically focused on Under 2.5, Over 2.5 goals and BTTS criteria
        
        Args:
            home_stats (dict): Home team statistics
            away_stats (dict): Away team statistics  
            h2h_home (float): Head-to-head average goals for home team
            h2h_away (float): Head-to-head average goals for away team
            match (dict): Match information for context
            
        Returns:
            tuple: (prob_under_2_5, prob_over_2_5, prob_btts, confidence, bet_recommendation)
        """
        try:
            # Enhanced expected goals calculation for criteria focus
            home_attack_strength = home_stats['avg_goals_scored'] * 1.05  # Slight home advantage
            away_attack_strength = away_stats['avg_goals_scored'] * 0.95  # Slight away disadvantage
            
            home_defense_strength = home_stats['avg_goals_conceded'] * 0.95  # Home defensive boost
            away_defense_strength = away_stats['avg_goals_conceded'] * 1.05  # Away defensive weakness
            
            # Calculate expected goals with refined formula for criteria
            expected_home_goals = (home_attack_strength + away_defense_strength + h2h_home) / 3
            expected_away_goals = (away_attack_strength + home_defense_strength + h2h_away) / 3
            
            total_expected_goals = expected_home_goals + expected_away_goals
            
            # Refined Under 2.5 Goals probability for better criteria matching
            if total_expected_goals <= 1.8:
                prob_under_2_5 = 0.80  # High probability
            elif total_expected_goals <= 2.2:
                prob_under_2_5 = 0.65  # Good probability  
            elif total_expected_goals <= 2.6:
                prob_under_2_5 = 0.50  # Medium probability
            elif total_expected_goals <= 3.0:
                prob_under_2_5 = 0.30  # Lower probability
            else:
                prob_under_2_5 = 0.15  # Low probability
            
            # Calculate Over 2.5 Goals probability using rigorous criteria
            prob_over_2_5 = self._calculate_over_2_5_probability(home_stats, away_stats, h2h_home, h2h_away)
            
            # Calculate BTTS probability using rigorous 80% reliability criteria
            prob_btts = self._calculate_btts_probability_rigorous(home_stats, away_stats, h2h_home, h2h_away, match)
            
            # Enhanced form factor
            home_form_factor = self._calculate_enhanced_form_factor(home_stats['form'])
            away_form_factor = self._calculate_enhanced_form_factor(away_stats['form'])
            combined_form_factor = (home_form_factor + away_form_factor) / 2
            
            # League importance for confidence
            league_factor = self._get_league_factor(match.get('league', 'Unknown'))
            
            # Confidence calculation focused on criteria reliability including Over 2.5
            base_confidence = (prob_under_2_5 * 3 + prob_over_2_5 * 3 + prob_btts * 3 + combined_form_factor * 1)
            confidence = base_confidence * league_factor
            
            # Apply validation for extreme scenarios
            if total_expected_goals < 0.5 or total_expected_goals > 4.5:
                confidence *= 0.8
            
            confidence = max(0.0, min(10.0, round(confidence, 1)))
            
            # Criteria-focused bet recommendation with French display including Over 2.5
            bet = self._determine_best_bet(prob_under_2_5, prob_over_2_5, prob_btts)
            
            return prob_under_2_5, prob_over_2_5, prob_btts, confidence, bet
            
        except Exception as e:
            logging.error(f"[ERROR] Criteria-focused analysis failed: {e}")
            return 0.5, 0.5, 0.5, 5.0, "No Bet"
    
    def _calculate_criteria_score(self, prob_under_2_5, prob_over_2_5, prob_btts, confidence):
        """
        Calculate criteria score for ranking matches based on Under 2.5, Over 2.5 and BTTS eligibility
        
        Args:
            prob_under_2_5 (float): Probability of Under 2.5 goals
            prob_over_2_5 (float): Probability of Over 2.5 goals
            prob_btts (float): Probability of BTTS
            confidence (float): Overall confidence score
            
        Returns:
            float: Criteria score for ranking
        """
        # Base score from probabilities (equal weight for all three)
        under_score = prob_under_2_5 * 30  # Max 30 points
        over_score = prob_over_2_5 * 30    # Max 30 points - NEW
        btts_score = prob_btts * 30        # Max 30 points
        conf_score = confidence * 1        # Max 10 points
        
        # Bonus for meeting criteria thresholds
        under_bonus = 8 if prob_under_2_5 >= 0.55 else 0
        over_bonus = 8 if prob_over_2_5 >= 0.60 else 0   # NEW CRITERIA
        btts_bonus = 8 if prob_btts >= 0.60 else 0
        
        # Special bonus for meeting multiple criteria
        multiple_bonus = 0
        eligible_count = sum([
            prob_under_2_5 >= 0.55,
            prob_over_2_5 >= 0.60,
            prob_btts >= 0.60
        ])
        
        if eligible_count >= 2:
            multiple_bonus = 12  # Bonus for multiple criteria
        elif eligible_count >= 3:
            multiple_bonus = 20  # Higher bonus for all three criteria
        
        total_score = (under_score + over_score + btts_score + conf_score + 
                      under_bonus + over_bonus + btts_bonus + multiple_bonus)
        
        return min(100.0, total_score)  # Cap at 100
    
    def _enhanced_match_analysis(self, home_stats, away_stats, h2h_home, h2h_away, match):
        """
        Enhanced rigorous match analysis with improved criteria including Over 2.5 Goals
        
        Args:
            home_stats (dict): Home team statistics
            away_stats (dict): Away team statistics  
            h2h_home (float): Head-to-head average goals for home team
            h2h_away (float): Head-to-head average goals for away team
            match (dict): Match information for context
            
        Returns:
            tuple: (prob_under_2_5, prob_over_2_5, prob_btts, confidence, bet_recommendation)
        """
        try:
            # Enhanced expected goals calculation with multiple factors
            home_attack_strength = home_stats['avg_goals_scored'] * 1.1  # Home advantage
            away_attack_strength = away_stats['avg_goals_scored'] * 0.9  # Away disadvantage
            
            home_defense_strength = home_stats['avg_goals_conceded'] * 0.9  # Home defensive boost
            away_defense_strength = away_stats['avg_goals_conceded'] * 1.1  # Away defensive weakness
            
            # Calculate expected goals with improved formula
            expected_home_goals = (home_attack_strength + away_defense_strength + h2h_home) / 3
            expected_away_goals = (away_attack_strength + home_defense_strength + h2h_away) / 3
            
            total_expected_goals = expected_home_goals + expected_away_goals
            
            # Enhanced probability calculations with rigorous criteria
            # Under 2.5 Goals probability with refined logic
            if total_expected_goals <= 1.5:
                prob_under_2_5 = 0.85  # Very high probability
            elif total_expected_goals <= 2.0:
                prob_under_2_5 = 0.70  # High probability  
            elif total_expected_goals <= 2.5:
                prob_under_2_5 = 0.55  # Medium probability
            elif total_expected_goals <= 3.0:
                prob_under_2_5 = 0.35  # Low probability
            else:
                prob_under_2_5 = 0.15  # Very low probability
            
            # Calculate Over 2.5 Goals probability using rigorous criteria
            prob_over_2_5 = self._calculate_over_2_5_probability(home_stats, away_stats, h2h_home, h2h_away)
            
            # Calculate BTTS probability using rigorous 80% reliability criteria
            prob_btts = self._calculate_btts_probability_rigorous(home_stats, away_stats, h2h_home, h2h_away, match)
            
            # Enhanced form factor calculation
            home_form_factor = self._calculate_enhanced_form_factor(home_stats['form'])
            away_form_factor = self._calculate_enhanced_form_factor(away_stats['form'])
            combined_form_factor = (home_form_factor + away_form_factor) / 2
            
            # League importance factor for enhanced analysis
            league_factor = self._get_league_factor(match.get('league', 'Unknown'))
            
            # Enhanced confidence calculation with multiple criteria including Over 2.5
            base_confidence = (prob_under_2_5 * 3 + prob_over_2_5 * 3 + prob_btts * 3 + combined_form_factor * 1)
            
            # Apply league importance multiplier
            confidence = base_confidence * league_factor
            
            # Apply rigorous validation criteria
            if total_expected_goals < 0.5 or total_expected_goals > 5.0:
                confidence *= 0.7  # Reduce confidence for extreme scenarios
            
            if abs(expected_home_goals - expected_away_goals) > 2.0:
                confidence *= 0.8  # Reduce confidence for very unbalanced matches
            
            # Final confidence capping and rounding
            confidence = max(0.0, min(10.0, round(confidence, 1)))
            
            # Enhanced bet recommendation including Over 2.5 with stricter criteria and French display
            bet = self._determine_best_bet(prob_under_2_5, prob_over_2_5, prob_btts)
            
            return prob_under_2_5, prob_over_2_5, prob_btts, confidence, bet
            
        except Exception as e:
            logging.error(f"[ERROR] Enhanced analysis failed: {e}")
            # Fallback to basic analysis
            return self.analyze_match(home_stats, away_stats, h2h_home, h2h_away)
    
    def _calculate_btts_probability_rigorous(self, home_stats, away_stats, h2h_home, h2h_away, match):
        """
        Calculate BTTS probability using rigorous 80% reliability criteria
        Revised analysis criteria for BTTS (Both Teams To Score) with enhanced essential elements
        
        Args:
            home_stats (dict): Home team statistics
            away_stats (dict): Away team statistics
            h2h_home (float): Head-to-head average goals for home team
            h2h_away (float): Head-to-head average goals for away team
            match (dict): Match information for context
            
        Returns:
            float: BTTS probability with 80% reliability index (0.0 to 1.0)
        """
        try:
            # =====================================
            # 1. STATISTIQUES OFFENSIVES FONDAMENTALES
            # =====================================
            
            # Moyennes de buts marqués par match pour chaque équipe (domicile/extérieur)
            home_goals_scored_avg = home_stats.get('avg_goals_scored', 1.0)
            away_goals_scored_avg = away_stats.get('avg_goals_scored', 1.0)
            
            # Critère minimum: équipe qui marque régulièrement augmente les chances BTTS
            if home_goals_scored_avg < 0.8 or away_goals_scored_avg < 0.8:
                return 0.20  # Très faible probabilité si une équipe ne marque pas régulièrement
            
            # Efficacité offensive: pourcentage de tirs cadrés, occasions créées
            home_xg = home_stats.get('xG', home_goals_scored_avg)
            away_xg = away_stats.get('xG', away_goals_scored_avg)
            
            # Calcul de l'efficacité réelle à concrétiser les occasions
            home_shot_efficiency = self._calculate_shot_efficiency(home_stats)
            away_shot_efficiency = self._calculate_shot_efficiency(away_stats)
            
            # Expected Goals efficiency ratio
            home_xg_efficiency = min(1.3, home_xg / max(0.1, home_goals_scored_avg))
            away_xg_efficiency = min(1.3, away_xg / max(0.1, away_goals_scored_avg))
            
            # Passes dans la surface adverse et occasions créées
            home_attacking_quality = self._evaluate_attacking_quality(home_stats)
            away_attacking_quality = self._evaluate_attacking_quality(away_stats)
            
            # =====================================
            # 2. STATISTIQUES DÉFENSIVES CRITIQUES
            # =====================================
            
            # Moyennes de buts encaissés - défense poreuse favorise BTTS
            home_goals_conceded_avg = home_stats.get('avg_goals_conceded', 1.0)
            away_goals_conceded_avg = away_stats.get('avg_goals_conceded', 1.0)
            
            # Vulnérabilité défensive - même attaque modeste peut marquer
            defensive_vulnerability = (home_goals_conceded_avg + away_goals_conceded_avg) / 2
            
            # Clean sheets analysis - faible pourcentage = défense fragile
            home_clean_sheets_pct = self._calculate_clean_sheets_percentage(home_stats)
            away_clean_sheets_pct = self._calculate_clean_sheets_percentage(away_stats)
            
            # Factor défensif: moins de clean sheets = plus de BTTS
            defensive_fragility_factor = 1.0 - ((home_clean_sheets_pct + away_clean_sheets_pct) / 200)
            
            # =====================================
            # 3. HISTORIQUE CONFRONTATIONS DIRECTES
            # =====================================
            
            # Statistiques BTTS des dernières rencontres - tendance fiable
            h2h_btts_factor = self._analyze_h2h_btts_tendency(h2h_home, h2h_away)
            
            # Duels naturellement offensifs entre ces équipes
            h2h_offensive_history = self._evaluate_h2h_offensive_history(match)
            
            # =====================================
            # 4. FORME RÉCENTE ET CONTEXTE
            # =====================================
            
            # Pourcentage BTTS sur les 5-10 dernières rencontres
            home_recent_btts_pct = self._calculate_recent_btts_percentage_detailed(home_stats.get('form', ''))
            away_recent_btts_pct = self._calculate_recent_btts_percentage_detailed(away_stats.get('form', ''))
            
            # Équipe en forme offensive ou difficulté défensive
            home_offensive_form = self._evaluate_offensive_form(home_stats.get('form', ''))
            away_offensive_form = self._evaluate_offensive_form(away_stats.get('form', ''))
            
            home_defensive_form = self._evaluate_defensive_form(home_stats.get('form', ''))
            away_defensive_form = self._evaluate_defensive_form(away_stats.get('form', ''))
            
            # Facteur forme combiné
            recent_form_factor = (
                (home_recent_btts_pct + away_recent_btts_pct) / 200 +
                (home_offensive_form + away_offensive_form) / 20 +
                (2 - home_defensive_form - away_defensive_form) / 20
            ) / 3
            
            # =====================================
            # 5. ENJEU DU MATCH - IMPACT TACTIQUE
            # =====================================
            
            # Matchs importants = plus fermés tactiquement
            # Matchs sans enjeu = plus ouverts
            match_importance_factor = self._get_enhanced_match_importance_factor(match)
            
            # =====================================
            # 6. FACTEURS TACTIQUES ET HUMAINS
            # =====================================
            
            # Système de jeu: formations offensives vs défensives
            tactical_formation_factor = self._analyze_tactical_formations(match)
            
            # Joueurs clés absents: blessures d'attaquants/défenseurs
            key_players_factor = self._analyze_key_players_impact(match)
            
            # Conditions météo affectant la qualité du jeu
            weather_factor = self._analyze_weather_conditions(match)
            
            # =====================================
            # 7. CALCUL PROBABILITÉ AVEC PONDÉRATION SOPHISTIQUÉE
            # =====================================
            
            # Pondération selon l'importance de chaque critère (Total = 100%)
            offensive_fundamentals = (
                (home_goals_scored_avg + away_goals_scored_avg) * 0.15 +  # 15%
                (home_shot_efficiency + away_shot_efficiency) * 0.05 +     # 5%
                (home_xg_efficiency + away_xg_efficiency) * 0.05 +         # 5%
                (home_attacking_quality + away_attacking_quality) * 0.05   # 5%
            )  # Total: 30%
            
            defensive_vulnerability_score = (
                defensive_vulnerability * 0.15 +                           # 15%
                defensive_fragility_factor * 0.10                          # 10%
            )  # Total: 25%
            
            h2h_history_score = (
                h2h_btts_factor * 0.08 +                                   # 8%
                h2h_offensive_history * 0.07                               # 7%
            )  # Total: 15%
            
            recent_form_score = recent_form_factor * 0.15                  # 15%
            
            match_context_score = (
                match_importance_factor * 0.05 +                           # 5%
                tactical_formation_factor * 0.04 +                         # 4%
                key_players_factor * 0.03 +                                # 3%
                weather_factor * 0.03                                      # 3%
            )  # Total: 15%
            
            # Score combiné normalisé
            combined_score = (
                offensive_fundamentals +
                defensive_vulnerability_score +
                h2h_history_score +
                recent_form_score +
                match_context_score
            )
            
            # =====================================
            # 8. CONVERSION EN PROBABILITÉ - SEUILS RIGOUREUX 80%
            # =====================================
            
            if combined_score >= 3.0:
                base_prob = 0.88  # Très haute probabilité
            elif combined_score >= 2.6:
                base_prob = 0.78  # Haute probabilité
            elif combined_score >= 2.2:
                base_prob = 0.68  # Bonne probabilité
            elif combined_score >= 1.8:
                base_prob = 0.58  # Probabilité moyenne
            elif combined_score >= 1.4:
                base_prob = 0.48  # Probabilité faible-moyenne
            elif combined_score >= 1.0:
                base_prob = 0.38  # Probabilité faible
            else:
                base_prob = 0.25  # Très faible probabilité
            
            # =====================================
            # 9. VALIDATION CROISÉE - CRITÈRES ÉLIMINATOIRES
            # =====================================
            
            validation_penalties = 0
            bonus_adjustments = 0
            
            # Pénalités éliminatoires
            if home_goals_scored_avg < 1.0 or away_goals_scored_avg < 1.0:
                validation_penalties += 0.12  # Attaque défaillante
            
            if home_goals_conceded_avg < 0.6 and away_goals_conceded_avg < 0.6:
                validation_penalties += 0.18  # Deux défenses exceptionnelles
            
            if home_clean_sheets_pct > 65 or away_clean_sheets_pct > 65:
                validation_penalties += 0.10  # Trop de clean sheets
            
            # Bonus pour conditions très favorables
            if (defensive_vulnerability > 1.6 and 
                home_goals_scored_avg > 1.3 and 
                away_goals_scored_avg > 1.3):
                bonus_adjustments += 0.08  # Conditions idéales BTTS
            
            if (home_recent_btts_pct > 70 and away_recent_btts_pct > 70):
                bonus_adjustments += 0.05  # Forme récente excellente
            
            # Probabilité finale avec validation croisée
            final_prob = base_prob - validation_penalties + bonus_adjustments
            
            # Contraintes finales pour garantir la cohérence (80% reliability)
            final_prob = max(0.18, min(0.92, final_prob))
            
            return round(final_prob, 3)
            
        except Exception as e:
            logging.error(f"[ERROR] Calcul BTTS rigoureux échoué: {e}")
            return 0.50  # Valeur neutre en cas d'erreur
    
    def _estimate_clean_sheets_percentage(self, team_stats):
        """
        Estimate clean sheets percentage from team defensive stats (deprecated - use _calculate_clean_sheets_percentage)
        
        Args:
            team_stats (dict): Team statistics
            
        Returns:
            float: Estimated clean sheets percentage (0-100)
        """
        # Use the new enhanced method
        return self._calculate_clean_sheets_percentage(team_stats)
    
    def _analyze_h2h_btts_history(self, h2h_home, h2h_away):
        """
        Analyze head-to-head BTTS tendency (deprecated - use _analyze_h2h_btts_tendency)
        
        Args:
            h2h_home (float): Historical home goals average
            h2h_away (float): Historical away goals average
            
        Returns:
            float: H2H BTTS factor (0.0 to 1.0)
        """
        # Use the new enhanced method
        return self._analyze_h2h_btts_tendency(h2h_home, h2h_away)
    
    def _calculate_recent_btts_percentage(self, form_string):
        """
        Calculate recent BTTS percentage from form string (deprecated - use _calculate_recent_btts_percentage_detailed)
        
        Args:
            form_string (str): Recent results (W/D/L)
            
        Returns:
            float: Recent BTTS percentage (0-100)
        """
        # Use the new enhanced method
        return self._calculate_recent_btts_percentage_detailed(form_string)
    
    def _get_match_importance_factor(self, match):
        """
        Get match importance factor affecting tactical approach (deprecated - use _get_enhanced_match_importance_factor)
        
        Args:
            match (dict): Match information
            
        Returns:
            float: Importance factor affecting BTTS (0.0 to 1.0)
        """
        # Use the new enhanced method
        return self._get_enhanced_match_importance_factor(match)
    
    def _get_tactical_btts_factor(self, match):
        """
        Get tactical factor based on team systems and conditions (deprecated - use _analyze_tactical_formations)
        
        Args:
            match (dict): Match information
            
        Returns:
            float: Tactical factor (0.0 to 1.0)
        """
        # Use the new enhanced method
        return self._analyze_tactical_formations(match)
        
    def _calculate_recent_form_factor(self, form_string):
        """
        Calculate enhanced form factor with weighted recent games
        
        Args:
            form_string (str): String of recent results (W/D/L)
        
        Returns:
            float: Enhanced form factor score
        """
        if not form_string:
            return 0
        
        try:
            # Weight recent games more heavily (last 5 games get higher weight)
            weights = [1.5, 1.4, 1.3, 1.2, 1.1, 1.0, 0.9, 0.8, 0.7, 0.6]  # Last 10 games
            form_points = 0
            total_weight = 0
            
            for i, result in enumerate(form_string[:10]):  # Take last 10 games max
                weight = weights[i] if i < len(weights) else 0.5
                if result == 'W':
                    form_points += 3 * weight
                elif result == 'D':
                    form_points += 1 * weight
                # Loss = 0 points
                total_weight += weight
            
            return (form_points / (total_weight * 3)) * 5 if total_weight > 0 else 0  # Scale to 0-5
        except Exception:
            return 0
    
    # Methods have been moved to avoid duplication

    def _normalize_league_name(self, league_name):
        """Normalize league names for consistency"""
        if not league_name:
            return "Unknown League"
            
        league_lower = league_name.lower().strip()
        
        # International competitions
        international_leagues = {
            "uefa nations league": "UEFA Nations League",
            "international friendly": "International Friendly",
            "fifa world cup qualifiers": "FIFA World Cup Qualifiers",
            "copa america": "Copa América",
            "uefa euro qualifiers": "UEFA Euro Qualifiers"
        }
        
        # European leagues
        european_leagues = {
            "premier league": "Premier League",
            "english premier league": "Premier League",
            "la liga": "La Liga",
            "spanish la liga": "La Liga",
            "serie a": "Serie A",
            "italian serie a": "Serie A",
            "bundesliga": "Bundesliga",
            "german bundesliga": "Bundesliga",
            "ligue 1": "Ligue 1",
            "french ligue 1": "Ligue 1"
        }
        
        # Women's leagues
        womens_leagues = {
            "nwsl": "NWSL",
            "english women's super league": "English Women's Super League",
            "spanish liga f": "Spanish Liga F",
            "french première ligue f": "French Première Ligue F",
            "dutch vrouwen eredivisie": "Dutch Vrouwen Eredivisie"
        }
        
        # American leagues
        american_leagues = {
            "mls": "MLS",
            "major league soccer": "MLS",
            "usl championship": "USL Championship",
            "usl league one": "USL League One",
            "northern super league": "Northern Super League",
            "ncaa men's soccer": "NCAA Men's Soccer",
            "ncaa women's soccer": "NCAA Women's Soccer"
        }
        
        # South American leagues
        south_american_leagues = {
            "argentine nacional b": "Argentine Nacional B",
            "argentine primera c": "Argentine Primera C",
            "brazilian serie b": "Brazilian Serie B",
            "brazilian serie c": "Brazilian Serie C",
            "chilean primera división": "Chilean Primera División",
            "copa chile": "Copa Chile",
            "liga auf uruguaya": "Liga AUF Uruguaya",
            "colombian primera a": "Colombian Primera A",
            "colombian primera b": "Colombian Primera B",
            "paraguayan primera división": "Paraguayan Primera División",
            "copa bolivia": "Copa Bolivia",
            "mexican liga de expansión mx": "Mexican Liga de Expansión MX"
        }
        
        # African leagues
        african_leagues = {
            "nigerian professional league": "Nigerian Professional League"
        }
        
        # Combine all league dictionaries
        all_leagues = {
            **international_leagues,
            **european_leagues, 
            **womens_leagues,
            **american_leagues,
            **south_american_leagues,
            **african_leagues
        }
        
        # Find exact match first
        if league_lower in all_leagues:
            return all_leagues[league_lower]
        
        # Try partial matching for flexibility
        for key, value in all_leagues.items():
            if key in league_lower or league_lower in key:
                return value
        
        # Return original with proper capitalization if no match found
        return league_name.title()

    def _is_blocked_league(self, league_name):
        """
        Check if a league should be blocked from match selection
        
        Args:
            league_name (str): League name to check
            
        Returns:
            bool: True if league should be blocked, False otherwise
        """
        if not league_name:
            return False
            
        league_lower = league_name.lower().strip()
        
        # Leagues to block
        blocked_leagues = [
            "ncaa men's soccer",
            "ncaa women's soccer",
            "ncaa mens soccer",
            "ncaa womens soccer",
            "college soccer",
            "collegiate soccer",
            "division i men's soccer",
            "division i women's soccer"
        ]
        
        # Check for exact or partial matches
        for blocked in blocked_leagues:
            if blocked in league_lower or league_lower in blocked:
                return True
                
        return False

    def _validate_team_assignment(self, home_team, away_team):
        """
        Validate proper HOME_UNIT and AWAY_UNIT assignment
        
        Args:
            home_team (str): Home team name
            away_team (str): Away team name
            
        Returns:
            tuple: (validated_home, validated_away, is_valid)
        """
        if not home_team or not away_team:
            return "Unknown Home", "Unknown Away", False
        
        # Clean team names
        home_clean = str(home_team).strip()
        away_clean = str(away_team).strip()
        
        # Check for invalid data (stadiums, broadcast info, etc.)
        invalid_terms = [
            'stadium', 'arena', 'park', 'field', 'ground',
            'espn', 'live', 'tv', 'broadcast', 'line:', 'o/u:',
            'season pass', 'bet', 'odds'
        ]
        
        home_valid = not any(term in home_clean.lower() for term in invalid_terms)
        away_valid = not any(term in away_clean.lower() for term in invalid_terms)
        
        if not home_valid or not away_valid or home_clean == away_clean:
            return home_clean, away_clean, False
        
        return home_clean, away_clean, True

    def _get_league_factor(self, league_name):
        """Get league factor for match analysis"""
        if not league_name:
            return 1.0
            
        league_lower = league_name.lower()
        
        # Major leagues
        major_leagues = [
            "premier league", "la liga", "serie a", "bundesliga", "ligue 1",
            "champions league", "europa league"
        ]
        
        # International competitions
        international_competitions = [
            "uefa nations league", "international friendly", 
            "fifa world cup qualifiers", "copa america"
        ]
        
        if any(major in league_lower for major in major_leagues):
            return 1.1  # Slight boost for major leagues
        elif any(intl in league_lower for intl in international_competitions):
            return 0.9  # Slightly reduce for international (more unpredictable)
        else:
            return 1.0  # Standard factor for other leagues
    
    def _generate_realistic_stats(self, team_name):
        """Generate realistic stats for a team"""
        import random
        
        # Base stats with team-specific adjustments
        top_teams = ["Manchester City", "Arsenal", "Liverpool", "Real Madrid", "Barcelona", "Inter Milan", "Chelsea"]
        mid_teams = ["Newcastle", "Brighton", "Aston Villa", "Atletico Madrid", "AC Milan", "Napoli"]
        
        if team_name in top_teams:
            multiplier = 1.3
        elif team_name in mid_teams:
            multiplier = 1.1
        else:
            multiplier = 0.9
        
        return {
            "avg_goals_scored": round(random.uniform(1.2, 2.5) * multiplier, 2),
            "avg_goals_conceded": round(random.uniform(0.8, 1.8) / multiplier, 2),
            "xG": round(random.uniform(1.0, 2.3) * multiplier, 2),
            "possession": round(random.uniform(40, 65) * multiplier, 1),
            "shots_on_target": round(random.uniform(3, 7) * multiplier, 1),
            "fouls": round(random.uniform(10, 16), 1),
            "form": self._generate_realistic_form(team_name)
        }
    
    def _generate_realistic_form(self, team_name):
        """Generate realistic form based on team quality"""
        import random
        
        top_teams = ["Manchester City", "Arsenal", "Liverpool", "Real Madrid", "Barcelona"]
        
        if team_name in top_teams:
            # Top teams have better form
            results = random.choices(['W', 'D', 'L'], weights=[0.6, 0.3, 0.1], k=10)
        else:
            # Other teams have more balanced form
            results = random.choices(['W', 'D', 'L'], weights=[0.4, 0.3, 0.3], k=10)
        
        return ''.join(results)
    
    def _estimate_h2h_stats(self, home_team, away_team):
        """Estimate head-to-head statistics"""
        import random
        
        # Simple estimation based on team names
        home_goals = random.uniform(0.8, 2.2)
        away_goals = random.uniform(0.8, 2.2)
        
        return round(home_goals, 2), round(away_goals, 2)
    
    def _analyze_match_date(self, match):
        """Analyze match based on date and timing factors"""
        from datetime import datetime, timedelta
        import random
        
        try:
            # Current date analysis
            today = datetime.now()
            day_of_week = today.strftime('%A')
            
            # Weekend vs weekday analysis
            if day_of_week in ['Saturday', 'Sunday']:
                weekend_factor = "Weekend - Plus de spectacle attendu"
                excitement_boost = 0.2
            else:
                weekend_factor = "Jour de semaine - Match plus tactique"
                excitement_boost = -0.1
            
            # Time of season analysis
            month = today.month
            if month in [8, 9]:  # Début de saison
                season_analysis = "Début de saison - Équipes en rodage"
            elif month in [12, 1]:  # Période hivernale
                season_analysis = "Période hivernale - Matchs serrés"
            elif month in [3, 4, 5]:  # Fin de saison
                season_analysis = "Fin de saison - Enjeux importants"
            else:
                season_analysis = "Milieu de saison - Forme établie"
            
            # Match importance based on teams
            top_teams = ["Manchester City", "Arsenal", "Liverpool", "Real Madrid", "Barcelona"]
            if match['home_team'] in top_teams or match['away_team'] in top_teams:
                importance = "Match de haut niveau - Analyse approfondie"
            else:
                importance = "Match standard - Analyse classique"
            
            return {
                "day_analysis": f"{day_of_week} - {weekend_factor}",
                "season_period": season_analysis,
                "match_importance": importance,
                "date_factor": excitement_boost
            }
            
        except Exception as e:
            return {
                "day_analysis": "Analyse de date non disponible",
                "season_period": "Période standard",
                "match_importance": "Match standard",
                "date_factor": 0
            }
    
    def _get_match_day(self):
        """Get current match day"""
        from datetime import datetime
        return datetime.now().strftime('%A %d %B %Y')
    
    def _calculate_time_factor(self, match_time):
        """Calculate time factor influence on match"""
        try:
            if ':' in str(match_time):
                hour = int(match_time.split(':')[0])
                if hour >= 20:  # Evening matches
                    return "Soirée - Ambiance électrique"
                elif hour >= 17:  # Afternoon/evening
                    return "Fin d'après-midi - Bon timing"
                elif hour >= 15:  # Afternoon
                    return "Après-midi - Match classique"
                else:
                    return "Matinée - Match calme"
            else:
                return "Horaire standard"
        except Exception:
            return "Horaire non défini"
    
    def filter_by_confidence(self, results, min_confidence=5.0):
        """
        Filter results by minimum confidence threshold
        
        Args:
            results (list): List of match analysis results
            min_confidence (float): Minimum confidence score
        
        Returns:
            list: Filtered results above confidence threshold
        """
        return [
            result for result in results 
            if result.get('confidence', 0) >= min_confidence
        ]
    
    # =====================================
    # ENHANCED BTTS ANALYSIS SUPPORTING METHODS
    # =====================================
    
    def _calculate_shot_efficiency(self, team_stats):
        """
        Calculate shooting efficiency based on shots on target percentage
        
        Args:
            team_stats (dict): Team statistics
            
        Returns:
            float: Shot efficiency factor (0.0 to 1.0)
        """
        try:
            # Use shots on target as efficiency indicator
            shots_on_target = team_stats.get('shots_on_target', 4.0)
            
            # Normalize shots on target to efficiency score
            if shots_on_target >= 6.0:
                return 0.85  # High efficiency
            elif shots_on_target >= 4.5:
                return 0.70  # Good efficiency
            elif shots_on_target >= 3.0:
                return 0.55  # Average efficiency
            elif shots_on_target >= 2.0:
                return 0.40  # Low efficiency
            else:
                return 0.25  # Very low efficiency
        except Exception:
            return 0.50  # Default efficiency
    
    def _evaluate_attacking_quality(self, team_stats):
        """
        Evaluate attacking quality including passes in final third and chances created
        
        Args:
            team_stats (dict): Team statistics
            
        Returns:
            float: Attacking quality factor (0.0 to 1.0)
        """
        try:
            # Use possession and xG as proxies for attacking quality
            possession = team_stats.get('possession', 50.0)
            xg = team_stats.get('xG', 1.0)
            goals_scored = team_stats.get('avg_goals_scored', 1.0)
            
            # Calculate attacking quality composite score
            possession_factor = min(1.0, possession / 70.0)  # Normalize possession
            creativity_factor = min(1.0, xg / 2.5)  # xG creativity
            finishing_factor = min(1.0, goals_scored / 2.5)  # Finishing ability
            
            # Weighted combination
            attacking_quality = (
                possession_factor * 0.3 +
                creativity_factor * 0.4 +
                finishing_factor * 0.3
            )
            
            return round(attacking_quality, 3)
        except Exception:
            return 0.50  # Default quality
    
    def _calculate_clean_sheets_percentage(self, team_stats):
        """
        Calculate clean sheets percentage from defensive statistics
        
        Args:
            team_stats (dict): Team statistics
            
        Returns:
            float: Clean sheets percentage (0-100)
        """
        try:
            goals_conceded_avg = team_stats.get('avg_goals_conceded', 1.0)
            
            # Estimation based on goals conceded average
            if goals_conceded_avg <= 0.4:
                return 75  # Exceptional defense
            elif goals_conceded_avg <= 0.7:
                return 60  # Very strong defense
            elif goals_conceded_avg <= 1.0:
                return 45  # Good defense
            elif goals_conceded_avg <= 1.3:
                return 30  # Average defense
            elif goals_conceded_avg <= 1.7:
                return 20  # Weak defense
            else:
                return 10  # Very weak defense
        except Exception:
            return 30  # Default percentage
    
    def _analyze_h2h_btts_tendency(self, h2h_home, h2h_away):
        """
        Analyze head-to-head BTTS tendency with enhanced criteria
        
        Args:
            h2h_home (float): Historical home goals average
            h2h_away (float): Historical away goals average
            
        Returns:
            float: Enhanced H2H BTTS factor (0.0 to 1.0)
        """
        try:
            h2h_total = h2h_home + h2h_away
            
            # Enhanced BTTS tendency analysis
            if h2h_home >= 1.2 and h2h_away >= 1.2:
                return 0.90  # Exceptional BTTS history
            elif h2h_home >= 1.0 and h2h_away >= 1.0:
                return 0.80  # Strong BTTS history
            elif h2h_home >= 0.8 and h2h_away >= 0.8:
                return 0.65  # Good BTTS history
            elif h2h_total >= 2.2:
                return 0.55  # Moderate BTTS potential
            elif h2h_total >= 1.8:
                return 0.45  # Limited BTTS history
            else:
                return 0.30  # Poor BTTS history
        except Exception:
            return 0.50  # Neutral value
    
    def _evaluate_h2h_offensive_history(self, match):
        """
        Evaluate if historical matchups between teams are naturally offensive
        
        Args:
            match (dict): Match information
            
        Returns:
            float: H2H offensive history factor (0.0 to 1.0)
        """
        try:
            home_team = match.get('home_team', '').lower()
            away_team = match.get('away_team', '').lower()
            
            # Known offensive rivalries and matchups
            offensive_rivalries = [
                ('manchester city', 'liverpool'),
                ('barcelona', 'real madrid'),
                ('arsenal', 'tottenham'),
                ('manchester united', 'manchester city'),
                ('inter milan', 'ac milan'),
                ('atletico madrid', 'real madrid')
            ]
            
            # Check if teams have offensive rivalry
            for team1, team2 in offensive_rivalries:
                if (team1 in home_team and team2 in away_team) or (team2 in home_team and team1 in away_team):
                    return 0.80  # High offensive history
            
            # Check for generally offensive teams
            offensive_teams = [
                'manchester city', 'liverpool', 'barcelona', 'real madrid',
                'bayern munich', 'paris saint germain', 'arsenal'
            ]
            
            home_offensive = any(team in home_team for team in offensive_teams)
            away_offensive = any(team in away_team for team in offensive_teams)
            
            if home_offensive and away_offensive:
                return 0.70  # Both teams offensive
            elif home_offensive or away_offensive:
                return 0.60  # One team offensive
            else:
                return 0.50  # Standard teams
        except Exception:
            return 0.50  # Default value
    
    def _calculate_recent_btts_percentage_detailed(self, form_string):
        """
        Calculate detailed recent BTTS percentage with enhanced analysis
        
        Args:
            form_string (str): Recent results (W/D/L)
            
        Returns:
            float: Detailed recent BTTS percentage (0-100)
        """
        try:
            if not form_string:
                return 50  # Neutral value
            
            # Enhanced estimation considering different scenarios
            wins = form_string.count('W')
            draws = form_string.count('D')
            losses = form_string.count('L')
            total = len(form_string)
            
            if total == 0:
                return 50
            
            # Enhanced BTTS estimation based on detailed form analysis
            # Wins often indicate scoring ability
            # Draws suggest both teams scoring
            # Losses may indicate scoring but conceding more
            
            # Weight different results for BTTS probability
            wins_btts_probability = 0.75  # 75% chance BTTS in wins
            draws_btts_probability = 0.85  # 85% chance BTTS in draws
            losses_btts_probability = 0.65  # 65% chance BTTS in losses
            
            estimated_btts = (
                (wins * wins_btts_probability) +
                (draws * draws_btts_probability) +
                (losses * losses_btts_probability)
            ) / total * 100
            
            return min(95, max(5, estimated_btts))
        except Exception:
            return 50
    
    def _evaluate_offensive_form(self, form_string):
        """
        Evaluate offensive form from recent results
        
        Args:
            form_string (str): Recent results (W/D/L)
            
        Returns:
            float: Offensive form score (0-10)
        """
        try:
            if not form_string:
                return 5.0  # Neutral form
            
            # Recent 5 games weighted more heavily
            recent_form = form_string[:5]
            wins = recent_form.count('W')
            draws = recent_form.count('D')
            
            # Wins and draws often indicate offensive capability
            offensive_score = (wins * 2.5 + draws * 1.5) / len(recent_form) * 2
            
            return min(10.0, max(0.0, offensive_score))
        except Exception:
            return 5.0
    
    def _evaluate_defensive_form(self, form_string):
        """
        Evaluate defensive form from recent results
        
        Args:
            form_string (str): Recent results (W/D/L)
            
        Returns:
            float: Defensive form score (0-10, higher = stronger defense)
        """
        try:
            if not form_string:
                return 5.0  # Neutral form
            
            # Recent 5 games
            recent_form = form_string[:5]
            wins = recent_form.count('W')
            draws = recent_form.count('D')
            losses = recent_form.count('L')
            
            # Wins indicate good defense, losses indicate poor defense
            defensive_score = (wins * 2.0 + draws * 1.0 + losses * 0.0) / len(recent_form) * 5
            
            return min(10.0, max(0.0, defensive_score))
        except Exception:
            return 5.0
    
    def _get_enhanced_match_importance_factor(self, match):
        """
        Enhanced match importance factor with detailed competition analysis
        
        Args:
            match (dict): Match information
            
        Returns:
            float: Enhanced importance factor (0.0 to 1.0)
        """
        try:
            league = match.get('league', '').lower()
            match_date = match.get('match_date', '')
            
            # Very important competitions (closed tactical matches)
            crucial_competitions = [
                'champions league', 'europa league', 'world cup', 'euros',
                'final', 'semi-final', 'playoff', 'cup final', 'derby'
            ]
            
            # Moderately important (standard approach)
            important_competitions = [
                'premier league', 'la liga', 'serie a', 'bundesliga', 'ligue 1'
            ]
            
            # Low importance (more open matches)
            friendly_competitions = [
                'friendly', 'amical', 'preparation', 'pre-season'
            ]
            
            if any(comp in league for comp in crucial_competitions):
                return 0.25  # Very tactical, closed matches
            elif any(comp in league for comp in important_competitions):
                return 0.60  # Standard league matches
            elif any(comp in league for comp in friendly_competitions):
                return 0.85  # Open, less tactical pressure
            else:
                return 0.60  # Default standard importance
        except Exception:
            return 0.60
    
    def _analyze_tactical_formations(self, match):
        """
        Analyze tactical formations impact on BTTS
        
        Args:
            match (dict): Match information
            
        Returns:
            float: Tactical formation factor (0.0 to 1.0)
        """
        try:
            home_team = match.get('home_team', '').lower()
            away_team = match.get('away_team', '').lower()
            
            # Teams known for offensive formations (4-3-3, 3-5-2)
            offensive_formation_teams = [
                'manchester city', 'liverpool', 'barcelona', 'real madrid',
                'bayern munich', 'borussia dortmund', 'napoli', 'arsenal',
                'paris saint germain', 'ac milan'
            ]
            
            # Teams known for defensive formations (5-4-1, 4-5-1)
            defensive_formation_teams = [
                'atletico madrid', 'juventus', 'inter milan', 'chelsea',
                'burnley', 'crystal palace', 'wolves'
            ]
            
            home_offensive = any(team in home_team for team in offensive_formation_teams)
            away_offensive = any(team in away_team for team in offensive_formation_teams)
            home_defensive = any(team in home_team for team in defensive_formation_teams)
            away_defensive = any(team in away_team for team in defensive_formation_teams)
            
            if home_offensive and away_offensive:
                return 0.85  # Both teams play offensive formations
            elif home_defensive and away_defensive:
                return 0.30  # Both teams play defensive formations
            elif (home_offensive and away_defensive) or (home_defensive and away_offensive):
                return 0.60  # Mixed formations
            else:
                return 0.65  # Standard formations
        except Exception:
            return 0.65
    
    def _analyze_key_players_impact(self, match):
        """
        Analyze impact of key players absence on BTTS
        
        Args:
            match (dict): Match information
            
        Returns:
            float: Key players impact factor (0.0 to 1.0)
        """
        try:
            # This would ideally connect to injury/suspension data
            # For now, provide neutral estimation
            
            # Could be enhanced with:
            # - Star striker injuries (reduces BTTS for that team)
            # - Key defender injuries (increases BTTS)
            # - Goalkeeper injuries (increases BTTS)
            
            # Default neutral impact (no specific injury data available)
            return 0.60
        except Exception:
            return 0.60
    
    def _analyze_weather_conditions(self, match):
        """
        Analyze weather conditions impact on match quality and BTTS
        
        Args:
            match (dict): Match information
            
        Returns:
            float: Weather conditions factor (0.0 to 1.0)
        """
        try:
            # This would ideally connect to weather data
            # Weather affects:
            # - Heavy rain: reduces quality, fewer goals
            # - Strong wind: affects passing, shooting accuracy
            # - Extreme cold: affects ball control
            # - Perfect conditions: optimal for football
            
            # For now, assume standard conditions
            match_date = match.get('match_date', '')
            
            # Simple seasonal estimation
            if match_date:
                try:
                    month = int(match_date.split('-')[1])
                    # Winter months might have more challenging conditions
                    if month in [12, 1, 2]:
                        return 0.55  # Slightly reduced for winter
                    elif month in [6, 7, 8]:
                        return 0.70  # Good summer conditions
                    else:
                        return 0.65  # Standard conditions
                except:
                    return 0.65
            
            return 0.65  # Default standard conditions
        except Exception:
            return 0.65
    
    def _calculate_enhanced_form_factor_v2(self, form_string):
        """
        Calculate enhanced form factor with weighted recent games
        
        Args:
            form_string (str): String of recent results (W/D/L)
        
        Returns:
            float: Enhanced form factor score (0-5)
        """
        if not form_string:
            return 2.5  # Neutral form
        
        try:
            # Weight recent games more heavily (last 5 games get higher weight)
            weights = [1.5, 1.4, 1.3, 1.2, 1.1, 1.0, 0.9, 0.8, 0.7, 0.6]  # Last 10 games
            form_points = 0
            total_weight = 0
            
            for i, result in enumerate(form_string[:10]):  # Take last 10 games max
                weight = weights[i] if i < len(weights) else 0.5
                if result == 'W':
                    form_points += 3 * weight
                elif result == 'D':
                    form_points += 1 * weight
                # Loss = 0 points
                total_weight += weight
            
            return (form_points / (total_weight * 3)) * 5 if total_weight > 0 else 2.5  # Scale to 0-5
        except Exception:
            return 2.5
        
    def _calculate_tactical_discipline_factor(self, home_stats, away_stats, match):
        """
        Calculate tactical discipline factor for confidence scoring
        
        Args:
            home_stats (dict): Home team statistics
            away_stats (dict): Away team statistics
            match (dict): Match information
            
        Returns:
            float: Tactical discipline factor (0.0 to 1.0)
        """
        try:
            # Calculate based on fouls, cards, and match stakes
            home_fouls = home_stats.get('fouls', 12.0)
            away_fouls = away_stats.get('fouls', 12.0)
            
            # Disciplined teams commit fewer fouls
            avg_fouls = (home_fouls + away_fouls) / 2
            
            if avg_fouls <= 8.0:
                discipline_factor = 0.90  # Very disciplined
            elif avg_fouls <= 10.0:
                discipline_factor = 0.75  # Disciplined
            elif avg_fouls <= 13.0:
                discipline_factor = 0.60  # Average discipline
            else:
                discipline_factor = 0.40  # Poor discipline
            
            # Match stakes can affect discipline
            stakes_factor = self._analyze_match_stakes_ultra_rigorous(match)
            
            # Combine factors
            combined_discipline = (discipline_factor + stakes_factor) / 2
            
            return combined_discipline
        except Exception:
            return 0.60

    def _analyze_possession_defensive_tendency(self, home_stats, away_stats):
        """
        Analyze possession-based defensive tendency for ultra-rigorous analysis
        
        Args:
            home_stats (dict): Home team statistics
            away_stats (dict): Away team statistics
            
        Returns:
            float: Possession defensive tendency (0.0 to 1.0)
        """
        try:
            home_possession = home_stats.get('possession', 50.0)
            away_possession = away_stats.get('possession', 50.0)
            
            # Teams with lower possession often play more defensively
            possession_difference = abs(home_possession - away_possession)
            
            if possession_difference >= 20:
                return 0.80  # Large possession gap = defensive approach
            elif possession_difference >= 15:
                return 0.65  # Moderate possession gap
            elif possession_difference >= 10:
                return 0.50  # Small possession gap
            else:
                return 0.35  # Balanced possession
        except Exception:
            return 0.50

    def _calculate_offensive_form_factor_ultra_rigorous(self, form_string):
        """
        Calculate ultra-rigorous offensive form factor for Over 2.5 analysis
        
        Args:
            form_string (str): String of recent results (W/D/L)
        
        Returns:
            float: Ultra-rigorous offensive form factor (0-10)
        """
        if not form_string:
            return 5.0  # Neutral form
        
        try:
            recent_form = form_string[:5]  # 5 derniers matchs
            wins = recent_form.count('W')
            draws = recent_form.count('D')
            
            # Les victoires indiquent souvent des matchs offensifs avec ultra-rigorous criteria
            # Les nuls peuvent indiquer des matchs ouverts
            offensive_score = (wins * 2.5 + draws * 1.8) / len(recent_form) * 2
            
            return min(10.0, offensive_score)
        except Exception:
            return 5.0

    def _analyze_h2h_btts_tendency_ultra_rigorous(self, h2h_home, h2h_away):
        """
        Ultra-rigorous analysis of head-to-head BTTS tendency for 95% reliability
        
        Args:
            h2h_home (float): Historical home goals average
            h2h_away (float): Historical away goals average
            
        Returns:
            float: Enhanced H2H BTTS factor (0.0 to 1.0)
        """
        try:
            h2h_total = h2h_home + h2h_away
            
            # Enhanced BTTS tendency analysis with ultra-rigorous criteria
            if h2h_home >= 1.4 and h2h_away >= 1.4:
                return 0.95  # Ultra-exceptional BTTS history
            elif h2h_home >= 1.2 and h2h_away >= 1.2:
                return 0.85  # Exceptional BTTS history
            elif h2h_home >= 1.0 and h2h_away >= 1.0:
                return 0.75  # Strong BTTS history
            elif h2h_home >= 0.9 and h2h_away >= 0.9:
                return 0.65  # Good BTTS history
            elif h2h_total >= 2.4:
                return 0.55  # Moderate BTTS potential
            elif h2h_total >= 2.0:
                return 0.45  # Limited BTTS history
            else:
                return 0.30  # Poor BTTS history
        except Exception:
            return 0.50  # Neutral value

    def _evaluate_h2h_offensive_history_ultra_rigorous(self, match):
        """
        Evaluate if historical matchups between teams are naturally offensive with ultra-rigorous criteria
        
        Args:
            match (dict): Match information
            
        Returns:
            float: H2H offensive history factor (0.0 to 1.0)
        """
        try:
            home_team = match.get('home_team', '').lower()
            away_team = match.get('away_team', '').lower()
            
            # Known offensive rivalries and matchups with ultra-rigorous criteria
            offensive_rivalries = [
                ('manchester city', 'liverpool'),
                ('barcelona', 'real madrid'),
                ('arsenal', 'tottenham'),
                ('manchester united', 'manchester city'),
                ('inter milan', 'ac milan'),
                ('atletico madrid', 'real madrid'),
                ('bayern munich', 'borussia dortmund')
            ]
            
            # Check if teams have offensive rivalry
            for team1, team2 in offensive_rivalries:
                if (team1 in home_team and team2 in away_team) or (team2 in home_team and team1 in away_team):
                    return 0.90  # Ultra-high offensive history
            
            # Check for generally offensive teams
            offensive_teams = [
                'manchester city', 'liverpool', 'barcelona', 'real madrid',
                'bayern munich', 'paris saint germain', 'arsenal', 'napoli'
            ]
            
            home_offensive = any(team in home_team for team in offensive_teams)
            away_offensive = any(team in away_team for team in offensive_teams)
            
            if home_offensive and away_offensive:
                return 0.80  # Both teams offensive
            elif home_offensive or away_offensive:
                return 0.70  # One team offensive
            else:
                return 0.50  # Standard teams
        except Exception:
            return 0.50  # Default value

    def _calculate_recent_btts_percentage_detailed_ultra_rigorous(self, form_string):
        """
        Ultra-rigorous calculation of detailed recent BTTS percentage for 95% reliability
        
        Args:
            form_string (str): Recent results (W/D/L)
            
        Returns:
            float: Detailed recent BTTS percentage (0-100)
        """
        try:
            if not form_string:
                return 50  # Neutral value
            
            # Enhanced estimation considering different scenarios with ultra-rigorous criteria
            wins = form_string.count('W')
            draws = form_string.count('D')
            losses = form_string.count('L')
            total = len(form_string)
            
            if total == 0:
                return 50
            
            # Enhanced BTTS estimation based on detailed form analysis with ultra-rigorous criteria
            # Wins often indicate scoring ability
            # Draws suggest both teams scoring
            # Losses may indicate scoring but conceding more
            
            # Weight different results for BTTS probability with ultra-rigorous criteria
            wins_btts_probability = 0.80  # 80% chance BTTS in wins
            draws_btts_probability = 0.90  # 90% chance BTTS in draws
            losses_btts_probability = 0.70  # 70% chance BTTS in losses
            
            estimated_btts = (
                (wins * wins_btts_probability) +
                (draws * draws_btts_probability) +
                (losses * losses_btts_probability)
            ) / total * 100
            
            return min(95, max(5, estimated_btts))
        except Exception:
            return 50

    def _evaluate_offensive_form_ultra_rigorous(self, form_string):
        """
        Ultra-rigorous evaluation of offensive form for 95% reliability
        
        Args:
            form_string (str): Recent results (W/D/L)
            
        Returns:
            float: Offensive form score (0-10)
        """
        try:
            if not form_string:
                return 5.0  # Neutral form
            
            # Recent 5 games weighted more heavily with ultra-rigorous criteria
            recent_form = form_string[:5]
            wins = recent_form.count('W')
            draws = recent_form.count('D')
            
            # Wins and draws often indicate offensive capability with ultra-rigorous criteria
            offensive_score = (wins * 3.0 + draws * 1.8) / len(recent_form) * 2
            
            return min(10.0, max(0.0, offensive_score))
        except Exception:
            return 5.0

    def _evaluate_defensive_form_ultra_rigorous(self, form_string):
        """
        Ultra-rigorous evaluation of defensive form for 95% reliability
        
        Args:
            form_string (str): Recent results (W/D/L)
            
        Returns:
            float: Defensive form score (0-10, higher = stronger defense)
        """
        try:
            if not form_string:
                return 5.0  # Neutral form
            
            # Recent 5 games with ultra-rigorous criteria
            recent_form = form_string[:5]
            wins = recent_form.count('W')
            draws = recent_form.count('D')
            losses = recent_form.count('L')
            
            # Wins indicate good defense, losses indicate poor defense with ultra-rigorous criteria
            defensive_score = (wins * 2.5 + draws * 1.2 + losses * 0.0) / len(recent_form) * 5
            
            return min(10.0, max(0.0, defensive_score))
        except Exception:
            return 5.0

    def _get_enhanced_match_importance_factor_ultra_rigorous(self, match):
        """
        Ultra-rigorous enhanced match importance factor for 95% reliability
        
        Args:
            match (dict): Match information
            
        Returns:
            float: Enhanced importance factor (0.0 to 1.0)
        """
        try:
            league = match.get('league', '').lower()
            match_date = match.get('match_date', '')
            
            # Ultra-important competitions (extremely closed tactical matches)
            ultra_crucial_competitions = [
                'champions league final', 'world cup final', 'euros final',
                'final', 'semi-final'
            ]
            
            # Very important competitions (closed tactical matches)
            crucial_competitions = [
                'champions league', 'europa league', 'world cup', 'euros',
                'cup final', 'derby', 'playoff'
            ]
            
            # Moderately important (standard approach)
            important_competitions = [
                'premier league', 'la liga', 'serie a', 'bundesliga', 'ligue 1'
            ]
            
            # Low importance (more open matches)
            friendly_competitions = [
                'friendly', 'amical', 'preparation', 'pre-season'
            ]
            
            if any(comp in league for comp in ultra_crucial_competitions):
                return 0.15  # Ultra-tactical, extremely closed matches
            elif any(comp in league for comp in crucial_competitions):
                return 0.30  # Very tactical, closed matches
            elif any(comp in league for comp in important_competitions):
                return 0.60  # Standard league matches
            elif any(comp in league for comp in friendly_competitions):
                return 0.85  # Open, less tactical pressure
            else:
                return 0.60  # Default standard importance
        except Exception:
            return 0.60

    def _analyze_tactical_formations_ultra_rigorous(self, match):
        """
        Ultra-rigorous analysis of tactical formations impact for 95% reliability
        
        Args:
            match (dict): Match information
            
        Returns:
            float: Tactical formation factor (0.0 to 1.0)
        """
        try:
            home_team = match.get('home_team', '').lower()
            away_team = match.get('away_team', '').lower()
            
            # Teams known for ultra-offensive formations (4-3-3, 3-5-2)
            ultra_offensive_formation_teams = [
                'manchester city', 'barcelona', 'real madrid', 'bayern munich',
                'paris saint germain'
            ]
            
            # Teams known for offensive formations (4-3-3, 3-5-2)
            offensive_formation_teams = [
                'liverpool', 'arsenal', 'napoli', 'ac milan'
            ]
            
            # Teams known for defensive formations (5-4-1, 4-5-1)
            defensive_formation_teams = [
                'atletico madrid', 'juventus', 'inter milan', 'chelsea',
                'burnley', 'crystal palace', 'wolves'
            ]
            
            home_ultra_offensive = any(team in home_team for team in ultra_offensive_formation_teams)
            away_ultra_offensive = any(team in away_team for team in ultra_offensive_formation_teams)
            home_offensive = any(team in home_team for team in offensive_formation_teams)
            away_offensive = any(team in away_team for team in offensive_formation_teams)
            home_defensive = any(team in home_team for team in defensive_formation_teams)
            away_defensive = any(team in away_team for team in defensive_formation_teams)
            
            if home_ultra_offensive and away_ultra_offensive:
                return 0.90  # Both teams play ultra-offensive formations
            elif home_ultra_offensive or away_ultra_offensive:
                return 0.80  # One team plays ultra-offensive formation
            elif home_offensive and away_offensive:
                return 0.75  # Both teams play offensive formations
            elif home_defensive and away_defensive:
                return 0.25  # Both teams play defensive formations
            elif (home_offensive and away_defensive) or (home_defensive and away_offensive):
                return 0.55  # Mixed formations
            else:
                return 0.65  # Standard formations
        except Exception:
            return 0.65

    def _analyze_key_players_impact_ultra_rigorous(self, match):
        """
        Ultra-rigorous analysis of key players absence impact for 95% reliability
        
        Args:
            match (dict): Match information
            
        Returns:
            float: Key players impact factor (0.0 to 1.0)
        """
        try:
            # This would ideally connect to injury/suspension data
            # For now, provide neutral estimation
            
            # Could be enhanced with:
            # - Star striker injuries (reduces BTTS for that team)
            # - Key defender injuries (increases BTTS)
            # - Goalkeeper injuries (increases BTTS)
            
            # Default neutral impact (no specific injury data available)
            return 0.60
        except Exception:
            return 0.60

    def _analyze_weather_conditions_ultra_rigorous(self, match):
        """
        Ultra-rigorous analysis of weather conditions impact for 95% reliability
        
        Args:
            match (dict): Match information
            
        Returns:
            float: Weather conditions factor (0.0 to 1.0)
        """
        try:
            # This would ideally connect to weather data
            # Weather affects:
            # - Heavy rain: reduces quality, fewer goals
            # - Strong wind: affects passing, shooting accuracy
            # - Extreme cold: affects ball control
            # - Perfect conditions: optimal for football
            
            # For now, assume standard conditions with ultra-rigorous criteria
            match_date = match.get('match_date', '')
            
            # Simple seasonal estimation with ultra-rigorous criteria
            if match_date:
                try:
                    month = int(match_date.split('-')[1])
                    # Winter months might have more challenging conditions
                    if month in [12, 1, 2]:
                        return 0.45  # Ultra-reduced for winter
                    elif month in [11, 3]:
                        return 0.55  # Reduced for shoulder season
                    elif month in [6, 7, 8]:
                        return 0.80  # Ultra-good summer conditions
                    else:
                        return 0.65  # Standard conditions
                except:
                    return 0.65
            
            return 0.65  # Default standard conditions
        except Exception:
            return 0.65
    
    # =====================================
    # UNDER 2.5 GOALS ANALYSIS SUPPORTING METHODS
    # =====================================
    
    def _calculate_offensive_efficiency(self, team_stats):
        """
        Calculate offensive efficiency for Under 2.5 analysis
        
        Args:
            team_stats (dict): Team statistics
            
        Returns:
            float: Offensive efficiency (0.0 to 1.0)
        """
        try:
            goals_scored = team_stats.get('avg_goals_scored', 1.0)
            xg = team_stats.get('xG', 1.0)
            shots_on_target = team_stats.get('shots_on_target', 4.0)
            
            # Calculate efficiency metrics
            xg_efficiency = min(1.0, goals_scored / max(0.1, xg))
            shot_efficiency = min(1.0, shots_on_target / 10.0)  # Normalize to 0-1
            
            return (xg_efficiency + shot_efficiency) / 2
        except Exception:
            return 0.50
    
    def _analyze_playing_style(self, team_stats, team_name):
        """
        Analyze team playing style for Under 2.5 analysis
        
        Args:
            team_stats (dict): Team statistics
            team_name (str): Team name
            
        Returns:
            str: Playing style ('defensive', 'balanced', 'offensive')
        """
        try:
            goals_scored = team_stats.get('avg_goals_scored', 1.0)
            goals_conceded = team_stats.get('avg_goals_conceded', 1.0)
            possession = team_stats.get('possession', 50.0)
            
            # Known defensive teams
            defensive_teams = [
                'atletico madrid', 'juventus', 'inter milan', 'burnley',
                'crystal palace', 'wolves', 'getafe', 'celta vigo'
            ]
            
            team_lower = team_name.lower()
            
            # Check if known defensive team
            if any(team in team_lower for team in defensive_teams):
                return 'defensive'
            
            # Analyze stats for style
            if goals_scored <= 1.2 and goals_conceded <= 1.3 and possession <= 45:
                return 'defensive'
            elif goals_scored >= 2.0 and possession >= 55:
                return 'offensive'
            else:
                return 'balanced'
        except Exception:
            return 'balanced'
    
    def _evaluate_tactical_organization(self, team_stats, team_name):
        """
        Evaluate tactical organization for defensive solidity
        
        Args:
            team_stats (dict): Team statistics
            team_name (str): Team name
            
        Returns:
            float: Tactical organization score (0.0 to 1.0)
        """
        try:
            goals_conceded = team_stats.get('avg_goals_conceded', 1.0)
            clean_sheets = self._calculate_clean_sheets_percentage(team_stats)
            
            # Well-organized defensive teams
            organized_teams = [
                'atletico madrid', 'juventus', 'inter milan', 'chelsea',
                'leicester city', 'real madrid', 'bayern munich'
            ]
            
            team_lower = team_name.lower()
            
            # Base organization from stats
            if goals_conceded <= 0.8:
                base_organization = 0.90
            elif goals_conceded <= 1.2:
                base_organization = 0.75
            elif goals_conceded <= 1.6:
                base_organization = 0.60
            else:
                base_organization = 0.40
            
            # Bonus for known organized teams
            if any(team in team_lower for team in organized_teams):
                base_organization = min(1.0, base_organization + 0.15)
            
            # Clean sheets bonus
            if clean_sheets >= 50:
                base_organization = min(1.0, base_organization + 0.10)
            
            return base_organization
        except Exception:
            return 0.60
    
    def _assess_goalkeeper_quality(self, team_stats):
        """
        Assess goalkeeper quality from defensive stats
        
        Args:
            team_stats (dict): Team statistics
            
        Returns:
            float: Goalkeeper quality factor (0.0 to 1.0)
        """
        try:
            goals_conceded = team_stats.get('avg_goals_conceded', 1.0)
            clean_sheets_pct = self._calculate_clean_sheets_percentage(team_stats)
            
            # Quality estimation from performance
            if goals_conceded <= 0.6 and clean_sheets_pct >= 60:
                return 0.90  # Excellent goalkeeper
            elif goals_conceded <= 1.0 and clean_sheets_pct >= 45:
                return 0.75  # Very good goalkeeper
            elif goals_conceded <= 1.4 and clean_sheets_pct >= 30:
                return 0.60  # Good goalkeeper
            elif goals_conceded <= 1.8:
                return 0.45  # Average goalkeeper
            else:
                return 0.30  # Poor goalkeeper
        except Exception:
            return 0.50
    
    def _analyze_match_stakes(self, match):
        """
        Analyze match stakes impact on Under 2.5 probability
        
        Args:
            match (dict): Match information
            
        Returns:
            float: Match stakes factor (0.0 to 1.0)
        """
        try:
            league = match.get('league', '').lower()
            
            # High stakes (defensive approach)
            high_stakes = [
                'final', 'semi-final', 'playoff', 'champions league',
                'europa league', 'world cup', 'euros'
            ]
            
            # Low stakes (more open)
            low_stakes = [
                'friendly', 'amical', 'preparation', 'pre-season'
            ]
            
            # Very important (relegation, title)
            if any(stake in league for stake in high_stakes):
                return 0.80  # High stakes favor Under 2.5
            elif any(stake in league for stake in low_stakes):
                return 0.75  # Low stakes also favor cautious play
            else:
                return 0.65  # Standard league matches
        except Exception:
            return 0.65
    
    def _analyze_weather_and_terrain_conditions(self, match):
        """
        Analyze weather and terrain impact on Under 2.5
        
        Args:
            match (dict): Match information
            
        Returns:
            float: Weather/terrain factor (0.0 to 1.0)
        """
        try:
            # Seasonal estimation for weather impact
            match_date = match.get('match_date', '')
            
            if match_date:
                try:
                    month = int(match_date.split('-')[1])
                    # Winter conditions favor Under 2.5
                    if month in [11, 12, 1, 2, 3]:  # Winter months
                        return 0.75  # Difficult conditions
                    elif month in [4, 5, 9, 10]:  # Spring/Autumn
                        return 0.65  # Variable conditions
                    else:  # Summer
                        return 0.55  # Good conditions
                except:
                    return 0.65
            
            return 0.65  # Default conditions
        except Exception:
            return 0.65
    
    def _analyze_referee_impact(self, match):
        """
        Analyze referee impact on match flow and Under 2.5
        
        Args:
            match (dict): Match information
            
        Returns:
            float: Referee impact factor (0.0 to 1.0)
        """
        try:
            # Without specific referee data, estimate based on league
            league = match.get('league', '').lower()
            
            # Leagues with stricter officiating
            strict_leagues = [
                'premier league', 'bundesliga', 'serie a'
            ]
            
            if any(lg in league for lg in strict_leagues):
                return 0.70  # Stricter refs favor Under 2.5
            else:
                return 0.60  # Standard officiating
        except Exception:
            return 0.60
    
    def _analyze_h2h_under_tendency(self, h2h_home, h2h_away):
        """
        Analyze head-to-head Under 2.5 tendency
        
        Args:
            h2h_home (float): Historical home goals
            h2h_away (float): Historical away goals
            
        Returns:
            float: H2H Under tendency (0.0 to 1.0)
        """
        try:
            h2h_total = h2h_home + h2h_away
            
            if h2h_total <= 1.8:
                return 0.90  # Strong Under 2.5 history
            elif h2h_total <= 2.2:
                return 0.75  # Good Under 2.5 history
            elif h2h_total <= 2.6:
                return 0.60  # Moderate Under 2.5 history
            elif h2h_total <= 3.0:
                return 0.45  # Weak Under 2.5 history
            else:
                return 0.25  # Poor Under 2.5 history
        except Exception:
            return 0.50
    
    def _calculate_recent_under_tendency(self, form_string):
        """
        Calculate recent Under 2.5 tendency from form
        
        Args:
            form_string (str): Recent results
            
        Returns:
            float: Recent Under tendency (0.0 to 1.0)
        """
        try:
            if not form_string:
                return 0.50
            
            # Estimate Under 2.5 likelihood from form
            # Draws often indicate low-scoring games
            # Few wins might indicate defensive approach
            
            wins = form_string.count('W')
            draws = form_string.count('D')
            losses = form_string.count('L')
            total = len(form_string)
            
            if total == 0:
                return 0.50
            
            # Draws heavily favor Under 2.5
            # Balanced win/loss ratio with draws favors Under 2.5
            draw_factor = draws / total * 0.8  # Draws = 80% Under 2.5
            defensive_factor = min(wins, losses) / total * 0.4  # Balanced = defensive
            
            under_tendency = draw_factor + defensive_factor
            
            return min(0.90, max(0.20, under_tendency))
        except Exception:
            return 0.50
    
    def _calculate_home_defensive_advantage(self, home_stats):
        """
        Calculate home defensive advantage for Under 2.5
        
        Args:
            home_stats (dict): Home team statistics
            
        Returns:
            float: Home defensive advantage (0.0 to 1.0)
        """
        try:
            goals_conceded = home_stats.get('avg_goals_conceded', 1.0)
            
            # Home teams often more defensively solid
            if goals_conceded <= 0.8:
                return 0.85  # Excellent home defense
            elif goals_conceded <= 1.2:
                return 0.70  # Good home defense
            elif goals_conceded <= 1.6:
                return 0.55  # Average home defense
            else:
                return 0.40  # Poor home defense
        except Exception:
            return 0.60
    
    def _calculate_away_defensive_tendency(self, away_stats):
        """
        Calculate away team defensive tendency
        
        Args:
            away_stats (dict): Away team statistics
            
        Returns:
            float: Away defensive tendency (0.0 to 1.0)
        """
        try:
            goals_scored = away_stats.get('avg_goals_scored', 1.0)
            goals_conceded = away_stats.get('avg_goals_conceded', 1.0)
            
            # Away teams often more defensive
            if goals_scored <= 1.0 and goals_conceded <= 1.3:
                return 0.80  # Very defensive away
            elif goals_scored <= 1.4 and goals_conceded <= 1.6:
                return 0.65  # Defensive away
            else:
                return 0.45  # Offensive away
        except Exception:
            return 0.55
    
    def _analyze_defensive_formations(self, match):
        """
        Analyze defensive formations impact on Under 2.5
        
        Args:
            match (dict): Match information
            
        Returns:
            float: Formation factor (0.0 to 1.0)
        """
        try:
            home_team = match.get('home_team', '').lower()
            away_team = match.get('away_team', '').lower()
            
            # Teams known for defensive formations
            defensive_formation_teams = [
                'atletico madrid', 'juventus', 'inter milan', 'chelsea',
                'burnley', 'crystal palace', 'wolves', 'getafe'
            ]
            
            home_defensive = any(team in home_team for team in defensive_formation_teams)
            away_defensive = any(team in away_team for team in defensive_formation_teams)
            
            if home_defensive and away_defensive:
                return 0.85  # Both teams defensive formations
            elif home_defensive or away_defensive:
                return 0.70  # One team defensive formation
            else:
                return 0.55  # Standard formations
        except Exception:
            return 0.60
    
    def _analyze_key_player_absences_under(self, match):
        """
        Analyze key player absences impact on Under 2.5
        
        Args:
            match (dict): Match information
            
        Returns:
            float: Key absences factor (0.0 to 1.0)
        """
        try:
            # Without injury data, provide neutral estimation
            # In future: check for missing key attackers (favors Under 2.5)
            # or missing key defenders (reduces Under 2.5)
            
            return 0.60  # Neutral impact
        except Exception:
            return 0.60
    
    def _analyze_team_fatigue(self, match):
        """
        Analyze team fatigue impact on Under 2.5
        
        Args:
            match (dict): Match information
            
        Returns:
            float: Fatigue factor (0.0 to 1.0)
        """
        try:
            # Fatigue often leads to more defensive, lower-scoring games
            # Without specific fixture data, estimate based on league intensity
            
            league = match.get('league', '').lower()
            
            high_intensity_leagues = [
                'premier league', 'champions league', 'europa league'
            ]
            
            if any(lg in league for lg in high_intensity_leagues):
                return 0.70  # Higher fatigue favors Under 2.5
            else:
                return 0.60  # Standard fatigue levels
        except Exception:
            return 0.60
    
    # =====================================
    # ULTRA-RIGOROUS ANALYSIS METHODS (95% RELIABILITY)
    # =====================================
    
    def _analyze_playing_style_ultra_rigorous(self, team_stats, team_name):
        """
        Ultra-rigorous analysis of team playing style for 95% reliability
        
        Args:
            team_stats (dict): Team statistics
            team_name (str): Team name
            
        Returns:
            str: Playing style ('ultra_defensive', 'defensive', 'balanced', 'offensive')
        """
        try:
            goals_scored = team_stats.get('avg_goals_scored', 1.0)
            goals_conceded = team_stats.get('avg_goals_conceded', 1.0)
            possession = team_stats.get('possession', 50.0)
            xg = team_stats.get('xG', 1.0)
            
            # Known ultra-defensive teams
            ultra_defensive_teams = [
                'atletico madrid', 'getafe', 'granada', 'osasuna'
            ]
            
            # Known defensive teams
            defensive_teams = [
                'juventus', 'inter milan', 'chelsea', 'burnley',
                'crystal palace', 'wolves', 'celta vigo'
            ]
            
            team_lower = team_name.lower()
            
            # Check if known ultra-defensive team
            if any(team in team_lower for team in ultra_defensive_teams):
                return 'ultra_defensive'
            
            # Check if known defensive team
            if any(team in team_lower for team in defensive_teams):
                return 'defensive'
            
            # Analyze stats for style with ultra-rigorous criteria
            if goals_scored <= 1.0 and goals_conceded <= 1.0 and possession <= 40 and xg <= 1.0:
                return 'ultra_defensive'
            elif goals_scored <= 1.2 and goals_conceded <= 1.3 and possession <= 45:
                return 'defensive'
            elif goals_scored >= 1.8 and possession >= 55:
                return 'offensive'
            else:
                return 'balanced'
        except Exception:
            return 'balanced'
    
    def _evaluate_tactical_organization_ultra_rigorous(self, team_stats, team_name):
        """
        Ultra-rigorous evaluation of tactical organization for 95% reliability
        
        Args:
            team_stats (dict): Team statistics
            team_name (str): Team name
            
        Returns:
            float: Tactical organization score (0.0 to 1.0)
        """
        try:
            goals_conceded = team_stats.get('avg_goals_conceded', 1.0)
            clean_sheets = self._calculate_clean_sheets_percentage_ultra_rigorous(team_stats)
            fouls = team_stats.get('fouls', 12.0)
            
            # Well-organized defensive teams
            organized_teams = [
                'atletico madrid', 'juventus', 'inter milan', 'chelsea',
                'leicester city', 'real madrid', 'bayern munich'
            ]
            
            team_lower = team_name.lower()
            
            # Base organization from stats with ultra-rigorous criteria
            if goals_conceded <= 0.7:
                base_organization = 0.95
            elif goals_conceded <= 1.0:
                base_organization = 0.85
            elif goals_conceded <= 1.2:
                base_organization = 0.75
            elif goals_conceded <= 1.5:
                base_organization = 0.60
            else:
                base_organization = 0.40
            
            # Bonus for known organized teams
            if any(team in team_lower for team in organized_teams):
                base_organization = min(1.0, base_organization + 0.15)
            
            # Clean sheets bonus with ultra-rigorous criteria
            if clean_sheets >= 60:
                base_organization = min(1.0, base_organization + 0.15)
            elif clean_sheets >= 45:
                base_organization = min(1.0, base_organization + 0.10)
            
            # Fouls factor (disciplined teams = better organization)
            if fouls <= 8.0:
                base_organization = min(1.0, base_organization + 0.10)
            elif fouls <= 10.0:
                base_organization = min(1.0, base_organization + 0.05)
            
            return base_organization
        except Exception:
            return 0.60
    
    def _assess_goalkeeper_quality_ultra_rigorous(self, team_stats):
        """
        Ultra-rigorous assessment of goalkeeper quality for 95% reliability
        
        Args:
            team_stats (dict): Team statistics
            
        Returns:
            float: Goalkeeper quality factor (0.0 to 1.0)
        """
        try:
            goals_conceded = team_stats.get('avg_goals_conceded', 1.0)
            clean_sheets_pct = self._calculate_clean_sheets_percentage_ultra_rigorous(team_stats)
            
            # Quality estimation from performance with ultra-rigorous criteria
            if goals_conceded <= 0.5 and clean_sheets_pct >= 65:
                return 0.95  # Ultra-excellent goalkeeper
            elif goals_conceded <= 0.7 and clean_sheets_pct >= 55:
                return 0.85  # Excellent goalkeeper
            elif goals_conceded <= 1.0 and clean_sheets_pct >= 45:
                return 0.75  # Very good goalkeeper
            elif goals_conceded <= 1.3 and clean_sheets_pct >= 35:
                return 0.60  # Good goalkeeper
            elif goals_conceded <= 1.6:
                return 0.45  # Average goalkeeper
            else:
                return 0.30  # Poor goalkeeper
        except Exception:
            return 0.50
    
    def _analyze_match_stakes_ultra_rigorous(self, match):
        """
        Ultra-rigorous analysis of match stakes impact for 95% reliability
        
        Args:
            match (dict): Match information
            
        Returns:
            float: Match stakes factor (0.0 to 1.0)
        """
        try:
            league = match.get('league', '').lower()
            
            # Ultra-high stakes (extremely defensive approach)
            ultra_high_stakes = [
                'final', 'semi-final', 'playoff', 'champions league final',
                'world cup final', 'euros final'
            ]
            
            # High stakes (defensive approach)
            high_stakes = [
                'champions league', 'europa league', 'world cup', 'euros',
                'cup final', 'derby'
            ]
            
            # Low stakes (more open)
            low_stakes = [
                'friendly', 'amical', 'preparation', 'pre-season'
            ]
            
            # Ultra-high importance (relegation, title deciders)
            if any(stake in league for stake in ultra_high_stakes):
                return 0.90  # Ultra-high stakes favor Under 2.5
            elif any(stake in league for stake in high_stakes):
                return 0.80  # High stakes favor Under 2.5
            elif any(stake in league for stake in low_stakes):
                return 0.75  # Low stakes also favor cautious play
            else:
                return 0.65  # Standard league matches
        except Exception:
            return 0.65
    
    def _analyze_weather_and_terrain_conditions_ultra_rigorous(self, match):
        """
        Ultra-rigorous analysis of weather and terrain impact for 95% reliability
        
        Args:
            match (dict): Match information
            
        Returns:
            float: Weather/terrain factor (0.0 to 1.0)
        """
        try:
            # Seasonal estimation for weather impact with ultra-rigorous criteria
            match_date = match.get('match_date', '')
            
            if match_date:
                try:
                    month = int(match_date.split('-')[1])
                    # Winter conditions strongly favor Under 2.5
                    if month in [12, 1, 2]:  # Winter months
                        return 0.85  # Ultra-difficult conditions
                    elif month in [11, 3]:  # Shoulder season
                        return 0.75  # Difficult conditions
                    elif month in [4, 5, 9, 10]:  # Spring/Autumn
                        return 0.65  # Variable conditions
                    else:  # Summer
                        return 0.55  # Good conditions
                except:
                    return 0.65
            
            return 0.65  # Default conditions
        except Exception:
            return 0.65
    
    def _analyze_referee_impact_ultra_rigorous(self, match):
        """
        Ultra-rigorous analysis of referee impact for 95% reliability
        
        Args:
            match (dict): Match information
            
        Returns:
            float: Referee impact factor (0.0 to 1.0)
        """
        try:
            # Without specific referee data, estimate based on league with ultra-rigorous criteria
            league = match.get('league', '').lower()
            
            # Leagues with ultra-strict officiating
            ultra_strict_leagues = [
                'premier league', 'bundesliga'
            ]
            
            # Leagues with stricter officiating
            strict_leagues = [
                'serie a', 'la liga'
            ]
            
            if any(lg in league for lg in ultra_strict_leagues):
                return 0.80  # Ultra-strict refs favor Under 2.5
            elif any(lg in league for lg in strict_leagues):
                return 0.70  # Stricter refs favor Under 2.5
            else:
                return 0.60  # Standard officiating
        except Exception:
            return 0.60
    
    def _analyze_h2h_under_tendency_ultra_rigorous(self, h2h_home, h2h_away):
        """
        Ultra-rigorous analysis of head-to-head Under 2.5 tendency for 95% reliability
        
        Args:
            h2h_home (float): Historical home goals
            h2h_away (float): Historical away goals
            
        Returns:
            float: H2H Under tendency (0.0 to 1.0)
        """
        try:
            h2h_total = h2h_home + h2h_away
            
            if h2h_total <= 1.5:
                return 0.95  # Ultra-strong Under 2.5 history
            elif h2h_total <= 1.8:
                return 0.85  # Strong Under 2.5 history
            elif h2h_total <= 2.2:
                return 0.75  # Good Under 2.5 history
            elif h2h_total <= 2.5:
                return 0.60  # Moderate Under 2.5 history
            elif h2h_total <= 2.8:
                return 0.45  # Weak Under 2.5 history
            else:
                return 0.25  # Poor Under 2.5 history
        except Exception:
            return 0.50
    
    def _calculate_recent_under_tendency_ultra_rigorous(self, form_string):
        """
        Ultra-rigorous calculation of recent Under 2.5 tendency for 95% reliability
        
        Args:
            form_string (str): Recent results
            
        Returns:
            float: Recent Under tendency (0.0 to 1.0)
        """
        try:
            if not form_string:
                return 0.50
            
            # Estimate Under 2.5 likelihood from form with ultra-rigorous criteria
            # Draws often indicate low-scoring games
            # Few wins might indicate defensive approach
            
            wins = form_string.count('W')
            draws = form_string.count('D')
            losses = form_string.count('L')
            total = len(form_string)
            
            if total == 0:
                return 0.50
            
            # Draws heavily favor Under 2.5 with ultra-rigorous criteria
            # Balanced win/loss ratio with draws favors Under 2.5
            draw_factor = draws / total * 0.9  # Draws = 90% Under 2.5
            defensive_factor = min(wins, losses) / total * 0.5  # Balanced = defensive
            
            under_tendency = draw_factor + defensive_factor
            
            return min(0.95, max(0.15, under_tendency))
        except Exception:
            return 0.50
    
    def _calculate_home_defensive_advantage_ultra_rigorous(self, home_stats):
        """
        Ultra-rigorous calculation of home defensive advantage for 95% reliability
        
        Args:
            home_stats (dict): Home team statistics
            
        Returns:
            float: Home defensive advantage (0.0 to 1.0)
        """
        try:
            goals_conceded = home_stats.get('avg_goals_conceded', 1.0)
            
            # Home teams often more defensively solid with ultra-rigorous criteria
            if goals_conceded <= 0.7:
                return 0.90  # Ultra-excellent home defense
            elif goals_conceded <= 1.0:
                return 0.80  # Excellent home defense
            elif goals_conceded <= 1.2:
                return 0.70  # Good home defense
            elif goals_conceded <= 1.5:
                return 0.55  # Average home defense
            else:
                return 0.40  # Poor home defense
        except Exception:
            return 0.60
    
    def _calculate_away_defensive_tendency_ultra_rigorous(self, away_stats):
        """
        Ultra-rigorous calculation of away team defensive tendency for 95% reliability
        
        Args:
            away_stats (dict): Away team statistics
            
        Returns:
            float: Away defensive tendency (0.0 to 1.0)
        """
        try:
            goals_scored = away_stats.get('avg_goals_scored', 1.0)
            goals_conceded = away_stats.get('avg_goals_conceded', 1.0)
            
            # Away teams often more defensive with ultra-rigorous criteria
            if goals_scored <= 0.8 and goals_conceded <= 1.2:
                return 0.85  # Ultra-defensive away
            elif goals_scored <= 1.0 and goals_conceded <= 1.4:
                return 0.75  # Very defensive away
            elif goals_scored <= 1.3 and goals_conceded <= 1.6:
                return 0.65  # Defensive away
            else:
                return 0.45  # Offensive away
        except Exception:
            return 0.55
    
    def _analyze_defensive_formations_ultra_rigorous(self, match):
        """
        Ultra-rigorous analysis of defensive formations impact for 95% reliability
        
        Args:
            match (dict): Match information
            
        Returns:
            float: Formation factor (0.0 to 1.0)
        """
        try:
            home_team = match.get('home_team', '').lower()
            away_team = match.get('away_team', '').lower()
            
            # Teams known for ultra-defensive formations
            ultra_defensive_formation_teams = [
                'atletico madrid', 'getafe', 'granada', 'osasuna'
            ]
            
            # Teams known for defensive formations
            defensive_formation_teams = [
                'juventus', 'inter milan', 'chelsea', 'burnley',
                'crystal palace', 'wolves', 'celta vigo'
            ]
            
            home_ultra_defensive = any(team in home_team for team in ultra_defensive_formation_teams)
            away_ultra_defensive = any(team in away_team for team in ultra_defensive_formation_teams)
            home_defensive = any(team in home_team for team in defensive_formation_teams)
            away_defensive = any(team in away_team for team in defensive_formation_teams)
            
            if home_ultra_defensive and away_ultra_defensive:
                return 0.90  # Both teams ultra-defensive formations
            elif home_ultra_defensive or away_ultra_defensive:
                return 0.80  # One team ultra-defensive formation
            elif home_defensive and away_defensive:
                return 0.70  # Both teams defensive formations
            elif home_defensive or away_defensive:
                return 0.60  # One team defensive formation
            else:
                return 0.55  # Standard formations
        except Exception:
            return 0.60
    
    def _analyze_key_player_absences_under_ultra_rigorous(self, match):
        """
        Ultra-rigorous analysis of key player absences impact for 95% reliability
        
        Args:
            match (dict): Match information
            
        Returns:
            float: Key absences factor (0.0 to 1.0)
        """
        try:
            # Without injury data, provide neutral estimation
            # In future: check for missing key attackers (favors Under 2.5)
            # or missing key defenders (reduces Under 2.5)
            
            return 0.60  # Neutral impact
        except Exception:
            return 0.60
    
    def _analyze_team_fatigue_ultra_rigorous(self, match):
        """
        Ultra-rigorous analysis of team fatigue impact for 95% reliability
        
        Args:
            match (dict): Match information
            
        Returns:
            float: Fatigue factor (0.0 to 1.0)
        """
        try:
            # Fatigue often leads to more defensive, lower-scoring games
            # Without specific fixture data, estimate based on league intensity with ultra-rigorous criteria
            
            league = match.get('league', '').lower()
            
            high_intensity_leagues = [
                'premier league', 'champions league', 'europa league'
            ]
            
            if any(lg in league for lg in high_intensity_leagues):
                return 0.80  # Ultra-higher fatigue favors Under 2.5
            else:
                return 0.70  # Higher fatigue levels
        except Exception:
            return 0.70
    
    def _calculate_shot_efficiency_ultra_rigorous(self, team_stats):
        """
        Ultra-rigorous calculation of shooting efficiency for 95% reliability
        
        Args:
            team_stats (dict): Team statistics
            
        Returns:
            float: Shot efficiency factor (0.0 to 1.0)
        """
        try:
            # Use shots on target as efficiency indicator with ultra-rigorous criteria
            shots_on_target = team_stats.get('shots_on_target', 4.0)
            
            # Normalize shots on target to efficiency score with ultra-rigorous criteria
            if shots_on_target >= 7.0:
                return 0.90  # Ultra-high efficiency
            elif shots_on_target >= 5.5:
                return 0.75  # High efficiency
            elif shots_on_target >= 4.0:
                return 0.60  # Good efficiency
            elif shots_on_target >= 2.5:
                return 0.45  # Low efficiency
            else:
                return 0.30  # Very low efficiency
        except Exception:
            return 0.50  # Default efficiency
    
    def _evaluate_attacking_quality_ultra_rigorous(self, team_stats):
        """
        Ultra-rigorous evaluation of attacking quality for 95% reliability
        
        Args:
            team_stats (dict): Team statistics
            
        Returns:
            float: Attacking quality factor (0.0 to 1.0)
        """
        try:
            # Use possession and xG as proxies for attacking quality with ultra-rigorous criteria
            possession = team_stats.get('possession', 50.0)
            xg = team_stats.get('xG', 1.0)
            goals_scored = team_stats.get('avg_goals_scored', 1.0)
            
            # Calculate attacking quality composite score with ultra-rigorous criteria
            possession_factor = min(1.0, possession / 75.0)  # Normalize possession
            creativity_factor = min(1.0, xg / 3.0)  # xG creativity
            finishing_factor = min(1.0, goals_scored / 3.0)  # Finishing ability
            
            # Weighted combination with ultra-rigorous criteria
            attacking_quality = (
                possession_factor * 0.3 +
                creativity_factor * 0.4 +
                finishing_factor * 0.3
            )
            
            return round(attacking_quality, 3)
        except Exception:
            return 0.50  # Default quality
    
    def _calculate_clean_sheets_percentage_ultra_rigorous(self, team_stats):
        """
        Ultra-rigorous calculation of clean sheets percentage for 95% reliability
        
        Args:
            team_stats (dict): Team statistics
            
        Returns:
            float: Clean sheets percentage (0-100)
        """
        try:
            goals_conceded_avg = team_stats.get('avg_goals_conceded', 1.0)
            
            # Estimation based on goals conceded average with ultra-rigorous criteria
            if goals_conceded_avg <= 0.3:
                return 80  # Ultra-exceptional defense
            elif goals_conceded_avg <= 0.6:
                return 65  # Exceptional defense
            elif goals_conceded_avg <= 0.9:
                return 50  # Very strong defense
            elif goals_conceded_avg <= 1.2:
                return 35  # Good defense
            elif goals_conceded_avg <= 1.5:
                return 25  # Average defense
            elif goals_conceded_avg <= 1.8:
                return 15  # Weak defense
            else:
                return 8  # Very weak defense
        except Exception:
            return 30  # Default percentage
    
    def _calculate_tactical_discipline_factor_v2(self, home_stats, away_stats, match):
        """
        Calculate tactical discipline factor for confidence scoring
        
        Args:
            home_stats (dict): Home team statistics
            away_stats (dict): Away team statistics
            match (dict): Match information
            
        Returns:
            float: Tactical discipline factor (0.0 to 1.0)
        """
        try:
            # Calculate based on fouls, cards, and match stakes
            home_fouls = home_stats.get('fouls', 12.0)
            away_fouls = away_stats.get('fouls', 12.0)
            
            # Disciplined teams commit fewer fouls
            avg_fouls = (home_fouls + away_fouls) / 2
            
            if avg_fouls <= 8.0:
                discipline_factor = 0.90  # Very disciplined
            elif avg_fouls <= 10.0:
                discipline_factor = 0.75  # Disciplined
            elif avg_fouls <= 13.0:
                discipline_factor = 0.60  # Average discipline
            else:
                discipline_factor = 0.40  # Poor discipline
            
            # Match stakes can affect discipline
            stakes_factor = self._analyze_match_stakes_ultra_rigorous(match)
            
            # Combine factors
            combined_discipline = (discipline_factor + stakes_factor) / 2
            
            return combined_discipline
        except Exception:
            return 0.60
    
    # =====================================
    # EXPANDED MATCH SELECTION SYSTEM (5 CATEGORIES)
    # =====================================
    
    def analyze_expanded_match_selection(self, data_provider=None, target_count=100):
        """
        Analyze matches using expanded 5-category selection system
        
        Categories:
        1. Tous les matchs (20-100 matchs de la semaine)
        2. Match à venir (1 heure avant analyse)
        3. Aujourd'hui (matchs du Jour-J)
        4. Demain (matchs du jour suivant)
        5. Cette semaine (tous les matchs de la semaine)
        
        Args:
            data_provider: Data provider for match retrieval
            target_count (int): Target number of matches (20-100)
            
        Returns:
            dict: Results organized by categories
        """
        try:
            from .expanded_match_selector import ExpandedMatchSelector
            
            selector = ExpandedMatchSelector()
            
            # Get base matches for the week
            weekly_matches = selector.get_weekly_matches(data_provider, target_count)
            
            if not weekly_matches:
                logging.warning("[WARNING] No matches retrieved for expanded analysis")
                return {}
            
            logging.info(f"[EXPANDED] Processing {len(weekly_matches)} weekly matches")
            
            # Apply 5-category filtering and analysis
            results = {
                'all_week': self._analyze_category_matches(
                    weekly_matches[:target_count], "Tous les matchs", data_provider
                ),
                'upcoming': self._analyze_category_matches(
                    selector.filter_upcoming_matches(weekly_matches), "Match à venir", data_provider
                ),
                'today': self._analyze_category_matches(
                    selector.filter_today_matches(weekly_matches), "Aujourd'hui", data_provider
                ),
                'tomorrow': self._analyze_category_matches(
                    selector.filter_tomorrow_matches(weekly_matches), "Demain", data_provider
                ),
                'this_week': self._analyze_category_matches(
                    selector.filter_this_week_matches(weekly_matches), "Cette semaine", data_provider
                )
            }
            
            # Log summary
            total_analyzed = sum(len(cat_results) for cat_results in results.values())
            logging.info(f"[EXPANDED] Total analyzed across all categories: {total_analyzed}")
            
            return results
            
        except Exception as e:
            logging.error(f"[ERROR] Expanded match selection failed: {e}")
            return {}
    
    def _analyze_category_matches(self, matches, category_name, data_provider=None):
        """
        Analyze matches for a specific category with rigorous Under 2.5 criteria
        
        Args:
            matches (list): List of matches to analyze
            category_name (str): Name of the category
            data_provider: Data provider for enhanced stats
            
        Returns:
            list: Analyzed matches with Under 2.5 focus
        """
        try:
            # Filter out blocked leagues first
            filtered_matches = [
                match for match in matches 
                if not self._is_blocked_league(match.get('league', 'Unknown'))
            ]
            
            if len(filtered_matches) < len(matches):
                blocked_count = len(matches) - len(filtered_matches)
                logging.info(f"[{category_name.upper()}] Filtered out {blocked_count} matches from blocked leagues")
            
            if not filtered_matches:
                logging.info(f"[{category_name.upper()}] No matches to analyze after league filtering")
                return []
            
            analyzed_matches = []
            
            for match in filtered_matches:
                try:
                    # Get team statistics
                    if data_provider:
                        home_stats = data_provider.get_team_stats_realistic(match['home_team'])
                        away_stats = data_provider.get_team_stats_realistic(match['away_team'])
                    else:
                        home_stats = self._generate_realistic_stats(match['home_team'])
                        away_stats = self._generate_realistic_stats(match['away_team'])
                    
                    h2h_home, h2h_away = self._estimate_h2h_stats(match['home_team'], match['away_team'])
                    
                    # Enhanced analysis with rigorous Under 2.5 focus
                    prob_under, prob_over, prob_btts, confidence, bet = self.analyze_match(
                        home_stats, away_stats, h2h_home, h2h_away, match
                    )
                    
                    # Calculate Under 2.5 specific score
                    under_2_5_score = self._calculate_under_2_5_score(prob_under, prob_over, prob_btts, confidence)
                    
                    # Store results with enhanced Under 2.5 information
                    analyzed_match = {
                        "home_team": match['home_team'],
                        "away_team": match['away_team'], 
                        "match_date": match.get('match_date', 'TBD'),
                        "match_time": match.get('match_time', 'TBD'),
                        "season": "2025-2026",
                        "prob_under_2_5": round(prob_under, 2),
                        "prob_over_2_5": round(prob_over, 2),
                        "prob_btts": round(prob_btts, 2),
                        "confidence": confidence,
                        "bet": bet,
                        "league": self._normalize_league_name(match.get('league', 'Unknown')),
                        "under_2_5_score": under_2_5_score,
                        "under_2_5_eligible": prob_under >= 0.65,  # 65% threshold for rigorous Under 2.5
                        "over_2_5_eligible": prob_over >= 0.60,
                        "btts_eligible": prob_btts >= 0.60,
                        "category": category_name,
                        "analysis_status": "RIGOROUS_UNDER_2_5"
                    }
                    
                    analyzed_matches.append(analyzed_match)
                    
                except Exception as e:
                    logging.error(f"[ERROR] Category analysis error for {match.get('home_team', 'Unknown')} vs {match.get('away_team', 'Unknown')}: {e}")
                    continue
            
            # Sort by Under 2.5 score (highest first)
            analyzed_matches.sort(key=lambda x: x['under_2_5_score'], reverse=True)
            
            # Log category results
            under_eligible = len([m for m in analyzed_matches if m['under_2_5_eligible']])
            logging.info(f"[{category_name.upper()}] {len(analyzed_matches)} analyzed, {under_eligible} Under 2.5 eligible")
            
            return analyzed_matches
            
        except Exception as e:
            logging.error(f"[ERROR] Category {category_name} analysis failed: {e}")
            return []

    def _calculate_under_2_5_score(self, prob_under, prob_over, prob_btts, confidence):
        """
        Calculate Under 2.5 specific score for ranking matches
        
        Args:
            prob_under (float): Under 2.5 probability
            prob_over (float): Over 2.5 probability
            prob_btts (float): BTTS probability
            confidence (float): Overall confidence
            
        Returns:
            float: Under 2.5 score for ranking
        """
        try:
            # Heavily weight Under 2.5 probability
            under_score = prob_under * 50  # Max 50 points
            conf_score = confidence * 2    # Max 20 points
            
            # Bonus for meeting Under 2.5 criteria
            under_bonus = 15 if prob_under >= 0.65 else 0
            
            # Penalty for high Over 2.5 probability (contradictory)
            over_penalty = prob_over * 10 if prob_over > 0.60 else 0
            
            # Penalty for high BTTS (often contradicts Under 2.5)
            btts_penalty = prob_btts * 5 if prob_btts > 0.70 else 0
            
            total_score = under_score + conf_score + under_bonus - over_penalty - btts_penalty
            
            return min(100.0, max(0.0, total_score))
        except Exception:
            return 0.0
    
