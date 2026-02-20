---
phase: 03-pdf-polish-and-language
plan: 02
subsystem: pipeline
tags: [whisper, language-detection, fastapi, pydantic, html-select]

# Dependency graph
requires:
  - phase: 02-web-ui-and-progress
    provides: web_server.py with ProcessRequest model and run_pipeline() integration
  - phase: 03-pdf-polish-and-language-01
    provides: pipeline.py extracted with run_pipeline() callable
provides:
  - transcribe() with explicit -l flag for whisper-cli (auto-detection by default)
  - run_pipeline() threads language kwarg end-to-end
  - ProcessRequest with language field
  - UI language dropdown with 13 languages + auto-detect; POST body includes language value
affects: [future transcription features, CLI usage, web UI]

# Tech tracking
tech-stack:
  added: []
  patterns: [end-to-end kwarg threading from UI through FastAPI Pydantic model to subprocess flag]

key-files:
  created: []
  modified:
    - src/transcribe.py
    - src/pipeline.py
    - src/web_server.py
    - src/static/index.html

key-decisions:
  - "language defaults to 'auto' at every layer — omitting the language arg is always safe and backward-compatible with CLI usage"
  - "Fixed <select> dropdown is the validation strategy — no free-text input eliminates invalid ISO code injection risk"
  - "resetToIdle() resets dropdown to 'auto' so next song starts clean"

patterns-established:
  - "Kwarg threading pattern: UI value -> JSON body -> Pydantic field -> function param -> subprocess flag"

requirements-completed: [PIPE-05]

# Metrics
duration: 1min
completed: 2026-02-20
---

# Phase 3 Plan 02: Language Detection Fix and UI Dropdown Summary

**whisper-cli language flag added (-l auto default, user-selectable via 13-language dropdown threaded from HTML select through FastAPI to subprocess)**

## Performance

- **Duration:** 1 min
- **Started:** 2026-02-20T04:05:34Z
- **Completed:** 2026-02-20T04:06:44Z
- **Tasks:** 2
- **Files modified:** 4

## Accomplishments
- Fixed language detection bug: whisper-cli now called with `-l auto` instead of omitting the flag (which caused forced-English transcription of all songs)
- Threaded `language` kwarg through the full stack: transcribe.py -> pipeline.py -> web_server.py -> UI
- Added 13-option language dropdown to the web UI (auto-detect default); POST body includes language value
- resetToIdle() resets dropdown to 'auto' after each completed/failed run

## Task Commits

Each task was committed atomically:

1. **Task 1: Fix language detection in transcribe.py and pipeline.py** - `87383c7` (fix)
2. **Task 2: Add language field to web_server.py and language dropdown to index.html** - `cbeccd4` (feat)

**Plan metadata:** (docs commit — see below)

## Files Created/Modified
- `src/transcribe.py` - Added `language: str = "auto"` param; passes `-l language` to whisper-cli subprocess args
- `src/pipeline.py` - Added `language: str = "auto"` param to `run_pipeline()`; threads it to `transcribe()`
- `src/web_server.py` - `ProcessRequest` gains `language: str = "auto"` Pydantic field; `_run_job()` accepts and passes language to `run_pipeline()`; `create_task` passes `body.language`
- `src/static/index.html` - Language `<select id="language-select">` with 13 options added between URL input and Generate button; `languageSelect.value` included in POST body; `resetToIdle()` resets to 'auto'

## Decisions Made
- `language` defaults to `"auto"` at every layer — omitting the argument is safe and backward-compatible with CLI usage (no breaking change)
- Fixed `<select>` dropdown is the validation strategy: only known-valid ISO 639-1 codes are selectable, so no server-side validation of the language string is needed
- `resetToIdle()` resets dropdown to `"auto"` so next song always starts in auto-detect mode

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered

None.

## User Setup Required

None - no external service configuration required.

## Next Phase Readiness
- Language threading is complete end-to-end; Plan 03-03 (remaining Phase 3 plan) can proceed
- CLI path backward-compatible; `./run.sh` works unchanged with default auto-detect language
- Non-English songs will now be correctly transcribed with whisper's auto-detection instead of being forced through English mode

---
*Phase: 03-pdf-polish-and-language*
*Completed: 2026-02-20*
