@echo off
setlocal
rem Copy this launcher to the study workspace alongside outputs and m6-clock-reference.
cd /d "%~dp0outputs\Export5_Full_Core_5s\SoilC_20261219_5s\One_Metre" || goto :missing
set "KOBE_WORKER_REPO=%~dp0m6-clock-reference"
set "KOBE_REVIEW_WORKER=1"
set "PYTHONHOME="
set "PYTHONPATH=%CD%"
if not exist "StepDriverConcurrent\m6_power.py" goto :missing
if not exist "StepDriverConcurrent\m6_cold_replay.py" goto :missing
if not exist "%KOBE_WORKER_REPO%\components\nonlinear_time_history\runner_and_gui.py" goto :missing
if not exist "D:\condaenvs\etabs_env312\pythonw.exe" goto :missing
start "" "D:\condaenvs\etabs_env312\pythonw.exe" -B "StepDriverConcurrent\m6_direct_view.py"
exit /b 0
:missing
echo Check the workspace, pinned worker and etabs_env312 paths in the M6 recovery guide.
pause
exit /b 1
