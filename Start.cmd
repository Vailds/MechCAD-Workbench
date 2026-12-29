@echo off
setlocal
cd /d "%~dp0"
set "MECH_PORT=8896"
if "%~1"=="--trusted-python" set "MECH_PORT=8793"
set "PY=.venv\Scripts\python.exe"
if not exist "%PY%" py -3.12 -m venv .venv
if not exist "%PY%" python -m venv .venv
if not exist "%PY%" (
  echo Please install 64-bit Python 3.12, then run Start.cmd again.
  goto fail
)
"%PY%" -c "import cadquery as cq; assert cq.__version__=='2.8.0'" 2>nul
if not errorlevel 1 goto run
"%PY%" -m pip install -r requirements.txt
if errorlevel 1 goto fail
:run
"%PY%" -c "import socket,sys;s=socket.socket();sys.exit(s.connect_ex(('127.0.0.1',%MECH_PORT%)))"
if errorlevel 1 goto launch
start "" "http://127.0.0.1:%MECH_PORT%/"
exit /b
:launch
"%PY%" server.py --open %1
if not errorlevel 1 exit /b
:fail
pause
