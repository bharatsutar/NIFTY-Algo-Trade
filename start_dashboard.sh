#!/bin/bash
# NIFTY Algo Trader - Dashboard Launcher
# Quick start script for Linux/Mac

echo "========================================"
echo "  NIFTY Algo Trader - Web Dashboard"
echo "========================================"
echo ""

# Check if virtual environment exists
if [ -d "venv" ]; then
    echo "Activating virtual environment..."
    source venv/bin/activate
else
    echo "⚠️  Warning: Virtual environment not found"
    echo "Using system Python..."
fi

echo ""
echo "Starting Streamlit dashboard..."
echo "Dashboard will open at: http://localhost:8501"
echo ""
echo "Press Ctrl+C to stop the dashboard"
echo "========================================"
echo ""

streamlit run web_dashboard/app.py
