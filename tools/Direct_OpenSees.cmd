@echo off
setlocal
cd /d "%~dp0.."
if errorlevel 1 exit /b 1
set "PYTHONUTF8=1"
set "MKL_THREADING_LAYER=SEQUENTIAL"
set "MKL_NUM_THREADS=1"
set "OMP_NUM_THREADS=1"
set "OPENBLAS_NUM_THREADS=1"
set "PY=python.exe"
if exist "D:\condaenvs\etabs_env312\python.exe" set "PY=D:\condaenvs\etabs_env312\python.exe"
if defined OPENSEES_PYTHON set "PY=%OPENSEES_PYTHON%"
echo Direct OpenSeesPy - saved M0 to M6 / ULS and SLS
echo Gravity, combinations, ESM, modal, MRSM, initial P-Delta, design and checks.
echo No histories. Run refreshes outdated case code and archives the old copy.
echo Choose Preview to check the current Saved layouts selection without writing results.
choice /C PRQ /N /M "P Preview   R Run all seven   Q Quit: "
if errorlevel 4 exit /b 1
if errorlevel 3 exit /b 0
if errorlevel 2 goto run
if not errorlevel 1 exit /b 1
"%PY%" -u -m components.model.run_all_checks --linear-layouts --update-case-code --dry-run
goto finish
:run
"%PY%" -u -m components.model.run_all_checks --linear-layouts --update-case-code --workers 1
:finish
set "RESULT=%ERRORLEVEL%"
if not "%RESULT%"=="0" echo Check the error above before retrying.
pause
exit /b %RESULT%
