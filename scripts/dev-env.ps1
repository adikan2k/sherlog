# Session-only settings for working on Sherlog.
# Dot-source it in each new PowerShell window:   . .\scripts\dev-env.ps1
#
# It keeps the two heavy, fast-changing things outside OneDrive:
#   - the Python virtual environment (uv reads UV_PROJECT_ENVIRONMENT)
#   - the DuckDB files               (Sherlog reads SHERLOG_DATA_DIR)
#
# These are set for this window only, on purpose. UV_PROJECT_ENVIRONMENT set for
# the whole user account would redirect every other uv project to this folder.

$sherlogLocal = Join-Path $env:LOCALAPPDATA "sherlog"
$env:UV_PROJECT_ENVIRONMENT = Join-Path $sherlogLocal "venv"
$env:SHERLOG_DATA_DIR = Join-Path $sherlogLocal "data"
New-Item -ItemType Directory -Force -Path $env:SHERLOG_DATA_DIR | Out-Null
