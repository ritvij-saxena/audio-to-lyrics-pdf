---
phase: 02-web-ui-and-progress
plan: "01"
subsystem: api
tags: [pipeline, refactor, progress-callback, pdf]

# Dependency graph
requires:
  - phase: 01-pipeline-foundation
    provides: src/main.py with full pipeline logic, src/transcribe.py, src/pdf_gen.py, src/sources/youtube.py
provides:
  - src/pipeline.py with run_pipeline(url, progress_cb=None) — shared callable for CLI and web server
  - Locked PDF filename convention: underscores instead of spaces
  - Three locked progress_cb step messages: "Downloading audio...", "Transcribing...", "Generating PDF..."
affects:
  - 02-02-PLAN (web_server.py uses run_pipeline via asyncio.to_thread)
  - 02-03-PLAN (SSE progress streaming calls progress_cb)
  - 02-04-PLAN (end-to-end verification of the full web flow)

# Tech tracking
tech-stack:
  added: []
  patterns:
    - Progress callback pattern: run_pipeline accepts optional callable progress_cb; callers pass lambda/queue update
    - Thin CLI wrapper pattern: main.py is <30 lines, all logic delegated to pipeline.py

key-files:
  created:
    - src/pipeline.py
  modified:
    - src/main.py

key-decisions:
  - "Pipeline extracted to pipeline.py so web server can call run_pipeline() via asyncio.to_thread without subprocessing main.py"
  - "PDF filename uses underscores: meta.title.replace(' ', '_') + '.pdf' — locked for both CLI and web paths"
  - "progress_cb silently ignored when None — CLI passes no callback; web server passes SSE queue writer"

patterns-established:
  - "Thin entry-point pattern: main.py imports and calls run_pipeline(), handles errors, prints Done/Error — no business logic"
  - "Progress notification via notify() inner function: if progress_cb is not None: progress_cb(msg)"

requirements-completed: [UI-01, PIPE-04]

# Metrics
duration: 1min
completed: 2026-02-19
---

# Phase 2 Plan 01: Pipeline Extraction Summary

**Pipeline logic extracted from main.py into shared pipeline.py with progress_cb hook and locked underscore PDF filenames**

## Performance

- **Duration:** ~1 min
- **Started:** 2026-02-19T16:32:18Z
- **Completed:** 2026-02-19T16:33:31Z
- **Tasks:** 2
- **Files modified:** 2 (1 created, 1 rewritten)

## Accomplishments
- Created src/pipeline.py exposing run_pipeline(url, progress_cb=None) — zero web dependencies
- Applied locked PDF filename fix: spaces replaced with underscores in generated filenames
- Wired three locked progress callback step messages: "Downloading audio...", "Transcribing...", "Generating PDF..."
- Slimmed main.py from 49 lines to 26 lines — all pipeline logic removed, CLI preserved

## Task Commits

Each task was committed atomically:

1. **Task 1: Create src/pipeline.py with shared pipeline logic and underscore filename fix** - `808231b` (feat)
2. **Task 2: Slim src/main.py to delegate to pipeline.py** - `b95ae04` (feat)

**Plan metadata:** TBD (docs: complete plan)

## Files Created/Modified
- `src/pipeline.py` - Shared pipeline callable: source dispatch, download, transcribe, PDF generation with progress_cb support
- `src/main.py` - CLI entry point rewritten as thin wrapper calling run_pipeline()

## Decisions Made
- Pipeline extracted now (before web server exists) so both paths get identical behavior from day one
- progress_cb=None default means CLI callers pass nothing — no breaking change to run.sh
- ValueError for unknown URL separated from general Exception — gives web server cleaner error handling

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered
None.

## User Setup Required

None - no external service configuration required.

## Next Phase Readiness
- run_pipeline() is ready for web server to call via asyncio.to_thread(run_pipeline, url, progress_cb)
- Progress callback hook in place — SSE plan (02-03) can pass a queue.put function as progress_cb
- CLI still works: ./run.sh <url> continues to function end-to-end
- Next: Plan 02-02 creates FastAPI web_server.py using this pipeline

---
*Phase: 02-web-ui-and-progress*
*Completed: 2026-02-19*

## Self-Check: PASSED

- src/pipeline.py: FOUND
- src/main.py: FOUND
- 02-01-SUMMARY.md: FOUND
- Commit 808231b: FOUND (feat: create pipeline.py)
- Commit b95ae04: FOUND (feat: slim main.py)
