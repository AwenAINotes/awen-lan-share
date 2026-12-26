@echo off
cd /d "%~dp0"
where pythonw >nul 2>nul
if %errorlevel%==0 goto run_pythonw
where python >nul 2>nul
if %errorlevel%==0 goto run_python
where pyw >nul 2>nul
if %errorlevel%==0 goto run_pyw
echo [ERROR] Python 3 not found in PATH. Please install Python 3.
pause
exit /b 1

:run_pythonw
start "" pythonw "%~dp0lan_share.py"
exit /b 0

:run_python
start "" python "%~dp0lan_share.py"
exit /b 0

:run_pyw
start "" pyw "%~dp0lan_share.py"
exit /b 0
