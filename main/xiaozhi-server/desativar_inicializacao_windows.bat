@echo off
title Desativar Inicializacao com Windows - Servidor Robo
echo ===================================================
echo   Removendo Servidor da Inicializacao do Windows
echo ===================================================

powershell -NoProfile -ExecutionPolicy Bypass -Command ^
    "$StartupFolder = [Environment]::GetFolderPath('Startup'); ^
     $ShortcutPath = Join-Path $StartupFolder 'ServidorRobo.lnk'; ^
     if (Test-Path $ShortcutPath) { ^
         Remove-Item -Path $ShortcutPath -Force; ^
         Write-Host '[OK] Inicializacao automatica removida com sucesso!' -ForegroundColor Yellow; ^
     } else { ^
         Write-Host '[INFO] O atalho nao estava presente na pasta de inicializacao.' -ForegroundColor Gray; ^
     }"

echo.
pause
