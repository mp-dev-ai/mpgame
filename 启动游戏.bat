@echo off
chcp 65001 >nul
title Loomy Extraction - Game Server
cd /d "%~dp0"

echo ==================================================
echo    Extraction Shooter   WebSocket Server
echo ==================================================
echo.

where node >nul 2>nul
if errorlevel 1 (
  echo [ERROR] Node.js not found. Please install it first:
  echo         https://nodejs.org/
  echo.
  pause
  exit /b 1
)

if not exist "node_modules\ws" (
  echo [First run] Installing dependency: ws ...
  call npm i ws --no-audit --no-fund
  if errorlevel 1 (
    echo [ERROR] npm install failed. Please run manually:  npm i ws
    echo.
    pause
    exit /b 1
  )
)

node server.js

echo.
echo --------------------------------------------------
echo Server stopped.
pause
