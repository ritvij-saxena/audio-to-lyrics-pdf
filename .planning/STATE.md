# Project State

## Project Reference

See: .planning/PROJECT.md (updated 2026-02-18)

**Core value:** Given a YouTube link, produce a formatted lyrics PDF — zero setup friction: git clone → docker compose up → done
**Current focus:** Phase 2 — Web UI and Progress

## Current Position

Phase: 2 of 4 (Web UI and Progress)
Plan: 0 of ? in current phase
Status: Phase 1 complete — Phase 2 not yet planned
Last activity: 2026-02-19 — Phase 1 complete (all 4 plans verified end-to-end)

Progress: [██████████] 100% Phase 1 complete

## Performance Metrics

**Velocity:**
- Total plans completed: 3
- Average duration: 3 min
- Total execution time: 0.1 hours

**By Phase:**

| Phase | Plans | Total | Avg/Plan |
|-------|-------|-------|----------|
| 01-pipeline-foundation | 4 | 13 min | 3 min |

**Recent Trend:**
- Last 5 plans: 2 min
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
- [Phase 01-pipeline-foundation Plan 03]: CLAUDE.md replaced original idea-doc placeholder with complete developer guide — five required sections cover prerequisites, setup, usage, plugin extension, and architecture
- [Phase 01-pipeline-foundation Plan 04]: Switched from ggml-medium (1.5GB, ~5 min/song) to ggml-small (466MB, ~1-2 min/song) — speed acceptable for MVP; configurable model (CONF-01) deferred to v2
- [Phase 01-pipeline-foundation Plan 04]: Output directory changed from ./output/ to ~/Downloads — immediately visible to non-technical users; all docs and docker-compose.yml updated to match

### Pending Todos

None yet.

### Blockers/Concerns

- whisper.cpp compilation on Alpine Linux: RESOLVED — switched to python:3.11-slim for both stages in Plan 01-01
- FastAPI BackgroundTasks vs. asyncio.to_thread() behavior for long subprocesses — validate in Phase 2 before committing to one pattern
- Docker daemon was not running during Plan 01-01 execution — `docker build --check` and `docker compose config` skipped; full validation deferred to Plan 04

## Session Continuity

Last session: 2026-02-19
Stopped at: Phase 1 complete — end-to-end verified, documentation gaps closed. Ready to plan Phase 2 (Web UI and Progress).
Resume file: None
