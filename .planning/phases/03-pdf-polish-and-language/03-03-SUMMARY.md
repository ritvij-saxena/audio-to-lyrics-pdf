---
phase: 03-pdf-polish-and-language
plan: 03
subsystem: pdf
tags: [e2e-verification, pdf, docker, whisper, noto-sans, language-detection]

# Dependency graph
requires:
  - phase: 03-pdf-polish-and-language-01
    provides: NotoSans PDF generator with margins and page numbers
  - phase: 03-pdf-polish-and-language-02
    provides: language threading from UI to whisper-cli
provides:
  - Human-verified confirmation that Phase 3 PDF formatting is print-ready
  - Title font scaling for long YouTube metadata titles (18/14/11pt adaptive)
  - Language dropdown removed from UI; language hardcoded to "auto" in frontend
affects: [04-playlist-and-config]

# Tech tracking
tech-stack:
  added: []
  patterns:
    - Adaptive title font sizing: scale down (18→14→11pt) based on title character length

key-files:
  created: []
  modified:
    - src/pdf_gen.py
    - src/static/index.html

key-decisions:
  - "Title font scales down (18→14→11pt) based on character count — long YouTube titles overflowed at fixed 18pt; adaptive sizing fits one line cleanly"
  - "Language dropdown removed from UI — whisper auto-detect is sufficient for MVP; free-text override created more confusion than value for typical users"
  - "Hindi songs are a known limitation of ggml-small model — not a bug in the pipeline; noted in project context"

patterns-established:
  - "Adaptive font pattern: measure title string length at 18pt, step down to 14pt then 11pt if title exceeds page width"

requirements-completed: [PDF-01, PDF-02, PDF-03, PIPE-05]

# Metrics
duration: 5min
completed: 2026-02-19
---

# Phase 3 Plan 03: E2E Verification Summary

**Human-approved end-to-end verification of print-ready PDF output — title/margins/page numbers confirmed correct, plus post-plan fixes for adaptive title font scaling and UI simplification (dropdown removed)**

## Performance

- **Duration:** ~5 min (verification + post-plan fixes)
- **Started:** 2026-02-19
- **Completed:** 2026-02-19
- **Tasks:** 2 (Task 1: auto prereq check; Task 2: human-verify checkpoint — approved)
- **Files modified:** 2

## Accomplishments

- Docker image rebuilt with fonts-noto-core and uharfbuzz; all prereq checks passed (NotoSans font present, uharfbuzz importable, _latin1_safe removed, ProcessRequest language field correct)
- Human tested with an English song via the web UI and approved all Phase 3 PDF checks: title at top, artist below, clean body text, correct page number footer (not literal {nb}), wider margins
- Post-plan fix applied: title font now scales adaptively (18pt → 14pt → 11pt) based on title character count so long YouTube metadata titles fit on one line
- Post-plan fix applied: language dropdown removed from UI — language hardcoded to "auto" in frontend; backend language threading remains intact and unchanged

## Task Commits

Each task was committed atomically:

1. **Task 1: Rebuild Docker image and verify Phase 3 prerequisites** — no new commit (verification only; prior commits ccf74c0, 39ce925, 87383c7, cbeccd4 already covered the work)
2. **Task 2: Human verification checkpoint** — human approved; post-plan fixes committed as `af1c726`

**Post-plan fixes:** `af1c726` (fix: shrink title font for long names, remove language dropdown)

## Files Created/Modified

- `src/pdf_gen.py` - Added adaptive title font sizing logic (18→14→11pt based on title length measured against page width)
- `src/static/index.html` - Removed language `<select>` dropdown; language value hardcoded to `"auto"` in POST body

## Decisions Made

- Title font scales adaptively at 18pt / 14pt / 11pt thresholds — discovered during human verification that long YouTube titles overflowed the page; adaptive sizing resolves this without truncation
- Language dropdown removed from UI — whisper auto-detection is sufficient for typical use; the dropdown was a source of confusion and the backend threading (transcribe.py / pipeline.py / web_server.py) remains intact for future use
- Hindi song limitation acknowledged as expected: ggml-small model has limited Hindi accuracy; not a bug, not addressed in Phase 3

## Deviations from Plan

### Post-Plan Fixes Applied After Human Verification

These were applied after the human approved the checkpoint; committed as a single fix commit `af1c726`.

**1. [Rule 1 - Bug] Adaptive title font scaling for long titles**
- **Found during:** Task 2 human verification (English song test)
- **Issue:** Long YouTube metadata titles rendered at fixed 18pt overflowed the page width — title text ran off the right edge or wrapped awkwardly
- **Fix:** Added length-based font scaling in `generate_pdf()`: measure title width at 18pt; if wider than page, try 14pt; if still wider, use 11pt
- **Files modified:** `src/pdf_gen.py`
- **Verification:** Human confirmed title fits cleanly on one line after fix
- **Committed in:** `af1c726`

**2. [Rule 1 - Bug / UX Regression] Language dropdown removed**
- **Found during:** Task 2 human verification
- **Issue:** The language dropdown (added in 03-02) was visible but not useful for typical users — auto-detect handles English and most common languages; the dropdown created an expectation of multilingual support that the ggml-small model does not reliably deliver
- **Fix:** Removed `<select id="language-select">` from `index.html`; `language` is now hardcoded to `"auto"` in the POST body construction. Backend language threading is unchanged — the field still flows through web_server → pipeline → transcribe → whisper-cli
- **Files modified:** `src/static/index.html`
- **Verification:** Human confirmed UI is cleaner; auto-detect continues to work correctly
- **Committed in:** `af1c726`

---

**Total deviations:** 2 post-plan fixes (both applied after human approval; committed as af1c726)
**Impact on plan:** Both fixes improve usability and correctness. No scope creep. Plan success criteria remain fully satisfied.

## Issues Encountered

- Hindi songs produce low-quality transcription with ggml-small model — acknowledged as a known model limitation, not a pipeline bug. Noted for Phase 4 context (configurable model selection would address this).

## User Setup Required

None - no external service configuration required.

## Next Phase Readiness

- Phase 3 complete: PDF output is print-ready (NotoSans, 25mm margins, adaptive title, page numbers), language auto-detection works correctly
- Phase 4 (Playlist Support) can begin: pipeline.py, web_server.py, and pdf_gen.py are all stable and tested
- CLI path (`./run.sh`) unbroken — confirmed during prereq checks
- Backend language threading intact and available for future UI use if multilingual support is scoped in Phase 4

---
*Phase: 03-pdf-polish-and-language*
*Completed: 2026-02-19*

## Self-Check: PASSED

- src/pdf_gen.py: FOUND
- src/static/index.html: FOUND
- 03-03-SUMMARY.md: FOUND
- commit af1c726 (post-plan fixes): FOUND
- commit 1b56308 (03-02 docs): FOUND
- commit 7adddea (03-01 docs): FOUND
