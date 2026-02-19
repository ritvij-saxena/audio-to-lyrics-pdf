---
phase: 01-pipeline-foundation
verified: 2026-02-19T00:00:00Z
status: gaps_found
score: 3/5 must-haves verified
gaps:
  - truth: "PDF file appears in the output directory"
    status: failed
    reason: "run.sh mounts ~/Downloads as /output inside the container — not ./output on the host. docker-compose.yml and CLAUDE.md both reference ./output, creating a three-way inconsistency. A user following CLAUDE.md will look in ./output and find nothing."
    artifacts:
      - path: "run.sh"
        issue: "OUTPUT_DIR is set to ${HOME}/Downloads, not to the repository ./output directory. This contradicts docker-compose.yml (./output:/output) and CLAUDE.md (PDF appears in ./output/)."
      - path: "CLAUDE.md"
        issue: "States 'The PDF appears in ./output/ on the host' — incorrect for the actual run.sh behavior."
    missing:
      - "run.sh must be consistent with docker-compose.yml: OUTPUT_DIR should be ${SCRIPT_DIR}/output (the repository ./output directory) OR CLAUDE.md must document the ~/Downloads output location and explain why the two differ."
  - truth: "The whisper.cpp medium model is bundled in the Docker image — first run does not trigger a multi-minute model download"
    status: failed
    reason: "The Dockerfile downloads and bakes ggml-small.bin, not ggml-medium.bin. The ROADMAP success criterion explicitly names the 'medium model'. CLAUDE.md still references ggml-medium.bin in its Prerequisites section. Three sources disagree: ROADMAP says medium, Dockerfile installs small, CLAUDE.md documents medium."
    artifacts:
      - path: "Dockerfile"
        issue: "Lines 25-27 download ggml-small model; line 44 copies ggml-small.bin. Medium model never built."
      - path: "CLAUDE.md"
        issue: "Line 16 says 'downloads the ggml-medium.bin model (~1.4 GB)' — describes a model that is not actually baked into the image."
    missing:
      - "Either: update ROADMAP.md success criterion 3 and CLAUDE.md to reflect the deliberate switch to ggml-small (and document why — speed), OR re-introduce ggml-medium into the Dockerfile. The decision was made in Plan 04 but the ROADMAP and CLAUDE.md were not updated to match."
human_verification:
  - test: "Run ./run.sh with a YouTube URL and observe where the PDF appears"
    expected: "PDF should be findable and its location should match what CLAUDE.md documents (currently they conflict)"
    why_human: "Cannot verify actual Docker runtime output path from static analysis alone; need to confirm the PDF is accessible and that the user experience matches documentation"
  - test: "Open the generated PDF and read the lyrics content"
    expected: "Song title at top, recognizable lyrics text below, no garbled or empty content"
    why_human: "PDF content quality — transcription accuracy, readability, correct song identification — requires human judgment"
---

# Phase 1: Pipeline Foundation — Verification Report

**Phase Goal:** A single YouTube URL produces a PDF inside Docker — the full pipeline runs reliably end-to-end with zero host dependencies
**Verified:** 2026-02-19T00:00:00Z
**Status:** gaps_found
**Re-verification:** No — initial verification

---

## Goal Achievement

### Observable Truths

| # | Truth | Status | Evidence |
|---|-------|--------|----------|
| 1 | User runs `git clone` then `docker compose up` with no additional host-side installation steps | VERIFIED | Dockerfile is self-contained. Only Docker + Docker Compose required. CLAUDE.md correctly states no Python/ffmpeg/whisper on host. All deps are inside the image. Note: actual workflow uses `docker compose build` then `./run.sh` — not `docker compose up` directly — but zero host deps hold. |
| 2 | User passes a single YouTube song URL and a PDF file appears in the output directory | FAILED | `run.sh` mounts `${HOME}/Downloads` as `/output`, but `docker-compose.yml` mounts `./output` and `CLAUDE.md` says the PDF appears in `./output/`. The three artifacts are inconsistent. A user following the documented setup would look in the wrong place. |
| 3 | The whisper.cpp medium model is bundled in the Docker image — first run does not trigger a multi-minute model download | FAILED | Dockerfile builds and bakes `ggml-small.bin`, not `ggml-medium.bin`. The ROADMAP success criterion names "medium model" explicitly. `CLAUDE.md` still says `ggml-medium.bin (~1.4 GB)` in the Prerequisites. The model IS baked in (no runtime download), but it is the wrong model per the spec, and the documentation is stale. |
| 4 | CLAUDE.md contains instructions sufficient for an AI agent to set up and run the project from scratch | VERIFIED | CLAUDE.md is 174 lines with all five required sections: Prerequisites, Setup, Usage, How to add a source plugin, Architecture overview. Contains concrete commands, code examples (LocalFileSource plugin), ASCII data-flow diagram, and file map. An agent can build, run, and extend the project from this document alone. Caveat: the output directory stated in CLAUDE.md (`./output/`) is wrong per the actual `run.sh` behavior. |
| 5 | Source input is implemented as a plugin interface — YouTube is one plugin, not hardcoded logic | VERIFIED | `AudioSource` ABC in `src/sources/base.py` defines three abstract methods (`validate_url`, `download`, `get_metadata`). `YouTubeSource` subclasses it. `SOURCES = [YouTubeSource()]` in `main.py` dispatches by iterating plugins. Adding a new source requires only subclassing and appending to `SOURCES`. Logic is not hardcoded. |

**Score: 3/5 truths verified**

---

### Required Artifacts

| Artifact | Status | Details |
|----------|--------|---------|
| `Dockerfile` | VERIFIED | Two named stages (builder, runtime). Builder: clones whisper.cpp, builds with `-DBUILD_SHARED_LIBS=0`, downloads ggml-small model with retry. Runtime: python:3.11-slim, installs ffmpeg+yt-dlp+fpdf2, copies binary and model. ENTRYPOINT correct. |
| `docker-compose.yml` | VERIFIED | Service definition with `./output:/output` volume mount, image named `audio-to-lyrics-pdf`. Valid v2 schema (no version key). |
| `run.sh` | PARTIAL | Exists, is executable (`-rwxr-xr-x`), correct shebang, correct shell syntax (`bash -n` passes), wraps `docker run`. ISSUE: mounts `${HOME}/Downloads` not `./output` — inconsistent with `docker-compose.yml` and `CLAUDE.md`. |
| `output/.gitkeep` | VERIFIED | Exists (empty file). Ensures `./output/` is tracked in git for volume mount. |
| `.gitignore` | VERIFIED | Exists, excludes `output/*.pdf`, `output/*.txt`, Python cache, `.env`, macOS artifacts. |
| `src/sources/__init__.py` | VERIFIED | Exists (empty package marker). |
| `src/sources/base.py` | VERIFIED | `AudioSource` ABC with three `@abstractmethod` decorators (`validate_url`, `download`, `get_metadata`). `TrackMetadata` dataclass. |
| `src/sources/youtube.py` | VERIFIED | `YouTubeSource(AudioSource)` with all three methods implemented. `validate_url` checks youtube.com/watch and youtu.be. `download` uses yt-dlp + ffmpeg (16000/-ar, -ac 1, pcm_s16le). `get_metadata` fetches via yt-dlp without downloading. |
| `src/transcribe.py` | VERIFIED | Calls `whisper-cli` subprocess with `-m /models/ggml-small.bin`, `-f`, `-otxt`, `--output-file`. Reads `.txt` output back. Raises `FileNotFoundError` if output absent. |
| `src/pdf_gen.py` | VERIFIED | Uses `fpdf2` `FPDF` class. Title (bold 18pt, centered), artist (italic 12pt, centered), lyrics body (11pt multi_cell). `_latin1_safe()` filter strips chars outside Latin-1 for Helvetica compatibility. |
| `src/utils.py` | VERIFIED | `sanitize_filename()` using regex. |
| `src/main.py` | VERIFIED | `SOURCES = [YouTubeSource()]` dispatch, `tempfile.TemporaryDirectory` for intermediates, `OUTPUT_DIR = Path("/output")`, `generate_pdf` call, prints `Done: output/{title}.pdf`, exits non-zero on exception. |
| `CLAUDE.md` | PARTIAL | All five required sections present, 174 lines, substantive content. ISSUE: Prerequisites says `ggml-medium.bin (~1.4 GB)` — wrong model. Usage says PDF appears in `./output/` — wrong output location per actual `run.sh`. |

---

### Key Link Verification

| From | To | Via | Status | Details |
|------|----|-----|--------|---------|
| `run.sh` | `docker run audio-to-lyrics-pdf` | `docker run` with `-v` mount | WIRED | `docker run --rm -v "${OUTPUT_DIR}:/output" audio-to-lyrics-pdf "$URL"` — correct invocation |
| `Dockerfile` builder | `-DBUILD_SHARED_LIBS=0` | `RUN cmake` | WIRED | Line 22: `RUN cmake -B build -DBUILD_SHARED_LIBS=0` — static linking confirmed |
| `Dockerfile` runtime | `/usr/local/bin/whisper-cli` | `COPY --from=builder` | WIRED | Line 41: `COPY --from=builder /build/build/bin/whisper-cli /usr/local/bin/whisper-cli` |
| `src/main.py` | `YouTubeSource` | `SOURCES` list + `validate_url` dispatch | WIRED | Line 5 imports, line 10: `SOURCES = [YouTubeSource()]`, line 26: `next((s for s in SOURCES if s.validate_url(url)), None)` |
| `src/sources/youtube.py` | `ffmpeg` subprocess | `subprocess.run ffmpeg -ar 16000 -ac 1 pcm_s16le` | WIRED | Lines 57-68: subprocess.run with `"-ar", "16000"`, `"-ac", "1"`, `"-c:a", "pcm_s16le"` |
| `src/transcribe.py` | `/usr/local/bin/whisper-cli` | `subprocess.run whisper-cli -m /models/ggml-small.bin` | WIRED | Lines 16-26: correct subprocess call with model path |
| `src/main.py` | `src/pdf_gen.py` | `generate_pdf(text, meta, pdf_path)` | WIRED | Line 7 imports `generate_pdf`, line 38 calls it with all three arguments |
| `run.sh` OUTPUT_DIR | `docker-compose.yml` volume | Consistency | NOT WIRED | `run.sh` uses `${HOME}/Downloads`; `docker-compose.yml` uses `./output`. These are different mount points. Users running `docker compose up` vs `./run.sh` will get PDFs in different locations. |

---

### Requirements Coverage

| Requirement | Source Plan | Description | Status | Evidence |
|-------------|------------|-------------|--------|----------|
| SETUP-01 | 01-01-PLAN.md | Tool runs entirely via Docker — git clone + docker compose up = working tool, no other host deps | SATISFIED | Dockerfile is self-contained. No host Python/ffmpeg/whisper needed. Docker + Docker Compose are the only host prerequisites. |
| SETUP-02 | 01-03-PLAN.md | CLAUDE.md provides complete setup instructions sufficient for an AI agent | SATISFIED (with caveat) | CLAUDE.md is comprehensive and actionable. Caveat: output directory and model size documented incorrectly (stale after Plan 04 changes). |
| ARCH-01 | 01-02-PLAN.md | Audio source abstracted via plugin architecture — YouTube is one plugin; interface supports adding more | SATISFIED | `AudioSource` ABC enforces the contract. `YouTubeSource` is a concrete plugin. `SOURCES` list in `main.py` is the extension point. `LocalFileSource` example in CLAUDE.md demonstrates adding a new plugin. |
| PIPE-01 | 01-02-PLAN.md, 01-04-PLAN.md | User can paste a YouTube song URL and receive a lyrics PDF | SATISFIED (human-confirmed per 01-04-SUMMARY.md) | Complete pipeline: yt-dlp download → ffmpeg WAV conversion → whisper-cli transcription → fpdf2 PDF. Human confirmed PDF with readable lyrics in Plan 04. |

**All four phase-1 requirement IDs accounted for. No orphaned requirements.**

---

### Anti-Patterns Found

| File | Line | Pattern | Severity | Impact |
|------|------|---------|----------|--------|
| `run.sh` | 13 | Output to `${HOME}/Downloads` instead of `./output` | Warning | Inconsistent with `docker-compose.yml` and `CLAUDE.md`; user cannot follow documentation to find their PDF |
| `CLAUDE.md` | 16 | Says `ggml-medium.bin (~1.4 GB)` — stale after Plan 04 model switch | Warning | Agent or developer building from CLAUDE.md will have incorrect expectations about build time and image size (~1.5GB vs ~460MB) |
| `CLAUDE.md` | 57 | Says `The PDF appears in ./output/ on the host` — wrong per `run.sh` | Warning | Directly misleads the user about where to find the output |

No blocker anti-patterns found (no `return null`, empty handler, or non-functional implementations). The warnings are documentation/consistency issues, not code stubs.

---

### Human Verification Required

#### 1. PDF Output Location

**Test:** Run `./run.sh "https://www.youtube.com/watch?v=dQw4w9WgXcQ"` and observe where the PDF appears.
**Expected:** PDF is findable. Currently it will appear in `~/Downloads/`, not `./output/`. Confirm whether the deliberate change to `~/Downloads` (made in Plan 04 for "immediate accessibility") should be preserved or reverted.
**Why human:** Requires a running Docker daemon and judgment call on the desired UX — two defensible choices exist (project directory vs. Downloads).

#### 2. PDF Lyrics Content Quality

**Test:** Open the generated PDF from the above run.
**Expected:** Song title at the top, recognizable English lyrics below, no empty content.
**Why human:** Transcription accuracy and PDF readability cannot be verified by static analysis.

---

### Gaps Summary

Two gaps block full goal achievement:

**Gap 1 — Output directory inconsistency:** `run.sh` was modified in Plan 04 to output PDFs to `~/Downloads` instead of `./output`. This was done for "immediate accessibility" during development/testing. However, `docker-compose.yml`, `CLAUDE.md`, and the success criterion ("PDF file appears in the output directory") all reference `./output`. The three artifacts disagree. A user who runs `docker compose up` (which the ROADMAP success criterion mentions) will get a different behavior than `./run.sh`. This is a documentation-vs-implementation mismatch that needs resolution in one direction: either revert `run.sh` to use `./output`, or update all documentation to describe `~/Downloads` as the intended output location.

**Gap 2 — Model size mismatch with spec and docs:** The Dockerfile was changed from `ggml-medium` to `ggml-small` during Plan 04 end-to-end testing (speed concern). This is a reasonable trade-off, but it was not propagated back to: (a) the ROADMAP success criterion, which names "medium model" specifically, and (b) `CLAUDE.md`, which still references `ggml-medium.bin` and `~1.4 GB`. The model IS baked in (no runtime download), so the spirit of SC #3 is met, but the letter of the criterion ("medium model") is not. The ROADMAP and CLAUDE.md must be updated to reflect the actual model in use.

Both gaps are documentation/consistency fixes, not pipeline logic failures. The pipeline itself runs end-to-end and produced a PDF with readable lyrics (human-confirmed in Plan 04). The goal is substantially achieved; these gaps prevent full verification sign-off.

---

_Verified: 2026-02-19T00:00:00Z_
_Verifier: Claude (gsd-verifier)_
