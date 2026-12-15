@echo off
setlocal
cd /d "%~dp0"
docker info >nul 2>&1
if errorlevel 1 (
  echo Install or start Docker Desktop in Linux container mode and try again.
  pause
  exit /b 1
)
docker compose up -d --build --wait --wait-timeout 180
if errorlevel 1 (
  echo Startup failed. Check docker compose logs.
  pause
  exit /b 1
)
start "" http://127.0.0.1:8000
echo To enable local AI, download the two models once. See README.md.
choice /M "Pull llama3.2:3b and nomic-embed-text now"
if errorlevel 2 exit /b 0
docker compose exec -T ollama ollama pull llama3.2:3b && docker compose exec -T ollama ollama pull nomic-embed-text
if errorlevel 1 pause
