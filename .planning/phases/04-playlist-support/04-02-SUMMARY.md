---
phase: 04-playlist-support
plan: 02
subsystem: web-server
tags: [fastapi, sse, playlist, zip-download, keepalive]

# Dependency graph
requires:
  - phase: 04-playlist-support
    plan: 01
    provides: run_playlist_pipeline, YouTubeSource.is_playlist
  - phase: 02-web-ui-and-progress
    provides: web_server.py base with job state, SSE streaming, run_pipeline routing
provides:
  - POST /process accepts one_per_song boolean field (default false)
  - web server routes playlist URLs to run_playlist_pipeline, single-song to run_pipeline
  - SSE done event for playlists carries JSON with type, count (playlist_zip) or plain filename (single)
  - GET /download-zip returns a zip of per-song PDFs with zip_buffer.seek(0) before StreamingResponse
  - SSE keepalive ping every 15 seconds via _keepalive coroutine
affects: [04-03-ui, 04-04-docker, 04-05-e2e]

# Tech tracking
tech-stack:
  added: []
  patterns:
    - "Playlist routing via YouTubeSource.is_playlist() inside executor thread — network call cannot block event loop"
    - "asyncio.ensure_future(_keepalive()) started before executor and cancelled in finally — guarantees cleanup"
    - "zip_buffer.seek(0) before StreamingResponse — mandatory; omitting produces 0-byte download"
    - "job_pdf_paths list separate from scalar job_pdf_path — playlist paths stored separately, no collision with single-song path"
    - "playlist_zip done JSON event — UI (Plan 03) detects type field to show zip link vs PDF link"

key-files:
  created: []
  modified:
    - src/web_server.py

key-decisions:
  - "job_pdf_paths list separate from job_pdf_path scalar — avoids type collision; playlist needs list, single needs Path"
  - "zip_filename omitted from done event JSON, fixed as playlist_lyrics.zip in Content-Disposition header — avoids coupling web_server to playlist title logic"
  - "_keepalive uses asyncio.ensure_future (not create_task) — compatible with Python 3.10 event loop context in _run_job"

# Metrics
duration: 2min
completed: 2026-02-20
---

# Phase 4 Plan 02: Web Server Playlist Routing and Zip Download Summary

**Playlist routing in web_server.py with is_playlist() detection, run_playlist_pipeline() dispatch, /download-zip zip endpoint, and 15-second SSE keepalive pings**

## Performance

- **Duration:** 2 min
- **Started:** 2026-02-20T14:51:03Z
- **Completed:** 2026-02-20T14:52:30Z
- **Tasks:** 2
- **Files modified:** 1

## Accomplishments

- `web_server.py` updated with `run_playlist_pipeline` import, `BytesIO`/`zipfile` imports, and `StreamingResponse` added to fastapi.responses import
- `ProcessRequest` model extended with `one_per_song: bool = False` field
- `job_pdf_paths: list = []` global added alongside existing `job_pdf_path` scalar; reset in `/process` alongside other state resets
- `_keepalive()` async coroutine added — emits SSE ping event every 15 seconds to prevent proxy/browser timeout on long playlist jobs
- `_run_job()` replaced with playlist-routing version: calls `YouTubeSource.is_playlist()` in executor thread (network call), routes to `run_playlist_pipeline()` for playlists and `run_pipeline()` for single songs
- Playlist done events emit JSON `{"type": "playlist_zip", "count": N}` for one_per_song mode, plain filename for combined PDF mode
- `/download-zip` GET endpoint added before static mount — builds zip from `job_pdf_paths`, calls `zip_buffer.seek(0)` before `StreamingResponse`, returns 404 if no paths available

## Task Commits

Each task was committed atomically:

1. **Task 1: Add playlist routing and job state to web_server.py** - `5bb3e24` (feat)
   - Note: Task 2 changes (/download-zip endpoint) were included in this same commit since both tasks modify only web_server.py; the full file rewrite covered both task specifications atomically

**Plan metadata:** (docs commit follows)

## Files Created/Modified

- `src/web_server.py` — playlist routing, keepalive, job_pdf_paths state, /download-zip endpoint, updated imports

## Decisions Made

- **job_pdf_paths list separate from job_pdf_path scalar** — avoids type collision; playlist jobs need a list of Paths while single-song jobs need a single Path
- **zip_filename omitted from done event JSON, fixed in Content-Disposition header** — avoids coupling web_server.py to playlist title logic in pipeline.py; simpler and sufficient
- **_keepalive uses asyncio.ensure_future (not create_task)** — compatible with the running event loop context inside an async function in Python 3.10+

## Deviations from Plan

**1. [Rule 3 - Blocking] Task 1 and Task 2 applied in single write**

- **Found during:** Task 2 setup
- **Issue:** Both Task 1 and Task 2 modify only `src/web_server.py`. Writing Task 1 changes and then applying Task 2 changes via Edit would produce the same result as a single rewrite. Since the full file was rewritten for Task 1 (to correctly integrate all changes), Task 2's /download-zip endpoint was included in that same write.
- **Fix:** Both tasks' changes applied together in one atomic file write, committed as a single feat commit covering the complete plan spec.
- **Files modified:** src/web_server.py
- **Commit:** 5bb3e24

## Self-Check

Verifying all claimed artifacts and commits exist...

## Self-Check: PASSED

- FOUND: src/web_server.py
- FOUND: .planning/phases/04-playlist-support/04-02-SUMMARY.md
- FOUND commit: 5bb3e24 (feat(04-02): add playlist routing, job_pdf_paths state, and SSE keepalive)
