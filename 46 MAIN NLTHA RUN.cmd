@echo off
rem Module 46. Main nonlinear run of the final building, M0 to M6. Guide: docs/programs/MAIN_NLTHA_RUN.md
setlocal
cd /d "%~dp0"
if errorlevel 1 exit /b 1
set "PYW=D:\condaenvs\etabs_env312\pythonw.exe"
if /i "%CONDA_DEFAULT_ENV%"=="etabs_env312" set "PYW=%CONDA_PREFIX%\pythonw.exe"
set "OUTPUTS=%~dp0..\outputs"
if not exist "%OUTPUTS%\OutriggerBeams\T3\Nonlinear_M0_M6" set "OUTPUTS=%USERPROFILE%\Documents\ChatGPT\Opensees\outputs"
if not exist "%PYW%" (
    echo Please activate the etabs_env312 Conda environment.
    pause
    exit /b 1
)
if not exist "%OUTPUTS%\OutriggerBeams\T3\Nonlinear_M0_M6" (
    echo The folder of the saved runs could not be found.
    pause
    exit /b 1
)
set "MKL_NUM_THREADS=1"
set "OPENBLAS_NUM_THREADS=1"
set "OMP_NUM_THREADS=1"
set "PYTHONUTF8=1"
start "" "%PYW%" -B "46_MAIN_NLTHA_RUN.py" "%OUTPUTS%"
