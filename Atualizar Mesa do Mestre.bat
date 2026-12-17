@echo off
setlocal
title Atualizar Mesa do Mestre
cd /d "%~dp0"

echo [1/4] Preparando o ambiente Python...
if not exist "backend\.venv\Scripts\python.exe" (
  py -m venv backend\.venv || goto :error
)
backend\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt || goto :error

echo [2/4] Instalando dependencias do frontend...
pushd frontend
call npm install || (popd & goto :error)

echo [3/4] Compilando o frontend...
call npm run build || (popd & goto :error)
popd

echo [4/4] Criando o atalho na area de trabalho...
powershell -NoProfile -ExecutionPolicy Bypass -File "launcher\criar-atalho.ps1" || goto :error

echo.
echo Pronto! Abra a Mesa do Mestre pelo atalho da area de trabalho.
pause
exit /b 0

:error
echo.
echo Ocorreu um erro. Veja as mensagens acima.
pause
exit /b 1
