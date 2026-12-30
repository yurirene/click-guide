@echo off
REM Gera o pacote PyInstaller no Windows.
setlocal EnableExtensions
cd /d "%~dp0.."

if not exist ".venv\Scripts\python.exe" (
  echo Ambiente virtual nao encontrado. Rode scripts\setup.bat primeiro.
  exit /b 1
)

call .venv\Scripts\activate.bat
python -m pip install -q -r requirements-dev.txt
if errorlevel 1 exit /b 1
pyinstaller --noconfirm click_guide.spec
if errorlevel 1 exit /b 1

set "TARGET=dist\ClickGuide"
if not exist "%TARGET%" mkdir "%TARGET%"
for %%D in (audios configuracoes musicas playlists) do (
  if exist "%%D" (
    xcopy /E /I /Y "%%D" "%TARGET%\%%D" >nul
  ) else (
    if not exist "%TARGET%\%%D" mkdir "%TARGET%\%%D"
  )
)
if not exist "%TARGET%\logs" mkdir "%TARGET%\logs"

echo.
echo Pacote gerado em %TARGET%\
echo Execute %TARGET%\ClickGuide.exe
echo Distribua a pasta inteira (exe + audios\ + configuracoes\ + musicas\ + playlists\).
endlocal
