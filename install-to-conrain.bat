@echo off
rem Install Nexus OS for Conrain MP3 (+ NexusCord app) onto a Conrain.
rem
rem Usage:
rem   install-to-conrain.bat X:
rem where X: is the drive letter of your Conrain (USB / TF card reader).
rem
rem Copies nexus-os\ and salvage\ into X:\NexusOS\ (side by side, which
rem the Music app's ..\salvage\ path expects). Your existing .LIB
rem library files are listed but NEVER modified or deleted. Media
rem folders (MUSIC, VIDEO, PICTURE, EBOOK) are created if missing.
rem macOS/Linux: use install-to-conrain.sh instead.
setlocal
set "SRC=%~dp0"
set "DEST=%~1"
if "%DEST%"=="" (
  echo Usage: %~n0 X:    ^(X: = Conrain drive letter, e.g. E:^)
  pause
  exit /b 1
)
if not exist "%DEST%\" (
  echo error: '%DEST%' is not a drive/folder -- connect the Conrain first.
  pause
  exit /b 1
)

set "TARGET=%DEST%\NexusOS"
mkdir "%TARGET%" 2>nul
echo Installing Nexus OS for Conrain MP3 -^> %TARGET%
xcopy /E /I /Y "%SRC%nexus-os" "%TARGET%\nexus-os" >nul
xcopy /E /I /Y "%SRC%salvage"  "%TARGET%\salvage"  >nul

for %%D in (MUSIC VIDEO PICTURE EBOOK) do (
  if not exist "%DEST%\%%D" ( mkdir "%DEST%\%%D" & echo created media folder: %DEST%\%%D )
)

echo.
echo Your .LIB libraries (left untouched):
dir /b "%DEST%\*.LIB" 2>nul || echo   (none found in root -- the player will create/rescan its indexes on first boot)

if not exist "%TARGET%\nexus-os\index.html" ( echo error: copy failed. & pause & exit /b 1 )
echo.
echo Installed. On the Conrain (Android M301/M301pro):
echo   1. Open your file manager -^> NexusOS\nexus-os\index.html in Chrome.
echo   2. NexusCord: tap the NexusCord app inside Nexus OS (or Chrome menu -^>
echo      Add to Home screen for the live chat: nexus-production-0f25f4ec.up.railway.app/friends^).
echo Safely eject the Conrain before unplugging.
pause
