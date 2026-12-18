# Local V4 model deployment and independent live acceptance; no paid services.
param([switch]$InstallFreeModels)
$ErrorActionPreference='Stop'
$base=Join-Path $env:LOCALAPPDATA 'MPT-ChatGPT'
$src=Join-Path $base 'source'
$python=Join-Path $base 'venv-runtime-noeditable\Scripts\python.exe'
$env:PYTHONUTF8='1'
$env:PYTHONIOENCODING='utf-8'
[Console]::OutputEncoding=New-Object System.Text.UTF8Encoding($false)
$env:Path=[Environment]::GetEnvironmentVariable('Path','Machine')+';'+[Environment]::GetEnvironmentVariable('Path','User')+';'+$env:Path
$log=Join-Path $base ('v4-live-'+(Get-Date -Format 'yyyyMMdd-HHmmss')+'.log')
Start-Transcript -Path $log | Out-Null
Push-Location $src
try {
    if ((& git remote get-url origin) -ne 'https://github.com/sy6236sy623615-dotcom/MoneyPrinterTurbo.git') { throw 'Unexpected repository' }
    if ((& git branch --show-current) -ne 'integration/chatgpt-free-local') { throw 'Unexpected branch' }
    if ((& git status --porcelain)) { throw 'Working tree not clean; no changes overwritten' }
    & git pull --ff-only origin integration/chatgpt-free-local
    if ($LASTEXITCODE -ne 0) { throw 'Git update failed' }
    & $python -X utf8 -m py_compile scripts/chatgpt_v4_live_checks.py scripts/chatgpt_v4_scene_render.py scripts/chatgpt_v4_whisper_setup.py scripts/chatgpt_v4_subtitles.py scripts/chatgpt_v4_advanced_ui.py
    if ($LASTEXITCODE -ne 0) { throw 'Syntax check failed' }
    $ram=[Math]::Round((Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory/1GB,1)
    $disk=[Math]::Round((Get-Item $base).PSDrive.Free/1GB,1)
    Write-Host "HARDWARE_GATE RAM_GiB=$ram FREE_DISK_GiB=$disk"
    if ($InstallFreeModels) {
        if ($ram -ge 8 -and $disk -ge 10) {
            & $python -X utf8 scripts/chatgpt_v4_whisper_setup.py install $base
            if ($LASTEXITCODE -ne 0) { Write-Host 'WHISPER_INSTALL failed; existing V4 unchanged' -ForegroundColor Yellow }
        } else { Write-Host 'WHISPER_INSTALL skipped: hardware gate' -ForegroundColor Yellow }
        $disk=[Math]::Round((Get-Item $base).PSDrive.Free/1GB,1)
        $ollama=Get-Command ollama -ErrorAction SilentlyContinue
        # Conservative CPU-first gate. A separate Ollama model drive needs space too.
        $modelDir=$env:OLLAMA_MODELS
        if (!$modelDir) { $modelDir=Join-Path $HOME '.ollama\models' }
        $modelDrive=[IO.Path]::GetPathRoot($modelDir)
        $modelFree=0
        if ($modelDrive) {
            try { $modelFree=[Math]::Round((New-Object System.IO.DriveInfo($modelDrive)).AvailableFreeSpace/1GB,1) } catch {}
        }
        if ($ollama -and $ram -ge 24 -and $disk -ge 15 -and $modelFree -ge 15) {
            & ollama pull qwen2.5vl:7b
            if ($LASTEXITCODE -eq 0) {
                & ollama show --license qwen2.5vl:7b
                Write-Host 'VISION_MODEL downloaded; review displayed license before commercial use; live inference tested separately.'
            } else { Write-Host 'VISION_MODEL download failed' -ForegroundColor Yellow }
        } else { Write-Host 'VISION_MODEL skipped: conservative hardware/storage gate or Ollama unavailable' -ForegroundColor Yellow }
    }
    Write-Host 'GPT-SOVITS: upstream runtime and weights not automatically installed; release and licensing must be reviewed. Existing local port will be checked.'
    & $python -X utf8 scripts/chatgpt_v4_live_checks.py
    if ($LASTEXITCODE -ne 0) { throw 'Live check runner failed' }
    Write-Host 'Review every individual result; runner completion is not all-pass.'
    Write-Host "Log: $log"
} finally {
    Pop-Location
    Stop-Transcript | Out-Null
}
