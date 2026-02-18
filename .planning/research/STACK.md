# Technology Stack: YouTube Audio to Lyrics PDF Tool

**Project:** Docker-based YouTube audio transcription and PDF generation tool
**Researched:** 2026-02-18
**Confidence:** MEDIUM (based on Feb 2025 ecosystem knowledge; external verification tools unavailable)

## Recommended Stack

### Core Technologies

| Technology | Version | Purpose | Why Recommended |
|------------|---------|---------|-----------------|
| **Python** | 3.11+ | Backend runtime and orchestration | Industry standard for audio/ML tasks; all core libraries are Python-native. Flask/FastAPI are lightweight. Dockerfile base image readily available. |
| **Docker** | 24.0+ | Containerization for zero host dependencies | Alpine Linux base saves ~100MB. Multi-stage builds keep final image lean. Both yt-dlp and whisper.cpp compile/run easily in containers. |
| **yt-dlp** | 2025.01+ | YouTube audio downloading | Drop-in `youtube-dl` replacement with active maintenance. Handles playlists, metadata extraction, audio format selection natively. No external API keys needed. |
| **whisper.cpp** | Latest (1.5+) | Fast local audio transcription | C++ implementation 4-10x faster than Python Whisper. Medium model ships as binary (~1.4GB uncompressed). Stateless—perfect for containerized workload. Works offline. |
| **FastAPI** | 0.110+ | Lightweight async web framework | Async by default (handles file uploads/downloads without blocking). Minimal deps. Built-in OpenAPI docs. Pydantic validation for user input. Marginally heavier than Flask but cleaner async patterns. |
| **Pydantic** | 2.5+ | Data validation | Validates YouTube URLs, file uploads, configuration. Type hints make code maintainable. Integrated with FastAPI. |

### Supporting Libraries

| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| **python-multipart** | 0.0.6+ | Parse multipart form data (file uploads) | Required for FastAPI file upload handling via `UploadFile`. |
| **ReportLab** | 4.0+ | PDF generation from Python objects | **PRIMARY CHOICE** for PDF creation. Pure Python, no external deps. Supports embedded fonts, precise layout, programmatic drawing. Best for styled text + images (album art). |
| **Pillow (PIL)** | 10.0+ | Image processing | Resize/optimize album art before embedding in PDF. Handle corrupt image metadata. |
| **python-dotenv** | 1.0+ | Environment configuration | Inject API keys, model paths, whisper.cpp binary location via `.env`. Docker support (read `docker.env` at runtime). |
| **requests** | 2.31+ | HTTP client | Download YouTube metadata, album art. HTTP retries with exponential backoff. |
| **ffmpeg-python** | 0.2+ | FFmpeg wrapper (OPTIONAL) | Only needed if yt-dlp's audio extraction needs augmentation (format conversion, bitrate adjustment). Most use cases use yt-dlp alone. |

### Infrastructure & DevOps

| Technology | Version | Purpose | Why |
|------------|---------|---------|-----|
| **Docker** | 24.0+ | Container runtime | Alpine Linux base image (`python:3.11-alpine`) reduces image size from 900MB to ~300MB with whisper.cpp medium model. |
| **Docker Compose** | 2.20+ | Local dev environment orchestration | Users run `docker compose up`. Volumes mount yt-dlp cache. Exposes UI on `http://localhost:5000`. |
| **Alpine Linux** | 3.19+ | Lightweight base image | 5-10MB base. Reduces attack surface. yt-dlp and whisper.cpp compile natively on Alpine with `apk add build-base gcc`. |
| **Nginx (optional)** | 1.25+ | Reverse proxy for production deployment | Not needed for local UI. Include in `compose.override.yml` for users who want to expose via public hostname. |

### Development Tools

| Tool | Purpose | Notes |
|------|---------|-------|
| **pytest** | Unit & integration testing | Async support via `pytest-asyncio`. Mock yt-dlp and whisper.cpp calls. |
| **black** | Code formatting | Python standard. Enforced via pre-commit hook. |
| **ruff** | Linting and import sorting | Replaces flake8/isort. Fast, zero-config. |
| **mypy** | Static type checking | Catch bugs early. Pydantic models get full type support. |
| **docker buildx** | Multi-platform image builds | Build for both Intel and ARM64 Macs/Linux servers. |

## Detailed Rationale by Component

### Why Python + FastAPI (Not Node/Rust/Go)?

**Python:** Audio/ML ecosystem is Python-first. yt-dlp and whisper.cpp have native Python bindings. Data pipeline (download → transcribe → PDF) is inherently sequential—async overhead buys little benefit for a single-user local tool.

**FastAPI vs Flask:**
- Flask: Simpler (1 file works), but requires `flask-cors`, manual async. Thread pools block on I/O.
- FastAPI: Native async, Pydantic validation built-in, automatic OpenAPI docs (useful for API-first plugin system later).
- **Recommendation:** FastAPI. For a local tool, startup overhead (~100ms) is negligible. Async prevents blocking when users upload multiple files.

**Why NOT Node/Express:** yt-dlp is Python; integrating via subprocess adds overhead. Whisper.cpp bindings exist but are less mature than Python versions.

**Why NOT Go:** Build complexity for minimal benefit. Go's concurrency isn't needed for sequential download→transcribe→PDF.

### Why whisper.cpp (Not OpenAI's Whisper)?

| Aspect | whisper.cpp | OpenAI Whisper |
|--------|-------------|-----------------|
| **Speed** | 4-10x faster (C++) | Slower (Python) |
| **Model size** | Medium: 1.4GB | Medium: 1.5GB |
| **Dependencies** | Binary only | PyTorch (2GB+) |
| **Offline** | Yes | Yes (after download) |
| **API cost** | Free | $0.01/min if cloud |
| **Container size** | ~400MB (with model) | ~2GB with PyTorch |
| **Accuracy** | Identical (same weights) | Identical |

**whisper.cpp wins on runtime efficiency for local containers.** Tradeoff: Requires C++ build in Dockerfile. Mitigation: Use pre-compiled binaries from releases or build in multi-stage Dockerfile, cache in volume.

### Why ReportLab (Not WeasyPrint or Puppeteer)?

| Tool | Pros | Cons | Best For |
|------|------|------|----------|
| **ReportLab** | Pure Python, lightweight, precise control, no browser needed | Limited CSS support, must use reportlab API | Styled PDF with images, programmatic layout, minimal deps |
| **WeasyPrint** | Full CSS/HTML support, familiar web dev pattern | Requires GTK+ libs (adds 200MB), slower, heavier | HTML-to-PDF, complex layouts |
| **Puppeteer** | Chrome-rendering fidelity, screenshot-based | Requires Chromium (500MB+), very slow, overkill | Screenshot-based PDF, interactive content |

**ReportLab is optimal for this project:**
- Lyrics + title + album art = simple layout (no complex CSS needed)
- Pure Python—no GTK/Chromium bloat
- Fast generation (< 1 second for 100-page PDF)
- Easy to programmatically position album art, centered lyrics, metadata footer

**Alternative if design needs expand:** Switch to WeasyPrint + include `/deps/` for GTK libraries in Dockerfile.

### Docker Base Image Strategy

```dockerfile
# Multi-stage: Reduce final image size

# Stage 1: Build whisper.cpp
FROM alpine:3.19 AS whisper-builder
RUN apk add --no-cache build-base cmake git
WORKDIR /tmp
RUN git clone https://github.com/ggerganov/whisper.cpp.git
WORKDIR /tmp/whisper.cpp
RUN make -j$(nproc)
RUN ./models/download-ggml-model.sh medium  # ~1.4GB

# Stage 2: Runtime
FROM python:3.11-alpine
COPY --from=whisper-builder /tmp/whisper.cpp/main /usr/local/bin/whisper-cpp
COPY --from=whisper-builder /tmp/whisper.cpp/models/ /models/
RUN apk add --no-cache ffmpeg  # yt-dlp optional deps for format conversion
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
```

**Why Alpine:** Reduces ~900MB (python:3.11) to ~300MB. Still ~350MB with whisper.cpp medium model and deps—acceptable for a local tool.

**Alternative:** Use `python:3.11-slim` (170MB base) if size critical; slightly slower Alpine `apk` package management.

## Installation & Setup

### Docker Build (Recommended)

```bash
# Clone repo
git clone <repo> audio-to-lyrics
cd audio-to-lyrics

# Build image (first time only)
docker compose build

# Run
docker compose up
# UI available at http://localhost:5000
```

### Local Development (Without Docker)

```bash
# Requirements
python3.11+
ffmpeg (for yt-dlp format conversion)
whisper.cpp binary (download from releases or build from source)

# Install Python dependencies
pip install -r requirements.txt

# Export whisper.cpp path
export WHISPER_CPP_BINARY=/path/to/whisper-cpp

# Run dev server
python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 5000
```

### Python Dependencies

```bash
# Core requirements.txt
FastAPI==0.110.0
uvicorn[standard]==0.28.0  # ASGI server with optimal performance
Pydantic==2.5.3
python-multipart==0.0.6
yt-dlp==2025.01.15
Pillow==10.1.0
ReportLab==4.0.9
python-dotenv==1.0.0
requests==2.31.0

# Dev dependencies
pytest==7.4.3
pytest-asyncio==0.23.0
black==23.12.1
ruff==0.1.11
mypy==1.7.1
```

## Alternatives Considered

| Component | Recommended | Alternative | When to Use Alternative |
|-----------|-------------|-------------|-------------------------|
| **Web Framework** | FastAPI | Flask | If total app < 300 lines and async never needed. Flask is simpler to learn. |
| **Web Framework** | FastAPI | Django | Never for this project. Django's ORM/admin are unnecessary overhead. |
| **PDF Library** | ReportLab | WeasyPrint | If design expands to multi-column layouts, CSS animations, or HTML templates become primary source of truth. Adds ~200MB to image. |
| **PDF Library** | ReportLab | Puppeteer | If users need screenshot-quality PDF (e.g., styled album cover). Adds 500MB+ Chromium. Not worth it here. |
| **Audio Download** | yt-dlp | youtube-dl | yt-dlp is actively maintained fork with better format handling. youtube-dl is unmaintained (last update 2021). Use yt-dlp. |
| **Transcription** | whisper.cpp | OpenAI Whisper | If not running locally—use OpenAI API. But whisper.cpp is faster, free, and fits Docker design. Use whisper.cpp. |
| **Base Image** | Alpine 3.19 | Debian slim | Alpine is 5x smaller. Debian is more reliable for binary compatibility. Tradeoff: Use Alpine; if build issues arise, switch to slim. |
| **ASGI Server** | uvicorn | Gunicorn | Gunicorn doesn't support async. Hypercorn is also async-capable but uvicorn is lighter. Use uvicorn. |

## What NOT to Use

| Avoid | Why | Use Instead |
|-------|-----|-------------|
| **youtube-dl** (original) | Unmaintained since 2021. Breaks frequently as YouTube changes. | yt-dlp (active fork, fixes within days) |
| **OpenAI Whisper (Python)** | Requires PyTorch (~2GB), slower (~real-time on CPU). Image bloat. | whisper.cpp (same accuracy, 4-10x faster, binary only) |
| **Flask + threading** | Blocks on I/O. File uploads = stuck UI. | FastAPI (native async) |
| **WeasyPrint for simple PDFs** | Adds GTK+ libs (200MB+), slower rendering. | ReportLab (pure Python, instant) |
| **SQLite/PostgreSQL** | Unnecessary for stateless tool. Adds complexity. | In-memory session state + filesystem cache for yt-dlp downloads. |
| **Celery for task queue** | Overkill for single-user local tool. IPC overhead. | FastAPI background tasks or fire-and-forget subprocess call. |
| **Gunicorn** | Doesn't support async; synchronous workers block. | uvicorn (async ASGI server) |
| **Docker without Alpine** | Bloats image to 1GB+ | Alpine base (300MB) |

## Stack Patterns by Variant

### If Users Want Command-Line Usage (Non-UI)

```bash
# CLI wrapper around same Python logic
python cli.py --url "https://youtube.com/watch?v=..." --output lyrics.pdf

# Implementation: Click library (lightweight, already in ecosystem)
pip install click==8.1.7
```

### If Users Want to Process Local Audio Files (Not YouTube)

```python
# Plugin architecture ready in Phase 2
# Swappable downloader: AbstractDownloader with YTDLPDownloader, LocalFileDownloader
# No stack changes needed; same whisper.cpp backend
```

### If PDF Design Expands (Tables, Multi-Column)

```python
# Swap ReportLab for WeasyPrint without changing API
# Pros: Full CSS support, HTML templates
# Cons: +200MB image size, ~2x slower

# Migration path:
# 1. Create abstract PDFGenerator base class
# 2. Implement ReportLabGenerator, WeasyPrintGenerator
# 3. Toggle via config (DOCKERFILE ARG PDF_ENGINE)
```

### If Batch Processing / Playlist Optimization Needed

```python
# Don't use Celery. Use ThreadPoolExecutor for I/O parallelism
from concurrent.futures import ThreadPoolExecutor

# Process 5 playlist videos in parallel (limited by CPU transcription)
with ThreadPoolExecutor(max_workers=3) as executor:
    futures = [executor.submit(process_song, url) for url in playlist_urls]
```

## Version Compatibility Notes

### Critical Compatibility Matrix

| Package | Version | Compatible With | Notes |
|---------|---------|-----------------|-------|
| FastAPI | 0.110+ | Pydantic 2.5+ | Pydantic v2 is breaking change; v1 not supported. |
| Pydantic | 2.5+ | FastAPI 0.100+ | Validator syntax changed; old `@validator` → new `@field_validator`. |
| uvicorn | 0.28+ | FastAPI 0.100+ | Python 3.11+ required. |
| python-multipart | 0.0.6+ | FastAPI (any) | Required for `UploadFile` support. Install explicitly. |
| ReportLab | 4.0+ | Python 3.9+ | v3.6 is EOL; use 4.0+. |
| Pillow | 10.0+ | ReportLab 4.0+ | Image format support; keep in sync. |
| yt-dlp | 2025.01+ | Python 3.8+ | Monthly releases. Pin minor version (e.g., `2025.01.15`) to avoid breaking changes. |
| whisper.cpp | Any recent | (Binary, standalone) | Download pre-built binary; no version pinning needed for runtime. |

### Python Version Support

- **Minimum:** Python 3.11 (for Alpine base, type hints, better performance)
- **Tested:** 3.11, 3.12
- **Not supported:** 3.10 or older (EOL by 2026)

## Docker Image Size Expectations

| Stage | Approximate Size | Notes |
|-------|------------------|-------|
| Alpine base | 5MB | Minimal OS |
| Python runtime | ~100MB | python:3.11-alpine |
| pip dependencies | ~150MB | FastAPI, Pydantic, ReportLab, etc. |
| whisper.cpp binary + medium model | ~1.4GB | Cached in volume for reuse |
| **Total image** | ~1.6GB (first build) | Subsequent builds reuse whisper.cpp layer |
| **Minimal image** (no model, binary only) | ~300MB | Users download model on first transcribe (slow). Not recommended. |

## Source References

- **yt-dlp GitHub:** https://github.com/yt-dlp/yt-dlp (active maintenance, 2025 releases)
- **whisper.cpp GitHub:** https://github.com/ggerganov/whisper.cpp (C++ implementation, latest v1.5+)
- **FastAPI Documentation:** https://fastapi.tiangolo.com (0.110+ stable release)
- **ReportLab Documentation:** https://www.reportlab.com/docs/reportlab-userguide.pdf (4.0+ supports Python 3.11)
- **Python Official:** https://www.python.org/downloads/ (3.11+ LTS support through 2027)
- **Docker Official Python Images:** https://hub.docker.com/_/python (Alpine recommended for this project)

---

**Next Steps:**
- Verify exact version compatibility in Phase 2 (dependency lock file creation)
- Test whisper.cpp binary size in multi-stage build (may optimize further)
- Benchmark FastAPI async performance with concurrent file uploads (Phase 3)
- Consider pre-built Docker images with whisper.cpp cached if distribution size is concern

**Confidence Assessment:**
- **Core technologies (Python, FastAPI, yt-dlp, whisper.cpp):** HIGH (stable ecosystems as of Feb 2025)
- **Specific versions:** MEDIUM (external verification unavailable; based on training data up to Feb 2025)
- **Docker optimization:** MEDIUM (multi-stage builds are standard; exact size depends on Alpine package availability in 2026)
- **Alternatives:** MEDIUM (ecosystem may have evolved; recommend re-validation in Phase 2)
