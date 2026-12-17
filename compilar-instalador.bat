@echo off
setlocal
title LoL Dynamic Build Assistant - Compilar Instalador Standalone (.exe)
cd /d "%~dp0"

set "PATH=%USERPROFILE%\.cargo\bin;%PATH%"

echo ============================================================
echo   LoL Dynamic Build Assistant - Build Standalone (.exe)
echo ============================================================
echo.

if not exist ".venv\Scripts\python.exe" goto no_venv
where npm.cmd >nul 2>&1
if errorlevel 1 goto no_node
where cargo >nul 2>&1
if errorlevel 1 goto no_rust

echo [1/4] Compilando Frontend React de produccion (frontend\dist)...
cd /d "%~dp0frontend"
call npm.cmd run build
if errorlevel 1 goto build_error

echo.
echo [2/4] Verificando PyInstaller en .venv...
cd /d "%~dp0"
".venv\Scripts\python.exe" -m PyInstaller --version >nul 2>&1
if errorlevel 1 goto install_pyinstaller
goto build_backend

:install_pyinstaller
echo Instalando PyInstaller en el entorno virtual...
".venv\Scripts\pip.exe" install pyinstaller
if errorlevel 1 goto build_error

:build_backend
echo.
echo [3/4] Empaquetando Backend Python + Frontend en un solo binario sidecar...
if not exist "frontend\src-tauri\binaries" mkdir "frontend\src-tauri\binaries"

".venv\Scripts\python.exe" -m PyInstaller ^
  --noconfirm ^
  --clean ^
  --onefile ^
  --noconsole ^
  --name "lol-assistant-backend-x86_64-pc-windows-msvc" ^
  --distpath "frontend\src-tauri\binaries" ^
  --workpath "build\pyinstaller" ^
  --specpath "build\pyinstaller" ^
  --add-data "%~dp0frontend\dist;frontend_dist" ^
  --hidden-import "uvicorn.logging" ^
  --hidden-import "uvicorn.loops" ^
  --hidden-import "uvicorn.loops.auto" ^
  --hidden-import "uvicorn.protocols" ^
  --hidden-import "uvicorn.protocols.http" ^
  --hidden-import "uvicorn.protocols.http.auto" ^
  --hidden-import "uvicorn.protocols.websockets" ^
  --hidden-import "uvicorn.protocols.websockets.auto" ^
  --hidden-import "uvicorn.lifespan" ^
  --hidden-import "uvicorn.lifespan.on" ^
  --hidden-import "backend.main" ^
  "backend\run_server.py"

if errorlevel 1 goto build_error

echo.
echo [4/4] Compilando Instalador Windows (.exe) con Tauri v2...
cd /d "%~dp0frontend"
call npm.cmd run tauri build -- --config src-tauri/tauri.release.conf.json
if errorlevel 1 goto build_error

echo.
echo ============================================================
echo   COMPILACION EXITOSA!
echo   Instalador listo para subir a GitHub Releases:
echo   frontend\src-tauri\target\release\bundle\nsis\
echo ============================================================
explorer "%~dp0frontend\src-tauri\target\release\bundle\nsis"
pause
exit /b 0

:no_venv
echo [ERROR] No se encontro .venv\Scripts\python.exe. Crea el entorno virtual primero.
pause
exit /b 1

:no_node
echo [ERROR] No se encontro npm.cmd. Instala Node.js LTS.
pause
exit /b 1

:no_rust
echo [ERROR] No se encontro cargo (Rust). Instala Rust desde https://rustup.rs/
pause
exit /b 1

:build_error
echo.
echo [ERROR] Fallo uno de los pasos de compilacion. Revisa el mensaje arriba.
pause
exit /b 1
