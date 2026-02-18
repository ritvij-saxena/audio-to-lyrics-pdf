# Phase 1: Pipeline Foundation - Context

**Gathered:** 2026-02-18
**Status:** Ready for planning

<domain>
## Phase Boundary

Build the core Docker environment and the download → transcribe → PDF pipeline for a single YouTube song. No web UI in this phase (Phase 2). The phase delivers a working end-to-end pipeline invocable via a shell script, with zero host dependencies beyond Docker.

</domain>

<decisions>
## Implementation Decisions

### Phase 1 invocation (before web UI)
- Entry point is a shell script: `./run.sh <youtube-url>` — wraps `docker run` internally
- This is the Phase 1 testing mechanism; Phase 2 replaces it with a web UI
- On success: print a clear stdout summary line — `Done: output/song-title.pdf`
- On failure: non-zero exit code + clear error message (not a stack trace)
- Re-runs overwrite existing output (no timestamping, no skip-if-exists)

### Whisper model delivery
- whisper.cpp is cloned and compiled from source inside Docker during `docker build` (multi-stage build — source discarded, binary kept)
- This ensures native compilation for the target architecture (ARM Mac, Linux x86, etc.)
- The `ggml-medium.bin` model file (~1.4GB) is downloaded during `docker build` using whisper.cpp's `models/download-ggml-model.sh` script — baked into the image
- Result: ~2GB Docker image, but `docker compose up` works immediately every time with no first-run download wait
- Medium model is the default; overridable via env var in a future phase

### Output delivery
- PDFs are written to `./output/` — a directory mounted as a Docker volume so files appear on the host
- Naming convention:
  - Single song → `{Song-Title}.pdf` (auto-derived from yt-dlp metadata)
  - Combined playlist PDF → user-specified name at runtime (required input for playlist mode)
  - Per-song playlist mode → `{Song-Title}.pdf` per song (auto from metadata)
- This convention must be established in Phase 1 even though playlist support is Phase 4

### CLAUDE.md scope
- Covers: setup (Docker install check), build (docker compose build), run (./run.sh usage), and extension guide (how to add a new source plugin)
- Written for both AI agent (Claude) and human developer: action-oriented but human-readable
- Sections: Prerequisites → Setup → Usage → How to add a source plugin → Architecture overview

### Claude's Discretion
- Docker base image selection (Alpine vs slim — validate whisper.cpp compilation in Phase 1; fall back to python:3.11-slim if Alpine compilation fails)
- Multi-stage Dockerfile structure
- yt-dlp version pinning strategy (use latest, not a pinned version — yt-dlp updates frequently)
- Audio format passed to whisper.cpp (wav recommended by whisper.cpp docs)
- Exact plugin interface design (abstract base class or protocol/duck typing)

</decisions>

<specifics>
## Specific Ideas

- User's prior experience: `git clone https://github.com/ggml-org/whisper.cpp.git` → `make` → use binary as CLI. This exact pattern maps to the Docker build stage: clone, build, use binary.
- The `run.sh` script is a temporary Phase 1 entry point — Phase 2's web UI supersedes it, but `run.sh` may remain as a power-user CLI path (deferred decision)

</specifics>

<deferred>
## Deferred Ideas

- None — discussion stayed within Phase 1 scope

</deferred>

---

*Phase: 01-pipeline-foundation*
*Context gathered: 2026-02-18*
