@echo off
REM Prepara o ambiente virtual no Windows.
setlocal EnableExtensions
cd /d "%~dp0.."

echo Click Guide — setup no Windows

where py >nul 2>nul
if %ERRORLEVEL%==0 (
  set "PYTHON_BIN=py -3"
) else (
  where python >nul 2>nul
  if errorlevel 1 (
    echo Python nao encontrado. Instale Python 3.10+ de https://www.python.org/downloads/
    echo Marque a opcao "tcl/tk and IDLE" e "Add python.exe to PATH".
    exit /b 1
  )
  set "PYTHON_BIN=python"
)

%PYTHON_BIN% -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)"
if errorlevel 1 (
  echo E necessario Python 3.10 ou superior.
  exit /b 1
)

%PYTHON_BIN% -c "import tkinter" >nul 2>nul
if errorlevel 1 (
  echo Aviso: Tkinter nao importou. Reinstale o Python com suporte a tcl/tk.
)

%PYTHON_BIN% -m venv .venv
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
pip install -r requirements.txt

echo.
echo Pronto. Para executar:
echo   scripts\run.bat
echo ou:
echo   .venv\Scripts\activate ^&^& python app.py
endlocal
