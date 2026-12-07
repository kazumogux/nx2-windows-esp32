@echo off
rem Build single-file exe: dist\nx2-esp32-updater.exe
rem Run from app\ in a Python venv (IDF venv works).
rem
rem Dependencies (cryptography / pyserial / esptool / PyInstaller)
rem must be installed in the SAME python that runs this build.
rem cryptography is only imported at runtime by the user-supplied
rem PC_SERVER\nx1_keys.py, so if it is missing here the exe will
rem fail later with "No module named 'cryptography'".
setlocal
cd /d %~dp0

echo Using Python:
python -c "import sys; print(sys.executable); print(sys.version)"
if errorlevel 1 goto :nopython

python -c "import cryptography, serial, esptool, PyInstaller; print('cryptography', cryptography.__version__)"
if errorlevel 1 goto :nodeps

if not exist firmware_bins\nx2_esp32_radio.bin (
  echo [warn] firmware_bins has no binaries.
  echo        Copy firmware\build outputs there first.
  echo        See firmware_bins\README.md
)

if not exist icon.ico (
  echo [error] icon.ico not found next to build_windows.bat.
  echo Copy app\icon.ico here ^(or run: python tools\make_icon.py^),
  echo otherwise the exe gets the default PyInstaller icon.
  exit /b 1
)
for %%F in (icon.ico) do echo exe icon: %%~fF ^(%%~zF bytes^)

rem Preserve settings.json across the clean below: a legacy copy
rem may still live in app\, dist\ (next to an old exe) or build\,
rem and deleting dist\ wholesale used to erase it before the app
rem could migrate it.  The primary copy in
rem %APPDATA%\nx2-esp32-updater\settings.json is never touched
rem by this script.  Backups are restored right after PyInstaller
rem runs, whether the build succeeds or fails.
if defined TEMP (
  set "SETTINGS_BACKUP=%TEMP%\nx2-esp32-settings-%RANDOM%%RANDOM%"
) else (
  set "SETTINGS_BACKUP=%CD%\.nx2-settings-backup-%RANDOM%%RANDOM%"
)
mkdir "%SETTINGS_BACKUP%\app" 2>nul
mkdir "%SETTINGS_BACKUP%\dist" 2>nul
mkdir "%SETTINGS_BACKUP%\build" 2>nul
if exist settings.json copy /y settings.json "%SETTINGS_BACKUP%\app\settings.json" >nul
if exist dist\settings.json copy /y dist\settings.json "%SETTINGS_BACKUP%\dist\settings.json" >nul
if exist build\settings.json copy /y build\settings.json "%SETTINGS_BACKUP%\build\settings.json" >nul
echo settings.json: preserved across clean ^(AppData copy untouched^)

rem Clean stale outputs/caches: an old build\ or dist\ exe
rem (or Explorer icon cache, see note below) can make a fresh
rem build look like the icon did not change.
if exist build rmdir /s /q build
if exist dist rmdir /s /q dist
if exist __pycache__ rmdir /s /q __pycache__
if exist ..\host\nx2esp\__pycache__ rmdir /s /q ..\host\nx2esp\__pycache__

python -m PyInstaller --clean --noconfirm nx2esp_app.spec
set "BUILD_RC=%ERRORLEVEL%"
call :restore_settings
if not "%BUILD_RC%"=="0" goto :err

if not exist dist\nx2-esp32-updater.exe goto :err

rem Prove the icon is embedded in the exe (RT_GROUP_ICON),
rem separating a build problem from the Explorer icon cache.
python tools\verify_exe_icon.py dist\nx2-esp32-updater.exe icon.ico
if errorlevel 1 (
  echo [error] exe has no embedded icon resource.
  echo Send the full build log, especially the "exe icon:" lines.
  exit /b 1
)

echo.
for %%F in (dist\nx2-esp32-updater.exe) do echo Done: %%~fF ^(%%~zF bytes^)
echo Note: unsigned exe; SmartScreen may warn.
echo.
echo If Explorer still shows the old/default icon, that is the
echo Windows icon cache ^(keyed by exe path^), not the build:
echo copy/rename the exe to a new name or folder, or refresh
echo the cache with:  ie4uinit.exe -show
goto :eof

:nopython
echo [error] python not found on PATH.
echo Activate the IDF venv first, e.g.:
echo     C:\Espressif\tools\python\v6.1.1\venv\Scripts\activate.bat
exit /b 1

:nodeps
echo.
echo [error] Required libraries are missing in this Python.
echo Install them into THIS Python, then run this bat again:
echo.
python -c "import sys; print('    \"' + sys.executable + '\" -m pip install -r requirements-app.txt')"
echo.
echo Do not build until the import check above passes;
echo otherwise the exe will fail with
echo "No module named 'cryptography'".
exit /b 1

:err
echo Build failed.
exit /b 1

:restore_settings
rem Put back any settings.json preserved before the clean, in its
rem original location (app\, dist\ or build\).  Never touches
rem %APPDATA%\nx2-esp32-updater\settings.json.
if exist "%SETTINGS_BACKUP%\app\settings.json" copy /y "%SETTINGS_BACKUP%\app\settings.json" settings.json >nul
if exist "%SETTINGS_BACKUP%\dist\settings.json" (
  if not exist dist mkdir dist
  copy /y "%SETTINGS_BACKUP%\dist\settings.json" dist\settings.json >nul
)
if exist "%SETTINGS_BACKUP%\build\settings.json" (
  if not exist build mkdir build
  copy /y "%SETTINGS_BACKUP%\build\settings.json" build\settings.json >nul
)
if exist "%SETTINGS_BACKUP%" rmdir /s /q "%SETTINGS_BACKUP%"
goto :eof
