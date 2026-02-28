@echo off
REM NIFTY Algo Trader - Dashboard Launcher
REM Quick start script for Windows

echo ========================================
echo   NIFTY Algo Trader - Web Dashboard
echo ========================================
echo.

REM Check if virtual environment exists
if exist "venv\Scripts\activate.bat" (
    echo Activating virtual environment...
    call venv\Scripts\activate.bat
) else (
    echo Warning: Virtual environment not found
    echo Using system Python...
)

echo.
echo Starting Streamlit dashboard...
echo Dashboard will open at: http://localhost:8501
echo.
echo Press Ctrl+C to stop the dashboard
echo ========================================
echo.

streamlit run web_dashboard\app.py

pause
