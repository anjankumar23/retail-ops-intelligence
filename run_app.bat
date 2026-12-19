@echo off
cd /d "%~dp0"
py -m streamlit run dashboard\app.py --server.port 8501 --server.address 127.0.0.1
pause
