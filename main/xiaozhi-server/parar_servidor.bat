@echo off
title Parar Servidor Robo Xiaozhi ESP32
echo ===================================================
echo     Parando Servidor Robo Xiaozhi ESP32...
echo ===================================================
powershell -Command "Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -like '*app.py*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }"
echo Servidor finalizado com sucesso!
timeout /t 3 >nul
