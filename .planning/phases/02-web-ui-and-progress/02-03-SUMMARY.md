---
phase: 02-web-ui-and-progress
plan: "03"
subsystem: ui
tags: [html, css, javascript, sse, eventsource, single-page-app, pdf-download]

# Dependency graph
requires:
  - phase: 02-web-ui-and-progress
    plan: "02"
    provides: src/web_server.py with POST /process, GET /stream, GET /download/{filename}
provides:
  - src/static/index.html — self-contained single-page UI, no build step
  - SSE client via EventSource connecting to /stream
  - PDF download via /download/<filename> anchor
  - Four UI states: idle, processing, done, error
  - Dev mode via ?dev=1 URLSearchParams
affects:
  - 02-04-PLAN (Docker image needs src/static/ in COPY and StaticFiles mount to resolve)
  - 02-05-PLAN (end-to-end test validates browser UI flow through entire stack)

# Tech tracking
tech-stack:
  added: []
  patterns:
    - Single-file SPA pattern: all HTML, CSS, JS inline in one file — no build step, no npm, no framework
    - SSE client pattern: EventSource connected after POST /process succeeds; evtSource.close() called in both done and error handlers to prevent auto-reconnect
    - State-machine pattern: setState(state, data) hides all sections then shows only the relevant one — no partial visibility bugs
    - Dev-mode gate pattern: ?dev=1 URLSearchParams routes SSE to /stream?dev=1 which substitutes technical error detail

key-files:
  created:
    - src/static/index.html
  modified: []

key-decisions:
  - "evtSource.close() called in BOTH done and error event handlers — native EventSource auto-reconnects if not explicitly closed; omitting close in error handler would cause infinite reconnect loop on server errors"
  - "Error state keeps URL input visible and filled — user can edit URL and retry without retyping; matches UX expectation for recoverable errors"
  - "Download link uses encodeURIComponent(filename) in href — protects against filenames with spaces or special characters breaking the URL"
  - "setActiveStep(idx) marks 0..idx-1 as done, idx as active, rest pending — single function handles all step state transitions without branching"

patterns-established:
  - "SSE-close-both-handlers pattern: always call evtSource.close() in done AND error handlers to suppress browser auto-reconnect"
  - "State-machine UI pattern: one setState(state) function manages all section visibility — avoids show/hide bugs when adding new states"

requirements-completed: [UI-01, PIPE-04]

# Metrics
duration: 2min
completed: 2026-02-19
---

# Phase 2 Plan 03: Browser UI Summary

**Self-contained single-page HTML/JS/CSS UI — paste a YouTube URL, watch real-time step progress via SSE, download the generated lyrics PDF**

## Performance

- **Duration:** ~2 min
- **Started:** 2026-02-19T22:01:28Z
- **Completed:** 2026-02-19T22:03:30Z
- **Tasks:** 1
- **Files modified:** 1 (1 created)

## Accomplishments
- Created src/static/index.html with four JS-managed UI states: idle, processing, done, error
- SSE client via EventSource; evtSource.close() called in both done and error handlers — prevents auto-reconnect
- Three LOCKED step names displayed as a progress list with CSS spinner + checkmark transitions
- PDF download via /download/<filename> anchor with encodeURIComponent safety
- Error state retains URL input value for easy retry; plain-English error messages in normal mode
- Dev mode via ?dev=1 routes SSE stream to /stream?dev=1 for technical error detail
- "Process another song" resets UI to idle without page reload
- Self-contained: 230 lines, zero external CDN or remote resource references

## Task Commits

Each task was committed atomically:

1. **Task 1: Create src/static/index.html — single-page UI with SSE progress and PDF download** - `07975be` (feat)

**Plan metadata:** TBD (docs: complete plan)

## Files Created/Modified
- `src/static/index.html` — single-page browser UI: form, SSE progress steps, done/error states, PDF download

## Decisions Made
- Called `evtSource.close()` in both `done` and `error` event listeners — the browser's native EventSource auto-reconnects unless explicitly closed; omitting close in either handler would cause infinite reconnection loops
- Used `encodeURIComponent(filename)` when constructing the download href — handles PDF filenames with spaces (e.g., "My Song.pdf") correctly
- Error state keeps the URL input visible and populated — users can correct the URL and click Start again without retyping; matches recoverable-error UX expectation
- `setActiveStep(idx)` marks `0..idx-1` as done and `idx` as active in a single pass — no separate completed-steps tracking needed

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered
None.

## User Setup Required

None - no external service configuration required.

## Next Phase Readiness
- src/static/index.html is ready; web_server.py mounts it via `StaticFiles(directory="src/static", html=True)`
- EventSource connects to GET /stream, form submits to POST /process, download hits GET /download/{filename} — all three server routes implemented in 02-02
- Next: Plan 02-04 updates the Dockerfile/docker-compose to serve the FastAPI app via uvicorn and COPY src/static/ into the image

---
*Phase: 02-web-ui-and-progress*
*Completed: 2026-02-19*

## Self-Check: PASSED

- src/static/index.html: FOUND
- 02-03-SUMMARY.md: FOUND
- Commit 07975be: FOUND (feat(02-03): create src/static/index.html — single-page UI with SSE progress and PDF download)
