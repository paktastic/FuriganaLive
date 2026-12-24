@echo off
rem Starts the furigana overlay. The first run creates the Python environment.
rem It lives in the home folder because the libraries break Windows' 260-character
rem path limit when they are installed inside a deep folder.
setlocal
set "HOME_DIR=%USERPROFILE%\.furigana-overlay"
set "PY=%HOME_DIR%\venv\Scripts\python.exe"
set "UV_PYTHON_INSTALL_DIR=%HOME_DIR%\python"
set "UV=uv"
where uv >nul 2>nul || set "UV=%USERPROFILE%\.local\bin\uv.exe"

fc /b "%~dp0requirements.txt" "%HOME_DIR%\installed.txt" >nul 2>nul && "%PY%" --version >nul 2>nul && goto run

echo Setting up, this takes a minute the first time...
"%UV%" venv --clear --managed-python --python 3.12 "%HOME_DIR%\venv" || goto failed
"%UV%" pip install --python "%PY%" -r "%~dp0requirements.txt" || goto failed
copy /y "%~dp0requirements.txt" "%HOME_DIR%\installed.txt" >nul

:run
if "%~1"=="--setup-only" exit /b 0
cd /d "%~dp0"
"%PY%" -m furigana_overlay %*
if errorlevel 1 pause
exit /b

:failed
echo Setup failed. uv is required: https://docs.astral.sh/uv/
pause
exit /b 1
