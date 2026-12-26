@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    py -3.12 -m venv .venv || python -m venv .venv || goto fail
)
if not exist ".venv\installed.flag" (
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto fail
    echo ready > ".venv\installed.flag"
)
echo Open http://127.0.0.1:5050 when the server is ready
".venv\Scripts\python.exe" app.py || goto fail
exit /b
:fail
echo Check the error above. Use Python 3.12 and see README.md for manual setup.
pause
exit /b 1
