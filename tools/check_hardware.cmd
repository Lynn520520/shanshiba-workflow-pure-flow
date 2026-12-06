@echo off
REM Double-click helper for Windows users to run hardware_check.py without typing commands.
REM Automatically skips pause when --no-pause or --json is passed.
setlocal EnableExtensions DisableDelayedExpansion
chcp 65001 >nul
set "PYTHONUTF8=1"
set "SCRIPT_DIR=%~dp0"
set "NO_PAUSE=0"
set "ARGS="

:parse_args
if "%~1"=="" goto run_check
if /I "%~1"=="--no-pause" (
    set "NO_PAUSE=1"
    shift /1
    goto parse_args
)
if /I "%~1"=="--json" (
    set "NO_PAUSE=1"
)
set "ARGS=%ARGS% %1"
shift /1
goto parse_args

:run_check
set "PY_CMD="
where python >nul 2>nul && set "PY_CMD=python"
if not defined PY_CMD (
    where py >nul 2>nul && set "PY_CMD=py -3"
)
if not defined PY_CMD (
    echo [error] Python 3 not found in PATH. Install Python 3.10-3.12 first: https://www.python.org/downloads/
    set "RC=1"
    goto done
)

%PY_CMD% "%SCRIPT_DIR%hardware_check.py"%ARGS%
set "RC=%ERRORLEVEL%"

:done
if "%NO_PAUSE%"=="0" (
    echo.
    pause
)
endlocal & exit /b %RC%
