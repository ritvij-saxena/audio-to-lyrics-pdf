# Project State

## Project Reference

See: .planning/PROJECT.md (updated 2026-02-18)

**Core value:** Given a YouTube link, produce a formatted lyrics PDF — zero setup friction: git clone → docker compose up → done
**Current focus:** Phase 1 — Pipeline Foundation

## Current Position

Phase: 1 of 4 (Pipeline Foundation)
Plan: 2 of 4 in current phase
Status: In progress
Last activity: 2026-02-18 — Plan 01-02 complete (Python pipeline)

Progress: [██░░░░░░░░] 20% (2/4 plans in phase 1)

## Performance Metrics

**Velocity:**
- Total plans completed: 2
- Average duration: 4 min
- Total execution time: 0.1 hours

**By Phase:**

| Phase | Plans | Total | Avg/Plan |
|-------|-------|-------|----------|
| 01-pipeline-foundation | 2 | 8 min | 4 min |

**Recent Trend:**
- Last 5 plans: 6 min
- Trend: baseline established

*Updated after each plan completion*

## Accumulated Context

### Decisions

Decisions are logged in PROJECT.md Key Decisions table.
Recent decisions affecting current work:

- Whisper-only transcription (no lyrics API) — no API keys, works for any song
- whisper.cpp over Python Whisper — 4-10x faster, no PyTorch dependency in Docker
- Web UI as primary interface — non-technical users need browser access; CLI deferred to v2
- Docker as primary delivery — zero host setup, platform-independent
- [Phase 01-pipeline-foundation]: python:3.11-slim for both Docker stages — Alpine musl libc causes pip wheel failures for multi-tool stack
- [Phase 01-pipeline-foundation]: Static linking (-DBUILD_SHARED_LIBS=0) required for whisper-cli to work in Docker runtime stage without libggml.so
- [Phase 01-pipeline-foundation]: whisper.cpp binary is whisper-cli (renamed from main in 2024) — COPY from builder must use correct path
- [Phase 01-pipeline-foundation Plan 02]: Plugin dispatch via SOURCES list with validate_url — adding new sources requires only subclassing AudioSource and appending to SOURCES
- [Phase 01-pipeline-foundation Plan 02]: whisper-cli -otxt flag used instead of stdout capture — progress logs contaminate stdout; -otxt produces clean .txt file
- [Phase 01-pipeline-foundation Plan 02]: WAV normalization (16kHz mono 16-bit pcm_s16le) done in YouTubeSource.download — whisper-cli requires this exact format

### Pending Todos

None yet.

### Blockers/Concerns

- whisper.cpp compilation on Alpine Linux: RESOLVED — switched to python:3.11-slim for both stages in Plan 01-01
- FastAPI BackgroundTasks vs. asyncio.to_thread() behavior for long subprocesses — validate in Phase 2 before committing to one pattern
- Docker daemon was not running during Plan 01-01 execution — `docker build --check` and `docker compose config` skipped; full validation deferred to Plan 04

## Session Continuity

Last session: 2026-02-18
Stopped at: Completed 01-02-PLAN.md — Python pipeline complete (AudioSource ABC, YouTubeSource, transcribe, pdf_gen, main.py), ready for Plan 03 (FastAPI web layer)
Resume file: None
