@echo off
rem Starts Reel Studio so teammates on the office network can open it.
rem The backend stays private to this PC; the team reaches it only through the dashboard.
cd /d "%~dp0"

start "Reel Studio backend" cmd /k "cd backend && .venv\Scripts\python run.py"
start "Reel Studio dashboard" cmd /k "cd frontend && npm run dev"

echo.
echo Reel Studio is starting. Share this link with the team (same office Wi-Fi/network):
for /f "tokens=2 delims=:" %%a in ('ipconfig ^| findstr /c:"IPv4" ^| findstr "192.168."') do for /f "tokens=*" %%b in ("%%a") do echo     http://%%b:5173
echo.
echo Keep both windows open. Closing them stops the dashboard for everyone.
pause
