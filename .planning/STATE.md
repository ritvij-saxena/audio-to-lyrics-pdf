# Project State

## Project Reference

See: .planning/PROJECT.md (updated 2026-02-18)

**Core value:** Given a YouTube link, produce a formatted lyrics PDF — zero setup friction: git clone → docker compose up → done
**Current focus:** Phase 2 — Web UI and Progress

## Current Position

Phase: 2 of 4 (Web UI and Progress)
Plan: 5 of 5 in current phase
Status: Phase 2 complete — all 5 plans done, human-verified
Last activity: 2026-02-19 — Plan 02-05 complete (Docker image built, PYTHONPATH bug fixed, all 7 E2E tests human-verified)

Progress: [██████████] 100% Phase 2 (5/5 plans)

## Performance Metrics

**Velocity:**
- Total plans completed: 9
- Average duration: 3 min
- Total execution time: 0.3 hours

**By Phase:**

| Phase | Plans | Total | Avg/Plan |
|-------|-------|-------|----------|
| 01-pipeline-foundation | 4 | 13 min | 3 min |
| 02-web-ui-and-progress | 5 | 21 min | 4 min |

**Recent Trend:**
- Last 5 plans: 3 min
- Trend: stable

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
- [Phase 02-web-ui-and-progress Plan 01]: Pipeline extracted to pipeline.py so web server can call run_pipeline() via asyncio.to_thread without subprocessing main.py
- [Phase 02-web-ui-and-progress Plan 01]: PDF filename uses underscores: meta.title.replace(' ', '_') + '.pdf' — locked for both CLI and web paths
- [Phase 02-web-ui-and-progress Plan 01]: progress_cb=None default means CLI passes nothing; web server will pass SSE queue writer
- [Phase 02-web-ui-and-progress]: loop.run_in_executor for blocking pipeline — async event loop never blocked; call_soon_threadsafe bridges executor thread to queue
- [Phase 02-web-ui-and-progress]: Error stored in job_error_user and job_error_detail — /stream substitutes based on ?dev=1 param at delivery time
- [Phase 02-web-ui-and-progress]: Static files mounted at / LAST in FastAPI — if mounted first, shadows all API routes /process /stream /download
- [Phase 02-web-ui-and-progress Plan 03]: evtSource.close() called in both done and error handlers — native EventSource auto-reconnects if not closed; omitting in error handler causes infinite reconnect loops
- [Phase 02-web-ui-and-progress Plan 03]: encodeURIComponent(filename) used in download href — handles PDF filenames with spaces or special characters
- [Phase 02-web-ui-and-progress Plan 03]: Error state keeps URL input visible and filled — user can edit and retry without retyping
- [Phase 02-web-ui-and-progress Plan 04]: ENTRYPOINT removed from Dockerfile, CMD uvicorn used instead — docker compose up starts web server; run.sh overrides with --entrypoint python for CLI use
- [Phase 02-web-ui-and-progress Plan 04]: No version pinning on fastapi or sse-starlette — consistent with yt-dlp unpinned policy; low breakage risk for simple SSE server
- [Phase 02-web-ui-and-progress Plan 05]: PYTHONPATH=/app/src set in Dockerfile ENV — without this, uvicorn cannot resolve src.web_server:app because /app/src is not on sys.path by default in the runtime stage

### Pending Todos

None yet.

### Blockers/Concerns

- whisper.cpp compilation on Alpine Linux: RESOLVED — switched to python:3.11-slim for both stages in Plan 01-01
- FastAPI BackgroundTasks vs. asyncio.to_thread() behavior for long subprocesses — validate in Phase 2 before committing to one pattern
- Docker daemon was not running during Plan 01-01 execution — `docker build --check` and `docker compose config` skipped; full validation deferred to Plan 04

## Session Continuity

Last session: 2026-02-19
Stopped at: Completed 02-web-ui-and-progress/02-05-PLAN.md (Phase 2 complete — Docker image built, PYTHONPATH bug fixed, all 7 E2E tests human-verified)
Resume file: None
