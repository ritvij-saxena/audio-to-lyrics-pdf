---
phase: 03-pdf-polish-and-language
plan: 01
subsystem: pdf
tags: [fpdf2, noto-sans, unicode, ttf, uharfbuzz, docker]

# Dependency graph
requires:
  - phase: 02-web-ui-and-progress
    provides: pdf_gen.py that generate_pdf() is called from pipeline.py
provides:
  - _LyricsPDF FPDF subclass with footer() override for page numbers
  - NotoSans TTF font loaded via add_font() for Unicode rendering
  - 25mm print-safe margins on all sides
  - Page numbers as "Page N/M" in footer on every page
  - uharfbuzz pip package for RTL text shaping in fpdf2
  - fonts-noto-core apt package in Docker runtime stage
affects: [04-playlist-and-config]

# Tech tracking
tech-stack:
  added: [uharfbuzz, fonts-noto-core]
  patterns:
    - FPDF subclassing (_LyricsPDF) for per-page footer injection
    - alias_nb_pages() before add_page() for total-page substitution
    - set_margins() before add_page() so margins apply on page creation
    - add_font() with TTF path for Unicode font support in fpdf2

key-files:
  created: []
  modified:
    - src/pdf_gen.py
    - Dockerfile

key-decisions:
  - "NotoSans-Regular.ttf and NotoSans-Bold.ttf loaded via add_font() — only supported fpdf2 TTF pattern for Unicode"
  - "_latin1_safe() removed entirely — stripping Unicode was harmful for non-Latin transcriptions"
  - "_LyricsPDF subclasses FPDF with footer() override — only fpdf2-supported pattern for per-page footers"
  - "fonts-noto-core (not fonts-noto-cjk) — 12MB vs 56MB; CJK deferred to v2"
  - "alias_nb_pages() must precede add_page() — called after produces literal {nb} string in footer"
  - "set_auto_page_break margin=20mm — reserves space above footer at y=-15"

patterns-established:
  - "FPDF subclass pattern: create _LyricsPDF(FPDF) and override footer() for per-page content"
  - "Font setup order: alias_nb_pages → set_auto_page_break → set_margins → add_font → add_page"

requirements-completed: [PDF-01, PDF-02, PDF-03]

# Metrics
duration: 2min
completed: 2026-02-20
---

# Phase 3 Plan 01: PDF Polish and Language Summary

**Print-ready PDF generator with NotoSans TTF Unicode font, 25mm margins, centered title/artist block, and Page N/M footer via _LyricsPDF FPDF subclass**

## Performance

- **Duration:** 2 min 16 sec
- **Started:** 2026-02-20T03:58:27Z
- **Completed:** 2026-02-20T04:00:43Z
- **Tasks:** 2
- **Files modified:** 2

## Accomplishments

- Replaced Helvetica (Latin-1 only) with NotoSans TTF loaded via fpdf2 add_font() — all non-Latin characters pass through to the font without stripping
- Removed _latin1_safe() which was actively harmful — would have produced empty/broken PDFs for non-Latin songs
- Added _LyricsPDF(FPDF) subclass with footer() override rendering "Page N/M" centered in 9pt on every page; alias_nb_pages() called before add_page() ensures total-page substitution works
- Added fonts-noto-core apt package and uharfbuzz pip package to Dockerfile runtime stage
- Set 25mm print-safe margins and 20mm auto page break margin (reserves footer space)

## Task Commits

1. **Task 1: Install NotoSans fonts and uharfbuzz in Dockerfile** - `ccf74c0` (chore)
2. **Task 2: Rewrite pdf_gen.py with NotoSans, margins, and page numbers** - `39ce925` (feat)

**Plan metadata:** (final commit hash — see below)

## Files Created/Modified

- `src/pdf_gen.py` - Replaced bare FPDF with _LyricsPDF subclass; NotoSans font; 25mm margins; page numbers; removed _latin1_safe()
- `Dockerfile` - Added fonts-noto-core to apt-get and uharfbuzz to pip install in runtime stage

## Decisions Made

- Used `_LyricsPDF(FPDF)` subclass pattern with `footer()` override — fpdf2's only supported approach for per-page footers
- Removed `_latin1_safe()` entirely rather than keeping it as fallback — with TTF font loaded, stripping is harmful not helpful
- `fonts-noto-core` chosen over `fonts-noto-cjk` (56MB) — keeps image lean; CJK deferred to v2
- `alias_nb_pages()` positioned before `add_page()` — if called after, `{nb}` placeholder is never substituted and renders as literal string
- `set_margins()` positioned before `add_page()` — fpdf2 applies margin state at page creation time

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered

- Arabic characters (e.g., `fonts-noto-core`) show a font warning for isolated Arabic glyphs — this is expected behavior since `fonts-noto-core` does not include the full Arabic shaping tables. Characters still pass through to the font (no stripping). Arabic full coverage requires `fonts-noto-extra` (out of scope per plan). Logged for awareness, not a failure.

## User Setup Required

None - no external service configuration required.

## Next Phase Readiness

- PDF generation is Unicode-capable and print-ready; ready for Phase 3 remaining plans
- generate_pdf() function signature unchanged — no callers (pipeline.py) require modification
- Docker image successfully rebuilt and verified with NotoSans font and uharfbuzz available in container

---
*Phase: 03-pdf-polish-and-language*
*Completed: 2026-02-20*

## Self-Check: PASSED

- src/pdf_gen.py: FOUND
- Dockerfile: FOUND
- 03-01-SUMMARY.md: FOUND
- commit ccf74c0 (Task 1): FOUND
- commit 39ce925 (Task 2): FOUND
- _latin1_safe absent: CONFIRMED
- _LyricsPDF present: CONFIRMED
