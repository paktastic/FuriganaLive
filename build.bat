@echo off
rem Builds dist\FuriganaLive\FuriganaLive.exe from the source.
setlocal
set "PY=%USERPROFILE%\.furigana-overlay\venv\Scripts\python.exe"
set "UV=uv"
where uv >nul 2>nul || set "UV=%USERPROFILE%\.local\bin\uv.exe"
call "%~dp0start.bat" --setup-only || exit /b 1
"%UV%" pip install --quiet --python "%PY%" pyinstaller==6.22.3 || exit /b 1
cd /d "%~dp0"
"%PY%" -X utf8 build.py
exit /b %errorlevel%
