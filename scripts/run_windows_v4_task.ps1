# Local job runner: file selection and explicit consent, no remote service.
param([Parameter(Position=0)][string]$TaskPath,[switch]$Verify)
$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Windows.Forms
$base=Join-Path $env:LOCALAPPDATA 'MPT-ChatGPT'
$src=Join-Path $base 'source'
$python=Join-Path $base 'venv-runtime-noeditable\Scripts\python.exe'
$env:PYTHONUTF8='1'
$env:PYTHONIOENCODING='utf-8'
[Console]::OutputEncoding=New-Object System.Text.UTF8Encoding($false)
if (!$TaskPath) {
    $job=New-Object System.Windows.Forms.OpenFileDialog
    $job.Title='Select ChatGPT JSON task'
    $job.Filter='JSON (*.json)|*.json'
    if ($job.ShowDialog() -ne [System.Windows.Forms.DialogResult]::OK) { return }
    $TaskPath=$job.FileName
}
$task=Get-Item -LiteralPath $TaskPath
if ($task.PSIsContainer -or $task.Extension -ne '.json' -or $task.Length -gt 20000) { throw 'Invalid JSON task file' }
$TaskPath=$task.FullName
Push-Location $src
try {
    $preview=& $python -X utf8 -c "import sys,json;from pathlib import Path;sys.path.insert(0,'scripts');from chatgpt_stage4_job import parse_job;print(json.dumps(parse_job(Path(sys.argv[1]).read_text(encoding='utf-8-sig')),ensure_ascii=False,indent=2))" $TaskPath
    if ($LASTEXITCODE -ne 0) { throw 'Invalid job JSON' }
    $assets=New-Object System.Windows.Forms.OpenFileDialog
    $assets.Title='Select actual local product photos or videos'
    $assets.Filter='Media|*.jpg;*.jpeg;*.png;*.webp;*.mp4;*.mov;*.avi;*.mkv'
    $assets.Multiselect=$true
    if ($assets.ShowDialog() -ne [System.Windows.Forms.DialogResult]::OK) { return }
    if ($assets.FileNames.Count -gt 12) { throw 'Maximum 12 assets' }
    $confirm="Task settings:" + [Environment]::NewLine + ($preview -join [Environment]::NewLine) + [Environment]::NewLine + "Files:" + [Environment]::NewLine + ($assets.FileNames -join [Environment]::NewLine) + [Environment]::NewLine + "Confirm rights and optional Edge TTS text transmission. Run locally?"
    if ([System.Windows.Forms.MessageBox]::Show($confirm,'MoneyPrinterTurbo PRO V4','YesNo','Question') -ne [System.Windows.Forms.DialogResult]::Yes) { return }
    $argv=@('-X','utf8','scripts/chatgpt_stage4_cli.py','--request',$TaskPath)
    foreach ($asset in $assets.FileNames) { $argv+=@('--material',$asset) }
    $argv+='--approve'
    if ($Verify) {
        $result=$null
        & $python @argv | ForEach-Object {
            Write-Host $_
            try { $event=$_ | ConvertFrom-Json -ErrorAction Stop; if ($event.status -eq 'passed' -and $event.file) { $result=$event.file } } catch {}
        }
        if ($LASTEXITCODE -ne 0 -or !$result) { throw 'Local render failed; review console and render.log' }
        & $python -X utf8 scripts/chatgpt_v4_remaining.py product --video $result
        if ($LASTEXITCODE -ne 0) { throw 'Product decode acceptance failed' }
    } else {
        & $python @argv
        if ($LASTEXITCODE -ne 0) { throw 'Local render failed; review console and render.log' }
    }
    Write-Host 'PASS: local task completed; output path above.'
} finally {
    Pop-Location
}
