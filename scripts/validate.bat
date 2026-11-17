@echo off
REM Valida dependencias, --check e a suite de testes no Windows.
setlocal EnableExtensions
cd /d "%~dp0.."

if not exist ".venv\Scripts\python.exe" (
  echo Ambiente virtual nao encontrado. Rode scripts\setup.bat primeiro.
  exit /b 1
)

set "PY=.venv\Scripts\python.exe"

echo == Dependencias ==
%PY% -c "import sys, numpy, sounddevice, soundfile, mido, customtkinter; print(sys.version.split()[0]); print('ok')"
if errorlevel 1 exit /b 1

echo.
echo == Auto-checagem ==
%PY% app.py --check
if errorlevel 1 exit /b 1

echo.
echo == Testes ==
%PY% -c "import tkinter as tk; r=tk.Tk(); r.destroy()" >nul 2>nul
if errorlevel 1 (
  set CLICK_GUIDE_SKIP_UI=1
  echo Display grafico indisponivel: teste de UI sera ignorado.
)

%PY% -m unittest discover -s tests -v
if errorlevel 1 exit /b 1

echo.
echo Validacao concluida.
endlocal
