---
phase: 05-model-config-and-hinglish
plan: "01"
subsystem: infra

tags: [docker, whisper, entrypoint, model-config, indic-transliteration]

requires:
  - phase: 04-playlist-support
    provides: Working Dockerfile and docker-compose.yml with web server and playlist pipeline

provides:
  - entrypoint.sh with model allowlist validation and lazy download to named Docker volume
  - WHISPER_MODEL env var wiring from docker-compose.yml through entrypoint to whisper-cli
  - Dynamic model path construction in transcribe.py via os.environ
  - indic-transliteration pip package available in runtime image

affects:
  - 05-02 (Hinglish romanization — will use indic-transliteration installed here)
  - Any future plan adding a new whisper model (extend allowlist in entrypoint.sh)

tech-stack:
  added: [indic-transliteration]
  patterns:
    - Entrypoint-as-download-guard pattern — shell script downloads model to named volume before exec-ing CMD
    - Named Docker volume for model persistence — avoids re-download on container restart
    - Allowlist validation in entrypoint — fail fast with human-readable error before uvicorn starts
    - Environment variable with shell default — WHISPER_MODEL=${WHISPER_MODEL:-small} in docker-compose.yml

key-files:
  created:
    - entrypoint.sh
  modified:
    - Dockerfile
    - docker-compose.yml
    - src/transcribe.py

key-decisions:
  - "Model downloaded to named Docker volume at container start (not baked into image) — enables model switching without Docker rebuild"
  - "Allowlist validation in entrypoint (small/medium/large-v3-turbo) — fail fast before uvicorn starts on invalid WHISPER_MODEL value"
  - "Single retry after 30s in entrypoint — handles HuggingFace rate limiting without human intervention"
  - "os.environ.get at module import time in transcribe.py — model name resolved once per process, not per transcription call"
  - "indic-transliteration added to Dockerfile now (not in 05-02) — pip layer already invalidated by entrypoint addition"

patterns-established:
  - "entrypoint.sh guard pattern: validate env → check volume → download if missing → exec CMD"
  - "WHISPER_MODEL flows: docker-compose.yml env → container env → entrypoint.sh → /models/ggml-{MODEL}.bin → transcribe.py subprocess -m flag"

requirements-completed: [CONF-01]

duration: 2min
completed: 2026-02-21
---

# Phase 5 Plan 01: Model Volume and WHISPER_MODEL Config Summary

**Whisper model moved from baked Docker image to lazy-downloaded named volume, selectable via WHISPER_MODEL env var without rebuilding the image**

## Performance

- **Duration:** ~2 min
- **Started:** 2026-02-21T01:31:50Z
- **Completed:** 2026-02-21T01:33:35Z
- **Tasks:** 3
- **Files modified:** 4

## Accomplishments

- Created entrypoint.sh with allowlist validation (small/medium/large-v3-turbo), lazy model download to /models volume, single retry on HuggingFace rate limit, and exec "$@" for proper PID 1 handoff
- Updated Dockerfile to remove baked model (download-ggml-model.sh + COPY ggml-small.bin), add indic-transliteration to pip install, and wire ENTRYPOINT to /entrypoint.sh
- Wired WHISPER_MODEL env var through docker-compose.yml (with whisper-models named volume) and src/transcribe.py (os.environ.get at import time)

## Task Commits

Each task was committed atomically:

1. **Task 1: Create entrypoint.sh — model download guard with allowlist validation** - `0d1cbaa` (feat)
2. **Task 2: Update Dockerfile — remove baked model, add indic-transliteration, wire ENTRYPOINT** - `d5dc439` (feat)
3. **Task 3: Update docker-compose.yml and transcribe.py — wire WHISPER_MODEL env + named volume** - `fe86a3e` (feat)

**Plan metadata:** (docs commit — see below)

## Files Created/Modified

- `entrypoint.sh` — Shell script: validates WHISPER_MODEL allowlist, downloads model to /models if absent, retries once, exec's CMD as PID 1
- `Dockerfile` — Removed builder model download and runtime model COPY; added COPY entrypoint.sh, RUN chmod, ENTRYPOINT directive; added indic-transliteration to pip install
- `docker-compose.yml` — Added WHISPER_MODEL environment variable (defaults to "small"), added whisper-models named volume in service and top-level volumes declaration
- `src/transcribe.py` — Added import os; MODEL_NAME reads from os.environ; WHISPER_MODEL now f-string from MODEL_NAME; removed hardcoded /models/ggml-small.bin

## Decisions Made

- Model baked into image replaced by named volume + entrypoint download — enables WHISPER_MODEL switching by changing one env var in docker-compose.yml, no rebuild required
- indic-transliteration added in this plan rather than 05-02 — the pip layer is already being invalidated by the entrypoint addition, so bundling it costs no extra layer
- Allowlist in entrypoint rather than Python code — catches typos before uvicorn starts, giving a clear shell-level error message

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered

None.

## User Setup Required

None - no external service configuration required. Users change WHISPER_MODEL in docker-compose.yml; the entrypoint downloads the model automatically on first start.

## Next Phase Readiness

- CONF-01 complete: model is now selectable via env var without rebuild
- indic-transliteration is installed in the runtime image, ready for 05-02 (Hinglish romanization)
- docker-compose.yml whisper-models volume is declared and mounted; container start will trigger model download

---
*Phase: 05-model-config-and-hinglish*
*Completed: 2026-02-21*

## Self-Check: PASSED

- FOUND: entrypoint.sh
- FOUND: Dockerfile
- FOUND: docker-compose.yml
- FOUND: src/transcribe.py
- FOUND: 05-01-SUMMARY.md
- FOUND commit: 0d1cbaa feat(05-01): add entrypoint.sh
- FOUND commit: d5dc439 feat(05-01): update Dockerfile
- FOUND commit: fe86a3e feat(05-01): wire WHISPER_MODEL env var
