@echo off
setlocal
title Mesa do Mestre
cd /d "%~dp0"

set "URL=http://localhost:8002"

if not exist "frontend\dist\index.html" goto :needs_build
if not exist "backend\.venv\Scripts\python.exe" goto :needs_build

netstat -ano | findstr /R /C:":8002 .*LISTENING" >nul
if not errorlevel 1 goto :open_app

start "Mesa do Mestre - servidor (pode minimizar)" /min cmd /c "cd /d "%~dp0backend" && .venv\Scripts\python.exe -m uvicorn main:app --port 8002"

set /a tries=0
:wait
set /a tries+=1
curl -s -o nul "%URL%/api/status"
if not errorlevel 1 goto :open_app
if %tries% geq 30 goto :failed
timeout /t 1 /nobreak >nul
goto :wait

:open_app
set "EDGE=%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe"
if exist "%EDGE%" (
  start "" "%EDGE%" --app=%URL%
) else (
  start "" %URL%
)
exit /b 0

:needs_build
echo A Mesa do Mestre ainda nao foi preparada.
echo Execute "Atualizar Mesa do Mestre.bat" uma vez e tente de novo.
pause
exit /b 1

:failed
echo O servidor nao respondeu em 30 segundos.
echo Verifique a janela "Mesa do Mestre - servidor" e o SQL Server.
pause
exit /b 1
