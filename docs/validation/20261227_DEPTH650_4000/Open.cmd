@echo off
setlocal
if "%~1"=="" (start "" "%~dp0index.html" & exit /b 0)
if not defined THESIS_REPO set "THESIS_REPO=%~dp0..\..\kobe-y-drift-nltha-speed"
if not exist "%THESIS_REPO%\01_MAIN_GUI.py" (echo Set THESIS_REPO to the project folder. & exit /b 1)
set "layout=%~2"
if not defined layout set "layout=M5"
pushd "%THESIS_REPO%" || exit /b 1
if /i "%CONDA_DEFAULT_ENV%"=="etabs_env312" (
    python -B "%~dp0Build\connect.py" "%~1" "%layout%"
) else (
    call conda run -n etabs_env312 --no-capture-output python -B "%~dp0Build\connect.py" "%~1" "%layout%"
)
set "code=%errorlevel%"
popd
exit /b %code%
