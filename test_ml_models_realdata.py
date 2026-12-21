import pandas as pd
import logging
import os
from modules.ml_models import MLModels
from modules.analyzer import MatchAnalyzer
from sklearn.metrics import accuracy_score, log_loss, brier_score_loss
import numpy as np

# Charger les vraies données CSV
CSV_PATH = os.path.join(os.path.dirname(__file__), "Strick_Analysis_V1.0.csv")
df = pd.read_csv(CSV_PATH)

# Mapping pour résultats (à adapter si colonne résultat existe)
LABELS = {'H': 0, 'D': 1, 'A': 2}

# Construction des features à partir du CSV (exemple simplifié)
def build_match_dict(row):
    return {
        'home_avg_goals_scored': row.get('home_avg_goals_scored', 1.5),
        'home_avg_goals_conceded': row.get('home_avg_goals_conceded', 1.2),
        'home_xG': row.get('home_xG', 1.4),
        'home_possession': row.get('home_possession', 50),
        'home_shots_on_target': row.get('home_shots_on_target', 4.5),
        'home_fouls': row.get('home_fouls', 12),
        'away_avg_goals_scored': row.get('away_avg_goals_scored', 1.3),
        'away_avg_goals_conceded': row.get('away_avg_goals_conceded', 1.4),
        'away_xG': row.get('away_xG', 1.2),
        'away_possession': row.get('away_possession', 48),
        'away_shots_on_target': row.get('away_shots_on_target', 4.2),
        'away_fouls': row.get('away_fouls', 13),
        'result': row.get('result', 'D')
    }

# Si le CSV ne contient pas les colonnes nécessaires, il faut adapter ici
matches = [build_match_dict(row) for _, row in df.iterrows()]

# Split train/test
split = int(0.8 * len(matches))
train_data = matches[:split]
test_data = matches[split:]

def get_true_labels(matches):
    return np.array([LABELS.get(m['result'], 1) for m in matches])

def report_on_real_data():
    logging.basicConfig(level=logging.INFO)
    ml = MLModels()
    print("[RAPPORT] Entraînement des modèles sur vraies données...")
    ml.train_models(train_data)
    if not ml.is_trained:
        print("[ERREUR] Les modèles n'ont pas pu être entraînés.")
        return
    print("[RAPPORT] Évaluation sur l'ensemble de test réel...")
    X_test, y_test = ml.prepare_features(test_data)
    X_test_scaled = ml.scaler.transform(X_test)
    for model_name in ['xgboost', 'random_forest', 'svm']:
        model = ml.models.get(model_name)
        if model is None:
            print(f"- {model_name}: Non entraîné ou indisponible.")
            continue
        try:
            y_proba = model.predict_proba(X_test_scaled)
            y_pred = np.argmax(y_proba, axis=1)
            acc = accuracy_score(y_test, y_pred)
            ll = log_loss(y_test, y_proba)
            brier = [brier_score_loss((y_test == i).astype(int), y_proba[:, i]) for i in range(3)]
            print(f"\nModèle: {model_name}")
            print(f"  - Accuracy: {acc:.3f}")
            print(f"  - Log Loss: {ll:.3f}")
            print(f"  - Brier Score (Home/Draw/Away): {brier}")
        except Exception as e:
            print(f"  [ERREUR] {model_name}: {e}")
    poisson = ml.models.get('poisson')
    if poisson is not None:
        try:
            y_pred = poisson.predict(X_test_scaled)
            y_true = X_test[:, 0]
            mse = np.mean((y_pred - y_true) ** 2)
            print(f"\nModèle: poisson (régression)")
            print(f"  - MSE (buts domicile): {mse:.3f}")
        except Exception as e:
            print(f"  [ERREUR] poisson: {e}")

if __name__ == "__main__":
    report_on_real_data()
