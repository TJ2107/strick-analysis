import logging
import random
from modules.ml_models import MLModels

# Générer des données factices pour l'entraînement et le test
# Chaque match est un dict avec les features attendues par MLModels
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
    for _ in range(30)
]

# Stats pour un match de test
HOME_STATS = {
    'avg_goals_scored': 1.6,
    'avg_goals_conceded': 1.1,
    'xG': 1.7,
    'possession': 52,
    'shots_on_target': 5,
    'fouls': 11
}
AWAY_STATS = {
    'avg_goals_scored': 1.3,
    'avg_goals_conceded': 1.4,
    'xG': 1.2,
    'possession': 48,
    'shots_on_target': 4,
    'fouls': 13
}

def test_ml_models():
    logging.basicConfig(level=logging.INFO)
    ml = MLModels()
    print("[TEST] Entraînement des modèles...")
    ml.train_models(SAMPLE_MATCHES)
    if not ml.is_trained:
        print("[ERREUR] Les modèles n'ont pas pu être entraînés.")
        return
    print("[TEST] Prédiction d'un match...")
    preds = ml.predict_match_outcome(HOME_STATS, AWAY_STATS)
    print("Prédictions par modèle:")
    for model, result in preds.items():
        print(f"  {model}: {result}")
    print("[TEST] Consensus:")
    consensus = ml.consensus_prediction(preds)
    print(consensus)

if __name__ == "__main__":
    test_ml_models()
