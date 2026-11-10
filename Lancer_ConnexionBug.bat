@echo off
cd /d "%~dp0"
title Teams Bad Connection Simulator

echo ============================================================
echo   DEMARRAGE DU SIMULATEUR DE MAUVAISE CONNEXION TEAMS
echo ============================================================
echo.

python app.py
if %errorlevel% neq 0 (
    echo.
    echo [ERREUR] Impossible de lancer l'application.
    echo Verifiez que Python est bien installe.
    pause
)
