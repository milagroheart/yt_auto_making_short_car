@echo off
setlocal EnableExtensions DisableDelayedExpansion
cd /d "%~dp0" || exit /b 1
set "SRC=%CD%\Source"
if not exist "%SRC%\BeatCut.py" set "SRC=D:\Working\Codex\catcut test\BeatCut\Source"
set "PY=%USERPROFILE%\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe"
set "PYTHONPATH=E:\SharedTools\python\beatcut-py312"
set "PYTHONUTF8=1"
set "PYTHONDONTWRITEBYTECODE=1"
set "FF=E:\SharedTools\bin\ffmpeg.exe"
set "WORK=%CD%\.cache\codex\build-beatcut"
set "TEMP=%WORK%\temp"
set "TMP=%TEMP%"
set "TMPDIR=%TEMP%"
set "PYINSTALLER_CONFIG_DIR=%WORK%\pyi"
if not exist "%TEMP%" mkdir "%TEMP%"
if not exist "%TEMP%" goto fail
echo [1/3] Checking dependencies
for %%F in ("%PY%" "%FF%" "%PYTHONPATH%\PyInstaller\__main__.py" "%SRC%\BeatCut.py" "%SRC%\music.py" "%SRC%\engine.py" "%SRC%\recommend.py" "%SRC%\BeatCut.ico" "%SRC%\dark_angel.zip") do (
 if not exist "%%~F" (
  echo Missing file "%%~F"
  goto fail
 )
)
"%PY%" -c "import cv2,numpy,tkinter,PyInstaller,PIL.ImageFont" || goto fail
REM Program icon (car and music bars), made by Source\make_icon.py
echo [2/3] Building BeatCut.exe
"%PY%" -m PyInstaller --noconfirm --onedir --windowed --noupx --log-level WARN ^
 --add-data "%PYTHONPATH%\cv2\config.py:cv2" --add-data "%PYTHONPATH%\cv2\config-3.py:cv2" ^
 --add-data "%USERPROFILE%\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\Lib\codex-rejected-cas.pem:." ^
 --icon "%SRC%\BeatCut.ico" --add-data "%SRC%\BeatCut.ico:." ^
 --add-data "%SRC%\dark_angel.zip:." ^
 --name BeatCut --paths "%PYTHONPATH%" --distpath "%CD%\dist" ^
 --workpath "%WORK%\work" --specpath "%WORK%" ^
 --exclude-module scipy --exclude-module matplotlib --exclude-module pandas ^
 --exclude-module torch --exclude-module IPython --exclude-module pytest ^
 "%SRC%\BeatCut.py"
if errorlevel 1 goto fail
echo [3/3] Copying FFmpeg
copy /y "%FF%" "dist\BeatCut\ffmpeg.exe" >nul || goto fail
if not exist "dist\BeatCut\BeatCut.exe" goto fail
if not exist "dist\BeatCut\_internal" goto fail
for %%C in (config.py config-3.py) do (
 copy /y "%PYTHONPATH%\cv2\%%C" "dist\BeatCut\_internal\cv2\%%C" >nul || goto fail
 if not exist "dist\BeatCut\_internal\cv2\%%C" goto fail
)
if not exist "dist\BeatCut\_internal\codex-rejected-cas.pem" goto fail
echo Build complete. "%CD%\dist\BeatCut\BeatCut.exe"
if /i not "%~1"=="--quiet" pause
exit /b 0
:fail
echo Build failed. Check the errors above and close any running dist copy.
if /i not "%~1"=="--quiet" pause
exit /b 1

