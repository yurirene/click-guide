@echo off
REM Gera o instalador do Windows: dist\ClickGuide-Setup-VERSAO.exe
setlocal EnableExtensions
cd /d "%~dp0.."

set "ISCC="
for /d %%D in ("%LOCALAPPDATA%\Programs\Inno Setup*" "%ProgramFiles(x86)%\Inno Setup*" "%ProgramFiles%\Inno Setup*") do (
  if exist "%%~D\ISCC.exe" set "ISCC=%%~D\ISCC.exe"
)
if not defined ISCC (
  echo Inno Setup nao encontrado. Instale com:
  echo   winget install --id JRSoftware.InnoSetup --scope user
  exit /b 1
)

call scripts\build.bat
if errorlevel 1 exit /b 1

set "VERSION="
for /f %%V in ('.venv\Scripts\python.exe -c "import click_guide; print(click_guide.__version__)"') do set "VERSION=%%V"
if not defined VERSION (
  echo Nao foi possivel ler a versao do Click Guide.
  exit /b 1
)

"%ISCC%" /Qp "/DAppVersion=%VERSION%" installer\click_guide.iss
if errorlevel 1 exit /b 1

echo.
echo Instalador gerado em dist\ClickGuide-Setup-%VERSION%.exe
endlocal
