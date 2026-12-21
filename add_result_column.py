import pandas as pd
import numpy as np

# Charger le CSV existant
CSV_PATH = "Strick_Analysis_V1.0.csv"
df = pd.read_csv(CSV_PATH)

# Détection automatique du résultat (exemple générique)
def infer_result(row):
    # À personnaliser selon vos colonnes !
    # Exemples de colonnes possibles : home_goals, away_goals
    if 'home_goals' in row and 'away_goals' in row:
        if row['home_goals'] > row['away_goals']:
            return 'H'
        elif row['home_goals'] < row['away_goals']:
            return 'A'
        else:
            return 'D'
    # Si pas de score, on met NaN
    return np.nan

# Appliquer la détection si possible
if 'home_goals' in df.columns and 'away_goals' in df.columns:
    df['result'] = df.apply(infer_result, axis=1)
    print("Colonne 'result' ajoutée à partir des scores.")
else:
    # Si pas de scores, on met tout à NaN pour édition manuelle
    df['result'] = np.nan
    print("Colonnes de score absentes. Colonne 'result' ajoutée vide (à remplir manuellement).")

# Sauvegarder le CSV avec la colonne result
CSV_OUT = "Strick_Analysis_V1.0.result.csv"
df.to_csv(CSV_OUT, index=False)
print(f"Nouveau fichier sauvegardé : {CSV_OUT}")
