@echo off
setlocal
cd /d "%~dp0"
where uv >nul 2>&1
if not errorlevel 1 (
    uv run --locked --no-dev python -m azs serve --port 0 --open
) else (
    if not exist ".venv\Scripts\python.exe" (
        where py >nul 2>&1
        if not errorlevel 1 (
            py -3 -m venv .venv
        ) else (
            python -m venv .venv
        )
    )
    .venv\Scripts\python.exe -m pip install -r requirements.txt && .venv\Scripts\python.exe -m azs serve --port 0 --open
)
if errorlevel 1 pause
