@echo off
title Desinstallation des Pilotes Virtuels

net session >nul 2>&1
if %errorlevel% neq 0 (
    powershell -Command "Start-Process cmd -ArgumentList '/c \"\"%~f0\"\"' -Verb RunAs"
    exit /b
)

cd /d "%~dp0"
echo Desenregistrement de la camera virtuelle...
regsvr32 /u /s "%~dp0drivers\unitycapture\UnityCaptureFilter64.dll"
regsvr32 /u /s "%~dp0drivers\unitycapture\UnityCaptureFilter32.dll"
echo Camera virtuelle desinstallee.
echo.
echo Pour desinstaller le cable audio, relancez VBCABLE_Setup_x64.exe et cliquez sur 'Remove Driver'.
pause
