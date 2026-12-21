@echo off
title Installation de Strick Analysis
echo ========================================
echo   INSTALLATION DE STRICK ANALYSIS
echo ========================================
echo.

echo Création de l'environnement virtuel...
python -m venv strick_env
if errorlevel 1 (
    echo Erreur lors de la création de l'environnement virtuel
    pause
    exit /b 1
)

echo Activation de l'environnement virtuel...
call strick_env\Scripts\activate.bat

echo Installation des dépendances...
pip install -r requirements.txt
if errorlevel 1 (
    echo Erreur lors de l'installation des dépendances
    pause
    exit /b 1
)

echo.
echo Installation terminée avec succès !
echo.
echo Pour démarrer l'application, double-cliquez sur start.bat
echo ou exécutez: python main.py
echo.
pause
