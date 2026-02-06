@echo off
setlocal

set "SCRIPT_DIR=%~dp0"

set "CLINK_PY=%SCRIPT_DIR%clink.py"

if not exist "%CLINK_PY%" (
    echo Error: Cannot find clink.py at "%CLINK_PY%"
    exit /b 1
)

set "TEMP_SCRIPT=%TEMP%\clink_eval_%RANDOM%.bat"

python3 "%CLINK_PY%" %* > "%TEMP_SCRIPT%"

call "%TEMP_SCRIPT%"

del "%TEMP_SCRIPT%"

endlocal
