@echo off
cd /d "%~dp0"
echo Lie To Me - Windows x64 / Python 3.11
echo This installs packages and downloads third-party model weights. See THIRD_PARTY.md.
if exist ".venv\Scripts\python.exe" goto deps
python -c "import sys; assert sys.version_info[:2]==(3,11)" >nul 2>&1
if errorlevel 1 (
  py -3.11 -m venv .venv || goto fail
) else (
  python -m venv .venv || goto fail
)
:deps
".venv\Scripts\python.exe" -c "import sys; assert sys.version_info[:2]==(3,11)" || goto fail
".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto fail
".venv\Scripts\python.exe" -m pip check || goto fail
".venv\Scripts\python.exe" -B scripts\models.py --fetch || goto fail
echo Verifying optional local meaning model...
".venv\Scripts\python.exe" -B scripts\setup_nli.py
if errorlevel 1 echo Optional meaning model unavailable. Retry scripts\setup_nli.py later.
echo Ready. Open Run Lie To Me.cmd.
pause
exit /b 0
:fail
echo Setup failed. Check the output above.
pause
exit /b 1
