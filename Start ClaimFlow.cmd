@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  py -3.14 -m venv .venv || goto fail
)
if not exist ".venv\ready" (
  .venv\Scripts\python.exe -m pip install -r requirements.txt || goto fail
  echo OK>.venv\ready
)
echo Open http://127.0.0.1:8765 in a browser. Press Ctrl+C to stop.
.venv\Scripts\python.exe -m uvicorn claims.api:app --host 127.0.0.1 --port 8765
if errorlevel 1 goto fail
exit /b 0
:fail
echo Setup or launch failed. Check Python 3.14, port 8765 and package access.
pause
exit /b 1
