@echo off
cd /d "%~dp0"
where node >nul 2>nul
if errorlevel 1 (
  echo Necesitas instalar Node.js 18 o superior: https://nodejs.org
  pause
  exit /b 1
)
echo Instalando dependencias (solo tarda la primera vez)...
call npm install
echo.
echo ===== Servidor de ESTUDIANTES =====
echo Abre en tu navegador: http://localhost:3000
echo (deja esta ventana abierta; para detener presiona Ctrl+C)
echo.
node server/index.js
echo.
echo El servidor se detuvo. Si hay un error, copialo y revisalo arriba.
pause
