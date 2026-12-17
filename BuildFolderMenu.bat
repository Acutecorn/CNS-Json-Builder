@echo off
rem Compiles the folder menu plugin once. Needs Visual Studio 2019 with "Game development with C++".
setlocal
set "UE=%~1"
if defined UE goto check

rem Ask the registry where the Epic launcher installed 4.26.
for /f "tokens=2,*" %%A in ('reg query "HKLM\SOFTWARE\EpicGames\Unreal Engine\4.26" /v InstalledDirectory 2^>nul') do set "UE=%%B"
if not defined UE set "UE=C:\Program Files\Epic Games\UE_4.26"
if exist "%UE%\Engine\Build\BatchFiles\RunUAT.bat" goto build

echo Could not find Unreal Engine 4.26 automatically.
echo Paste the full path of your UE_4.26 folder, the one that contains "Engine".
set /p "UE=Path: "

:check
set "UE=%UE:"=%"
if exist "%UE%\Engine\Build\BatchFiles\RunUAT.bat" goto build
echo.
echo ERROR: there is no Engine\Build\BatchFiles\RunUAT.bat inside:
echo   "%UE%"
goto end

:build
if exist "%~dp0CNSFolderMenu\CNSFolderMenu.uplugin" goto run
echo ERROR: CNSFolderMenu folder not found next to this file.
echo Extract the whole zip first, then run the bat from the extracted folder.
goto end

:run
echo Using Unreal at "%UE%"
echo Building, this can take a few minutes...
call "%UE%\Engine\Build\BatchFiles\RunUAT.bat" BuildPlugin -Plugin="%~dp0CNSFolderMenu\CNSFolderMenu.uplugin" -Package="%~dp0Built\CNSFolderMenu" -TargetPlatforms=Win64 -Rocket > "%~dp0build_log.txt" 2>&1
type "%~dp0build_log.txt"
echo.
if exist "%~dp0Built\CNSFolderMenu\Binaries\Win64\UE4Editor-CNSFolderMenu.dll" goto ok
echo BUILD FAILED. Send the file build_log.txt from this folder.
goto end

:ok
echo BUILD SUCCEEDED. Copy Built\CNSFolderMenu into your project's Plugins folder.

:end
pause
