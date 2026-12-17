@echo off
setlocal
title LoL Dynamic Build Assistant - Lanzador Web
cd /d "%~dp0"

echo ==================================================
echo   LoL Dynamic Build Assistant - Modo Web Local
echo ==================================================
echo.

if not exist ".venv\Scripts\python.exe" (
    echo [1/3] Creando entorno virtual Python .venv...
    python -m venv .venv
)

echo [1/3] Verificando dependencias de Python...
".venv\Scripts\pip.exe" install -q -r backend\requirements.txt

netstat -ano | findstr ":8000 " | findstr "LISTENING" >nul 2>nul
if errorlevel 1 goto START_BACKEND
echo [2/3] Backend FastAPI ya esta corriendo en http://127.0.0.1:8000 - reutilizando.
goto CHECK_FRONTEND

:START_BACKEND
echo [2/3] Iniciando Backend FastAPI en http://127.0.0.1:8000 ...
start "LoL Assistant - Backend" cmd /k "cd /d %~dp0 && .venv\Scripts\uvicorn.exe backend.main:app --reload --host 127.0.0.1 --port 8000"

:CHECK_FRONTEND
if exist "frontend\node_modules\@tauri-apps\api" goto START_WEB
echo [2.5/3] Instalando dependencias de Frontend...
pushd frontend
call npm.cmd install
popd

:START_WEB
netstat -ano | findstr ":5173 " | findstr "LISTENING" >nul 2>nul
if errorlevel 1 goto LAUNCH_VITE
echo [3/3] Frontend Web ya esta corriendo en http://localhost:5173 - abriendo navegador.
goto OPEN_BROWSER

:LAUNCH_VITE
echo [3/3] Iniciando Frontend Web en http://localhost:5173 ...
start "LoL Assistant - Web Frontend" cmd /k "cd /d %~dp0frontend && npm.cmd run dev"
timeout /t 3 /nobreak >nul

:OPEN_BROWSER
start "" "http://localhost:5173"
echo.
echo Listo! El asistente ya esta corriendo en http://localhost:5173
pause
exit /b 0
