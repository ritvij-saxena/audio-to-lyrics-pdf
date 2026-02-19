---
plan: 01-04
phase: 01-pipeline-foundation
status: complete
completed: 2026-02-19
---

# Plan 01-04 Summary: End-to-End Verification

## What Was Built

Verified the complete Phase 1 pipeline end-to-end:
- Docker image builds successfully with whisper-cli binary and model baked in
- `./run.sh <youtube-url>` produces a PDF in `~/Downloads/`
- Human-confirmed: PDF contains song title and recognizable lyrics

## Issues Found and Fixed

1. **Unicode crash** (`♪` character) — `pdf_gen.py` now strips chars outside Latin-1 range before writing to Helvetica PDF. Unicode font support deferred to Phase 3.
2. **Output location** — changed from `./output/` to `~/Downloads/` for immediate accessibility.
3. **Model size** — switched from `medium` (1.5GB, ~5 min/song) to `small` (466MB, ~1-2 min/song). Speed still noted as a concern — configurable model size (CONF-01) planned for v2.

## Commits

- `05eb77c`: fix(01-04): strip Unicode chars for Helvetica compat, output to ~/Downloads
- `d661d70`: fix(01-04): switch to small whisper model (~460MB, ~2x faster)

## Key Files

- `Dockerfile` — rebuilt with `ggml-small.bin`
- `src/pdf_gen.py` — `_latin1_safe()` filter added
- `src/transcribe.py` — model path updated to `ggml-small.bin`
- `run.sh` — output dir changed to `~/Downloads`
