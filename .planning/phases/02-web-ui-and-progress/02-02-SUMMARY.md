---
phase: 02-web-ui-and-progress
plan: "02"
subsystem: api
tags: [fastapi, sse, streaming, asyncio, thread-pool, pdf-download]

# Dependency graph
requires:
  - phase: 02-web-ui-and-progress
    plan: "01"
    provides: src/pipeline.py with run_pipeline(url, progress_cb=None)
provides:
  - src/web_server.py with FastAPI app: POST /process, GET /stream, GET /download/{filename}
  - SSE streaming via sse_starlette.EventSourceResponse
  - Thread-pool execution of blocking pipeline via loop.run_in_executor
  - asyncio.Queue thread-to-async bridge for progress events
  - LOCKED error messages for user-facing error display
affects:
  - 02-03-PLAN (frontend HTML/JS connects to these exact endpoints)
  - 02-04-PLAN (Docker entry point serves this FastAPI app via uvicorn)
  - 02-05-PLAN (end-to-end Docker integration test)

# Tech tracking
tech-stack:
  added:
    - fastapi
    - sse-starlette
    - pydantic (BaseModel for request body)
  patterns:
    - Thread-pool pattern: blocking pipeline runs in asyncio.get_event_loop().run_in_executor(None, ...) — never called directly in async def
    - Queue bridge pattern: thread calls loop.call_soon_threadsafe(queue.put_nowait, ...) to push events from executor thread to async queue
    - Sentinel pattern: job_queue.put_nowait(None) signals SSE generator to stop iteration
    - Serialization pattern: asyncio.Lock() as job_lock — concurrent /process requests rejected with 409
    - Static-mount-last pattern: app.mount("/") declared after all @app.post/get routes to prevent route shadowing

key-files:
  created:
    - src/web_server.py
  modified: []

key-decisions:
  - "loop.run_in_executor(None, lambda: run_pipeline(url, progress_cb)) — lambda captures loop-local progress_cb that uses call_soon_threadsafe"
  - "Error stored in two forms (job_error_user, job_error_detail) — /stream substitutes based on ?dev=1 param at delivery time"
  - "Static files mounted at '/' LAST — if mounted before routes, FastAPI never reaches /process, /stream, /download"
  - "Path(filename).name as path traversal guard in /download/{filename} — strips directory components before lookup"

patterns-established:
  - "Two-error-form pattern: _map_error(exc, dev_mode=False) and _map_error(exc, dev_mode=True) stored separately; SSE endpoint decides which to send based on ?dev=1"
  - "Queue-sentinel pattern: final None in job_queue terminates SSE generator cleanly — no polling, no timeout needed"

requirements-completed: [UI-01, PIPE-04]

# Metrics
duration: 5min
completed: 2026-02-19
---

# Phase 2 Plan 02: Web Server Summary

**FastAPI web server with SSE progress streaming, thread-pool pipeline execution, and PDF download — browser-facing API surface for the audio-to-lyrics-PDF tool**

## Performance

- **Duration:** ~5 min
- **Started:** 2026-02-19T21:49:47Z
- **Completed:** 2026-02-19T21:55:00Z
- **Tasks:** 1
- **Files modified:** 1 (1 created)

## Accomplishments
- Created src/web_server.py with three routes: POST /process, GET /stream, GET /download/{filename}
- Pipeline runs in thread pool via loop.run_in_executor — async event loop never blocked
- asyncio.Queue bridges progress_cb callbacks from executor thread to SSE client
- asyncio.Lock serializes jobs — concurrent /process requests return 409 immediately
- Static files mounted last to prevent route shadowing at "/"
- Path traversal protection via Path(filename).name in /download
- LOCKED error messages implemented exactly as specified in CONTEXT.md/RESEARCH.md

## Task Commits

Each task was committed atomically:

1. **Task 1: Create src/web_server.py with FastAPI, SSE streaming, and PDF download** - `5964ce4` (feat)

**Plan metadata:** TBD (docs: complete plan)

## Files Created/Modified
- `src/web_server.py` - FastAPI application: POST /process, GET /stream, GET /download/{filename}, static mount at "/"

## Decisions Made
- Used `asyncio.get_event_loop()` in `_run_job` and `loop.call_soon_threadsafe(queue.put_nowait, ...)` in progress_cb — the executor thread cannot directly call `await queue.put()` so call_soon_threadsafe is the correct bridge
- Stored `job_error_user` and `job_error_detail` as separate globals — the error happens in the background task but dev mode is determined by the SSE client at connect time; two stored forms enables correct substitution without re-raising
- Sentinel `None` placed in queue after error event to cleanly terminate the SSE generator — prevents the generator from hanging indefinitely waiting for items that will never arrive

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered
None.

## User Setup Required

None - no external service configuration required.

## Next Phase Readiness
- src/web_server.py defines `app` importable by uvicorn as `web_server:app` (from /app/src working directory in Docker)
- POST /process ready for frontend form submission
- GET /stream ready for EventSource JavaScript connection
- GET /download/{filename} ready for frontend download link
- Next: Plan 02-03 creates the HTML/JS frontend that connects to these endpoints

---
*Phase: 02-web-ui-and-progress*
*Completed: 2026-02-19*

## Self-Check: PASSED

- src/web_server.py: FOUND
- 02-02-SUMMARY.md: FOUND
- Commit 5964ce4: FOUND (feat(02-02): create web_server.py with FastAPI, SSE streaming, and PDF download)
