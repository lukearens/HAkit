@echo off
rem Acty Flare Studio - double-click to start. Opens in your web browser.
cd /d "%~dp0"
set PY=
where py >nul 2>nul && set PY=py
if not defined PY where python >nul 2>nul && set PY=python
if not defined PY (
  echo Python 3 was not found. Install it from https://www.python.org/downloads/ ^(tick "Add python.exe to PATH"^) and try again.
  pause
  exit /b 1
)
%PY% -c "import numpy, manifold3d" >nul 2>nul || (
  echo Installing what the app needs ^(first start only^)...
  %PY% -m pip install --user -r requirements.txt || (echo Could not install the packages. & pause & exit /b 1)
)
echo Starting Acty Flare Studio - keep this window open while you use it.
%PY% app.py
if errorlevel 1 pause
