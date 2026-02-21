---
phase: 05-model-config-and-hinglish
plan: "02"
subsystem: ui
tags: [html, javascript, python, indic-transliteration, hinglish, language-selector]

# Dependency graph
requires:
  - phase: 05-model-config-and-hinglish
    provides: indic-transliteration installed in Docker image (plan 05-01)
  - phase: 03-pdf-polish-and-language
    provides: language threading through pipeline and web server (language param in run_pipeline)
provides:
  - Language dropdown in web UI with Auto-detect / English / Hindi (outputs Hinglish) options
  - langSelect.value wired into POST /process body
  - resetToIdle() resets dropdown to 'auto'
  - romanize_hindi() function in pipeline.py using indic_transliteration DEVANAGARI->IAST
  - Hi-language guard in both run_pipeline() and run_playlist_pipeline()
affects: [future ui changes, future language support extensions]

# Tech tracking
tech-stack:
  added: []
  patterns:
    - Lazy import of indic_transliteration inside romanize_hindi() body to avoid import-time failure in dev
    - Language guard pattern: if language == "hi": text = romanize_hindi(text) applied after transcribe()

key-files:
  created: []
  modified:
    - src/static/index.html
    - src/pipeline.py

key-decisions:
  - "Language dropdown uses fixed <select> with three options — no free-text eliminates invalid ISO code risk"
  - "romanize_hindi() lazy-imports indic_transliteration inside function body — avoids import-time failure if package missing during dev"
  - "Romanization guard applied immediately after transcribe() return, before any PDF generation — ensures both run_pipeline and run_playlist_pipeline are covered"

patterns-established:
  - "Language post-processing guard pattern: if language == 'hi': text = transform(text), applied at transcribe() return site"

requirements-completed: [LANG-01, LANG-02]

# Metrics
duration: 2min
completed: 2026-02-21
---

# Phase 5 Plan 02: Language Selector and Hinglish Romanization Summary

**Language dropdown (Auto-detect/English/Hindi) added to web UI and wired to fetch body; Hindi transcriptions romanized via indic_transliteration DEVANAGARI→IAST before PDF generation**

## Performance

- **Duration:** 2 min
- **Started:** 2026-02-21T01:36:19Z
- **Completed:** 2026-02-21T01:37:44Z
- **Tasks:** 2
- **Files modified:** 2

## Accomplishments
- Language dropdown with three options (Auto-detect, English, Hindi/Hinglish) added to UI before the one-per-song toggle
- `langSelect.value` wired into `POST /process` body replacing the hardcoded `'auto'`
- `resetToIdle()` resets dropdown to `'auto'` so next song always starts in auto-detect mode
- `romanize_hindi()` added to `pipeline.py` using `indic_transliteration.sanscript` DEVANAGARI→IAST
- Both `run_pipeline()` and `run_playlist_pipeline()` apply romanization strictly when `language == 'hi'`
- Updated lang-notice text from small-model limitation note to Hindi/Hinglish capability note

## Task Commits

Each task was committed atomically:

1. **Task 1: Restore language dropdown in index.html and wire to fetch body** - `8b4ddfd` (feat)
2. **Task 2: Add romanize_hindi() to pipeline.py with hi-language guard** - `2d9603a` (feat)

**Plan metadata:** (pending — docs commit follows)

## Files Created/Modified
- `src/static/index.html` - Added .form-row CSS, lang-select dropdown HTML, langSelect JS variable, wired to fetch body, reset in resetToIdle(), updated lang-notice text
- `src/pipeline.py` - Added romanize_hindi() function, if language == "hi" guard in run_pipeline() and run_playlist_pipeline()

## Decisions Made
- `romanize_hindi()` uses a lazy import of `indic_transliteration` inside the function body to avoid import-time failure if the package is absent in local dev environments (package was added to Docker image in plan 05-01, but developers may not have it installed locally)
- Fixed `<select>` dropdown (not free-text input) is the validation strategy — eliminates invalid ISO code injection risk; no server-side validation needed (established in phase 03)
- `resetToIdle()` resets dropdown to `'auto'` so each new song starts from the safe default

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered
None

## User Setup Required
None - no external service configuration required.

## Next Phase Readiness
- Phase 5 (Model Config and Hinglish) is now complete — all 2 plans delivered
- WHISPER_MODEL env var lets users switch models without rebuild (05-01)
- Language dropdown lets users select Hindi and receive Hinglish PDF output (05-02)
- Project is feature-complete per ROADMAP

---
*Phase: 05-model-config-and-hinglish*
*Completed: 2026-02-21*
