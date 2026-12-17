# Install and test MoneyPrinterTurbo on Windows without paid services.
# Run as the normal Windows user, not administrator.
$ErrorActionPreference = 'Stop'
$repo = 'https://github.com/sy6236sy623615-dotcom/MoneyPrinterTurbo.git'
$branch = 'integration/chatgpt-free-local'
$base = Join-Path $env:LOCALAPPDATA 'MPT-ChatGPT'
$checkout = Join-Path $base 'source'
$run = Join-Path $base ('acceptance-' + (Get-Date -Format 'yyyyMMdd-HHmmss'))
New-Item -ItemType Directory -Force -Path $run | Out-Null
$log = Join-Path $run 'acceptance.log'
function Invoke-Checked([string]$program, [string[]]$arguments) {
    & $program @arguments
    if ($LASTEXITCODE -ne 0) { throw "$program failed (exit $LASTEXITCODE)" }
}
function Refresh-Path {
    $env:Path = [Environment]::GetEnvironmentVariable('Path','Machine') + ';' + [Environment]::GetEnvironmentVariable('Path','User') + ';' + $env:Path
}
function Require-Tool([string]$name, [string]$package) {
    if (-not (Get-Command $name -ErrorAction SilentlyContinue)) {
        if (-not (Get-Command winget -ErrorAction SilentlyContinue)) { throw "Install $name from its official source; winget unavailable." }
        Invoke-Checked 'winget' @('install','--id',$package,'--exact','--source','winget','--accept-package-agreements','--accept-source-agreements')
        Refresh-Path
        if (-not (Get-Command $name -ErrorAction SilentlyContinue)) { throw "$name not on PATH. Reopen PowerShell and rerun." }
    }
}
$oldHome = $env:MPT_HOME
$oldProjectEnv = $env:UV_PROJECT_ENVIRONMENT
$oldUtf8 = $env:PYTHONUTF8
$oldIoEncoding = $env:PYTHONIOENCODING
$entered = $false
Start-Transcript -Path $log | Out-Null
try {
    # Python 3.11 reads .pth files with the locale encoding. On zh-TW Windows,
    # UTF-8 paths in editable-install .pth files can fail under CP950.
    $env:PYTHONUTF8 = '1'
    $env:PYTHONIOENCODING = 'utf-8'
    Write-Host 'Python UTF-8 mode enabled for this installation session.'
    Require-Tool 'git' 'Git.Git'
    Require-Tool 'uv' 'astral-sh.uv'
    if (-not (Test-Path $checkout)) {
        Invoke-Checked 'git' @('clone','--depth','1','--single-branch','--branch',$branch,$repo,$checkout)
    }
    Push-Location $checkout
    $entered = $true
    $origin = (& git remote get-url origin)
    if ($LASTEXITCODE -ne 0 -or $origin -ne $repo) { throw 'Existing source directory is not the intended repository.' }
    $current = (& git branch --show-current)
    if ($LASTEXITCODE -ne 0 -or $current -ne $branch) { throw 'Wrong branch; existing checkout left unchanged.' }
    $changes = (& git status --porcelain)
    if ($LASTEXITCODE -ne 0 -or $changes) { throw 'Existing checkout has changes; refusing to overwrite.' }
    Invoke-Checked 'git' @('pull','--ff-only','origin',$branch)
    Invoke-Checked 'git' @('rev-parse','HEAD')
    $env:MPT_HOME = $run
    # Keep the old .venv intact. Avoid editable project .pth files containing non-ASCII paths.
    $env:UV_PROJECT_ENVIRONMENT = Join-Path $base 'venv-runtime-noeditable'
    Write-Host 'Installing locked dependencies in a separate non-editable environment.'
    Invoke-Checked 'uv' @('sync','--frozen','--python','3.11','--no-install-project','--no-dev')
    $pythonExe = Join-Path $env:UV_PROJECT_ENVIRONMENT 'Scripts\python.exe'
    Invoke-Checked $pythonExe @('-X','utf8','-c','import sys; assert sys.flags.utf8_mode == 1; print(sys.version); print(sys.getfilesystemencoding())')
    Write-Host 'TEST 1: silent local MP4'
    Invoke-Checked $pythonExe @('-X','utf8','scripts/chatgpt_smoke_test.py')
    Write-Host 'TEST 2: Edge TTS + subtitle + 1080p MP4'
    Invoke-Checked $pythonExe @('-X','utf8','scripts/chatgpt_smoke_test.py','--voice')
    Write-Host "PASS: automated tests. Review visual subtitles and narration manually. Files: $run"
} catch {
    Write-Host "FAILED: $($_.Exception.Message)" -ForegroundColor Red
    Write-Host "Log: $log"
    throw
} finally {
    if ($entered) { Pop-Location }
    $env:MPT_HOME = $oldHome
    $env:UV_PROJECT_ENVIRONMENT = $oldProjectEnv
    $env:PYTHONUTF8 = $oldUtf8
    $env:PYTHONIOENCODING = $oldIoEncoding
    Stop-Transcript | Out-Null
}
