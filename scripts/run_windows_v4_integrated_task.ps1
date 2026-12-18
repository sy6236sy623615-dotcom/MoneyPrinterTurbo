# Local interactive launcher for the new integrated engine, not a remote listener.
param([string]$TaskPath)
$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Windows.Forms
$base=Join-Path $env:LOCALAPPDATA 'MPT-ChatGPT'
$src=Join-Path $base 'source'
$python=Join-Path $base 'venv-runtime-noeditable\Scripts\python.exe'
$env:PYTHONUTF8='1'
$env:PYTHONIOENCODING='utf-8'
[Console]::OutputEncoding=New-Object System.Text.UTF8Encoding($false)
if (!$TaskPath) {
    $d=New-Object System.Windows.Forms.OpenFileDialog
    $d.Title='Select enterprise JSON from ChatGPT'
    $d.Filter='JSON (*.json)|*.json'
    if ($d.ShowDialog() -ne 'OK') { return }
    $TaskPath=$d.FileName
}
$file=Get-Item -LiteralPath $TaskPath
if ($file.PSIsContainer -or $file.Length -gt 20000 -or $file.Extension -ne '.json') { throw 'Invalid task file' }
$raw=[IO.File]::ReadAllText($file.FullName,[Text.Encoding]::UTF8)
$q=$raw | ConvertFrom-Json
$names=@($q.PSObject.Properties.Name)
if (@('script','topic','aspect' | Where-Object {$_ -notin $names}).Count -ne 0 -or @($names | Where-Object {$_ -notin @('script','topic','aspect','caption_style','encoder_mode')}).Count -ne 0) { throw 'Invalid task fields' }
$d=New-Object System.Windows.Forms.OpenFileDialog
$d.Title='Select 1-8 approved product images or videos'
$d.Filter='Media|*.jpg;*.jpeg;*.png;*.webp;*.mp4;*.mov;*.avi;*.mkv'
$d.Multiselect=$true
if ($d.ShowDialog() -ne 'OK') { return }
$media=$d.FileNames
if ($media.Count -gt 8) { throw 'Maximum 8 assets' }
$d=New-Object System.Windows.Forms.OpenFileDialog
$d.Title='Select your approved narration, 1-56 seconds'
$d.Filter='Audio|*.wav;*.mp3;*.m4a;*.aac;*.flac;*.ogg'
if ($d.ShowDialog() -ne 'OK') { return }
$voice=$d.FileName
$prompt=$raw+[Environment]::NewLine+($media -join [Environment]::NewLine)+[Environment]::NewLine+$voice+[Environment]::NewLine+'Confirm media and voice rights, and run local AI?'
if ([System.Windows.Forms.MessageBox]::Show($prompt,'MPT V4 Integrated','YesNo','Question') -ne 'Yes') { return }
$argv=@('-X','utf8','scripts/chatgpt_v4_integrated_cli.py','--request',$file.FullName,'--narration',$voice)
foreach ($m in $media) {$argv+=@('--material',$m)}
$argv+='--approve'
Push-Location $src
try {
    & $python @argv
    if ($LASTEXITCODE -ne 0) { throw 'Integrated job failed; review report' }
} finally { Pop-Location }
