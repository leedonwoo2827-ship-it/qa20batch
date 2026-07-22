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
echo ==========================================================================
echo  [check] ChatGPT answer generation needs the OpenAI Codex CLI.
echo ==========================================================================
where codex >nul 2>nul
if %errorlevel%==0 goto CODEX_OK
echo  [!] codex CLI was NOT found on this PC.
echo      Answer generation will NOT work until you install and log in:
echo        1) Install Node.js         : https://nodejs.org  (LTS)
echo        2) Install codex CLI       : npm i -g @openai/codex
echo        3) Log in with ChatGPT     : codex login
echo      (No API key needed - just your ChatGPT account.)
goto CODEX_DONE
:CODEX_OK
echo  [ok] codex CLI found. If you have not logged in yet, run:  codex login
:CODEX_DONE
echo.
echo [setup] Done! Now run run.bat
pause
endlocal
