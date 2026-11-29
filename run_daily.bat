@echo off
cd /d "%~dp0"
.venv\Scripts\python.exe -X utf8 main.py run --limit 1
