@echo off
REM ==========================================================================
REM  QA20Batch web app launcher. Run setup.bat first. Browser opens auto.
REM  Window always pauses on exit so you can read errors.
REM ==========================================================================
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
  echo [error] .venv not found. Run setup.bat first.
  echo.
  pause
  exit /b 1
)

REM Web app port. Change this one value if 8850 is already in use.
set "PORT=8850"
set "PYTHONPATH=%~dp0;%PYTHONPATH%"
set "PYTHONIOENCODING=utf-8"

echo [run] Starting server... http://localhost:%PORT% will open shortly.
echo       (Close this window or press Ctrl+C to stop the server.)
echo.

start "" http://localhost:%PORT%

".venv\Scripts\python.exe" -m uvicorn app.main:app --host 127.0.0.1 --port %PORT% --reload --reload-dir app

echo.
echo [run] Server stopped. If there is a red error above, copy it and report it.
echo       (e.g. "address already in use" = port %PORT% busy; change PORT in run.bat)
pause
endlocal
