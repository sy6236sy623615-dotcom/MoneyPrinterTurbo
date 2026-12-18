@echo off
setlocal
cd /d "%~dp0.."
set "PY=..\venv-runtime-noeditable\Scripts\python.exe"
if not exist "%PY%" (
  echo V4 local Python runtime missing.
  pause
  exit /b 1
)
powershell.exe -NoProfile -Command "try { if ((Invoke-RestMethod http://127.0.0.1:18646/_stcore/health -TimeoutSec 2) -eq 'ok') {exit 0} } catch {} exit 1"
if not errorlevel 1 (
  start "" "http://127.0.0.1:18646"
  exit /b 0
)
"%PY%" -X utf8 -m streamlit run scripts/chatgpt_stage4_ui.py --server.address 127.0.0.1 --server.port 18646 --server.headless false --browser.serverAddress 127.0.0.1 --browser.gatherUsageStats false
if errorlevel 1 pause
