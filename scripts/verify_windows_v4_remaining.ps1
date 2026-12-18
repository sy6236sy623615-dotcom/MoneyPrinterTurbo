# Run only outstanding V4 acceptance; no installation, no scheduling.
$ErrorActionPreference='Stop'
$base=Join-Path $env:LOCALAPPDATA 'MPT-ChatGPT'
$src=Join-Path $base 'source'
$python=Join-Path $base 'venv-runtime-noeditable\Scripts\python.exe'
$branch='integration/chatgpt-free-local'
$env:PYTHONUTF8='1'
$env:PYTHONIOENCODING='utf-8'
[Console]::OutputEncoding=New-Object System.Text.UTF8Encoding($false)
Push-Location $src
try {
    if ((& git remote get-url origin) -ne 'https://github.com/sy6236sy623615-dotcom/MoneyPrinterTurbo.git') { throw 'Unexpected repository' }
    if ((& git branch --show-current) -ne $branch) { throw 'Unexpected branch' }
    if ((& git status --porcelain)) { throw 'Working tree not clean; no changes overwritten' }
    & git pull --ff-only origin $branch
    if ($LASTEXITCODE -ne 0) { throw 'Git update failed' }
    & $python -X utf8 -m py_compile scripts/chatgpt_v4_remaining.py
    if ($LASTEXITCODE -ne 0) { throw 'Syntax check failed' }
    $desktop=[Environment]::GetFolderPath('Desktop')
    $link=Join-Path $desktop 'MPT V4 - Run ChatGPT Task.lnk'
    $runner=Join-Path $src 'scripts\run_windows_v4_task.ps1'
    if (Test-Path -LiteralPath $link) {
        $shell=New-Object -ComObject WScript.Shell
        $shortcut=$shell.CreateShortcut($link)
        if ((Test-Path -LiteralPath $shortcut.TargetPath) -and $shortcut.Arguments.Contains($runner) -and $shortcut.WorkingDirectory -eq $src) {
            Write-Host 'PASS: existing task shortcut configuration (not a click test)'
        } else { Write-Host 'PENDING: shortcut configuration differs' -ForegroundColor Yellow }
    } else { Write-Host 'PENDING: task shortcut not found' -ForegroundColor Yellow }
    & $python -X utf8 scripts/chatgpt_v4_remaining.py stock
    if ($LASTEXITCODE -ne 0) { Write-Host 'PENDING: stock check did not complete' -ForegroundColor Yellow }
    Write-Host 'Select the JSON task and real company product photos in the next dialogs. Cancel to skip.'
    & $runner -Verify
    Write-Host 'Review PIXABAY_MATCH and PRODUCT_RENDER results individually; cancellation is not a pass.'
} finally {
    Pop-Location
}
