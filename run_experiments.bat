@echo off
REM Proposal E1-E4 evaluation suite.
REM   run_experiments.bat              full presets (all E1-E4)
REM   run_experiments.bat smoke        short CI / smoke mode
REM   run_experiments.bat --smoke -e e1
REM Extra args are forwarded to ``python -m experiments``.

setlocal EnableExtensions
cd /d "%~dp0"

set "PYEXE="
if exist "%~dp0.venv\Scripts\python.exe" set "PYEXE=%~dp0.venv\Scripts\python.exe"
if not defined PYEXE (
  where python >nul 2>&1 && set "PYEXE=python"
)

set "MODE_ARGS="
if /I "%~1"=="smoke" (
  set "MODE_ARGS=--smoke"
  shift
)

set "EXTRA_ARGS="
:collect_args
if "%~1"=="" goto :dispatch
set "EXTRA_ARGS=%EXTRA_ARGS% %1"
shift
goto :collect_args

:dispatch
if not defined MODE_ARGS if not defined EXTRA_ARGS set "MODE_ARGS=--mode full"

if defined PYEXE (
  "%PYEXE%" -m experiments %MODE_ARGS% %EXTRA_ARGS%
  exit /b %ERRORLEVEL%
)

where py >nul 2>&1
if errorlevel 1 (
  echo [ERROR] Python 3 not found. Activate .venv or install Python 3.10+.
  exit /b 1
)
py -3 -m experiments %MODE_ARGS% %EXTRA_ARGS%
exit /b %ERRORLEVEL%
