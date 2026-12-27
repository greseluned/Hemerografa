@echo off
setlocal
cd /d "%~dp0"
title Instalar Hemeroteca
if not exist requirements.txt goto sinextraer
py -3.12 --version >nul 2>&1
if errorlevel 1 goto sinpython
echo Preparando la aplicacion. La primera vez tarda varios minutos.
if not exist .venv\Scripts\python.exe py -3.12 -m venv .venv
if errorlevel 1 goto fallo
.venv\Scripts\python.exe -m pip install --disable-pip-version-check -r requirements.txt -c versiones.txt
if errorlevel 1 goto fallo
set PYTHONUTF8=1
echo Comprobando la lectura de imagenes y el reconocimiento de nombres...
.venv\Scripts\python.exe comprobar.py
if errorlevel 1 goto fallo
echo.
echo Instalacion terminada. Para usarla, haz doble clic en Abrir.bat
pause
exit /b 0
:sinextraer
echo Extrae primero el ZIP completo en una carpeta y abre Instalar.bat desde ella.
pause
exit /b 1
:sinpython
echo Falta Python 3.12 de 64 bits. Instalalo desde:
echo https://www.python.org/downloads/windows/
echo Despues vuelve a abrir Instalar.bat
pause
exit /b 1
:fallo
echo.
echo La instalacion no ha terminado. Copia el mensaje de error que aparece arriba.
echo Si menciona una DLL, instala https://aka.ms/vs/17/release/vc_redist.x64.exe y repite.
pause
exit /b 1
