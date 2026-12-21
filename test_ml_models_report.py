import logging
import random
from modules.ml_models import MLModels
from sklearn.metrics import accuracy_score, log_loss, brier_score_loss
import numpy as np

# Générer des données factices pour l'entraînement et le test
SAMPLE_MATCHES = [
    {
        'home_avg_goals_scored': random.uniform(1, 2),
        'home_avg_goals_conceded': random.uniform(0.8, 1.5),
        'home_xG': random.uniform(1, 2),
        'home_possession': random.uniform(45, 60),
        'home_shots_on_target': random.uniform(3, 7),
        'home_fouls': random.uniform(8, 16),
        'away_avg_goals_scored': random.uniform(1, 2),
        'away_avg_goals_conceded': random.uniform(0.8, 1.5),
        'away_xG': random.uniform(1, 2),
        'away_possession': random.uniform(45, 60),
        'away_shots_on_target': random.uniform(3, 7),
        'away_fouls': random.uniform(8, 16),
        'result': random.choice(['H', 'D', 'A'])
    }
    for _ in range(100)
]

LABELS = {'H': 0, 'D': 1, 'A': 2}

# Split data
split = int(0.8 * len(SAMPLE_MATCHES))
train_data = SAMPLE_MATCHES[:split]
test_data = SAMPLE_MATCHES[split:]

def get_true_labels(matches):
    return np.array([LABELS.get(m['result'], 1) for m in matches])

def detailed_report():
    logging.basicConfig(level=logging.INFO)
    ml = MLModels()
    print("[RAPPORT] Entraînement des modèles...")
    ml.train_models(train_data)
    if not ml.is_trained:
        print("[ERREUR] Les modèles n'ont pas pu être entraînés.")
        return
    print("[RAPPORT] Évaluation sur l'ensemble de test...")
    X_test, y_test = ml.prepare_features(test_data)
    X_test_scaled = ml.scaler.transform(X_test)
    # Pour chaque modèle, prédire et calculer les scores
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
            # Brier score pour chaque classe
            brier = [brier_score_loss((y_test == i).astype(int), y_proba[:, i]) for i in range(3)]
            print(f"\nModèle: {model_name}")
            print(f"  - Accuracy: {acc:.3f}")
            print(f"  - Log Loss: {ll:.3f}")
            print(f"  - Brier Score (Home/Draw/Away): {brier}")
        except Exception as e:
            print(f"  [ERREUR] {model_name}: {e}")
    # Poisson (régression)
    poisson = ml.models.get('poisson')
    if poisson is not None:
        try:
            y_pred = poisson.predict(X_test_scaled)
            y_true = X_test[:, 0]  # home_avg_goals_scored
            mse = np.mean((y_pred - y_true) ** 2)
            print(f"\nModèle: poisson (régression)")
            print(f"  - MSE (buts domicile): {mse:.3f}")
        except Exception as e:
            print(f"  [ERREUR] poisson: {e}")

if __name__ == "__main__":
    detailed_report()
