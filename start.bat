@echo off
setlocal
cd /d "%~dp0"
where uv >nul 2>&1
if not errorlevel 1 (
    uv run --offline python -m azs serve --port 0 --open
) else (
    where py >nul 2>&1
    if not errorlevel 1 (
        py -3 -m azs serve --port 0 --open
    ) else (
        python -m azs serve --port 0 --open
    )
)
if errorlevel 1 pause
