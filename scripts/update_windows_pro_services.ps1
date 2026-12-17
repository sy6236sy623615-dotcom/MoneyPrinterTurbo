# Optional local AI setup + PRO update. No paid APIs or cloud model.
$ErrorActionPreference = 'Stop'
$base = Join-Path $env:LOCALAPPDATA 'MPT-ChatGPT'
$src = Join-Path $base 'source'
$python = Join-Path $base 'venv-runtime-noeditable\Scripts\python.exe'
$branch = 'integration/chatgpt-free-local'
if (!(Test-Path $python)) { throw 'Install verified Stage 1 first.' }
$env:PYTHONUTF8='1'
$env:PYTHONIOENCODING='utf-8'
$env:OLLAMA_HOST='127.0.0.1:11434'
$env:OLLAMA_NO_CLOUD='1'
$log=Join-Path $base ('pro-update-'+(Get-Date -Format 'yyyyMMdd-HHmmss')+'.log')
Start-Transcript -Path $log | Out-Null
Push-Location $src
try {
    $origin = & git remote get-url origin
    if ($LASTEXITCODE -ne 0 -or $origin -ne 'https://github.com/sy6236sy623615-dotcom/MoneyPrinterTurbo.git') { throw 'Unexpected source.' }
    $current = & git branch --show-current
    if ($LASTEXITCODE -ne 0 -or $current -ne $branch) { throw 'Unexpected branch.' }
    $changes = & git status --porcelain
    if ($LASTEXITCODE -ne 0 -or $changes) { throw 'Working tree not clean; refusing to overwrite.' }
    & git pull --ff-only origin $branch
    if ($LASTEXITCODE -ne 0) { throw 'Git update failed.' }
    & $python -X utf8 -m py_compile scripts/chatgpt_stage3_job.py scripts/chatgpt_stage3_sources.py scripts/chatgpt_stage3_ui.py scripts/chatgpt_stage3_acceptance.py scripts/chatgpt_live_acceptance.py
    if ($LASTEXITCODE -ne 0) { throw 'Python syntax check failed.' }
    Write-Host 'PASS: updated source syntax'
    try {
        $ram=(Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory
        $drive=(Get-Item $base).PSDrive
        if ($ram -lt 4GB -or $drive.Free -lt 5GB) { throw 'Need at least 4 GiB RAM and 5 GiB free disk for this small model.' }
        $cmd=Get-Command ollama -ErrorAction SilentlyContinue
        if (!$cmd) {
            $candidate=Join-Path $env:LOCALAPPDATA 'Programs\Ollama\ollama.exe'
            if (!(Test-Path $candidate)) {
                & winget install --id Ollama.Ollama --exact --source winget --accept-package-agreements --accept-source-agreements
                if ($LASTEXITCODE -ne 0) { throw 'Ollama installation failed.' }
            }
            $env:Path=[Environment]::GetEnvironmentVariable('Path','Machine')+';'+[Environment]::GetEnvironmentVariable('Path','User')+';'+$env:Path
            $cmd=Get-Command ollama -ErrorAction SilentlyContinue
            if ($cmd) { $ollama=$cmd.Source } elseif (Test-Path $candidate) { $ollama=$candidate } else { throw 'Ollama executable not found. Reopen PowerShell.' }
        } else { $ollama=$cmd.Source }
        try { Invoke-RestMethod 'http://127.0.0.1:11434/api/tags' -TimeoutSec 3 | Out-Null }
        catch {
            Start-Process -FilePath $ollama -ArgumentList 'serve' -WindowStyle Hidden
            $ready=$false
            for ($i=0; $i -lt 20; $i++) {
                Start-Sleep -Seconds 2
                try { Invoke-RestMethod 'http://127.0.0.1:11434/api/tags' -TimeoutSec 2 | Out-Null; $ready=$true; break } catch {}
            }
            if (!$ready) { throw 'Local Ollama service unavailable.' }
        }
        $models=Invoke-RestMethod 'http://127.0.0.1:11434/api/tags' -TimeoutSec 5
        if (!($models.models | Where-Object { $_.name -eq 'qwen2.5:1.5b' -and $_.size -gt 0 })) {
            & $ollama pull 'qwen2.5:1.5b'
            if ($LASTEXITCODE -ne 0) { throw 'Local model download failed.' }
        } else { Write-Host 'Reusing existing local Qwen model.' }
        & $python -X utf8 scripts/chatgpt_live_acceptance.py
        if ($LASTEXITCODE -ne 0) { throw 'Ollama generation test failed.' }
        Write-Host 'PASS: local Ollama model and script generation'
    } catch {
        Write-Host ('OLLAMA_PENDING: '+$_.Exception.Message) -ForegroundColor Yellow
    }
    & $python -X utf8 scripts/chatgpt_stage3_acceptance.py
    if ($LASTEXITCODE -ne 0) { throw 'Updated local render acceptance failed. See transcript and render.log.' }
    Write-Host 'PASS: updated local render; inspect each VOICE_CHECK separately.'
    Write-Host 'Open existing MoneyPrinterTurbo PRO desktop shortcut. Use the diagnostics tab to enter free stock API keys locally.'
} finally {
    Pop-Location
    Stop-Transcript | Out-Null
}
