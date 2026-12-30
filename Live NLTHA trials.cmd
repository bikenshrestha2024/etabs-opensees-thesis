@echo off
setlocal
cd /d "%~dp0"
if errorlevel 1 exit /b 1
set "PYW=D:\condaenvs\etabs_env312\pythonw.exe"
if /i "%CONDA_DEFAULT_ENV%"=="etabs_env312" set "PYW=%CONDA_PREFIX%\pythonw.exe"
set "OUTPUTS=%~dp0..\outputs"
if not exist "%OUTPUTS%\Study42\Trials" set "OUTPUTS=%USERPROFILE%\Documents\ChatGPT\Opensees\outputs"
if not exist "%PYW%" (
    echo Please activate the etabs_env312 Conda environment.
    pause
    exit /b 1
)
if not exist "%OUTPUTS%\Study42\Trials" (
    echo The local trial folder could not be found.
    pause
    exit /b 1
)
set "MKL_NUM_THREADS=1"
set "OPENBLAS_NUM_THREADS=1"
set "OMP_NUM_THREADS=1"
set "PYTHONUTF8=1"
start "" "%PYW%" -B -m components.ui.trial_runs "%OUTPUTS%" --gui
