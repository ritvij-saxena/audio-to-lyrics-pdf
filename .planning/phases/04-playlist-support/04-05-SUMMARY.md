---
phase: 04-playlist-support
plan: 05
subsystem: infra
tags: [docker, shell, batch, launcher, ux]

# Dependency graph
requires:
  - phase: 04-playlist-support plan 01
    provides: web server running on localhost:8000 via docker compose up
provides:
  - Double-clickable macOS launcher (start.command) with full Docker lifecycle management
  - Double-clickable Windows launcher (start.bat) with full Docker lifecycle management
affects: []

# Tech tracking
tech-stack:
  added: []
  patterns:
    - "cd to script directory at startup so launchers work when double-clicked from any location"
    - "curl polling loop to wait for HTTP server readiness before opening browser"
    - "Docker image inspect to detect first-run and trigger build automatically"

key-files:
  created:
    - start.command
    - start.bat
  modified: []

key-decisions:
  - "start.command uses cd $(dirname $0) so macOS double-click from Finder works regardless of launch directory"
  - "start.bat uses cd /d %~dp0 for the same reason on Windows"
  - "Docker daemon check separate from install check on macOS — launcher auto-starts Docker Desktop via open -a Docker"
  - "WAIT_LOOP in start.bat has no timeout cap — compose up returns quickly once image is built so infinite loop is acceptable"
  - "start.command waits 30 iterations (60s max) for Docker Desktop to start before giving up with friendly message"

patterns-established:
  - "Launcher pattern: check installed → check running → build if needed → up -d → wait for ready → open browser → wait for user → down"

requirements-completed: [PIPE-02]

# Metrics
duration: 3min
completed: 2026-02-20
---

# Phase 4 Plan 05: Launcher Scripts Summary

**Double-clickable macOS and Windows launchers that handle the full Docker app lifecycle: install check, daemon check, first-run build, compose up, browser open, and clean compose down on exit**

## Performance

- **Duration:** 3 min
- **Started:** 2026-02-20T14:54:17Z
- **Completed:** 2026-02-20T14:57:00Z
- **Tasks:** 2
- **Files modified:** 2

## Accomplishments

- `start.command` (macOS): checks Docker installed, auto-starts Docker Desktop if not running, builds image on first run, starts compose, waits for localhost:8000, opens browser, shuts down cleanly on Enter
- `start.bat` (Windows): equivalent lifecycle for Windows using batch scripting, curl WAIT_LOOP, and `start ""` browser open
- Both launchers use `cd` to their own directory so they work correctly when double-clicked from Finder/Explorer regardless of launch location

## Task Commits

Each task was committed atomically:

1. **Task 1: Create start.command for macOS** - `2d4ba39` (feat)
2. **Task 2: Create start.bat for Windows** - `1fa3090` (feat)

**Plan metadata:** (docs commit follows)

## Files Created/Modified

- `start.command` - macOS double-clickable launcher: Docker check, daemon auto-start, first-run build, compose up, curl wait, browser open, compose down on Enter
- `start.bat` - Windows double-clickable launcher: docker info check, first-run build, compose up, curl WAIT_LOOP, browser open via start, compose down on key press

## Decisions Made

- `start.command` uses `cd "$(dirname "$0")"` so macOS Finder double-click sets the correct working directory for `docker compose` to find `docker-compose.yml`
- `start.bat` uses `cd /d "%~dp0"` for the same reason on Windows
- macOS launcher has a 60-second Docker Desktop startup wait (30 iterations x 2s sleep) with graceful failure message
- Windows launcher's WAIT_LOOP has no iteration cap — acceptable because `compose up -d` returns quickly once the image is built and the server starts within seconds
- Docker image inspect used for first-run detection rather than checking image list — more reliable; inspect exits non-zero if image absent

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered

None.

## User Setup Required

None - no external service configuration required.

## Next Phase Readiness

- Launcher scripts complete. Phase 4 (Playlist Support) is now fully implemented.
- Non-technical musicians can double-click to start the app without opening a terminal.
- Phase 4 all 5 plans complete.

---
*Phase: 04-playlist-support*
*Completed: 2026-02-20*

## Self-Check: PASSED

- FOUND: start.command
- FOUND: start.bat
- FOUND: 04-05-SUMMARY.md
- FOUND commit: 2d4ba39
- FOUND commit: 1fa3090
