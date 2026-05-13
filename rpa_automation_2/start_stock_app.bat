@echo off
echo Starting NSE Stock Insights App...

set VENV=C:\Users\SrividhyaGanesan\OneDrive - EPAM\Sri\AI\genai_learning_sri\venv\Scripts

echo [1/2] Starting Flask backend on port 5000...
start "Flask Backend" cmd /k ""%VENV%\python.exe" "%~dp0flask_backend.py""

timeout /t 3 /nobreak >nul

echo [2/2] Starting Streamlit frontend on port 8501...
start "Streamlit App" cmd /k ""%VENV%\streamlit.exe" run "%~dp0streamlit_app.py""

echo.
echo App started!
echo   Backend  : http://localhost:5000/health
echo   Frontend : http://localhost:8501
