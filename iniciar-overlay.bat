@echo off
setlocal
title LoL Dynamic Build Assistant - Lanzador Overlay Tauri v2
cd /d "%~dp0"

set "PATH=%USERPROFILE%\.cargo\bin;%PATH%"

echo ============================================================
echo   LoL Dynamic Build Assistant - Overlay Transparente Tauri
echo ============================================================
echo.

where cargo >nul 2>nul
if errorlevel 1 goto NO_RUST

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
if exist "frontend\node_modules\@tauri-apps\cli" goto START_OVERLAY
echo [2.5/3] Instalando dependencias de Frontend y Tauri v2...
pushd frontend
call npm.cmd install
popd

:START_OVERLAY
echo [3/3] Iniciando Overlay Transparente Tauri v2...
echo     - Pon League of Legends en modo Sin Bordes / Borderless
echo     - Atajo Alt+B: Modo Fantasma Click-Through / Interactivo
echo     - Atajo Alt+H: Ocultar / Mostrar Overlay
echo.
start "LoL Assistant - Overlay Tauri" cmd /k "cd /d %~dp0frontend && npm.cmd run tauri dev"

echo Listo! La primera compilacion de Rust tarda 1-2 minutos; luego abre instantaneo.
echo.
pause
exit /b 0

:NO_RUST
echo [ERROR] No se encontro Rust/Cargo en el sistema.
echo Termina de instalar Rust desde https://rustup.rs/ y reinicia esta ventana.
echo Mientras tanto puedes usar "iniciar-web.bat" en tu navegador.
echo.
pause
exit /b 1
