"""
Machine Learning Models for Football Match Prediction
Implements XGBoost, Random Forest, SVM, Poisson and Consensus ML models

🎯 OBJECTIF DE L'ENTRAÎNEMENT:
• FOCUS sur la précision analytique et les résultats escomptés
• Éviter les facteurs émotionnels ou sentimentaux
• Améliorer les prédictions basées sur les données objectives

⚠️  IMPORTANCE DE LA PRÉCISION ANALYTIQUE:
Les émotions et sentiments ne doivent pas influencer l'entraînement.
Seules les données objectives et vérifiables sont pertinentes.
L'objectif est d'améliorer la précision des prédictions basées sur les statistiques.
"""

import numpy as np
import pandas as pd
import logging
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.svm import SVC, SVR
from sklearn.preprocessing import StandardScaler
from sklearn.model_selection import train_test_split
import xgboost as xgb


class MLModels:
    """Machine Learning models for football match prediction
    
    🎯 OBJECTIF DE L'ENTRAÎNEMENT:
    • FOCUS sur la précision analytique et les résultats escomptés
    • Éviter les facteurs émotionnels ou sentimentaux
    • Améliorer les prédictions basées sur les données objectives
    
    ⚠️  IMPORTANCE DE LA PRÉCISION ANALYTIQUE:
    Les émotions et sentiments ne doivent pas influencer l'entraînement.
    Seules les données objectives et vérifiables sont pertinentes.
    L'objectif est d'améliorer la précision des prédictions basées sur les statistiques.
    """
    
    def __init__(self):
        """Initialize all ML models"""
        # Initialize models dictionary without type annotations to avoid linter issues
        self.models = dict()
        self.models['xgboost'] = None
        self.models['random_forest'] = None
        self.models['svm'] = None
        self.models['poisson'] = None
        self.scaler = StandardScaler()
        self.is_trained = False
        
    def prepare_features(self, matches_data):
        """
        Prepare features for ML models from match data
        
        Args:
            matches_data (list): List of match dictionaries with statistics
            
        Returns:
            tuple: (X, y) where X is feature matrix and y is target vector
        """
        try:
            # Convert to DataFrame for easier manipulation
            df = pd.DataFrame(matches_data)
            
            # Extract features
            features = []
            targets = []
            
            for _, match in df.iterrows():
                # Home team features
                home_features = [
                    match.get('home_avg_goals_scored', 1.5) or 1.5,
                    match.get('home_avg_goals_conceded', 1.2) or 1.2,
                    match.get('home_xG', 1.4) or 1.4,
                    match.get('home_possession', 50) or 50,
                    match.get('home_shots_on_target', 4.5) or 4.5,
                    match.get('home_fouls', 12) or 12
                ]
                
                # Away team features
                away_features = [
                    match.get('away_avg_goals_scored', 1.3) or 1.3,
                    match.get('away_avg_goals_conceded', 1.4) or 1.4,
                    match.get('away_xG', 1.2) or 1.2,
                    match.get('away_possession', 48) or 48,
                    match.get('away_shots_on_target', 4.2) or 4.2,
                    match.get('away_fouls', 13) or 13
                ]
                
                # Combined features
                combined_features = home_features + away_features
                
                # Add some derived features
                combined_features.extend([
                    (home_features[0] or 1.5) - (away_features[1] or 1.4),  # Home attack vs Away defense
                    (away_features[0] or 1.3) - (home_features[1] or 1.2),  # Away attack vs Home defense
                    (home_features[2] or 1.4) - (away_features[2] or 1.2),  # xG difference
                    ((home_features[3] or 50) + (away_features[3] or 48)) / 2  # Average possession
                ])
                
                features.append(combined_features)
                
                # Target: 0 if home win, 1 if draw, 2 if away win (sklearn format)
                # For regression targets, we can use actual goals scored
                if 'result' in match:
                    if match['result'] == 'H':
                        targets.append(0)  # Home win
                    elif match['result'] == 'D':
                        targets.append(1)  # Draw
                    elif match['result'] == 'A':
                        targets.append(2)  # Away win
                    else:
                        targets.append(1)  # Default to draw
                else:
                    # Default target if not available
                    targets.append(1)  # Default to draw
            
            return np.array(features), np.array(targets)
            
        except Exception as e:
            logging.error(f"Error preparing features: {e}")
            # Return default features if error
            return np.array([[1.5, 1.2, 1.4, 50, 4.5, 12, 1.3, 1.4, 1.2, 48, 4.2, 13, 0.3, -0.1, 0.2, 49]]), np.array([1])
    
    def train_models(self, matches_data):
        """
        Train all ML models with provided match data
        
        🎯 OBJECTIF DE L'ENTRAÎNEMENT:
        • FOCUS sur la précision analytique et les résultats escomptés
        • Éviter les facteurs émotionnels ou sentimentaux
        • Améliorer les prédictions basées sur les données objectives
        
        ⚠️  IMPORTANCE DE LA PRÉCISION ANALYTIQUE:
        Les émotions et sentiments ne doivent pas influencer l'entraînement.
        Seules les données objectives et vérifiables sont pertinentes.
        L'objectif est d'améliorer la précision des prédictions basées sur les statistiques.
        
        Args:
            matches_data (list): List of match dictionaries with statistics
        """
        try:
            logging.info("Training ML models...")
            
            # Prepare features and targets
            X, y = self.prepare_features(matches_data)
            
            # Scale features
            X_scaled = self.scaler.fit_transform(X)
            
            # Ensure we have at least some data for each class or handle appropriately
            unique_classes = np.unique(y)
            logging.info(f"Unique classes in training data: {unique_classes}")
            
            # If we don't have all 3 classes, we'll train a binary classifier or use a different approach
            if len(unique_classes) < 2:
                logging.warning("Not enough classes for training. Need at least 2 classes.")
                self.is_trained = False
                return
            
            # Split data
            if len(X_scaled) > 2:
                X_train, X_test, y_train, y_test = train_test_split(
                    X_scaled, y, test_size=0.2, random_state=42
                )
            else:
                # If we have very little data, use all of it for training
                X_train, y_train = X_scaled, y
                X_test, y_test = X_scaled, y
            
            # Train XGBoost Classifier
            try:
                xgb_model = xgb.XGBClassifier(
                    n_estimators=100,
                    max_depth=6,
                    learning_rate=0.1,
                    random_state=42
                )
                xgb_model.fit(X_train, y_train)
                self.models['xgboost'] = xgb_model
            except Exception as e:
                logging.warning(f"Failed to train XGBoost: {e}")
                self.models['xgboost'] = None
            
            # Train Random Forest Classifier
            try:
                rf_model = RandomForestClassifier(
                    n_estimators=100,
                    max_depth=10,
                    random_state=42
                )
                rf_model.fit(X_train, y_train)
                self.models['random_forest'] = rf_model
            except Exception as e:
                logging.warning(f"Failed to train Random Forest: {e}")
                self.models['random_forest'] = None
            
            # Train SVM Classifier
            try:
                svm_model = SVC(
                    kernel='rbf',
                    C=1.0,
                    probability=True,
                    random_state=42
                )
                svm_model.fit(X_train, y_train)
                self.models['svm'] = svm_model
            except Exception as e:
                logging.warning(f"Failed to train SVM: {e}")
                self.models['svm'] = None
            
            # For Poisson regression, we'll use a simplified approach
            # In practice, this would be more complex
            try:
                poisson_model = RandomForestRegressor(
                    n_estimators=50,
                    max_depth=8,
                    random_state=42
                )
                # Train on goals scored (simplified Poisson approach)
                # Extract the first column (home goals scored feature) using a more compatible approach
                home_goals = []
                for i in range(len(X_train)):
                    home_goals.append(X_train[i][0])
                home_goals = np.array(home_goals)
                poisson_model.fit(X_train, home_goals)
                self.models['poisson'] = poisson_model
            except Exception as e:
                logging.warning(f"Failed to train Poisson model: {e}")
                self.models['poisson'] = None
            
            self.is_trained = True
            logging.info("ML models training completed")
            
        except Exception as e:
            logging.error(f"Error training ML models: {e}")
            self.is_trained = False
    
    def predict_match_outcome(self, home_stats, away_stats):
        """
        Predict match outcome using all trained models
        
        Args:
            home_stats (dict): Home team statistics
            away_stats (dict): Away team statistics
            
        Returns:
            dict: Predictions from all models
        """
        if not self.is_trained:
            logging.warning("Models not trained yet. Returning default predictions.")
            return self._default_predictions()
        
        try:
            # Prepare features for this match
            features = [
                home_stats.get('avg_goals_scored', 1.5),
                home_stats.get('avg_goals_conceded', 1.2),
                home_stats.get('xG', 1.4),
                home_stats.get('possession', 50),
                home_stats.get('shots_on_target', 4.5),
                home_stats.get('fouls', 12),
                away_stats.get('avg_goals_scored', 1.3),
                away_stats.get('avg_goals_conceded', 1.4),
                away_stats.get('xG', 1.2),
                away_stats.get('possession', 48),
                away_stats.get('shots_on_target', 4.2),
                away_stats.get('fouls', 13),
            ]
            
            # Add derived features
            features.extend([
                features[0] - features[7],  # Home attack vs Away defense
                features[6] - features[1],  # Away attack vs Home defense
                features[2] - features[8],  # xG difference
                (features[3] + features[9]) / 2  # Average possession
            ])
            
            # Convert to numpy array and reshape
            X = np.array(features).reshape(1, -1)
            
            # Scale features
            X_scaled = self.scaler.transform(X)
            
            # Get predictions from all models
            predictions = {}
            
            # Classification predictions (win/draw/loss)
            for model_name in ['xgboost', 'random_forest', 'svm']:
                model = self.models.get(model_name)
                # Check if model is a classifier (has predict_proba method)
                if model and hasattr(model, 'predict_proba'):
                    try:
                        # Get probability predictions
                        proba = model.predict_proba(X_scaled)[0]
                        predictions[model_name] = {
                            'home_win': float(proba[0]) if len(proba) > 0 else 0.33,
                            'draw': float(proba[1]) if len(proba) > 1 else 0.33,
                            'away_win': float(proba[2]) if len(proba) > 2 else 0.33
                        }
                    except Exception as e:
                        logging.warning(f"Error getting predictions from {model_name}: {e}")
                        predictions[model_name] = {
                            'home_win': 0.33, 'draw': 0.33, 'away_win': 0.33
                        }
                else:
                    predictions[model_name] = {
                        'home_win': 0.33, 'draw': 0.33, 'away_win': 0.33
                    }
            
            # Poisson prediction (goals)
            poisson_model = self.models.get('poisson')
            if poisson_model:
                goals_prediction = poisson_model.predict(X_scaled)[0]
                predictions['poisson'] = {
                    'expected_goals': float(goals_prediction)
                }
            
            return predictions
            
        except Exception as e:
            logging.error(f"Error predicting match outcome: {e}")
            return self._default_predictions()
    
    def consensus_prediction(self, predictions):
        """
        Generate consensus prediction from all models
        
        Args:
            predictions (dict): Predictions from all models
            
        Returns:
            dict: Consensus prediction
        """
        try:
            # Initialize consensus values
            consensus = {
                'home_win': 0.0,
                'draw': 0.0,
                'away_win': 0.0,
                'expected_goals': 0.0,
                'confidence': 0.0
            }
            
            model_count = 0
            
            # Aggregate classification predictions
            for model_name in ['xgboost', 'random_forest', 'svm']:
                if model_name in predictions and predictions[model_name]:
                    model_pred = predictions[model_name]
                    consensus['home_win'] += model_pred.get('home_win', 0.33)
                    consensus['draw'] += model_pred.get('draw', 0.33)
                    consensus['away_win'] += model_pred.get('away_win', 0.33)
                    model_count += 1
            
            # Average the classification predictions
            if model_count > 0:
                consensus['home_win'] /= model_count
                consensus['draw'] /= model_count
                consensus['away_win'] /= model_count
            
            # Add Poisson prediction if available
            if 'poisson' in predictions and predictions['poisson']:
                consensus['expected_goals'] = predictions['poisson'].get('expected_goals', 1.5)
            
            # Calculate confidence as the maximum probability
            consensus['confidence'] = max(
                consensus['home_win'],
                consensus['draw'],
                consensus['away_win']
            )
            
            return consensus
            
        except Exception as e:
            logging.error(f"Error generating consensus prediction: {e}")
            return self._default_consensus()
    
    def _default_predictions(self):
        """Return default predictions when models are not trained"""
        return {
            'xgboost': {'home_win': 0.33, 'draw': 0.33, 'away_win': 0.33},
            'random_forest': {'home_win': 0.33, 'draw': 0.33, 'away_win': 0.33},
            'svm': {'home_win': 0.33, 'draw': 0.33, 'away_win': 0.33},
            'poisson': {'expected_goals': 1.5}
        }
    
    def _default_consensus(self):
        """Return default consensus when aggregation fails"""
        return {
            'home_win': 0.33,
            'draw': 0.33,
            'away_win': 0.33,
            'expected_goals': 1.5,
            'confidence': 0.33
        }