@echo off
title AutoShaders setup
cd /d "%~dp0"
set "PY=python3.11"
where python3.11 >nul 2>nul || (
  echo Installation de Python 3.11...
  winget install -e --id Python.Python.3.11 --scope user --silent --accept-package-agreements --accept-source-agreements
  set "PY=%LOCALAPPDATA%\Programs\Python\Python311\python.exe"
)
"%PY%" -m venv .venv || (echo Echec : installe Python 3.11 a la main puis relance. & pause & exit /b 1)
.venv\Scripts\python.exe -m pip install -r requirements.txt
echo.
echo Installation terminee. Lance AutoShaders.bat.
pause
