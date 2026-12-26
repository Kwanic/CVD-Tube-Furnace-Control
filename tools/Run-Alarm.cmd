@echo off
setlocal DisableDelayedExpansion
rem LabVIEW passes exactly two literal arguments. Eurotherm OPC is 32-bit.
set "host=%SystemRoot%\SysWOW64\cscript.exe"
if not exist "%host%" if /i "%PROCESSOR_ARCHITECTURE%"=="x86" if not defined PROCESSOR_ARCHITEW6432 set "host=%SystemRoot%\System32\cscript.exe"
if not exist "%host%" (
  echo Alarm check failed. The 32-bit Windows Script Host is missing.
  exit /b 1
)
"%host%" //NoLogo //T:65 "%~dp0alarm_ack.vbs" %*
exit /b %errorlevel%
