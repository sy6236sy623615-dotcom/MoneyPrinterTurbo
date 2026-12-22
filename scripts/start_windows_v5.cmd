@echo off
setlocal
cd /d "%~dp0.."
set "PY=..\venv-runtime-noeditable\Scripts\python.exe"
if not exist "%PY%" exit /b 1
powershell.exe -NoProfile -Command "try {if ((Invoke-RestMethod http://127.0.0.1:18647/_stcore/health -TimeoutSec 2) -eq 'ok'){exit 0}}catch{};exit 1"
if not errorlevel 1 (
  start "" "http://127.0.0.1:18647"
  exit /b 0
)
"%PY%" -X utf8 -m streamlit run scripts/chatgpt_v5_studio.py --server.address 127.0.0.1 --server.port 18647 --server.headless false --browser.serverAddress 127.0.0.1 --browser.gatherUsageStats false --theme.base dark --theme.primaryColor "#DAB570" --theme.backgroundColor "#101114" --theme.secondaryBackgroundColor "#1C1E24" --theme.textColor "#F1EFEA"
