@echo off
chcp 65001 >nul
setlocal EnableDelayedExpansion

echo ============================================================
echo   Far Cry 3 - Greek Mod Disabler (Non-Destructive)
echo   Απενεργοποίηση Ελληνικού Mod (Χωρίς Διαγραφή Αρχείων)
echo ============================================================
echo.

set "GAME_DIR="
for /f "tokens=2,*" %%A in ('reg query "HKLM\SOFTWARE\WOW6432Node\Ubisoft\Far Cry 3" /v installdir 2^>nul ^| find /i "installdir"') do (
    set "GAME_DIR=%%B"
)
if not defined GAME_DIR (
    set /p "GAME_DIR=Enter full path to Far Cry 3 folder: "
)

if not exist "%GAME_DIR%\data_win32\patch_english.dat" (
    echo Greek mod is not currently active in "%GAME_DIR%\data_win32".
    pause
    exit /b 0
)

if not exist "%GAME_DIR%\data_win32\GreekMod_Disabled" mkdir "%GAME_DIR%\data_win32\GreekMod_Disabled"
move /Y "%GAME_DIR%\data_win32\patch_english.dat" "%GAME_DIR%\data_win32\GreekMod_Disabled\" >nul
move /Y "%GAME_DIR%\data_win32\patch_english.fat" "%GAME_DIR%\data_win32\GreekMod_Disabled\" >nul

echo [OK] Greek mod disabled cleanly (moved to data_win32\GreekMod_Disabled\).
echo Your original Far Cry 3 files remain 100%% untouched.
pause
