@echo off
rem The Microsoft Store alias answers to "python" without being one, so probe it.
python -c "" >nul 2>&1
if not errorlevel 1 (
    python "%~dp0tools\vdr.py" %*
) else (
    py "%~dp0tools\vdr.py" %*
)
rem Without this the exit code is lost, and `vdr status --check` always passes.
exit /b %errorlevel%
