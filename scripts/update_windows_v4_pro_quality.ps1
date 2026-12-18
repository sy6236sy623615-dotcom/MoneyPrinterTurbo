# Upgrade professional captions and run only new acceptance checks.
param([switch]$Bench)
$ErrorActionPreference='Stop'
$base=Join-Path $env:LOCALAPPDATA 'MPT-ChatGPT'
$src=Join-Path $base 'source'
$python=Join-Path $base 'venv-runtime-noeditable\Scripts\python.exe'
if (!(Test-Path -LiteralPath $python)) { throw 'Existing V4 Python environment not found' }
$env:PYTHONUTF8='1'
$env:PYTHONIOENCODING='utf-8'
[Console]::OutputEncoding=New-Object System.Text.UTF8Encoding($false)
$log=Join-Path $base ('v4-pro-quality-'+(Get-Date -Format 'yyyyMMdd-HHmmss')+'.log')
Start-Transcript -Path $log | Out-Null
Push-Location $src
try {
    if ((& git remote get-url origin) -ne 'https://github.com/sy6236sy623615-dotcom/MoneyPrinterTurbo.git') { throw 'Unexpected repository' }
    if ((& git branch --show-current) -ne 'integration/chatgpt-free-local') { throw 'Unexpected branch' }
    if ((& git status --porcelain)) { throw 'Working tree not clean; no changes overwritten' }
    & git pull --ff-only origin integration/chatgpt-free-local
    if ($LASTEXITCODE -ne 0) { throw 'Git update failed' }
    & $python -X utf8 -m py_compile scripts/chatgpt_v4_caption_style.py scripts/chatgpt_v4_burn_subtitles.py scripts/chatgpt_v4_whisper_setup.py scripts/chatgpt_v4_subtitles.py scripts/chatgpt_v4_vision_cache.py scripts/chatgpt_v4_encoder_choice.py scripts/chatgpt_v4_integrated.py scripts/chatgpt_v4_advanced_ui.py scripts/chatgpt_v4_integrated_cli.py scripts/chatgpt_v4_pro_quality_acceptance.py
    if ($LASTEXITCODE -ne 0) { throw 'Syntax check failed' }
    $argv=@('-X','utf8','scripts/chatgpt_v4_pro_quality_acceptance.py')
    if ($Bench) { $argv+='--bench' }
    & $python @argv
    if ($LASTEXITCODE -ne 0) { throw 'Acceptance runner failed' }
    Write-Host 'Review each result in the report. Runner completion is not all-pass.'
    Write-Host "Log: $log"
} finally {
    Pop-Location
    Stop-Transcript | Out-Null
}
