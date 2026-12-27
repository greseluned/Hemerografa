@echo off
setlocal
cd /d "%~dp0"
title Hemeroteca - no cierres esta ventana mientras la uses
if not exist .venv\Scripts\python.exe (
  echo Primero hay que instalar. Haz doble clic en Instalar.bat
  pause
  exit /b 1
)
set PYTHONUTF8=1
if not "%~1"=="" set "HEMEROTECA_DATOS=%~1"
echo Se abrira en el navegador. Para cerrar la aplicacion, cierra esta ventana.
.venv\Scripts\python.exe -m streamlit run app.py --server.port 8511
if errorlevel 1 pause
