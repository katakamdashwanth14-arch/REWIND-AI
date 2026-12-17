@echo off
cd /d "%~dp0"
set "PYTHONPATH=%CD%\vendor"
if not exist vendor\fastapi (
 python -m pip install --target vendor -r requirements.txt
 if errorlevel 1 exit /b 1
)
echo Open http://127.0.0.1:8765 in your browser
python -m uvicorn app:app --host 127.0.0.1 --port 8765
pause
