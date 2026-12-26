@echo off
setlocal
title Control Room
cd /d "%~dp0"
set "PYTHONUTF8=1"
set "PY="
py -3 -c "import sys; sys.exit(sys.version_info < (3, 9))" >nul 2>nul && set "PY=py -3"
if not defined PY python -c "import sys; sys.exit(sys.version_info < (3, 9))" >nul 2>nul && set "PY=python"
if not defined PY (
  echo.
  echo   Control Room needs Python 3.9 or newer, and it isn't on this PC yet.
  echo   Get it from https://www.python.org/downloads/ and tick "Add python.exe to PATH".
  echo   Then double-click this file again.
  echo.
  pause
  exit /b 1
)
%PY% -m controlroom
if errorlevel 1 (
  echo.
  echo   Control Room stopped because of a problem. The lines above say what happened.
  echo.
  pause
)
