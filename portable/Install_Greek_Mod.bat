@echo off
chcp 65001 >nul
setlocal EnableDelayedExpansion

echo ============================================================
echo   Far Cry 3 - Complete Greek Subtitles ^& Menus Installer
echo   Εγκαταστάτης Ελληνικών Υποτίτλων ^& Μενού για Far Cry 3
echo ============================================================
echo.

set "MOD_DIR=%~dp0data_win32"
if not exist "%MOD_DIR%\patch_english.dat" (
    echo [ERROR] Could not find "%MOD_DIR%\patch_english.dat"!
    echo Please extract the entire GreekMod_Portable folder before running.
    pause
    exit /b 1
)

set "GAME_DIR="

:: 1. Try Registry (Ubisoft / Steam 32-bit WOW6432Node)
for /f "tokens=2,*" %%A in ('reg query "HKLM\SOFTWARE\WOW6432Node\Ubisoft\Far Cry 3" /v installdir 2^>nul ^| find /i "installdir"') do (
    set "GAME_DIR=%%B"
)

:: 2. Try standard Steam locations if registry lookup failed
if not defined GAME_DIR (
    for %%D in (
        "C:\Program Files (x86)\Steam\steamapps\common\Far Cry 3"
        "C:\Program Files\Steam\steamapps\common\Far Cry 3"
        "D:\Steam\steamapps\common\Far Cry 3"
        "D:\SteamLibrary\steamapps\common\Far Cry 3"
        "C:\Data\Games\Steam\steamapps\common\Far Cry 3"
    ) do (
        if exist "%%~D\data_win32\common.dat" set "GAME_DIR=%%~D"
    )
)

:: 3. Ask user if not auto-detected
if not defined GAME_DIR (
    echo Could not auto-detect Far Cry 3 folder.
    set /p "GAME_DIR=Enter full path to Far Cry 3 folder (e.g. C:\Games\Far Cry 3): "
)

if not exist "%GAME_DIR%\data_win32\common.dat" (
    echo [ERROR] "%GAME_DIR%\data_win32\common.dat" not found!
    echo Please check your Far Cry 3 installation path.
    pause
    exit /b 1
)

echo Target Far Cry 3 folder: "%GAME_DIR%"
echo.

:: Non-destructive copy: back up if an older patch_english exists
if exist "%GAME_DIR%\data_win32\patch_english.dat" (
    if not exist "%GAME_DIR%\data_win32\patch_english_backup" mkdir "%GAME_DIR%\data_win32\patch_english_backup"
    copy /Y "%GAME_DIR%\data_win32\patch_english.dat" "%GAME_DIR%\data_win32\patch_english_backup\" >nul
    copy /Y "%GAME_DIR%\data_win32\patch_english.fat" "%GAME_DIR%\data_win32\patch_english_backup\" >nul
)

copy /Y "%MOD_DIR%\patch_english.dat" "%GAME_DIR%\data_win32\patch_english.dat" >nul
copy /Y "%MOD_DIR%\patch_english.fat" "%GAME_DIR%\data_win32\patch_english.fat" >nul

if %ERRORLEVEL% NEQ 0 (
    echo [ERROR] Failed to copy files. Try running as Administrator if installed in Program Files.
    pause
    exit /b 1
)

echo [OK] Installed patch_english.dat and patch_english.fat into:
echo      "%GAME_DIR%\data_win32\"
echo.
echo IMPORTANT:
echo  - Zero original game files were modified or deleted!
echo  - Launch Far Cry 3 normally (DX9 or DX11).
echo  - Enable Subtitles in: Επιλογές ^> Ήχος ^> Υπότιτλοι ^> ΕΛΛΗΝΙΚΑ
echo.
pause
