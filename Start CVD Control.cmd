@echo off
setlocal
set "script=%~dp0MoS2\cvd-control-next\Start-CVD.ps1"
if not exist "%script%" set "script=%~dp0Start-CVD.ps1"
if not exist "%script%" (
  echo CVD startup script missing. Check the MoS2\cvd-control-next folder.
  pause
  exit /b 1
)
if "%~1"=="" goto launch
if /I not "%~1"=="-DryRun" exit /b 2
:launch
"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -ExecutionPolicy Bypass -File "%script%" %~1
set "result=%errorlevel%"
if not "%result%"=="0" if "%~1"=="" pause
exit /b %result%
