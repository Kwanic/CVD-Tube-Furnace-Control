@echo off
setlocal DisableDelayedExpansion
if defined CVD_PYTHON goto configured_python
if exist "%~dp0..\..\labview-automation\runtime\python\python.exe" goto adjacent_python
where /q py.exe
if not errorlevel 1 goto py_launcher
where /q python.exe
if not errorlevel 1 goto path_python
>&2 echo Python 3 was not found. Install Python or set CVD_PYTHON to its executable path.
exit /b 9009

:configured_python
"%CVD_PYTHON%" -I -X utf8 "%~dp0recipe_store.py" %*
exit /b %errorlevel%

:adjacent_python
"%~dp0..\..\labview-automation\runtime\python\python.exe" -I -X utf8 "%~dp0recipe_store.py" %*
exit /b %errorlevel%

:py_launcher
py.exe -3 -I -X utf8 "%~dp0recipe_store.py" %*
exit /b %errorlevel%

:path_python
python.exe -I -X utf8 "%~dp0recipe_store.py" %*
exit /b %errorlevel%
