@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"
if errorlevel 1 exit /b 1
set "PYW=%CONDA_PREFIX%\pythonw.exe"
if /i not "%CONDA_DEFAULT_ENV%"=="etabs_env312" set "PYW=D:\condaenvs\etabs_env312\pythonw.exe"
if not exist "%PYW%" (
    echo Please activate the etabs_env312 Conda environment.
    pause
    exit /b 1
)
start "" "%PYW%" -B -m components.ui.plate_comparison
