@echo off
REM Cai dat thu vien Python can thiet (chay mot lan, can Internet)
cd /d "%~dp0"
python --version || (echo Chua cai Python. Tai tu https://www.python.org/downloads/ va chon "Add python.exe to PATH". & pause & exit /b 1)
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m pip install streamlit==1.67.0
echo Cai dat xong. Chay run_app.bat de khoi dong.
pause
