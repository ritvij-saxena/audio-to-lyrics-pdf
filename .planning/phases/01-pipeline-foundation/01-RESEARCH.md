# Phase 1: Pipeline Foundation - Research

**Researched:** 2026-02-18
**Domain:** Docker multi-stage builds, whisper.cpp compilation, yt-dlp audio extraction, Python PDF generation, plugin architecture
**Confidence:** HIGH (core stack verified via official docs and GitHub)

---

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions
- Entry point is `./run.sh <youtube-url>` — wraps `docker run` internally
- On success: print `Done: output/song-title.pdf` to stdout
- On failure: non-zero exit code + clear error message (not a stack trace)
- Re-runs overwrite existing output (no timestamping, no skip-if-exists)
- whisper.cpp cloned and compiled from source inside Docker (multi-stage build — source discarded, binary kept)
- Native compilation for target architecture (ARM Mac, Linux x86, etc.)
- `ggml-medium.bin` model (~1.4GB) downloaded during `docker build` using `models/download-ggml-model.sh` — baked into image
- Result: ~2GB Docker image, instant startup (no first-run download wait)
- PDFs written to `./output/` mounted as Docker volume
- Single song → `{Song-Title}.pdf` (auto-derived from yt-dlp metadata)
- CLAUDE.md sections: Prerequisites → Setup → Usage → How to add a source plugin → Architecture overview
- Written for both AI agent (Claude) and human developer

### Claude's Discretion
- Docker base image (Alpine vs slim — validate whisper.cpp compilation; fall back to python:3.11-slim if Alpine fails)
- Multi-stage Dockerfile structure
- yt-dlp version strategy (use latest, not pinned)
- Audio format for whisper.cpp (wav recommended)
- Plugin interface design (abstract base class or protocol/duck typing)

### Deferred Ideas (OUT OF SCOPE)
- None — discussion stayed within Phase 1 scope
</user_constraints>

---

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|-----------------|
| SETUP-01 | Tool runs entirely via Docker — git clone + docker compose up produces a working local tool with no other host dependencies | Multi-stage Dockerfile structure; docker-compose.yml with bind mount for ./output; no host Python/ffmpeg/whisper needed |
| SETUP-02 | CLAUDE.md provides complete, step-by-step setup instructions sufficient for an AI agent to set up the project from scratch | Documented structure: Prerequisites → Setup → Usage → Plugin guide → Architecture |
| ARCH-01 | Audio source input abstracted via plugin architecture — YouTube implemented as one source plugin; interface supports adding local audio and other platforms | Python ABC pattern for AudioSource with `download()` and `get_metadata()` abstract methods |
| PIPE-01 | User can paste a single YouTube song URL and receive a lyrics PDF | Full pipeline: yt-dlp → ffmpeg WAV conversion → whisper-cli transcription → PDF generation |
</phase_requirements>

---

## Summary

This phase builds a Docker-based pipeline: YouTube URL in, PDF out. The core technical challenge is the multi-stage Dockerfile that compiles whisper.cpp from source in a build stage and produces a clean runtime image containing the compiled binary, the ~1.4GB model, Python, yt-dlp, ffmpeg, and the pipeline scripts.

The standard approach for whisper.cpp in Docker uses debian/ubuntu-based images (not Alpine). Alpine's musl libc historically caused compilation problems with whisper.cpp (missing POSIX headers); those were resolved in the codebase, but Python on Alpine still requires slow from-source compilation of many pip packages due to missing glibc wheels. The recommended base is `python:3.11-slim` (Debian Bookworm), which avoids both problems and supports all required packages via prebuilt wheels and apt.

whisper.cpp now uses CMake as its primary build system (not plain `make`). The CLI binary is `whisper-cli` at `./build/bin/whisper-cli`. It requires audio in 16-bit WAV at 16kHz mono — ffmpeg conversion is mandatory. Output can be captured via `-otxt` (writes a `.txt` file) or stdout redirection. The PDF library should be `fpdf2` for simplicity (pure Python, no external deps), or `reportlab` if richer layout is needed later.

**Primary recommendation:** Use `python:3.11-slim` as the runtime base. Build whisper.cpp with static linking (`-DBUILD_SHARED_LIBS=0`) so the binary is self-contained and can be copied into the runtime stage without carrying over shared library dependencies. Use the Python `abc.ABC` pattern for the source plugin interface.

---

## Standard Stack

### Core
| Library / Tool | Version | Purpose | Why Standard |
|----------------|---------|---------|--------------|
| python:3.11-slim | 3.11 (Bookworm) | Runtime base image | glibc, prebuilt wheels, small footprint vs full python |
| whisper.cpp | master / latest tag | Speech-to-text, compiled CLI | 4-10x faster than PyTorch Whisper, no GPU required |
| yt-dlp | latest (pip install yt-dlp) | YouTube audio download | Active maintenance, frequent YouTube-compat updates |
| ffmpeg | system (apt) | Audio format conversion to 16kHz WAV mono | Required by both yt-dlp and whisper.cpp |
| fpdf2 | latest stable | PDF generation from transcribed text | Pure Python, zero external deps, simple text layout |
| cmake | system (apt) | whisper.cpp build system | Current official build method (replaced plain make) |

### Supporting
| Library / Tool | Version | Purpose | When to Use |
|----------------|---------|---------|-------------|
| git | system (apt) | Clone whisper.cpp in build stage | Build stage only |
| curl or wget | system (apt) | Download ggml model file | Required by `models/download-ggml-model.sh` |
| build-essential | system (apt) | C++ compiler (g++, make) for whisper.cpp | Build stage only |
| python:3.11-slim (build stage) | same | Compile whisper.cpp | Keeps consistent glibc version between stages |

### Alternatives Considered
| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| python:3.11-slim | Alpine Linux | Alpine's musl libc causes 50x slower Python pip installs from source; whisper.cpp POSIX issues resolved but Alpine remains risky for this multi-tool stack |
| fpdf2 | reportlab | reportlab is more powerful but heavier; fpdf2 is sufficient for plain text lyric pages |
| fpdf2 | weasyprint | weasyprint requires many system libs; overkill for plain text |
| abc.ABC | typing.Protocol | Protocol is valid duck-typing approach; ABC gives clearer errors when subclass forgets to implement required methods |

**Installation (runtime stage):**
```bash
# System packages
apt-get install -y ffmpeg curl wget

# Python packages
pip install yt-dlp fpdf2
```

**Installation (build stage only):**
```bash
apt-get install -y git cmake build-essential
```

---

## Architecture Patterns

### Recommended Project Structure
```
audio_to_lyrics_pdf/
├── Dockerfile               # Multi-stage: builder + runtime
├── docker-compose.yml       # Defines service, mounts ./output
├── run.sh                   # Host entry point: ./run.sh <youtube-url>
├── CLAUDE.md                # Setup + extension guide
├── src/
│   ├── main.py              # Pipeline orchestrator (CLI entry point inside container)
│   ├── sources/
│   │   ├── base.py          # AudioSource ABC
│   │   └── youtube.py       # YouTubeSource plugin
│   ├── transcribe.py        # Calls whisper-cli subprocess, returns text
│   ├── pdf_gen.py           # Converts text to PDF via fpdf2
│   └── utils.py             # Filename sanitization, temp file management
├── models/                  # (baked into image during build, not in repo)
└── output/                  # Mounted volume, PDFs land here
```

### Pattern 1: Multi-Stage Dockerfile
**What:** Stage 1 (builder) compiles whisper.cpp with static linking. Stage 2 (runtime) is a clean python:3.11-slim with only the binary, model, and Python dependencies.
**When to use:** Always when the build toolchain is heavy but the runtime artifact is small.

```dockerfile
# Source: whisper.cpp official Dockerfile pattern + static build guide
FROM python:3.11-slim AS builder

RUN apt-get update && apt-get install -y \
    git cmake build-essential curl wget \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /build
RUN git clone https://github.com/ggml-org/whisper.cpp.git .
RUN cmake -B build -DBUILD_SHARED_LIBS=0
RUN cmake --build build -j --config Release

# Download the model using the project's own script
RUN bash models/download-ggml-model.sh medium

# --- Runtime stage ---
FROM python:3.11-slim AS runtime

RUN apt-get update && apt-get install -y \
    ffmpeg curl \
    && rm -rf /var/lib/apt/lists/*

# Copy ONLY the compiled binary and model — source discarded
COPY --from=builder /build/build/bin/whisper-cli /usr/local/bin/whisper-cli
COPY --from=builder /build/models/ggml-medium.bin /models/ggml-medium.bin

RUN pip install --no-cache-dir yt-dlp fpdf2

COPY src/ /app/src/
WORKDIR /app

ENTRYPOINT ["python", "src/main.py"]
```

### Pattern 2: AudioSource Plugin ABC
**What:** Abstract base class enforces the contract every audio source must implement.
**When to use:** Any time a new source (local file, SoundCloud, etc.) is added.

```python
# Source: Python docs abc module — https://docs.python.org/3/library/abc.html
# src/sources/base.py
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path

@dataclass
class TrackMetadata:
    title: str          # Used for PDF filename — must be filesystem-safe
    artist: str = ""
    duration_sec: int = 0

class AudioSource(ABC):
    """Plugin interface for all audio sources."""

    @abstractmethod
    def validate_url(self, url: str) -> bool:
        """Return True if this plugin handles the given URL."""
        ...

    @abstractmethod
    def download(self, url: str, dest_dir: Path) -> Path:
        """Download audio, return path to WAV file (16kHz mono 16-bit)."""
        ...

    @abstractmethod
    def get_metadata(self, url: str) -> TrackMetadata:
        """Fetch track metadata without downloading audio."""
        ...
```

### Pattern 3: YouTube Plugin Implementation
**What:** Concrete `AudioSource` that uses yt-dlp to download and ffmpeg to convert.

```python
# src/sources/youtube.py
import subprocess
import yt_dlp
from pathlib import Path
from .base import AudioSource, TrackMetadata

class YouTubeSource(AudioSource):

    def validate_url(self, url: str) -> bool:
        return "youtube.com/watch" in url or "youtu.be/" in url

    def get_metadata(self, url: str) -> TrackMetadata:
        with yt_dlp.YoutubeDL({"quiet": True}) as ydl:
            info = ydl.extract_info(url, download=False)
        title = info.get("title", "unknown")
        # Sanitize: remove characters unsafe for filenames
        safe_title = "".join(c for c in title if c.isalnum() or c in " -_").strip()
        return TrackMetadata(title=safe_title, artist=info.get("uploader", ""))

    def download(self, url: str, dest_dir: Path) -> Path:
        raw_audio = dest_dir / "raw_audio"
        ydl_opts = {
            "format": "bestaudio/best",
            "outtmpl": str(raw_audio),
            "noplaylist": True,
            "quiet": True,
        }
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            ydl.download([url])

        # Convert to 16kHz mono 16-bit WAV — required by whisper-cli
        wav_path = dest_dir / "audio.wav"
        subprocess.run([
            "ffmpeg", "-i", str(list(dest_dir.glob("raw_audio*"))[0]),
            "-ar", "16000", "-ac", "1", "-c:a", "pcm_s16le",
            str(wav_path), "-y"
        ], check=True, capture_output=True)
        return wav_path
```

### Pattern 4: Pipeline Orchestrator
**What:** `main.py` wires together source detection → download → transcribe → PDF.

```python
# src/main.py
import sys
from pathlib import Path
from sources.youtube import YouTubeSource
from transcribe import transcribe
from pdf_gen import generate_pdf

SOURCES = [YouTubeSource()]
OUTPUT_DIR = Path("/output")

def main():
    if len(sys.argv) != 2:
        print("Usage: main.py <url>", file=sys.stderr)
        sys.exit(1)

    url = sys.argv[1]
    source = next((s for s in SOURCES if s.validate_url(url)), None)
    if not source:
        print(f"Error: no plugin found for URL: {url}", file=sys.stderr)
        sys.exit(1)

    try:
        meta = source.get_metadata(url)
        import tempfile, os
        with tempfile.TemporaryDirectory() as tmp:
            wav = source.download(url, Path(tmp))
            text = transcribe(wav)
        OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        pdf_path = OUTPUT_DIR / f"{meta.title}.pdf"
        generate_pdf(text, meta, pdf_path)
        print(f"Done: output/{meta.title}.pdf")
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)

if __name__ == "__main__":
    main()
```

### Pattern 5: Transcription via whisper-cli subprocess

```python
# src/transcribe.py
import subprocess
from pathlib import Path

WHISPER_MODEL = "/models/ggml-medium.bin"
WHISPER_BIN = "whisper-cli"

def transcribe(wav_path: Path) -> str:
    """Run whisper-cli on a WAV file, return plain text transcript."""
    # -otxt writes <wav_path>.txt; we read it back
    result = subprocess.run(
        [WHISPER_BIN, "-m", WHISPER_MODEL, "-f", str(wav_path), "-otxt", "--output-file", str(wav_path)],
        check=True,
        capture_output=True,
        text=True,
    )
    txt_path = Path(str(wav_path) + ".txt")
    return txt_path.read_text().strip()
```

### Pattern 6: PDF Generation via fpdf2

```python
# src/pdf_gen.py
from fpdf import FPDF
from pathlib import Path
from sources.base import TrackMetadata

def generate_pdf(text: str, meta: TrackMetadata, output_path: Path) -> None:
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 16)
    pdf.cell(0, 10, meta.title, ln=True, align="C")
    if meta.artist:
        pdf.set_font("Helvetica", "", 12)
        pdf.cell(0, 8, meta.artist, ln=True, align="C")
    pdf.ln(6)
    pdf.set_font("Helvetica", "", 11)
    # fpdf2 multi_cell handles line wrapping automatically
    pdf.multi_cell(0, 6, text)
    pdf.output(str(output_path))
```

### Pattern 7: run.sh Host Entry Point

```bash
#!/usr/bin/env bash
# run.sh — Phase 1 entry point
set -euo pipefail

if [ $# -ne 1 ]; then
    echo "Usage: ./run.sh <youtube-url>" >&2
    exit 1
fi

URL="$1"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

docker run --rm \
    -v "${SCRIPT_DIR}/output:/output" \
    audio-to-lyrics-pdf \
    "$URL"
```

### Pattern 8: docker-compose.yml

```yaml
# docker-compose.yml
services:
  pipeline:
    build: .
    image: audio-to-lyrics-pdf
    volumes:
      - ./output:/output
```

### Anti-Patterns to Avoid
- **Pinning yt-dlp to an exact version:** yt-dlp breaks with YouTube changes frequently; always install latest.
- **Using Alpine as Python runtime base:** musl libc means many pip wheels compile from source (50x slower builds); no benefit for this project.
- **Using plain `make` to build whisper.cpp:** cmake is the current official method; `make` targets are for quick demos only.
- **Copying shared whisper-cli binary without static linking:** The binary links against libggml.so and others; without `-DBUILD_SHARED_LIBS=0`, the runtime stage must also have those .so files or the binary crashes.
- **Not converting audio before passing to whisper-cli:** whisper-cli requires exactly 16kHz mono 16-bit WAV. Passing raw YouTube audio (opus/m4a) directly will fail.
- **Writing PDF to /tmp inside container without a volume mount:** Output will vanish when the container exits.

---

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| YouTube audio download | Custom requests/youtube parsing | yt-dlp (pip) | YouTube changes APIs constantly; yt-dlp has a full-time team tracking this |
| WAV conversion | Custom audio resampling | ffmpeg (system) | Handles every codec, sample rate, channel layout edge case |
| PDF generation | Custom PDF byte writing | fpdf2 (pip) | PDF format is complex; font encoding, Unicode, pagination all handled |
| Filename sanitization | Custom regex | yt-dlp `%(title)S` template or Python string filter | Edge cases: Unicode, control chars, OS-reserved names |
| Model download | Custom HuggingFace fetch | `models/download-ggml-model.sh` from whisper.cpp repo | Script handles URL logic, model name mapping, integrity |

**Key insight:** The three custom pieces (transcription caller, PDF layout, plugin dispatcher) are all thin wrappers — the heavy lifting is yt-dlp, ffmpeg, whisper-cli, and fpdf2.

---

## Common Pitfalls

### Pitfall 1: Shared Library Missing at Runtime After Multi-Stage Copy
**What goes wrong:** `COPY --from=builder /build/build/bin/whisper-cli /usr/local/bin/whisper-cli` succeeds, but running it gives `error while loading shared libraries: libggml.so.0`.
**Why it happens:** Recent whisper.cpp splits out shared libraries (libggml, libwhisper) that the binary dynamically links against. The runtime stage has none of them.
**How to avoid:** Build with `-DBUILD_SHARED_LIBS=0` in cmake. This produces a static binary that bundles all dependencies.
**Warning signs:** `ldd /usr/local/bin/whisper-cli` in the runtime container shows unresolved libraries.

### Pitfall 2: whisper-cli Audio Format Rejection
**What goes wrong:** `whisper-cli` silently produces empty output or exits with an error when given non-WAV or wrong-sample-rate audio.
**Why it happens:** whisper-cli currently only accepts 16-bit WAV at 16kHz mono. YouTube downloads typically come as opus or m4a.
**How to avoid:** Always run `ffmpeg -i <input> -ar 16000 -ac 1 -c:a pcm_s16le output.wav` before invoking whisper-cli. The `-y` flag overwrites any existing file.
**Warning signs:** Empty transcript text, whisper-cli stderr containing "unsupported format".

### Pitfall 3: yt-dlp Breaks on YouTube Changes
**What goes wrong:** Download fails with `ERROR: Unable to extract video data` or similar.
**Why it happens:** YouTube changes its internal APIs; yt-dlp releases fixes within days but pinned versions stay broken.
**How to avoid:** Never pin yt-dlp to a specific version. Use `pip install yt-dlp` without a version constraint. The tradeoff is occasional API-breaking yt-dlp updates — acceptable given the alternative.
**Warning signs:** YouTube download failures that started recently with no code changes.

### Pitfall 4: Model Download Fails During Docker Build
**What goes wrong:** `docker build` hangs or fails fetching ggml-medium.bin from HuggingFace.
**Why it happens:** HuggingFace rate-limits unauthenticated downloads; build environment may lack network access; the 1.4GB download takes minutes on slow connections.
**How to avoid:** Add `--timeout` and retry logic to the build. Ensure Docker BuildKit has network access. For CI environments, pre-download the model and use `COPY` instead of downloading in-build.
**Warning signs:** `curl: (6) Could not resolve host` or timeout during build.

### Pitfall 5: PDF File Not Appearing on Host
**What goes wrong:** Pipeline completes, prints "Done", but `./output/` on the host is empty.
**Why it happens:** Volume mount not specified in `docker run`, or output directory inside container is `/app/output` while the script writes to `/output`.
**How to avoid:** Standardize on `/output` as the container-side mount point. In `run.sh`, always pass `-v "${SCRIPT_DIR}/output:/output"`. Create `./output/` on the host before first run (or let Docker create it).
**Warning signs:** File visible inside container at `/output/` but missing from host.

### Pitfall 6: Alpine Compilation Failures
**What goes wrong:** Docker build fails during whisper.cpp compilation with `alloca.h: No such file or directory` or `undefined reference to 'clock_gettime'`.
**Why it happens:** Alpine musl libc historically lacked these POSIX headers for gcc. The main fix was merged, but Alpine is still fragile for multi-tool stacks.
**How to avoid:** Use `python:3.11-slim` (Debian Bookworm) as both build and runtime base. Only attempt Alpine if image size is a critical constraint.
**Warning signs:** Compilation errors mentioning musl, alloca, or POSIX functions.

### Pitfall 7: Container output/ Directory Permission Issues
**What goes wrong:** Python script fails with `PermissionError: [Errno 13] Permission denied: '/output/Song.pdf'`.
**Why it happens:** Docker creates the host `./output/` directory as root when mounting a nonexistent path; the container's Python process runs as a non-root user and cannot write.
**How to avoid:** Either run the container as root (simplest for Phase 1) or pre-create `./output/` on the host before running. Add `mkdir -p output` in `run.sh`.

---

## Code Examples

Verified patterns from official sources:

### whisper-cli invocation (text output)
```bash
# Source: whisper.cpp README — https://github.com/ggml-org/whisper.cpp
# -otxt writes <audio_file>.txt next to the audio file
whisper-cli -m /models/ggml-medium.bin -f audio.wav -otxt --output-file audio
# Result: audio.txt containing the transcript
```

### whisper-cli invocation (stdout)
```bash
# Source: whisper.cpp issue #17 — transcription text goes to stdout, logs to stderr
whisper-cli -m /models/ggml-medium.bin -f audio.wav 2>/dev/null
```

### ffmpeg WAV conversion
```bash
# Source: whisper.cpp README audio requirements
ffmpeg -i input.m4a -ar 16000 -ac 1 -c:a pcm_s16le output.wav -y
```

### yt-dlp metadata extraction (Python API)
```python
# Source: yt-dlp documentation
import yt_dlp
with yt_dlp.YoutubeDL({"quiet": True, "no_warnings": True}) as ydl:
    info = ydl.extract_info(url, download=False)
title = info.get("title", "unknown")
```

### yt-dlp filename sanitization via output template
```bash
# Source: yt-dlp man page — %(title)S sanitizes unsafe filesystem characters
yt-dlp -x --audio-format best --no-playlist -o "%(title)S.%(ext)s" <url>
```

### CMake build (static)
```bash
# Source: whisper.cpp GitHub + static build guide (casadelkrogh.dk, Feb 2025)
git clone https://github.com/ggml-org/whisper.cpp.git
cd whisper.cpp
cmake -B build -DBUILD_SHARED_LIBS=0
cmake --build build -j --config Release
# Binary: ./build/bin/whisper-cli
```

### Model download
```bash
# Source: whisper.cpp models/download-ggml-model.sh
# Requires: curl OR wget OR wget2
bash models/download-ggml-model.sh medium
# Downloads to: models/ggml-medium.bin (~1.5GB)
```

### fpdf2 basic text PDF
```python
# Source: fpdf2 documentation
from fpdf import FPDF
pdf = FPDF()
pdf.add_page()
pdf.set_font("Helvetica", "B", 16)
pdf.cell(0, 10, "Song Title", ln=True, align="C")
pdf.set_font("Helvetica", "", 11)
pdf.multi_cell(0, 6, "Lyric text here...")
pdf.output("output.pdf")
```

---

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| `make` to build whisper.cpp | `cmake -B build && cmake --build build` | ~2024 | Must use cmake; `make` works for demos only |
| `./main` binary name | `whisper-cli` binary name | ~2024 refactor | Binary is at `build/bin/whisper-cli`, not `main` |
| whisper.cpp single binary | Separate whisper-cli + libggml.so + libwhisper.so | ~2024 | Must use `-DBUILD_SHARED_LIBS=0` for portable copy |
| Python Whisper (pip) | whisper.cpp (compiled C++) | Design decision | 4-10x faster, no PyTorch, smaller Docker image |
| Alpine as Python base | python:3.11-slim (Debian) | Ongoing guidance | Alpine pip installs 50x slower; glibc wheels incompatible |

**Deprecated/outdated:**
- `./main` binary: replaced by `whisper-cli` — do not reference old binary name in documentation
- `make base.en`: quick demo only, not for Docker builds — use cmake
- Dynamic linking in multi-stage builds: now requires `-DBUILD_SHARED_LIBS=0` or copying all .so files

---

## Open Questions

1. **Alpine whisper.cpp compilation — resolved in codebase, but untested for this full stack**
   - What we know: POSIX header issues were fixed via PR #576; Alpine is used by some users
   - What's unclear: Whether the full stack (Python + yt-dlp + ffmpeg + whisper.cpp binary) compiles cleanly on Alpine in one image
   - Recommendation: Start with `python:3.11-slim`; validate Alpine only if image size becomes a real constraint

2. **whisper-cli `--output-file` flag behavior**
   - What we know: `-otxt` writes `<input>.txt`; `--output-file` sets the output prefix
   - What's unclear: Exact behavior when `--output-file` path conflicts with input path; whether stdout is clean enough for piping
   - Recommendation: Use `-otxt --output-file /tmp/transcript` and read `/tmp/transcript.txt`; test stdout path as alternative

3. **HuggingFace download reliability during `docker build`**
   - What we know: `download-ggml-model.sh` fetches from `huggingface.co`; requires curl/wget; ~1.5GB
   - What's unclear: Whether HuggingFace rate-limits Docker build network traffic; download failure recovery
   - Recommendation: Add `RUN bash models/download-ggml-model.sh medium || (sleep 30 && bash models/download-ggml-model.sh medium)` for one retry; document the ~10-minute first build time

4. **whisper-cli transcription quality for music vs. speech**
   - What we know: Whisper was trained primarily on speech; music with lyrics is a degraded input
   - What's unclear: Whether `medium` model is the right tradeoff (accuracy vs. build time) for lyrics; whether any whisper flags (`--language en`, `--no-speech-thold`) improve music transcription
   - Recommendation: Use `medium` per the locked decision; add `--language en` if source is English; note in CLAUDE.md that accuracy varies by song

---

## Sources

### Primary (HIGH confidence)
- [github.com/ggml-org/whisper.cpp](https://github.com/ggml-org/whisper.cpp) — binary name, build system, audio requirements, model download
- [github.com/ggml-org/whisper.cpp/blob/master/models/download-ggml-model.sh](https://github.com/ggml-org/whisper.cpp/blob/master/models/download-ggml-model.sh) — download script analysis, HuggingFace URL, model names
- [github.com/ggml-org/whisper.cpp/issues/17](https://github.com/ggml-org/whisper.cpp/issues/17) — stdout/stderr output behavior
- [docs.python.org/3/library/abc.html](https://docs.python.org/3/library/abc.html) — ABC plugin pattern
- [github.com/ggml-org/whisper.cpp/issues/37](https://github.com/ggml-org/whisper.cpp/issues/37) — Alpine MUSL compilation issues and resolution (PR #576)

### Secondary (MEDIUM confidence)
- [casadelkrogh.dk/2025/02/whisper.cpp-compile-static-release](https://casadelkrogh.dk/2025/02/whisper.cpp-compile-static-release/) — static build flags (`-DBUILD_SHARED_LIBS=0`), Feb 2025
- [deepwiki.com/ggml-org/whisper.cpp/5.2-model-download-and-conversion](https://deepwiki.com/ggml-org/whisper.cpp/5.2-model-download-and-conversion) — model sizes, download mechanism
- [pythonspeed.com/articles/alpine-docker-python](https://pythonspeed.com/articles/alpine-docker-python/) — Alpine vs Debian slim for Python Docker (50x build time difference)
- [yt-dlp/yt-dlp GitHub](https://github.com/yt-dlp/yt-dlp) — filename sanitization `%(title)S`, Python API, no-playlist flag

### Tertiary (LOW confidence)
- Various web results on fpdf2 usage — library is well-established but specific API cross-verified with docs
- whisper.cpp music transcription quality — anecdotal; no controlled benchmarks found

---

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH — all tools verified via official repos and docs
- Docker multi-stage pattern: HIGH — verified via official whisper.cpp .devops Dockerfiles
- Static binary requirement: HIGH — verified via GitHub issue #3023 (shared lib split) and static build guide
- Audio conversion requirement: HIGH — verified via whisper.cpp README and issue discussions
- Architecture pattern (ABC plugin): HIGH — Python stdlib, well-documented
- PDF generation (fpdf2): MEDIUM — library is established; specific API from official docs
- Alpine compilation: MEDIUM — MUSL issue resolved in code, but full-stack risk remains
- whisper-cli music transcription quality: LOW — no benchmarks found

**Research date:** 2026-02-18
**Valid until:** 2026-03-18 (30 days — yt-dlp changes frequently; check for breaking versions sooner if pipeline fails)
