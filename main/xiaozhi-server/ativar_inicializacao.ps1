$WshShell = New-Object -ComObject WScript.Shell
$StartupFolder = [Environment]::GetFolderPath('Startup')
$ShortcutPath = Join-Path $StartupFolder 'ServidorRobo.lnk'
$Shortcut = $WshShell.CreateShortcut($ShortcutPath)
$Shortcut.TargetPath = "wscript.exe"
$Shortcut.Arguments = "`"D:\Documentos\Projetos\Robo\xiaozhi-esp32-server\main\xiaozhi-server\iniciar_servidor_silencioso.vbs`""
$Shortcut.WorkingDirectory = "D:\Documentos\Projetos\Robo\xiaozhi-esp32-server\main\xiaozhi-server"
$Shortcut.Description = "Inicializacao Automatica do Servidor Robo Xiaozhi"
$Shortcut.Save()

if (Test-Path $ShortcutPath) {
    Write-Host "[OK] Inicializacao automatica configurada com sucesso em: $ShortcutPath" -ForegroundColor Green
} else {
    Write-Host "[ERRO] Falha ao criar o atalho." -ForegroundColor Red
}
