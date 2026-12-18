# Update only new integrated modules, no downloads or dependency installation.
param([switch]$CommonsLive)
$ErrorActionPreference='Stop'
$base=Join-Path $env:LOCALAPPDATA 'MPT-ChatGPT'
$src=Join-Path $base 'source'
$python=Join-Path $base 'venv-runtime-noeditable\Scripts\python.exe'
$env:PYTHONUTF8='1'
$env:PYTHONIOENCODING='utf-8'
[Console]::OutputEncoding=New-Object System.Text.UTF8Encoding($false)
$log=Join-Path $base ('v4-integrated-'+(Get-Date -Format 'yyyyMMdd-HHmmss')+'.log')
Start-Transcript -Path $log | Out-Null
Push-Location $src
try {
    if ((& git remote get-url origin) -ne 'https://github.com/sy6236sy623615-dotcom/MoneyPrinterTurbo.git') {throw 'Unexpected repository'}
    if ((& git branch --show-current) -ne 'integration/chatgpt-free-local') {throw 'Unexpected branch'}
    if ((& git status --porcelain)) {throw 'Working tree not clean; no changes overwritten'}
    & git pull --ff-only origin integration/chatgpt-free-local
    if ($LASTEXITCODE -ne 0) {throw 'Git update failed'}
    & $python -X utf8 -m py_compile scripts/chatgpt_v4_integrated.py scripts/chatgpt_v4_integrated_cli.py scripts/chatgpt_v4_integrated_acceptance.py scripts/chatgpt_v4_scene_render.py scripts/chatgpt_v4_advanced_ui.py
    if ($LASTEXITCODE -ne 0) {throw 'Syntax check failed'}
    $shell=New-Object -ComObject WScript.Shell
    $desktop=[Environment]::GetFolderPath('Desktop')
    $link=Join-Path $desktop 'MPT V4 - Integrated Task.lnk'
    $runner=Join-Path $src 'scripts\run_windows_v4_integrated_task.ps1'
    $shortcut=$shell.CreateShortcut($link)
    $shortcut.TargetPath=Join-Path $PSHOME 'powershell.exe'
    $shortcut.Arguments='-NoProfile -STA -NoExit -ExecutionPolicy Bypass -File "'+$runner+'"'
    $shortcut.WorkingDirectory=$src
    $shortcut.Description='Approved local enterprise JSON, media and narration'
    $shortcut.Save()
    Write-Host 'Integrated shortcut configured (not a click test). Existing shortcuts unchanged.'
    $argv=@('-X','utf8','scripts/chatgpt_v4_integrated_acceptance.py')
    if ($CommonsLive) {$argv+='--commons-live'}
    & $python @argv
    if ($LASTEXITCODE -ne 0) {throw 'Integrated acceptance runner failed'}
    Write-Host 'Check INTEGRATED_LIVE, NVENC and COMMONS statuses individually.'
    Write-Host "Log: $log"
} finally {
    Pop-Location
    Stop-Transcript | Out-Null
}
