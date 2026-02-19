---
phase: 01-pipeline-foundation
plan: "02"
subsystem: pipeline
tags: [python, yt-dlp, ffmpeg, whisper-cli, fpdf2, abc, plugin-architecture]

# Dependency graph
requires:
  - phase: 01-pipeline-foundation/01-01
    provides: Docker image with whisper-cli, yt-dlp, ffmpeg, fpdf2 installed
provides:
  - AudioSource ABC plugin interface with TrackMetadata dataclass
  - YouTubeSource concrete plugin: yt-dlp download + ffmpeg WAV conversion
  - transcribe() whisper-cli subprocess wrapper using -otxt for reliable output
  - generate_pdf() fpdf2-based PDF with title/artist header and lyrics body
  - main.py pipeline orchestrator with SOURCES dispatch and full error handling
affects:
  - 01-pipeline-foundation/01-03
  - 01-pipeline-foundation/01-04

# Tech tracking
tech-stack:
  added:
    - yt-dlp (YouTube metadata and audio download)
    - fpdf2 (PDF generation)
    - ffmpeg subprocess (WAV conversion to 16kHz mono 16-bit)
    - whisper-cli subprocess (speech-to-text transcription)
  patterns:
    - Plugin architecture via ABC: new sources implement AudioSource and register in SOURCES list
    - WAV normalization: all sources must produce 16kHz mono 16-bit WAV for whisper-cli
    - Temp directory pattern: download/transcribe in tempfile.TemporaryDirectory, output to /output

key-files:
  created:
    - src/sources/__init__.py
    - src/sources/base.py
    - src/sources/youtube.py
    - src/transcribe.py
    - src/pdf_gen.py
    - src/utils.py
    - src/main.py
  modified: []

key-decisions:
  - "Plugin dispatch via SOURCES list with validate_url — adding new sources requires only subclassing AudioSource and appending to SOURCES"
  - "whisper-cli -otxt flag used instead of stdout capture — progress logs mixed with transcript in stdout make stdout unreliable"
  - "WAV normalization (16kHz mono 16-bit) done in YouTubeSource.download — whisper-cli requires this exact format"

patterns-established:
  - "Plugin pattern: AudioSource ABC enforces validate_url/download/get_metadata contract at instantiation"
  - "Safe title pattern: strip non-alphanumeric chars in YouTubeSource.get_metadata for filesystem-safe PDF filenames"
  - "Error exit pattern: all errors in main() print to stderr and sys.exit(1)"

requirements-completed: [ARCH-01, PIPE-01]

# Metrics
duration: 2min
completed: 2026-02-18
---

# Phase 1 Plan 02: Python Pipeline Implementation Summary

**AudioSource ABC plugin system + YouTubeSource (yt-dlp/ffmpeg) + whisper-cli transcription wrapper + fpdf2 PDF generator wired together in a main.py orchestrator**

## Performance

- **Duration:** 2 min
- **Started:** 2026-02-19T02:59:10Z
- **Completed:** 2026-02-19T03:00:58Z
- **Tasks:** 2
- **Files modified:** 7

## Accomplishments

- AudioSource ABC enforces the plugin contract (validate_url, download, get_metadata) — instantiating the ABC directly raises TypeError
- YouTubeSource downloads best audio via yt-dlp, converts to 16kHz mono 16-bit WAV via ffmpeg for whisper-cli compatibility
- transcribe() wraps whisper-cli using -otxt flag (avoids progress log contamination in stdout), reads back the .txt output file
- generate_pdf() produces fpdf2-based PDF with centered title, artist line, and multi-cell lyrics body
- main.py wires all components: URL dispatch via SOURCES list, temp dir for intermediate files, /output for final PDFs, non-zero exit on all failure paths

## Task Commits

Each task was committed atomically:

1. **Task 1: AudioSource plugin architecture and YouTubeSource implementation** - `6fca613` (feat)
2. **Task 2: Transcription, PDF generation, utility functions, and pipeline orchestrator** - `dba82be` (feat)

## Files Created/Modified

- `src/sources/__init__.py` - Package marker for sources module
- `src/sources/base.py` - AudioSource ABC with validate_url/download/get_metadata abstract methods; TrackMetadata dataclass
- `src/sources/youtube.py` - YouTubeSource: yt-dlp metadata extraction, yt-dlp audio download, ffmpeg WAV conversion
- `src/transcribe.py` - whisper-cli subprocess wrapper; uses -otxt + --output-file, reads .txt output back
- `src/pdf_gen.py` - fpdf2 FPDF-based PDF generator with title (bold 18pt), artist (italic 12pt), lyrics body (11pt)
- `src/utils.py` - sanitize_filename() utility stripping unsafe filesystem characters
- `src/main.py` - Pipeline orchestrator: SOURCES dispatch, tempfile for intermediates, /output for PDF, error handling

## Decisions Made

- Plugin dispatch via SOURCES list with validate_url — adding new sources requires only subclassing AudioSource and appending to SOURCES in main.py
- whisper-cli -otxt flag used instead of stdout capture — whisper-cli mixes progress logs with transcript on stdout, making stdout unreliable; -otxt writes a clean .txt file
- WAV normalization (16kHz mono 16-bit pcm_s16le) performed in YouTubeSource.download — whisper-cli requires this exact format regardless of source

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered

None.

## User Setup Required

None - no external service configuration required.

## Next Phase Readiness

- Complete Python pipeline is in place: src/ has all 7 modules ready
- Pipeline runs fully inside Docker container (no host dependencies)
- Plan 03 (web API / FastAPI layer) can now wrap main.py logic in HTTP endpoints
- Concern carried forward: FastAPI BackgroundTasks vs asyncio.to_thread() behavior for long subprocesses — validate in Phase 2 (Plan 03) before committing to one pattern

---
*Phase: 01-pipeline-foundation*
*Completed: 2026-02-18*
