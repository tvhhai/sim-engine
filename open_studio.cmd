@echo off
rem Bam dup de mo Studio (trinh duyet tu mo). Dong cua so nay la tat Studio.
cd /d "%~dp0.."
set "PY=%USERPROFILE%\.venvs\sim-engine\Scripts\python.exe"
if not exist "%PY%" set "PY=python"
rem Studio dang chay san thi chi mo trinh duyet
curl -s -f -o nul -m 2 http://127.0.0.1:8765/studio/health && (start "" http://127.0.0.1:8765 & exit /b 0)
"%PY%" -m sim_engine.studio
if errorlevel 1 pause
