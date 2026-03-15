@echo off
echo Starting NIS Protocol Development Environment...
echo.

REM Check if VS Code is installed
code --version >nul 2>&1
if %errorlevel% neq 0 (
    echo VS Code not found. Please install from https://code.visualstudio.com/
    echo Press any key to open download page...
    pause >nul
    start https://code.visualstudio.com/
    exit /b 1
)

echo Opening NIS Protocol in VS Code...
code "C:\Users\DiegoTorres\Desktop\NIS_Protocol"

echo.
echo To start the NIS Protocol server:
echo 1. Open terminal in VS Code (Ctrl+`)
echo 2. Run: python main_pi.py
echo.
echo To push changes to Pi:
echo 1. Edit files
echo 2. Run: python push_to_pi.py
echo.

pause
