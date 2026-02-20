@echo off
setlocal

:: Audio to Lyrics PDF — Windows launcher
:: Double-click this file to start the app.

:: Change to the directory this script lives in
cd /d "%~dp0"

echo.
echo  ======================================
echo       Audio to Lyrics PDF
echo  ======================================
echo.

:: Check Docker is available
docker info >nul 2>&1
if %errorlevel% neq 0 (
    echo Docker is not running or not installed.
    echo.
    echo If Docker Desktop is installed, please open it and wait for
    echo it to show "Docker is running", then double-click this file again.
    echo.
    echo If Docker Desktop is not installed, download it from:
    echo https://www.docker.com/products/docker-desktop/
    echo.
    pause
    start "" "https://www.docker.com/products/docker-desktop/"
    exit /b 1
)

:: Build image if it doesn't exist
docker image inspect audio-to-lyrics-pdf >nul 2>&1
if %errorlevel% neq 0 (
    echo First run: building the app (this takes 10-15 minutes, only happens once)...
    echo.
    docker compose build
    if %errorlevel% neq 0 (
        echo.
        echo Build failed. Please check the error above.
        pause
        exit /b 1
    )
)

:: Start the container
echo Starting Audio to Lyrics PDF...
docker compose up -d

:: Wait until the web server responds
echo Waiting for app to be ready...
:WAIT_LOOP
timeout /t 1 >nul
curl -s http://localhost:8000 >nul 2>&1
if %errorlevel% neq 0 goto WAIT_LOOP

:: Open the browser
start "" "http://localhost:8000"

echo.
echo  App is running at http://localhost:8000
echo.
echo  Your browser should have opened automatically.
echo  If not, go to: http://localhost:8000
echo.
echo  Press any key here when you are done to stop the app safely.
echo.
pause >nul

:: Shut down cleanly
echo Stopping app...
docker compose down
echo Done. Goodbye!
