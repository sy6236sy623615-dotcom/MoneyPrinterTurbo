# V4 advanced workbench update; existing environment only, no model installs.
$ErrorActionPreference='Stop'
$base=Join-Path $env:LOCALAPPDATA 'MPT-ChatGPT'
$src=Join-Path $base 'source'
$python=Join-Path $base 'venv-runtime-noeditable\Scripts\python.exe'
$env:PYTHONUTF8='1'
$env:PYTHONIOENCODING='utf-8'
[Console]::OutputEncoding=New-Object System.Text.UTF8Encoding($false)
$log=Join-Path $base ('v4-advanced-'+(Get-Date -Format 'yyyyMMdd-HHmmss')+'.log')
Start-Transcript -Path $log | Out-Null
Push-Location $src
try {
    if ((& git remote get-url origin) -ne 'https://github.com/sy6236sy623615-dotcom/MoneyPrinterTurbo.git') { throw 'Unexpected repository' }
    if ((& git branch --show-current) -ne 'integration/chatgpt-free-local') { throw 'Unexpected branch' }
    if ((& git status --porcelain)) { throw 'Working tree not clean; no changes overwritten' }
    & git pull --ff-only origin integration/chatgpt-free-local
    if ($LASTEXITCODE -ne 0) { throw 'Git update failed' }
    & $python -X utf8 -m py_compile scripts/chatgpt_v4_commons.py scripts/chatgpt_v4_storyboard.py scripts/chatgpt_v4_subtitles.py scripts/chatgpt_v4_voice_profile.py scripts/chatgpt_v4_intro.py scripts/chatgpt_v4_advanced_ui.py scripts/chatgpt_stage4_job.py scripts/chatgpt_stage4_cli.py scripts/chatgpt_stage4_ui.py scripts/chatgpt_v4_advanced_acceptance.py
    if ($LASTEXITCODE -ne 0) { throw 'Syntax check failed' }
    & $python -X utf8 scripts/chatgpt_v4_advanced_acceptance.py
    if ($LASTEXITCODE -ne 0) { throw 'Advanced acceptance failed' }
    Write-Host 'PASS: advanced baseline. Restart existing PRO V4 shortcut. Open AI advanced tab.'
    Write-Host "Log: $log"
} finally {
    Pop-Location
    Stop-Transcript | Out-Null
}
