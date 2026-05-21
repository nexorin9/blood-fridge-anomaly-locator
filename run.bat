@echo off
REM Blood Fridge Anomaly Locator - Quick Start Script (Windows)
REM
REM Usage: run.bat

echo ====================================================
echo Blood Fridge Anomaly Locator - Quick Start
echo ====================================================

echo.
echo [1/3] Generating example data...
python scripts\generate_examples.py
if errorlevel 1 (
    echo Failed to generate example data
    exit /b 1
)

echo.
echo [2/3] Building TypeScript...
call npm run build
if errorlevel 1 (
    echo TypeScript build failed
    exit /b 1
)

echo.
echo [3/3] Running Python detection cycle...
python -m src.main cycle --with-anomaly
if errorlevel 1 (
    echo Python detection failed
    exit /b 1
)

echo.
echo ====================================================
echo All systems ready!
echo.
echo To start the web server:
echo   npm run start:server
echo.
echo Then open in browser:
echo   http://localhost:3000/fridge_dashboard
echo   http://localhost:3000/locate_result
echo ====================================================

echo.
echo Tip: To run continuous monitoring, use:
echo   python -m src.main continuous 60
echo.

pause