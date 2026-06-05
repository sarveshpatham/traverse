@echo off
setlocal
set "TRAV_CWD_FILE=%TEMP%\trav-cwd-%RANDOM%-%RANDOM%.tmp"
set "TRAV_TARGET="

where py >nul 2>nul
if %errorlevel% equ 0 (
  py -3 "%~dp0trav.py" --write-cwd "%TRAV_CWD_FILE%" %*
) else (
  python "%~dp0trav.py" --write-cwd "%TRAV_CWD_FILE%" %*
)
set "TRAV_EXIT=%ERRORLEVEL%"

if exist "%TRAV_CWD_FILE%" (
  for /f "usebackq delims=" %%D in ("%TRAV_CWD_FILE%") do set "TRAV_TARGET=%%D"
  del "%TRAV_CWD_FILE%" >nul 2>nul
)

endlocal & if not "%TRAV_TARGET%"=="" cd /d "%TRAV_TARGET%" & exit /b %TRAV_EXIT%
