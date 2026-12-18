# Stage 4 maintenance: reuse the verified Windows dependency-only environment.
$ErrorActionPreference = 'Stop'
$base = Join-Path $env:LOCALAPPDATA 'MPT-ChatGPT'
$src = Join-Path $base 'source'
$python = Join-Path $base 'venv-runtime-noeditable\Scripts\python.exe'
$repo = 'https://github.com/sy6236sy623615-dotcom/MoneyPrinterTurbo.git'
$branch = 'integration/chatgpt-free-local'
if (!(Test-Path $python) -or !(Test-Path (Join-Path $src '.git'))) { throw 'Stage 1 must be installed first.' }
$env:PYTHONUTF8 = '1'
$env:PYTHONIOENCODING = 'utf-8'
$log = Join-Path $base ('v4-maintenance-' + (Get-Date -Format 'yyyyMMdd-HHmmss') + '.log')
Start-Transcript -Path $log | Out-Null
Push-Location $src
try {
    $origin = & git remote get-url origin
    if ($LASTEXITCODE -ne 0 -or $origin -ne $repo) { throw 'Unexpected repository.' }
    $current = & git branch --show-current
    if ($LASTEXITCODE -ne 0 -or $current -ne $branch) { throw 'Unexpected branch.' }
    $changes = & git status --porcelain
    if ($LASTEXITCODE -ne 0 -or $changes) { throw 'Working tree is not clean. No files overwritten.' }
    & git pull --ff-only origin $branch
    if ($LASTEXITCODE -ne 0) { throw 'Git update failed.' }
    & $python -X utf8 -c "import streamlit, filelock, PIL, moviepy; print('PASS: installed dependencies')"
    if ($LASTEXITCODE -ne 0) { throw 'Dependency check failed.' }
    & $python -X utf8 -m py_compile scripts/chatgpt_stage4_ai.py scripts/chatgpt_stage4_job.py scripts/chatgpt_stage4_cli.py scripts/chatgpt_stage4_voice.py scripts/chatgpt_stage4_ui.py scripts/chatgpt_stage4_live.py scripts/chatgpt_v4_outro.py scripts/chatgpt_v4_offline_voice.py scripts/chatgpt_v4_maintenance_acceptance.py
    if ($LASTEXITCODE -ne 0) { throw 'Stage 4 syntax check failed.' }
    & $python -X utf8 'scripts/chatgpt_v4_maintenance_acceptance.py'
    if ($LASTEXITCODE -ne 0) { throw 'V4 maintenance acceptance failed. Review transcript and render.log.' }
    $ui = Join-Path $src 'scripts\chatgpt_stage4_ui.py'
    $desktop = [Environment]::GetFolderPath('Desktop')
    if (!(Test-Path $desktop)) { throw 'Windows desktop folder unavailable.' }
    $link = Join-Path $desktop 'MoneyPrinterTurbo PRO V4.lnk'
    $shell = New-Object -ComObject WScript.Shell
    $shortcut = $shell.CreateShortcut($link)
    $shortcut.TargetPath = $python
    $shortcut.Arguments = '-X utf8 -m streamlit run "' + $ui + '" --server.address=127.0.0.1 --server.port=8505 --server.headless=false --server.enableXsrfProtection=true --server.maxUploadSize=150 --browser.gatherUsageStats=false --theme.base=dark --theme.primaryColor=#D9B56B --theme.backgroundColor=#10151C --theme.secondaryBackgroundColor=#202A35 --theme.textColor=#F3F4F6'
    $shortcut.WorkingDirectory = $src
    $shortcut.Description = 'MoneyPrinterTurbo PRO V4 local video studio (localhost only)'
    $shortcut.Save()
    Write-Host "Desktop shortcut created: $link"
    $taskLink=Join-Path $desktop 'MPT V4 - Run ChatGPT Task.lnk'
    $taskShortcut=$shell.CreateShortcut($taskLink)
    $taskShortcut.TargetPath=Join-Path $PSHOME 'powershell.exe'
    $taskShortcut.Arguments='-NoProfile -STA -NoExit -ExecutionPolicy Bypass -File "'+(Join-Path $src 'scripts\run_windows_v4_task.ps1')+'"'
    $taskShortcut.WorkingDirectory=$src
    $taskShortcut.Description='Select approved JSON and actual local product media'
    $taskShortcut.Save()
    Write-Host "Local task shortcut created: $taskLink"
    Write-Host 'PASS: V4 maintenance baseline. Check OFFLINE_TW_MALE separately. Live stock matching and real product media require local input.'
    Write-Host "Log: $log"
} finally {
    Pop-Location
    Stop-Transcript | Out-Null
}
