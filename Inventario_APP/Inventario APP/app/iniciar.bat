@echo off
cd /d "%~dp0"
echo Instalando dependencias (solo tarda la primera vez)...
py -m pip install -r requirements.txt
echo.
echo ===== Servidor de INVENTARIO =====
echo Abre en tu navegador: http://127.0.0.1:8002
echo (deja esta ventana abierta; para detener presiona Ctrl+C)
echo.
py run.py
echo.
echo El servidor se detuvo. Si hay un error, copialo y revisalo arriba.
pause
