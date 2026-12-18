# Start an already extracted, reviewed official GPT-SoVITS Windows distribution.
# This does not download or install unverified executable files or model weights.
param([string]$PackageRoot=(Join-Path $env:LOCALAPPDATA 'MPT-ChatGPT\optional-ai\GPT-SoVITS'),[switch]$ReviewedLicenses)
$ErrorActionPreference='Stop'
if (!$ReviewedLicenses) { throw 'Review official runtime and model licenses before starting. Use -ReviewedLicenses only after review.' }
if (!(Test-Path -LiteralPath $PackageRoot -PathType Container)) { throw 'Reviewed local package not found. Extract the official Windows package into the optional-ai directory first.' }
$PackageRoot=(Resolve-Path -LiteralPath $PackageRoot).Path
$entry=Join-Path $PackageRoot 'api_v2.py'
$cfg=Join-Path $PackageRoot 'GPT_SoVITS\configs\tts_infer.yaml'
if (!(Test-Path -LiteralPath $entry) -or !(Test-Path -LiteralPath $cfg)) { throw 'Expected api_v2.py and v2 inference config not found' }
$python=@((Join-Path $PackageRoot 'runtime\python.exe'),(Join-Path $PackageRoot '.venv\Scripts\python.exe'),(Join-Path $PackageRoot 'venv\Scripts\python.exe')) | Where-Object {Test-Path -LiteralPath $_ -PathType Leaf} | Select-Object -First 1
if (!$python) { throw 'Separate GPT-SoVITS Python runtime not found; no changes made to V4' }
if (Get-NetTCPConnection -LocalPort 9880 -State Listen -ErrorAction SilentlyContinue) { throw 'Port 9880 is already in use; verify the existing service first' }
$env:PYTHONUTF8='1'
$env:PYTHONIOENCODING='utf-8'
$env:HF_HUB_OFFLINE='1'
$env:TRANSFORMERS_OFFLINE='1'
Push-Location $PackageRoot
try {
    & $python -X utf8 -c "import torch; print('CUDA available:',torch.cuda.is_available()); print('Device:',torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'CPU')"
    if ($LASTEXITCODE -ne 0) { throw 'GPT-SoVITS runtime check failed' }
    Write-Host 'Starting reviewed local GPT-SoVITS API only on 127.0.0.1:9880. Actual synthesis is a separate check.'
    & $python -X utf8 $entry -a 127.0.0.1 -p 9880 -c $cfg
    if ($LASTEXITCODE -ne 0) { throw 'GPT-SoVITS API exited with an error' }
} finally { Pop-Location }
