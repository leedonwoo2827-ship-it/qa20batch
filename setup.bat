@echo off
REM ==========================================================================
REM  QA20Batch first-time setup: create .venv + install dependencies.
REM  Run this once.
REM ==========================================================================
setlocal
cd /d "%~dp0"

where py >nul 2>nul
if %errorlevel%==0 (set "PY=py -3") else (set "PY=python")

if not exist ".venv\Scripts\python.exe" (
  echo [setup] Creating virtual environment .venv ...
  %PY% -m venv .venv
  if errorlevel 1 (
    echo [error] venv creation failed. Make sure Python 3.11+ is installed.
    pause
    exit /b 1
  )
)

echo [setup] Installing dependencies ...
".venv\Scripts\python.exe" -m pip install --upgrade pip
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 (
  echo [error] dependency install failed. See error above.
  pause
  exit /b 1
)

echo.
echo [setup] Done! Now run run.bat
echo         (To use ChatGPT answer generation, run "codex login" once in a terminal.)
pause
endlocal
