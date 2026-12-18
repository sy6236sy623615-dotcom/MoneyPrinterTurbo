# Targeted V4 upgrade; reuse existing installation.
$ErrorActionPreference='Stop'
$base=Join-Path $env:LOCALAPPDATA 'MPT-ChatGPT'
$src=Join-Path $base 'source'
$python=Join-Path $base 'venv-runtime-noeditable\Scripts\python.exe'
$branch='integration/chatgpt-free-local'
if (!(Test-Path $python)) { throw 'Existing V4 environment not found' }
$env:PYTHONUTF8='1'
$env:PYTHONIOENCODING='utf-8'
[Console]::OutputEncoding=New-Object System.Text.UTF8Encoding($false)
$log=Join-Path $base ('v4-upgrade-'+(Get-Date -Format 'yyyyMMdd-HHmmss')+'.log')
Start-Transcript -Path $log | Out-Null
Push-Location $src
try {
    if ((& git remote get-url origin) -ne 'https://github.com/sy6236sy623615-dotcom/MoneyPrinterTurbo.git') { throw 'Unexpected repository' }
    if ((& git branch --show-current) -ne $branch) { throw 'Unexpected branch' }
    if ((& git status --porcelain)) { throw 'Working tree not clean; no changes overwritten' }
    & git pull --ff-only origin $branch
    if ($LASTEXITCODE -ne 0) { throw 'Git update failed' }
    & $python -X utf8 -m py_compile scripts/chatgpt_stage3_sources.py scripts/chatgpt_stage4_ai.py scripts/chatgpt_stage4_job.py scripts/chatgpt_stage4_ui.py scripts/chatgpt_stage4_live.py scripts/chatgpt_v4_perf.py scripts/chatgpt_v4_voice_readiness.py scripts/chatgpt_v4_audio.py scripts/chatgpt_v4_upgrade_acceptance.py
    if ($LASTEXITCODE -ne 0) { throw 'Syntax check failed' }
    & $python -X utf8 scripts/chatgpt_v4_upgrade_acceptance.py
    if ($LASTEXITCODE -ne 0) { throw 'Upgrade baseline acceptance failed' }
    $desktop=[Environment]::GetFolderPath('Desktop')
    $shell=New-Object -ComObject WScript.Shell
    $link=Join-Path $desktop 'MPT V4 - Run ChatGPT Task.lnk'
    $runner=Join-Path $src 'scripts\run_windows_v4_task.ps1'
    $shortcut=$shell.CreateShortcut($link)
    $shortcut.TargetPath=Join-Path $PSHOME 'powershell.exe'
    $shortcut.Arguments='-NoProfile -STA -NoExit -ExecutionPolicy Bypass -File "'+$runner+'" -Verify'
    $shortcut.WorkingDirectory=$src
    $shortcut.Description='Approved local JSON task and full output validation'
    $shortcut.Save()
    Write-Host 'PASS: updated task shortcut; explicit JSON path accepted. No public listener.'
    Write-Host "Log: $log"
} finally {
    Pop-Location
    Stop-Transcript | Out-Null
}
Write-Host 'Optional live stock acceptance (hidden key prompt, outside transcript):'
& $python -X utf8 (Join-Path $src 'scripts\chatgpt_v4_remaining.py') stock
