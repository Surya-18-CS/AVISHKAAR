@echo off
cd /d "%~dp0"
echo Starting PharmaLead AI (Merged Backend + Frontend) on http://127.0.0.1:8000 ...
backend\.venv\Scripts\python.exe run.py
pause
