# Package de Déploiement Strick Analysis

## Structure du Package

```
strick_analysis/
├── main.py                      # Point d'entrée principal
├── requirements.txt             # Dépendances Python
├── .env.example                # Exemple de configuration
├── start.bat                   # Script de démarrage Windows
├── README.md                   # Documentation
├── config/
│   └── settings.py             # Configuration de l'application
├── modules/                    # Modules principaux
│   ├── __init__.py
│   ├── analyzer.py             # Analyseur de matchs
│   ├── gui.py                  # Interface graphique
│   ├── real_data_provider.py   # Fournisseur de données
│   ├── espn_scraper.py         # Scraper ESPN
│   ├── export_service.py       # Service d'export
│   ├── notification_service.py  # Service de notifications
│   ├── team_comparator.py      # Comparateur d'équipes
│   ├── performance_history.py   # Historique de performance
│   ├── played_matches_filter.py # Filtre des matchs joués
│   └── ...                     # Autres modules
├── assets/                     # Ressources
│   ├── logo.svg                # Logo de l'application
│   └── styles.css              # Styles CSS
├── data/                       # Données persistantes
│   ├── notifications.json      # Notifications
│   ├── performance_history.json # Historique de performance
│   └── real_time_stats.json    # Statistiques en temps réel
└── exports/                    # Répertoire d'export
    ├── csv/                    # Fichiers CSV exportés
    ├── json/                   # Fichiers JSON exportés
    └── pdf/                    # Fichiers PDF exportés
```

## Instructions de Déploiement

### 1. Prérequis Système
- Python 3.8 ou supérieur
- Windows 10/11 (recommandé)
- Accès à Internet

### 2. Installation

1. **Créer un environnement virtuel** :
   ```bash
   python -m venv strick_env
   strick_env\Scripts\activate
   ```

2. **Installer les dépendances** :
   ```bash
   pip install -r requirements.txt
   ```

3. **Configuration** :
   - Copier `.env.example` en `.env`
   - Modifier les paramètres dans `.env` si nécessaire

### 3. Démarrage

- **Windows** : Double-cliquer sur `start.bat`
- **Ligne de commande** : `python main.py`

## Fonctionnalités Clés

### Analyse Automatique
- Mise à jour toutes les 3 minutes
- Analyse quotidienne à 8h30
- Données ESPN en temps réel

### Interface Graphique
- Tableau de bord futuriste
- Filtres avancés (date, heure, ligue)
- Visualisation colorée par confiance

### Export de Données
- CSV (compatible Excel)
- JSON (pour développeurs)
- PDF (rapports imprimables)
- Ouverture automatique des fichiers exportés

### Notifications
- Centre de notifications en temps réel
- Alertes pour matchs intéressants
- Historique des notifications

### Fonctionnalités Avancées
- Comparaison d'équipes
- Historique de performance
- Filtre automatique des matchs joués
- Support multi-formats d'export

## Maintenance

### Mise à Jour
- Remplacer les fichiers dans `modules/`
- Mettre à jour `requirements.txt` si nécessaire

### Sauvegarde
- Sauvegarder le répertoire `data/`
- Sauvegarder les exports importants

### Dépannage
- Vérifier `strick_analysis.log` pour les erreurs
- S'assurer que Chrome est installé (pour le scraping)