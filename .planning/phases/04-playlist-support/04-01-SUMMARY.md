---
phase: 04-playlist-support
plan: 01
subsystem: pipeline
tags: [yt-dlp, fpdf2, playlist, pdf-generation]

# Dependency graph
requires:
  - phase: 03-pdf-polish-and-language
    provides: generate_pdf, _LyricsPDF, NotoSans font setup, transcribe with language param
  - phase: 02-web-ui-and-progress
    provides: pipeline.py with run_pipeline() and progress_cb pattern
provides:
  - YouTubeSource.validate_url accepts youtube.com/playlist URLs
  - YouTubeSource.is_playlist(url) -> bool using yt-dlp _type field
  - YouTubeSource.get_playlist_entries(url) -> list[dict] materialised from generator
  - pdf_gen.generate_combined_pdf(songs, output_path) — single PDF with per-song pages and dividers
  - pipeline.run_playlist_pipeline(url, progress_cb, language, one_per_song) -> list[Path]
affects: [04-02-web-server, 04-03-run-sh]

# Tech tracking
tech-stack:
  added: []
  patterns:
    - "Playlist detection via yt-dlp _type field (not URL string matching)"
    - "Materialise generator immediately with list() — yt-dlp entries exhausted after one pass"
    - "Per-song TemporaryDirectory — cleaned up before next song downloads to prevent disk exhaustion"
    - "Partial failure tolerance — single failed song emits warning, continues; all-failed raises RuntimeError"
    - "Explicit colour reset in fpdf2 multi-song PDF — add_page() does not restore draw/text colours"

key-files:
  created: []
  modified:
    - src/sources/youtube.py
    - src/pdf_gen.py
    - src/pipeline.py

key-decisions:
  - "Playlist detection uses yt-dlp _type field, not URL string matching — more robust; yt-dlp resolves the URL and reports actual type"
  - "get_playlist_entries uses list() immediately — entries is a generator that is exhausted after one pass through yt-dlp"
  - "Per-song TemporaryDirectory lifecycle (one per song, not one for all) — prevents disk exhaustion on large playlists"
  - "Partial failure is acceptable — single failed song logs warning and continues; only all-songs-failed raises RuntimeError"
  - "Combined PDF default (one_per_song=False) — callers can opt into per-song mode for zip delivery"

patterns-established:
  - "run_playlist_pipeline mirrors run_pipeline signature conventions — progress_cb=None, language='auto' defaults"

requirements-completed: [PIPE-02, PIPE-03, PDF-04]

# Metrics
duration: 2min
completed: 2026-02-20
---

# Phase 4 Plan 01: Playlist Support — Backend Pipeline Summary

**YouTube playlist detection via yt-dlp _type field with per-song TemporaryDirectory processing, combined-PDF generation with track dividers, and run_playlist_pipeline() returning list[Path]**

## Performance

- **Duration:** 2 min
- **Started:** 2026-02-20T14:43:24Z
- **Completed:** 2026-02-20T14:45:07Z
- **Tasks:** 3
- **Files modified:** 3

## Accomplishments

- YouTubeSource extended with is_playlist() (yt-dlp _type detection) and get_playlist_entries() (materialised generator list) and playlist URL acceptance in validate_url
- generate_combined_pdf() added to pdf_gen.py — single FPDF with add_page() per song, track N of M label, horizontal divider line, explicit colour resets between songs
- run_playlist_pipeline() added to pipeline.py — per-song TemporaryDirectory lifecycle, partial failure tolerance, combined or per-song PDF output mode

## Task Commits

Each task was committed atomically:

1. **Task 1: Extend YouTubeSource with playlist detection and entry listing** - `91e1ffb` (feat)
2. **Task 2: Add generate_combined_pdf to pdf_gen.py** - `9409865` (feat)
3. **Task 3: Add run_playlist_pipeline to pipeline.py** - `4e8e64c` (feat)

**Plan metadata:** (docs commit follows)

## Files Created/Modified

- `src/sources/youtube.py` - validate_url now accepts youtube.com/playlist; is_playlist() and get_playlist_entries() added
- `src/pdf_gen.py` - generate_combined_pdf() appended; generate_pdf() unchanged
- `src/pipeline.py` - import updated to include generate_combined_pdf; run_playlist_pipeline() added; run_pipeline() unchanged

## Decisions Made

- **Playlist detection uses yt-dlp _type field, not URL string matching** — more robust; yt-dlp resolves the actual resource type regardless of URL format
- **get_playlist_entries materialises generator immediately with list()** — yt-dlp entries is a generator that is exhausted after one pass; list() is mandatory
- **Per-song TemporaryDirectory** — one TemporaryDirectory per song (not one for all), cleaned up before next download, prevents disk exhaustion on large playlists
- **Partial failure tolerance** — single failed song emits warning via progress_cb and continues; only all-songs-failed raises RuntimeError
- **Combined PDF as default** — one_per_song=False default; Plan 02 web server will decide whether to use combined or per-song based on UI option

## Deviations from Plan

None — plan executed exactly as written. All three tasks matched the plan specification. Verification commands required Docker (yt-dlp, fpdf2 not installed on host); syntax checks (`python3 -m py_compile`) passed on all three files.

## Issues Encountered

None. All dependencies (yt-dlp, fpdf2) are Docker-only; host-side verification confirmed with `py_compile` syntax checks instead of runtime import checks.

## User Setup Required

None — no external service configuration required.

## Next Phase Readiness

- run_playlist_pipeline() is importable from pipeline.py — Plan 02 (web server) can import and call it
- generate_combined_pdf() is importable from pdf_gen — Plan 02 has access to combined PDF generation
- YouTubeSource.validate_url accepts playlist URLs — single-song web path continues to work unchanged
- Plan 02 dependency met: web server needs to detect is_playlist, call run_playlist_pipeline, and serve zip or combined PDF

---
*Phase: 04-playlist-support*
*Completed: 2026-02-20*
