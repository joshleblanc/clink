@echo off
setlocal EnableDelayedExpansion

REM --- Configuration ---
set "SCRIPT_DIR=%~dp0"
if "%CLINK_INSTALL_DIR%"=="" (
    set "INSTALL_DIR=%USERPROFILE%\.local\bin"
) else (
    set "INSTALL_DIR=%CLINK_INSTALL_DIR%"
)

echo Installing Clink...

REM --- Step 1: Create Directory ---
if exist "%INSTALL_DIR%" goto :COPY_FILES
mkdir "%INSTALL_DIR%"
if %errorlevel% neq 0 (
    echo Error: Could not create directory %INSTALL_DIR%
    goto :FAIL
)

:COPY_FILES
REM --- Step 2: Copy Files ---
if not exist "%SCRIPT_DIR%clink.cmd" (
    echo Error: Could not find clink.cmd in "%SCRIPT_DIR%"
    echo Please ensure the wrapper script is named "clink.cmd"
    goto :FAIL
)

echo Copying files to %INSTALL_DIR%...
copy /Y "%SCRIPT_DIR%clink.cmd" "%INSTALL_DIR%\clink.cmd" >nul
copy /Y "%SCRIPT_DIR%clink.py" "%INSTALL_DIR%\clink.py" >nul

REM --- Step 3: Check PATH ---
REM We use a clean check that avoids parentheses issues
echo %PATH% | find /i "%INSTALL_DIR%" >nul
if %errorlevel% equ 0 goto :VERIFY

echo.
echo Note: %INSTALL_DIR% is not in your PATH.
echo.
set /p "REPLY=Add to User PATH? [y/N] "

if /i "%REPLY%" neq "y" goto :MANUAL_PATH

:ADD_PATH
REM Using PowerShell to safely add to PATH
powershell -NoProfile -ExecutionPolicy Bypass -Command "$p=[Environment]::GetEnvironmentVariable('Path','User'); $np=$p+';%INSTALL_DIR%'; [Environment]::SetEnvironmentVariable('Path',$np,'User')"
echo.
echo Added to User PATH.
echo You will need to restart your terminal for this to take effect.
goto :VERIFY

:MANUAL_PATH
echo.
echo To add manually, search for 'Edit the system environment variables' in Windows.

:VERIFY
REM --- Step 4: Verify Installation ---
echo.
echo Verify installation:
if exist "%INSTALL_DIR%\clink.cmd" (
    call "%INSTALL_DIR%\clink.cmd" --version
)
goto :SUCCESS

:FAIL
exit /b 1

:SUCCESS
echo.
echo clink is ready to use!
endlocal
