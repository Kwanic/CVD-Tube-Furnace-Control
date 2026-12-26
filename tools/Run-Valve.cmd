@echo off
setlocal DisableDelayedExpansion
if not "%~3"=="" goto bad_args
if defined CVD_PYTHON goto configured_python
if exist "%~dp0..\..\labview-automation\runtime\python\python.exe" goto adjacent_python
where /q py.exe
if not errorlevel 1 goto py_launcher
echo Valve request blocked. Configure CVD_PYTHON or install Python 3.
exit /b 9009

:bad_args
echo Valve request blocked. Check the command format.
exit /b 1

:configured_python
"%CVD_PYTHON%" -I -B -X utf8 "%~dp0valve_command.py" "%~1" "%~2"
exit /b %errorlevel%

:adjacent_python
"%~dp0..\..\labview-automation\runtime\python\python.exe" -I -B -X utf8 "%~dp0valve_command.py" "%~1" "%~2"
exit /b %errorlevel%

:py_launcher
py.exe -3 -I -B -X utf8 "%~dp0valve_command.py" "%~1" "%~2"
exit /b %errorlevel%
