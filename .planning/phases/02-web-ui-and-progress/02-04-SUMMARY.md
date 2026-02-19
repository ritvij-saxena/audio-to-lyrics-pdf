---
phase: 02-web-ui-and-progress
plan: "04"
subsystem: infra
tags: [docker, fastapi, uvicorn, sse-starlette, docker-compose]

# Dependency graph
requires:
  - phase: 02-web-ui-and-progress
    provides: web_server.py FastAPI app (src.web_server:app) and src/static/index.html frontend
provides:
  - Dockerfile runtime stage with FastAPI+sse-starlette installed and CMD uvicorn default
  - docker-compose.yml with port 8000:8000 binding for browser access
  - run.sh CLI path via --entrypoint python override
affects:
  - 02-05-PLAN (end-to-end test / final verification)

# Tech tracking
tech-stack:
  added: [fastapi[standard], sse-starlette]
  patterns:
    - CMD exec form for uvicorn so docker compose up starts web server automatically
    - --entrypoint python override in run.sh for CLI use without ENTRYPOINT lock-in

key-files:
  created: []
  modified:
    - Dockerfile
    - docker-compose.yml
    - run.sh

key-decisions:
  - "ENTRYPOINT removed from Dockerfile — CMD uvicorn used instead so docker compose up starts web server while run.sh can override with --entrypoint python for CLI"
  - "No version pinning on fastapi or sse-starlette — consistent with yt-dlp unpinned policy in this project"

patterns-established:
  - "CMD exec form (JSON array) for uvicorn — prevents shell wrapping, ensures proper SIGTERM propagation and fast shutdown"
  - "CLI override via --entrypoint python + src/main.py arg — decouples Docker image default from CLI usage"

requirements-completed: [UI-01]

# Metrics
duration: 3min
completed: 2026-02-19
---

# Phase 2 Plan 04: Docker Infrastructure Wiring Summary

**ENTRYPOINT removed from Dockerfile, CMD uvicorn added, FastAPI+sse-starlette installed, ports 8000:8000 bound in docker-compose.yml, and run.sh updated with --entrypoint python CLI override**

## Performance

- **Duration:** 3 min
- **Started:** 2026-02-19T22:07:03Z
- **Completed:** 2026-02-19T22:10:49Z
- **Tasks:** 2
- **Files modified:** 3

## Accomplishments

- Dockerfile runtime stage updated: ENTRYPOINT removed, CMD uvicorn exec form added, fastapi[standard] and sse-starlette added to pip install, EXPOSE 8000 added
- docker-compose.yml updated: ports 8000:8000 binding added so browser can reach uvicorn at localhost:8000
- run.sh updated: --entrypoint python override added with src/main.py as command argument so CLI path continues to work without ENTRYPOINT

## Task Commits

Each task was committed atomically:

1. **Task 1: Update Dockerfile runtime stage** - `1de5480` (chore)
2. **Task 2: Update docker-compose.yml and run.sh** - `511cb54` (chore)

**Plan metadata:** (docs commit follows)

## Files Created/Modified

- `Dockerfile` - Runtime stage: added fastapi[standard] + sse-starlette to pip install, added EXPOSE 8000, removed ENTRYPOINT, added CMD ["uvicorn", "src.web_server:app", "--host", "0.0.0.0", "--port", "8000"]
- `docker-compose.yml` - Added ports: ["8000:8000"] binding for browser access
- `run.sh` - Added --entrypoint python override and src/main.py as explicit command arg after image name

## Decisions Made

- **ENTRYPOINT removed, CMD used instead:** This is required because docker compose up must start uvicorn (CMD) while run.sh must run src/main.py (CLI). ENTRYPOINT would force one or the other; removing it and using CMD + --entrypoint override supports both.
- **No version pinning:** fastapi and sse-starlette left unpinned, consistent with the project's yt-dlp unpinned policy. Breaking changes in these libraries are low risk for a simple SSE server.

## Deviations from Plan

None - plan executed exactly as written.

The plan noted that `COPY src/ /app/src/` already recursively copies `src/static/` (no separate COPY needed). This was confirmed — no separate COPY for static/ was added.

## Issues Encountered

None.

## User Setup Required

None - no external service configuration required.

## Next Phase Readiness

- Docker infrastructure fully wired: `docker compose up` will start uvicorn serving the FastAPI web server on port 8000 after image rebuild
- `./run.sh <url>` will continue to work via --entrypoint python override
- Ready for Plan 02-05: end-to-end integration test verifying the full browser-to-PDF pipeline

## Self-Check: PASSED

- Dockerfile: FOUND
- docker-compose.yml: FOUND
- run.sh: FOUND
- 02-04-SUMMARY.md: FOUND
- Commit 1de5480: FOUND
- Commit 511cb54: FOUND

---
*Phase: 02-web-ui-and-progress*
*Completed: 2026-02-19*
