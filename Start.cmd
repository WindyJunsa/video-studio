@echo off
cd /d "%~dp0"
if exist "%~dp0.venv\Scripts\pythonw.exe" (
  start "Video Studio" "%~dp0.venv\Scripts\pythonw.exe" "%~dp0app.py"
) else if exist "%USERPROFILE%\miniconda312\pythonw.exe" (
  start "Video Studio" "%USERPROFILE%\miniconda312\pythonw.exe" "%~dp0app.py"
) else (
  start "Video Studio" pythonw "%~dp0app.py"
)
