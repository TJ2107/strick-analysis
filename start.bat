@echo off
title Strick Analysis - Football Betting Predictor
echo ========================================
echo   STRICK ANALYSIS V1.2 - DÉMARRAGE
echo ========================================
echo.

REM Vérifier si l'environnement virtuel existe
if exist "strick_env\Scripts\activate.bat" (
    echo Activation de l'environnement virtuel...
    call strick_env\Scripts\activate.bat
) else (
    echo Environnement virtuel non trouvé, utilisation de Python système
    echo Si vous rencontrez des erreurs, veuillez créer un environnement virtuel:
    echo python -m venv strick_env
    echo.
)

REM Vérifier si les dépendances sont installées
REM Installer automatiquement les dépendances listées dans requirements.txt (une seule fois)
set "DEPS_MARKER=%~dp0.deps_installed"
if exist "%DEPS_MARKER%" (
    echo Dépendances déjà installées (marqueur trouvé).
) else (
    echo Installation des dépendances depuis requirements.txt (cela peut prendre quelques minutes)...
    python -m pip install --upgrade pip
    python -m pip install -r requirements.txt
    if errorlevel 1 (
        echo Erreur lors de l'installation des dépendances. Exécution interrompue.
        pause
        exit /b 1
    )
    rem créer un fichier marqueur pour éviter réinstallations futures
    echo Installed > "%DEPS_MARKER%"
)

REM Vérifier que Tkinter est disponible
python -c "import tkinter" >nul 2>&1
if errorlevel 1 (
    echo Erreur: Tkinter non disponible. Veuillez installer Python avec Tkinter.
    pause
    exit /b 1
)

REM Démarrer l'application
echo Démarrage de Strick Analysis...
echo.
REM Run CSV migration script to ensure data/ CSV exists (will backup/move existing files or create an empty CSV)
echo Vérification/migration du fichier CSV des résultats...
python .\scripts\migrate_csv.py --force-create

echo Lancement de l'application principale...
python main.py

REM En cas d'erreur, garder la fenêtre ouverte
if errorlevel 1 (
    echo.
    echo Une erreur s'est produite lors du démarrage.
    echo Veuillez vérifier le fichier strick_analysis.log pour plus de détails.
    pause
)