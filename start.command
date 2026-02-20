#!/bin/bash
# Audio to Lyrics PDF — macOS launcher
# Double-click this file to start the app.

# Change to the directory this script lives in — required for docker compose to find files
cd "$(dirname "$0")"

echo ""
echo "╔══════════════════════════════════════╗"
echo "║     Audio to Lyrics PDF              ║"
echo "╚══════════════════════════════════════╝"
echo ""

# Check Docker is installed
if ! command -v docker &> /dev/null; then
  echo "Docker is not installed."
  echo ""
  echo "Please download and install Docker Desktop, then double-click this file again:"
  echo "https://www.docker.com/products/docker-desktop/"
  echo ""
  read -p "Press Enter to open the download page in your browser..."
  open "https://www.docker.com/products/docker-desktop/"
  exit 1
fi

# Check Docker daemon is running — if not, try to open Docker Desktop
if ! docker info &> /dev/null 2>&1; then
  echo "Docker is installed but not running. Starting Docker Desktop..."
  open -a Docker
  echo "Waiting for Docker to start (this may take 30-60 seconds)..."
  for i in $(seq 1 30); do
    sleep 2
    if docker info &> /dev/null 2>&1; then
      echo "Docker is ready."
      break
    fi
    if [ $i -eq 30 ]; then
      echo ""
      echo "Docker did not start in time."
      echo "Please open Docker Desktop manually, wait for it to show 'Docker is running',"
      echo "then double-click this file again."
      read -p "Press Enter to exit..."
      exit 1
    fi
  done
fi

# Build image if it doesn't exist yet
if ! docker image inspect audio-to-lyrics-pdf &> /dev/null 2>&1; then
  echo ""
  echo "First run: building the app (this takes 10-15 minutes, only happens once)..."
  echo ""
  docker compose build
  if [ $? -ne 0 ]; then
    echo ""
    echo "Build failed. Please check the error above."
    read -p "Press Enter to exit..."
    exit 1
  fi
fi

# Start the container in the background
echo "Starting Audio to Lyrics PDF..."
docker compose up -d

# Wait until the web server responds
echo "Waiting for app to be ready..."
for i in $(seq 1 30); do
  sleep 1
  if curl -s http://localhost:8000 > /dev/null 2>&1; then
    break
  fi
  if [ $i -eq 30 ]; then
    echo ""
    echo "App did not start in time. Check logs with: docker compose logs"
    read -p "Press Enter to exit..."
    docker compose down
    exit 1
  fi
done

# Open the browser
open http://localhost:8000

echo ""
echo "✓ App is running at http://localhost:8000"
echo ""
echo "  Your browser should have opened automatically."
echo "  If not, go to: http://localhost:8000"
echo ""
echo "  Press Enter here when you are done to stop the app safely."
echo ""
read

# Shut down cleanly
echo "Stopping app..."
docker compose down
echo "Done. Goodbye!"
