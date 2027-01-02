@echo off
setlocal EnableExtensions DisableDelayedExpansion
cd /d "%~dp0" || exit /b 1
REM 현재 폴더(D:\Working\Claude\BeatCut-Library)의 Source만 사용하도록 구형 Codex 경로 fallback 제거
set "SRC=%CD%\Source"
set "PY=%USERPROFILE%\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe"
REM PEM 경로를 변수로 분리하여 가독성 및 유지보수성 개선
set "PEM=%USERPROFILE%\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\Lib\codex-rejected-cas.pem"
set "PYTHONPATH=E:\SharedTools\python\beatcut-py312"
set "PYTHONUTF8=1"
set "PYTHONDONTWRITEBYTECODE=1"
set "FF=E:\SharedTools\bin\ffmpeg.exe"
REM 공용 FFmpeg가 없을 경우 기존 dist 폴더 내 ffmpeg.exe를 fallback으로 사용
if not exist "%FF%" if exist "%CD%\dist\BeatCut\ffmpeg.exe" set "FF=%CD%\dist\BeatCut\ffmpeg.exe"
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
REM BeatCut이 켜져 있으면 PyInstaller가 이전 파일을 일부만 지우고 멈춰 실행 파일이 망가지므로, 지우기 전에 확인하고 중단 (safety check).
"%PY%" -c "import os;[open(p,'ab').close() for p in (r'dist\BeatCut\BeatCut.exe',r'dist\BeatCut\_internal\cv2\cv2.pyd') if os.path.exists(p)]" 2>nul || goto running
REM 다크엔젤 전환의 천사 그림(dark_angel.zip)도 함께 넣음 (angel frames)
REM 프로그램 아이콘(자동차와 음악 막대): Source\make_icon.py로 만든 BeatCut.ico를 EXE와 창에 넣음 (program icon)
echo [2/3] Building BeatCut.exe
"%PY%" -m PyInstaller --noconfirm --onedir --windowed --noupx --log-level WARN ^
 --add-data "%PYTHONPATH%\cv2\config.py:cv2" --add-data "%PYTHONPATH%\cv2\config-3.py:cv2" ^
 --add-data "%PEM%:." ^
 --icon "%SRC%\BeatCut.ico" --add-data "%SRC%\BeatCut.ico:." ^
 --add-data "%SRC%\dark_angel.zip:." ^
 --name BeatCut --paths "%PYTHONPATH%" --distpath "%CD%\dist" ^
 --workpath "%WORK%\work" --specpath "%WORK%" ^
 --exclude-module scipy --exclude-module matplotlib --exclude-module pandas ^
 --exclude-module torch --exclude-module IPython --exclude-module pytest ^
 "%SRC%\BeatCut.py"
if errorlevel 1 goto fail
echo [3/3] Copying FFmpeg
REM fallback 경로(%CD%\dist\BeatCut\ffmpeg.exe)와 대상이 같을 때 자기 복사로 실패하지 않도록 분기
if /i not "%FF%"=="%CD%\dist\BeatCut\ffmpeg.exe" (
 copy /y "%FF%" "dist\BeatCut\ffmpeg.exe" >nul || goto fail
)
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
:running
echo.
echo BeatCut is still open. Nothing was changed.
echo Close every BeatCut window and error message, then run this file again.
if /i not "%~1"=="--quiet" pause
exit /b 1
:fail
echo Build failed. Check the errors above and close any running dist copy.
if /i not "%~1"=="--quiet" pause
exit /b 1

