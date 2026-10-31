@echo off
title Ativar Inicializacao com Windows - Servidor Robo
cd /d "%~dp0"
powershell -ExecutionPolicy Bypass -File .\ativar_inicializacao.ps1
echo.
pause
