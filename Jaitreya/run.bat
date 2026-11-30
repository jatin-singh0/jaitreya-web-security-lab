@echo off
REM Jaitreya - Copyright (c) 2026 Jatin Singh Kushwaha. MIT License (see LICENSE). Do not remove this notice.
REM ---------------------------------------------------------------------------
REM  Jaitreya launcher for Windows
REM
REM  Double-click this file for an interactive menu, or use it from a terminal:
REM
REM      run.bat                 open the menu
REM      run.bat secure          start the shop in secure mode (default site)
REM      run.bat vulnerable      start the intentionally vulnerable demo mode
REM      run.bat test            run the automated test suite
REM      run.bat reset-lab       rebuild the disposable lab database
REM      run.bat reset-main      rebuild the main shop database (asks to confirm)
REM      run.bat setup           only create the virtual environment + databases
REM
REM  On the first run it automatically creates a virtual environment (venv),
REM  installs the dependencies and creates the SQLite databases.
REM ---------------------------------------------------------------------------
setlocal EnableExtensions

REM Always work from the folder that contains this file.
cd /d "%~dp0"
title Jaitreya Launcher

REM Make Python use UTF-8 for console output (product names contain symbols).
set "PYTHONUTF8=1"

if not defined PORT set "PORT=5000"
if not defined HOST set "HOST=127.0.0.1"

set "VENV_PY=%~dp0venv\Scripts\python.exe"
set "PY_CMD="

REM ------------------------------------------------------------ find Python
where py >nul 2>&1
if not errorlevel 1 (
    py -3 -c "import sys" >nul 2>&1
    if not errorlevel 1 set "PY_CMD=py -3"
)
if not defined PY_CMD (
    where python >nul 2>&1
    if not errorlevel 1 (
        python -c "import sys" >nul 2>&1
        if not errorlevel 1 set "PY_CMD=python"
    )
)
if not defined PY_CMD (
    echo.
    echo [ERROR] Python 3 was not found on this computer.
    echo.
    echo   1. Download Python 3.10 or newer from https://www.python.org/downloads/
    echo   2. During installation, tick "Add python.exe to PATH".
    echo   3. Close this window and run run.bat again.
    echo.
    pause
    exit /b 1
)

REM Require Python 3.10+
%PY_CMD% -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>&1
if errorlevel 1 (
    echo.
    echo [ERROR] Python 3.10 or newer is required. Your version is:
    %PY_CMD% --version
    echo Please install a newer version from https://www.python.org/downloads/
    echo.
    pause
    exit /b 1
)

REM -------------------------------------------- virtual environment + setup
if not exist "%VENV_PY%" (
    echo [setup] Creating virtual environment in "venv" ...
    %PY_CMD% -m venv venv
    if errorlevel 1 (
        echo [ERROR] Could not create the virtual environment.
        pause
        exit /b 1
    )
)

echo [setup] Checking dependencies ...
"%VENV_PY%" -m pip install --disable-pip-version-check -q -r requirements.txt
if errorlevel 1 (
    echo.
    echo [ERROR] Installing dependencies failed. Check your internet connection
    echo         and try again.
    pause
    exit /b 1
)

if not exist "database\jaitreya.db" goto :initdb
if not exist "database\lab.db" goto :initdb
goto :afterdb
:initdb
echo [setup] Creating and seeding the databases ...
"%VENV_PY%" database\init_db.py
if errorlevel 1 (
    echo [ERROR] Database setup failed.
    pause
    exit /b 1
)
:afterdb

REM ----------------------------------------------------------- dispatch args
set "ACTION=%~1"
if /i "%ACTION%"=="secure"      goto :secure
if /i "%ACTION%"=="vulnerable"  goto :vulnerable
if /i "%ACTION%"=="test"        goto :tests
if /i "%ACTION%"=="reset-lab"   goto :resetlab
if /i "%ACTION%"=="reset-main"  goto :resetmain
if /i "%ACTION%"=="setup" (
    echo.
    echo [OK] Setup complete. Run "run.bat" again to start the application.
    exit /b 0
)
if not "%ACTION%"=="" (
    echo [ERROR] Unknown option: %ACTION%
    echo Usage: run.bat [secure ^| vulnerable ^| test ^| reset-lab ^| reset-main ^| setup]
    exit /b 1
)

REM -------------------------------------------------------------------- menu
:menu
cls
echo ==============================================================
echo   Jaitreya - Educational Web Security Lab
echo   Created by Jatin Singh Kushwaha
echo ==============================================================
echo.
echo   [1] Start shop - SECURE mode (normal site)
echo   [2] Start shop - VULNERABLE demo mode (localhost only)
echo   [3] Run automated tests
echo   [4] Reset lab database
echo   [5] Reset main shop database
echo   [6] Exit
echo.
choice /c 123456 /n /m "Select an option (1-6): "
if errorlevel 6 goto :end
if errorlevel 5 goto :resetmain
if errorlevel 4 goto :resetlab
if errorlevel 3 goto :tests
if errorlevel 2 goto :vulnerable
if errorlevel 1 goto :secure
goto :menu

REM ---------------------------------------------------------------- actions
:secure
set "SECURITY_MODE=secure"
goto :runapp

:vulnerable
set "SECURITY_MODE=vulnerable"
set "HOST=127.0.0.1"
echo.
echo [WARNING] Vulnerable mode is intentionally insecure. It is bound to
echo           127.0.0.1 only. Never expose it to a network.
goto :runapp

:runapp
echo.
echo Starting Jaitreya in %SECURITY_MODE% mode ...
echo   URL : http://%HOST%:%PORT%/
echo   Stop: press Ctrl+C in this window
echo.
REM Open the browser a few seconds after the server has started.
start "" /min cmd /c "timeout /t 3 /nobreak >nul & start http://%HOST%:%PORT%/"
"%VENV_PY%" app.py
echo.
echo Server stopped.
goto :finish

:tests
echo.
echo Running the automated test suite (this takes about a minute) ...
echo.
"%VENV_PY%" -m unittest discover -s tests -v
goto :finish

:resetlab
echo.
"%VENV_PY%" database\init_db.py --reset-lab
goto :finish

:resetmain
echo.
"%VENV_PY%" database\init_db.py --reset-main
goto :finish

:finish
echo.
if "%ACTION%"=="" (
    pause
    goto :menu
)
pause

:end
endlocal
exit /b 0
