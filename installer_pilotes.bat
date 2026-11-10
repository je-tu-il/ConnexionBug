@echo off
setlocal EnableDelayedExpansion
title Installation des Pilotes Virtuels (Webcam & Audio) pour Teams

:: Vérifier si exécuté en administrateur
net session >nul 2>&1
if %errorlevel% neq 0 (
    echo ============================================================
    echo    Demande des droits administrateur pour l'installation...
    echo ============================================================
    powershell -Command "Start-Process cmd -ArgumentList '/c \"\"%~f0\"\"' -Verb RunAs"
    exit /b
)

cd /d "%~dp0"

echo ============================================================
echo   INSTALLATION DES PERIPHERIQUES VIRTUELS POUR TEAMS
echo ============================================================
echo.

echo 1/2. Enregistrement de la Camera Virtuelle (Unity Video Capture)...
regsvr32 /s "%~dp0drivers\unitycapture\UnityCaptureFilter64.dll"
regsvr32 /s "%~dp0drivers\unitycapture\UnityCaptureFilter32.dll"
echo    [OK] Camera virtuelle enregistree avec succes !
echo.

echo 2/2. Lancement de l'installateur du Cable Audio Virtuel (VB-Audio Cable)...
echo    Une fenetre VB-CABLE va s'ouvrir.
echo    Cliquez simplement sur 'Install Driver' puis 'OK'.
echo.
if exist "%~dp0drivers\vbcable\VBCABLE_Setup_x64.exe" (
    "%~dp0drivers\vbcable\VBCABLE_Setup_x64.exe"
    echo    [OK] Fin de l'etape VB-Audio Cable.
) else (
    echo    [!] Fichier VBCABLE_Setup_x64.exe introuvable.
)

echo.
echo ============================================================
echo   CONFIGURATION TERMINEE !
echo   - Camera virtuelle : "Unity Video Capture"
echo   - Micro virtuel : "CABLE Output (VB-Audio Virtual Cable)"
echo ============================================================
echo.
echo Appuyez sur une touche pour quitter.
pause >nul
