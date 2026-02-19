---
phase: 01-pipeline-foundation
plan: "01"
subsystem: infra
tags: [docker, whisper.cpp, ffmpeg, yt-dlp, fpdf2, multi-stage-build]

requires: []
provides:
  - Multi-stage Dockerfile compiling whisper.cpp with static linking and ggml-medium.bin baked in
  - docker-compose.yml with ./output volume mount
  - run.sh host entry point wrapping docker run
  - output/.gitkeep ensuring output directory tracked in git
  - .gitignore excluding generated PDFs and txt files
affects:
  - 01-02-pipeline-foundation
  - 01-03-pipeline-foundation
  - 01-04-pipeline-foundation

tech-stack:
  added: [whisper.cpp, ggml-medium.bin, yt-dlp, fpdf2, ffmpeg, docker]
  patterns:
    - Multi-stage Docker build separating compile-time and runtime dependencies
    - Static binary linking (-DBUILD_SHARED_LIBS=0) for portable runtime copy

key-files:
  created:
    - Dockerfile
    - docker-compose.yml
    - run.sh
    - output/.gitkeep
    - .gitignore
  modified: []

key-decisions:
  - "python:3.11-slim (Debian Bookworm) for both stages — Alpine musl libc causes pip wheel issues"
  - "Static linking (-DBUILD_SHARED_LIBS=0) required — without it libggml.so missing in runtime stage"
  - "Binary is whisper-cli not main — renamed in 2024"
  - "Model download has single retry with 30s delay for HuggingFace rate limiting"
  - "No version pin on yt-dlp — it updates to fix YouTube breakage"

patterns-established:
  - "Multi-stage Docker: builder compiles C++, runtime copies only binary + model"
  - "run.sh resolves its own directory with BASH_SOURCE[0] — works from any CWD"

requirements-completed: [SETUP-01]

duration: 6min
completed: 2026-02-18
---

# Phase 1 Plan 01: Docker Infrastructure Summary

**Multi-stage Dockerfile compiling whisper.cpp with static linking, ggml-medium.bin baked into image, plus run.sh entry point and docker-compose.yml for zero-host-dependency execution**

## Performance

- **Duration:** ~6 min
- **Started:** 2026-02-19T02:54:45Z
- **Completed:** 2026-02-19T02:56:00Z
- **Tasks:** 2
- **Files modified:** 5

## Accomplishments

- Dockerfile with two named stages (builder, runtime) using python:3.11-slim for both — avoids Alpine musl libc pip wheel failures
- Builder compiles whisper.cpp with `-DBUILD_SHARED_LIBS=0` static linking; downloads ggml-medium.bin with HuggingFace retry
- Runtime stage copies only the whisper-cli binary and model, installs yt-dlp + fpdf2 + ffmpeg
- run.sh is executable, resolves its own directory, prints usage and exits 1 with no arguments
- output/.gitkeep tracks the mount directory; .gitignore excludes generated PDFs and txt files

## Task Commits

Each task was committed atomically:

1. **Task 1: Multi-stage Dockerfile with whisper.cpp and baked model** - `32e0f4f` (feat)
2. **Task 2: docker-compose.yml, run.sh entry point, and output directory** - `bae459e` (feat)

## Files Created/Modified

- `Dockerfile` - Two-stage build: builder compiles whisper.cpp statically, runtime is python:3.11-slim with ffmpeg/yt-dlp/fpdf2
- `docker-compose.yml` - Pipeline service with ./output:/output volume mount, image named audio-to-lyrics-pdf
- `run.sh` - Host entry point wrapping docker run; validates args, ensures output dir, mounts volume
- `output/.gitkeep` - Empty file to track output/ directory in git for volume mounting
- `.gitignore` - Excludes output/*.pdf, output/*.txt, Python cache, .env, and macOS artifacts

## Decisions Made

- **python:3.11-slim for both stages:** Alpine's musl libc causes pip wheel failures for the multi-tool stack (ffmpeg, yt-dlp, fpdf2). Debian Bookworm is the safer choice.
- **Static linking mandatory:** `-DBUILD_SHARED_LIBS=0` ensures the whisper-cli binary works in the runtime stage without libggml.so. Without this flag, the copy succeeds but the binary is broken.
- **Binary name is whisper-cli:** The whisper.cpp binary was renamed from `main` to `whisper-cli` in 2024. Using the old name would cause a silent copy failure.
- **No version pin on yt-dlp:** YouTube's API changes frequently break yt-dlp; pinning a version risks breaking the pipeline silently. Latest is always safest here.

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered

- Docker daemon was not running on the host, so `docker build --check .` and `docker compose config` could not be executed. All verification was performed via grep and structural checks against the file contents directly. Full build validation is deferred to Plan 04 as specified in the plan.

## User Setup Required

None - no external service configuration required.

## Next Phase Readiness

- Docker infrastructure is in place; Plan 02 can now create `src/` and implement the Python pipeline
- The Dockerfile COPY src/ line is correct and ready — it will succeed once src/ exists
- Full end-to-end Docker build + whisper.cpp compilation validation is deferred to Plan 04 checkpoint (requires Docker daemon)

---
*Phase: 01-pipeline-foundation*
*Completed: 2026-02-18*

## Self-Check: PASSED

- FOUND: Dockerfile
- FOUND: docker-compose.yml
- FOUND: run.sh
- FOUND: output/.gitkeep
- FOUND: .gitignore
- FOUND commit: 32e0f4f (feat(01-01): multi-stage Dockerfile)
- FOUND commit: bae459e (feat(01-01): docker-compose.yml, run.sh, output)
