# Installation de Strick Analysis

## Prérequis Système

- **Système d'exploitation** : Windows 10/11 (recommandé)
- **Python** : Version 3.8 ou supérieure
- **Navigateur** : Google Chrome (pour le scraping des données)
- **Connexion Internet** : Requise pour récupérer les données en temps réel

## Étapes d'Installation

### 1. Vérification de Python

Ouvrez l'invite de commande et tapez :
```bash
python --version
```

Si Python n'est pas installé, téléchargez-le depuis [python.org](https://www.python.org/downloads/)

### 2. Création de l'Environnement Virtuel (Recommandé)

```bash
python -m venv strick_env
strick_env\Scripts\activate
```

### 3. Installation des Dépendances

```bash
pip install -r requirements.txt
```

### 4. Configuration

1. Copiez le fichier `.env.example` en `.env` :
   ```bash
   copy .env.example .env
   ```

2. Ouvrez `.env` avec un éditeur de texte et configurez vos paramètres si nécessaire

### 5. Premier Démarrage

Double-cliquez sur `start.bat` ou exécutez :
```bash
python main.py
```

## Résolution des Problèmes

### Problèmes Courants

1. **Erreur "No module named tkinter"**
   - Solution : Installez Python avec Tkinter ou utilisez une distribution comme Anaconda

2. **ChromeDriver non trouvé**
   - Solution : Assurez-vous que Google Chrome est installé

3. **Permissions insuffisantes**
   - Solution : Exécutez l'invite de commande en tant qu'administrateur

### Logs et Débogage

Les logs de l'application sont disponibles dans :
- `strick_analysis.log` : Logs principaux
- `logs/` : Répertoire des logs détaillés

## Mise à Jour

Pour mettre à jour l'application :
1. Remplacez les fichiers dans le répertoire `modules/`
2. Exécutez `pip install -r requirements.txt` pour mettre à jour les dépendances

## Support

Pour toute question ou problème, consultez la documentation dans `README.md` ou contactez le support.