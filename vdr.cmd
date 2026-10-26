@echo off
rem The Microsoft Store alias answers to "python" without being one, so probe it.
python -c "" >nul 2>&1 && (python "%~dp0tools\vdr.py" %* & goto :eof)
py "%~dp0tools\vdr.py" %*
