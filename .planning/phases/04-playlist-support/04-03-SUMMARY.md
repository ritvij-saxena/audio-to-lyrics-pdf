---
phase: 04-playlist-support
plan: 03
subsystem: ui
tags: [html, css, javascript, sse, playlist, zip, checkbox]

# Dependency graph
requires:
  - phase: 04-playlist-support plan 01
    provides: run_playlist_pipeline with one_per_song flag, generate_combined_pdf
provides:
  - English notice visible on idle screen
  - One-PDF-per-song checkbox toggle (one_per_song POST field)
  - Free-form SSE playlist progress display in playlist-status element
  - Zip download link in done section for playlist_zip SSE event
  - resetToIdle clears checkbox and hides zip link
affects:
  - 04-02 (web server must accept one_per_song in POST body, emit playlist_zip done event)
  - 04-04 (zip download route must serve file at /download-zip)

# Tech tracking
tech-stack:
  added: []
  patterns:
    - SSE done event parsed as JSON first; plain string fallback — backward-compatible with single-song mode
    - Checkbox state read at click time and sent in POST body — no persistent client state needed
    - playlist-status element shows free-form text for non-STEPS SSE messages — display, not silently drop

key-files:
  created: []
  modified:
    - src/static/index.html

key-decisions:
  - "playlist_zip SSE done event uses JSON parse with try/catch fallback — single-song done events remain plain filenames; no breaking change"
  - "lang-notice placed outside input-section div so it persists across all states (idle, error) — locked user requirement"
  - "toggle-row checkbox placed inside input-section so it hides during processing and done states — matches idle-only intent"

patterns-established:
  - "SSE progress branching: STEPS.indexOf >= 0 activates step indicator; else shows in playlistStatus — extensible for future event types"

requirements-completed: [UI-02, PIPE-02]

# Metrics
duration: 1min
completed: 2026-02-20
---

# Phase 4 Plan 03: Playlist UI Changes Summary

**English notice, one-per-song checkbox, playlist SSE progress display, and zip done path added to index.html — all playlist-aware UI changes complete**

## Performance

- **Duration:** 1 min
- **Started:** 2026-02-20T14:47:21Z
- **Completed:** 2026-02-20T14:48:53Z
- **Tasks:** 2
- **Files modified:** 1

## Accomplishments
- Added "Best results with English songs" notice (locked user instruction) visible on idle screen as `.lang-notice` outside state sections
- Added one-PDF-per-song checkbox (`#one-per-song-cb`) that sends `one_per_song: checked` in POST body and resets on `resetToIdle()`
- Updated SSE progress handler to display free-form playlist status text (instead of silently no-oping on non-STEPS messages)
- Updated done handler to branch on JSON `playlist_zip` type vs plain filename, showing zip or PDF download link accordingly
- Added `#zip-download-link` anchor (hidden by default) in done section pointing to `/download-zip`
- Updated time-hint to mention playlist duration

## Task Commits

Each task was committed atomically:

1. **Task 1: Add English notice and playlist toggle to idle screen** - `6988711` (feat)
2. **Task 2: Update JavaScript for playlist-aware SSE and zip done state** - `1623de1` (feat)

**Plan metadata:** (docs commit follows)

## Files Created/Modified
- `src/static/index.html` - All HTML, CSS, and JavaScript changes for playlist UI support

## Decisions Made
- `playlist_zip` done event parsed via `try { JSON.parse } catch` with fallback to `null` — single-song done events (plain filenames) continue to work unchanged; no server changes needed for backward compat
- `lang-notice` placed outside `#input-section` so it remains visible in both idle and error states (inside input-section would hide during processing)
- `toggle-row` placed inside `#input-section` so checkbox naturally hides during processing and done states
- `playlistStatus.textContent = ''` added in `setState('processing')` to clear stale text from previous run

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered
None.

## User Setup Required
None - no external service configuration required.

## Next Phase Readiness
- UI changes complete; web server (plan 04-02) must accept `one_per_song` field in POST /process body and emit `playlist_zip` JSON done event
- Zip download route (plan 04-04/05) must serve file at `/download-zip` endpoint
- All UI contract points documented in frontmatter `affects` field

---
*Phase: 04-playlist-support*
*Completed: 2026-02-20*
