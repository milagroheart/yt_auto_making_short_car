@echo off
setlocal EnableExtensions DisableDelayedExpansion
cd /d "%~dp0" || exit /b 1
REM Moves the downloaded tools and AI models to the shared folder (see Source\move_tools.py). Run it once after building.
set "PY=%USERPROFILE%\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe"
if not exist "%PY%" (
 echo Python was not found: "%PY%"
 pause
 exit /b 1
)
set "PYTHONUTF8=1"
set "PYTHONDONTWRITEBYTECODE=1"
"%PY%" "%CD%\Source\move_tools.py"
pause
