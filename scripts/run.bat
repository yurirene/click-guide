@echo off
REM Executa o Click Guide no Windows.
setlocal EnableExtensions
cd /d "%~dp0.."

if not exist ".venv\Scripts\python.exe" (
  echo Ambiente virtual nao encontrado. Rode scripts\setup.bat primeiro.
  exit /b 1
)

".venv\Scripts\python.exe" app.py %*
endlocal
