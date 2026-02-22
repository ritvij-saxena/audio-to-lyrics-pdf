# Project State

## Project Reference

See: .planning/PROJECT.md (updated 2026-02-18)

**Core value:** Given a YouTube link, produce a formatted lyrics PDF — zero setup friction: git clone → docker compose up → done
**Current focus:** Phase 5 — Model Config and Hinglish

## Current Position

Phase: 5 of 5 (Model Config and Hinglish)
Plan: 3 of 3 in current phase — Plan 05-03 in progress (Task 1 complete)
Status: Executing 05-03 — Docker image rebuilt, container running, awaiting human verification
Last activity: 2026-02-22 — Plan 05-03 Task 1 complete (docker compose build succeeded, all services up: redis + api + worker)

Progress: [#####################] 100% Phase 5 (3/3 plans, 05-03 in progress)

## Performance Metrics

**Velocity:**
- Total plans completed: 11
- Average duration: 3 min
- Total execution time: 0.3 hours

**By Phase:**

| Phase | Plans | Total | Avg/Plan |
|-------|-------|-------|----------|
| 01-pipeline-foundation | 4 | 13 min | 3 min |
| 02-web-ui-and-progress | 5 | 21 min | 4 min |
| 03-pdf-polish-and-language | 3 | 8 min | 3 min |
| 04-playlist-support | 5 (of 5) | 6 min | 1 min |
| 05-model-config-and-hinglish | 2 (of 2) | 4 min | 2 min |

**Recent Trend:**
- Last 5 plans: 2 min
- Trend: stable

*Updated after each plan completion*
| Phase 04-playlist-support P02 | 2 | 2 tasks | 1 files |
| Phase 04-playlist-support P05 | 3 | 2 tasks | 2 files |
| Phase 04-playlist-support P04 | 5 | 2 tasks | 0 files |
| Phase 05-model-config-and-hinglish P01 | 2 | 3 tasks | 4 files |
| Phase 05-model-config-and-hinglish P02 | 2 | 2 tasks | 2 files |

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
- [Phase 03-pdf-polish-and-language Plan 01]: _LyricsPDF(FPDF) subclass with footer() override — only fpdf2-supported pattern for per-page footers; footer() must use set_y(-15) to position below body
- [Phase 03-pdf-polish-and-language Plan 01]: alias_nb_pages() must precede add_page() — called after produces literal {nb} string in footer instead of total page count
- [Phase 03-pdf-polish-and-language Plan 01]: _latin1_safe() removed entirely — with NotoSans TTF loaded, stripping is harmful for non-Latin songs (would produce empty PDFs)
- [Phase 03-pdf-polish-and-language Plan 01]: fonts-noto-core (not fonts-noto-cjk) — 12MB vs 56MB; CJK support deferred to v2
- [Phase 03-pdf-polish-and-language Plan 02]: language defaults to 'auto' at every layer — omitting language arg is safe and backward-compatible with CLI usage
- [Phase 03-pdf-polish-and-language Plan 02]: Fixed <select> dropdown is the validation strategy — no free-text input eliminates invalid ISO code injection risk; no server-side validation needed
- [Phase 03-pdf-polish-and-language Plan 02]: resetToIdle() resets dropdown to 'auto' so next song always starts in auto-detect mode
- [Phase 03-pdf-polish-and-language Plan 03]: Title font scales adaptively (18→14→11pt) based on character count — long YouTube titles overflow at fixed 18pt
- [Phase 03-pdf-polish-and-language Plan 03]: Language dropdown removed from UI — auto-detect sufficient for MVP; backend language threading intact for future use
- [Phase 03-pdf-polish-and-language Plan 03]: Hindi songs are a known ggml-small limitation — not a pipeline bug; configurable model deferred to v2
- [Phase 04-playlist-support Plan 01]: Playlist detection uses yt-dlp _type field, not URL string matching — more robust; yt-dlp resolves the actual resource type regardless of URL format
- [Phase 04-playlist-support Plan 01]: get_playlist_entries materialises generator immediately with list() — yt-dlp entries is a generator exhausted after one pass; list() is mandatory
- [Phase 04-playlist-support Plan 01]: Per-song TemporaryDirectory lifecycle — one per song, cleaned before next download, prevents disk exhaustion on large playlists
- [Phase 04-playlist-support Plan 01]: Partial failure tolerance — single failed song emits warning and continues; only all-songs-failed raises RuntimeError
- [Phase 04-playlist-support Plan 01]: Combined PDF default (one_per_song=False) — web server Plan 02 decides mode based on UI option
- [Phase 04-playlist-support Plan 03]: playlist_zip SSE done event uses JSON parse with try/catch fallback — single-song done events remain plain filenames; no breaking change
- [Phase 04-playlist-support Plan 03]: lang-notice placed outside input-section div so it persists in both idle and error states — locked user requirement
- [Phase 04-playlist-support Plan 03]: SSE progress branching: STEPS.indexOf >= 0 activates step indicator; else shows in playlistStatus — extensible for future event types
- [Phase 04-playlist-support]: job_pdf_paths list separate from job_pdf_path scalar — avoids type collision; playlist needs list, single needs Path
- [Phase 04-playlist-support]: zip_filename fixed as playlist_lyrics.zip in Content-Disposition, omitted from done event — avoids coupling web_server to playlist title logic in pipeline
- [Phase 04-playlist-support]: start.command uses cd $(dirname $0) so macOS double-click from Finder works regardless of launch directory
- [Phase 04-playlist-support]: start.bat uses cd /d %~dp0 for the same reason on Windows
- [Phase 04-playlist-support]: WAIT_LOOP in start.bat has no timeout cap — compose up returns quickly once image is built so infinite loop is acceptable
- [Phase 05-model-config-and-hinglish Plan 01]: Model downloaded to named Docker volume at container start (not baked into image) — enables model switching without Docker rebuild
- [Phase 05-model-config-and-hinglish Plan 01]: Allowlist validation in entrypoint (small/medium/large-v3-turbo) — fail fast before uvicorn starts on invalid WHISPER_MODEL value
- [Phase 05-model-config-and-hinglish Plan 01]: Single retry after 30s in entrypoint — handles HuggingFace rate limiting without human intervention
- [Phase 05-model-config-and-hinglish Plan 01]: indic-transliteration added in this plan (not 05-02) — pip layer already invalidated by entrypoint addition, no extra cost
- [Phase 05-model-config-and-hinglish Plan 01]: os.environ.get at module import time in transcribe.py — model name resolved once per process, not per transcription call
- [Phase 05-model-config-and-hinglish Plan 02]: Language dropdown uses fixed <select> with three options — no free-text eliminates invalid ISO code risk; no server-side validation needed
- [Phase 05-model-config-and-hinglish Plan 02]: romanize_hindi() lazy-imports indic_transliteration inside function body — avoids import-time failure if package missing during local dev
- [Phase 05-model-config-and-hinglish Plan 02]: Romanization guard applied immediately after transcribe() return in both run_pipeline and run_playlist_pipeline — ensures all code paths covered

### Pending Todos

None yet.

### Blockers/Concerns

- whisper.cpp compilation on Alpine Linux: RESOLVED — switched to python:3.11-slim for both stages in Plan 01-01
- FastAPI BackgroundTasks vs. asyncio.to_thread() behavior for long subprocesses — validate in Phase 2 before committing to one pattern
- Docker daemon was not running during Plan 01-01 execution — `docker build --check` and `docker compose config` skipped; full validation deferred to Plan 04. RESOLVED in Plan 04-04 — Docker image rebuilt successfully, all Phase 4 features verified end-to-end by human.

## Session Continuity

Last session: 2026-02-22
Stopped at: 05-03 Task 1 complete — Docker image rebuilt, containers running. Checkpoint for Task 2 (human-verify: model volume, language dropdown, Hinglish PDF)
Resume file: None
