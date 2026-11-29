@echo off
rem ncd - runs NCD, then cd to the chosen directory (cmd.exe)
setlocal
set "_DU_CD=%TEMP%\dosutil_cd_%RANDOM%%RANDOM%.txt"
python "%~dp0ncd.py" --cdfile "%_DU_CD%" --cdenc oem %*
set "_DU_DIR="
if exist "%_DU_CD%" (
  for /f "usebackq delims=" %%d in ("%_DU_CD%") do set "_DU_DIR=%%d"
  del "%_DU_CD%" >nul 2>&1
)
endlocal & if not "%_DU_DIR%"=="" cd /d "%_DU_DIR%"
