@echo off
setlocal
cd /d "%~dp0"
where uv >nul 2>&1
if errorlevel 1 (
    echo Install uv from https://docs.astral.sh/uv/getting-started/installation/ and try again.
    pause
    exit /b 1
)
uv run --locked --no-dev python launch.py
if errorlevel 1 pause
