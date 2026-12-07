@echo off
cd /d "%~dp0"
if not exist .venv (
  echo Creating virtual environment...
  python -m venv .venv
  call .venv\Scripts\activate
  python -m pip install -r requirements.txt
) else (
  call .venv\Scripts\activate
)
if not exist .env copy .env.example .env >nul
start "" cmd /c "timeout /t 4 >nul & start http://127.0.0.1:8000/dashboard"
python -m uvicorn app.main:app --reload
