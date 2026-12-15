@echo off
REM Proposal E1–E4 evaluation suite.
REM   run_experiments.bat              full presets (all E1–E4)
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
if not defined PYEXE (
  where py >nul 2>&1 && set "PYEXE=py -3"
)
if not defined PYEXE (
  echo [ERROR] Python 3 not found. Activate .venv or install Python 3.10+.
  exit /b 1
)

if /I "%~1"=="smoke" goto :smoke_mode

if "%~1"=="" (
  %PYEXE% -m experiments --mode full
  exit /b %ERRORLEVEL%
)

%PYEXE% -m experiments %*
exit /b %ERRORLEVEL%

:smoke_mode
shift
set "ARGS="
:collect_args
if "%~1"=="" goto :run_smoke
call set "ARGS=%%ARGS%% %1"
shift
goto :collect_args
:run_smoke
%PYEXE% -m experiments --smoke %ARGS%
exit /b %ERRORLEVEL%
