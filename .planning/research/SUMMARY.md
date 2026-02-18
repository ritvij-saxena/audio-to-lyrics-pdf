# Project Research Summary

**Project:** YouTube Audio-to-Lyrics PDF Tool
**Domain:** Stateless audio transcription and document generation pipeline
**Researched:** 2026-02-18
**Confidence:** MEDIUM-HIGH

## Executive Summary

This is a Docker-based, self-contained tool that takes a YouTube URL, downloads audio via yt-dlp, transcribes it using whisper.cpp, and generates a formatted lyrics PDF via ReportLab. The domain is well-understood: audio transcription and PDF generation are mature areas with clear ecosystem winners. The recommended approach is a stateless, single-container pipeline with three manager classes (one per external tool) orchestrated by a FastAPI async web server. No database, no authentication, no cloud infrastructure — the tool is intentionally scoped to local or single-user self-hosted use.

The stack (Python + FastAPI + yt-dlp + whisper.cpp + ReportLab on Alpine Linux) represents the leanest possible path to a working pipeline. whisper.cpp over OpenAI's Python Whisper is the most consequential decision: same transcription accuracy, 4-10x faster, no 2GB PyTorch dependency, keeps Docker image manageable. ReportLab over WeasyPrint or Puppeteer is correct for simple layouts — no browser dependency, pure Python, sub-second PDF generation. The architecture is pipeline-shaped (download → transcribe → generate), and the central design concern is ensuring subprocess calls to yt-dlp and whisper.cpp do not block FastAPI's async event loop.

The primary risks are operational, not architectural. whisper.cpp's 1.4GB model must be pre-cached in the Docker image during the build stage — failing to do this makes the first user experience appear broken (5-15 minute hang with no feedback). yt-dlp releases frequently and YouTube breaks extractors every 3-6 months, so the version pinning strategy is critical. Blocking subprocess calls inside async functions are easy to write accidentally and will freeze the entire UI. All three pitfalls are preventable with deliberate decisions made in Phase 1. A focused MVP (URL in, PDF out, Docker Compose) is achievable in 2-3 phases; polish and extensibility follow naturally.

## Key Findings

### Recommended Stack

The Python ecosystem is the correct home for this tool. yt-dlp and whisper.cpp both have Python-native integration paths, and ReportLab is pure Python with no system dependencies. FastAPI was chosen over Flask for its native async support — critical because transcription takes 2-5 minutes and a synchronous framework would block other requests during that window. The full stack runs on Alpine Linux in Docker, keeping the runtime image around 300MB (plus 1.4GB for the whisper.cpp medium model cached in a Docker volume after first build).

**Core technologies:**
- **Python 3.11+**: Runtime and orchestration — industry standard for audio/ML; all core libraries are Python-native
- **FastAPI 0.110+**: Web framework — native async prevents blocking during long transcriptions; Pydantic validation built-in
- **yt-dlp 2025.01+**: YouTube audio download — actively maintained fork of youtube-dl; handles metadata, playlists, format selection natively
- **whisper.cpp (latest)**: Transcription — C++ binary, 4-10x faster than Python Whisper, same accuracy, no PyTorch needed, offline-capable
- **ReportLab 4.0+**: PDF generation — pure Python, fast, precise programmatic layout; optimal for simple lyrics + album art
- **Pillow 10.0+**: Image processing — resize and validate album art before embedding in PDF
- **Docker + Alpine Linux 3.19+**: Containerization — multi-stage build keeps final image lean; zero host dependencies for users
- **Docker Compose 2.20+**: Local orchestration — one-liner `docker compose up`; volumes for cache persistence

**Do not use:** youtube-dl (unmaintained since 2021), OpenAI Whisper Python (2GB PyTorch dependency), WeasyPrint (200MB GTK+), Puppeteer (500MB Chromium), SQLite/Postgres (unnecessary state), Celery (overkill for single-user), Gunicorn (does not support async), Flask threading (blocks on I/O).

**Version compatibility note:** Pydantic v2 is a breaking change from v1; use `@field_validator` not `@validator`. Pin yt-dlp at minor version (`2025.01.*`) not exact patch.

### Expected Features

The MVP is tightly scoped: YouTube URL in, PDF out. Album art embedding is included in MVP because it is low-effort (Pillow + ReportLab) and high-value. Verse/chorus detection is explicitly deferred to Phase 4 or later — heuristics are brittle (70-80% accuracy) and LLM-based labeling requires API credential management that adds significant scope to an otherwise credential-free tool.

**Must have (table stakes):**
- YouTube URL input via web UI — core use case
- Audio download via yt-dlp — pipeline foundation
- Transcription via whisper.cpp — primary output
- PDF with title, artist, and lyrics — expected deliverable format
- Album art embedded in PDF — low-effort, high-value polish
- Docker Compose one-liner setup — the "zero host dependencies" requirement
- User-friendly error messages — usability baseline; users must know what went wrong

**Should have (differentiators):**
- Progress indicator via polling endpoint — transcription takes minutes; users need feedback
- Multiple language support — Whisper supports 99 languages; UI dropdown is roughly 1 hour of work
- CLI wrapper (Click library) — power users; wraps identical pipeline logic
- Playlist batch processing — high value, deferred to Phase 4 with explicit UX warning flow

**Defer to v2+:**
- Verse/chorus/bridge labels — requires LLM integration (Phase 5)
- Timestamp markers in lyrics — post-processing complexity (Phase 5)
- PDF history and shareable links — adds session state (Phase 6)
- Desktop app, mobile, SaaS deployment — out of scope entirely

**Explicitly avoid:** database, user authentication, real-time WebSocket progress, Spotify/Apple Music API integration, commercial licensing compliance features.

### Architecture Approach

The architecture follows a linear pipeline pattern with manager classes encapsulating each external tool. FastAPI sits at the top as the HTTP orchestrator. Three manager classes (YouTubeDownloadManager, WhisperTranscriber, PDFGenerator) each own one external dependency. Docker volumes provide filesystem-backed persistence for cached audio and generated PDFs. Long-running operations (transcription) run as FastAPI BackgroundTasks, returning a job ID immediately with a polling `/api/status/{job_id}` endpoint — avoiding WebSocket complexity while keeping the UI responsive during 2-5 minute transcriptions.

**Major components:**
1. **FastAPI Web Server** — HTTP handling, Pydantic request validation, async orchestration, background task management, polling status endpoint
2. **YouTubeDownloadManager** — wraps yt-dlp subprocess, manages URL-hash-keyed audio cache, extracts metadata (title, artist, album art URL)
3. **WhisperTranscriber** — wraps whisper.cpp subprocess with timeout, validates transcript length to catch silent empty-output failures
4. **PDFGenerator** — ReportLab layout engine, Pillow image processing for album art, graceful fallback when art unavailable
5. **Storage/Cache Layer** — filesystem-based via Docker volume mounts; URL-hash keys to avoid re-downloading identical URLs
6. **Error Handler** — custom exception hierarchy (DownloadError, TranscribeError, GenerateError) propagating readable messages to the API response

Plugin abstract base classes (AbstractDownloader, AbstractTranscriber, AbstractGenerator) are designed for Phase 4 extensibility. The directory structure should accommodate `app/plugins/` from the start even if the interfaces are not implemented until later.

**Key anti-patterns to avoid:** synchronous `open()` calls inside async functions (use `aiofiles` or load config at startup), subprocess calls without `timeout=` parameter, reading large audio files into memory (pass file paths, not contents), re-downloading previously downloaded URLs (always check cache first).

### Critical Pitfalls

1. **whisper.cpp model not pre-cached in Docker image** — First transcription triggers a 1.4GB download (5-15 minutes) with no user feedback; appears broken. Prevention: add `RUN ./models/download-ggml-model.sh medium` in the Dockerfile build stage so the model ships with the image. Never lazy-load on first request.

2. **yt-dlp version pinned too tightly or not pinned at all** — YouTube breaks extractors every 3-6 months; exact patch pinning misses backported fixes; no pinning causes surprise breakage. Prevention: pin minor version (`yt-dlp==2025.01.*`), add startup health check against a known YouTube URL, automate weekly version review.

3. **Blocking subprocess calls in async FastAPI context** — `subprocess.run()` inside `async def` blocks the entire event loop for 2-5 minutes; status polling endpoints freeze; UI appears stuck. Prevention: always wrap yt-dlp and whisper.cpp calls in `BackgroundTasks` or `asyncio.to_thread()`.

4. **Empty transcript from whisper.cpp with no error raised** — Incompatible audio formats cause silent empty output; PDF generator produces blank PDF with no error. Prevention: validate `len(transcript.strip()) >= 10` after transcription, raise `TranscribeError` otherwise; force WAV format in yt-dlp audio extraction for whisper compatibility.

5. **Docker image size bloat beyond 2.5GB** — Without proper multi-stage builds, image reaches 3-5GB, deterring users and breaking CI/CD. Prevention: multi-stage Dockerfile (builder stage for whisper.cpp compilation discards gcc/cmake), Alpine base image, comprehensive `.dockerignore` (exclude `.git`, `tests/`, `*.pyc`, `.env`).

## Implications for Roadmap

Based on research, suggested phase structure:

### Phase 1: Core Pipeline and Docker Foundation
**Rationale:** Everything else depends on this phase working reliably. The download → transcribe → PDF pipeline must be proven before adding UI, error handling, or feature polish. Building Docker containerization from day one avoids environment drift and forces correct decisions about binary caching and audio format handling.
**Delivers:** A working `docker compose up` command that takes a YouTube URL (passed via environment variable or config) and produces a PDF file in the output volume. Non-interactive but demonstrably functional.
**Addresses:** YouTube URL download, audio extraction, whisper.cpp transcription, basic PDF output with metadata
**Avoids:** whisper.cpp model caching pitfall (bake model into build stage), blocking subprocess pitfall (establish async patterns from the start), empty transcript pitfall (validate output length), Docker bloat pitfall (multi-stage from day one)
**Key implementation decisions:** Multi-stage Dockerfile, whisper.cpp medium model in build stage, Alpine 3.19 base, WAV audio format for whisper compatibility, URL-hash-keyed cache

### Phase 2: FastAPI Web Server and Basic UI
**Rationale:** Once pipeline logic is proven in isolation, wrap it in an API with a browser-accessible interface. Non-technical users should never need a terminal. This phase introduces proper async patterns, job ID/polling architecture, and error messaging.
**Delivers:** Browser-accessible web UI. User pastes a YouTube URL, sees a progress indicator (polling), and downloads a PDF on completion.
**Uses:** FastAPI BackgroundTasks, Pydantic URL validation and YouTube domain check, in-memory job store with UUID keys, polling `/api/status/{job_id}` endpoint, basic static HTML/CSS/JS frontend
**Implements:** FastAPI Web Server component, Error Handler, basic progress reporting
**Avoids:** Blocking async pitfall (BackgroundTasks), missing error messages pitfall (HTTP responses with readable detail strings)

### Phase 3: PDF Polish and Metadata
**Rationale:** Raw transcription output does not resemble a professional lyrics PDF. This phase makes the output worth printing and sharing — the primary user motivation. PDF polish is logically separate from the web server phase because the API can be tested with plain-text output first.
**Delivers:** Professional-quality PDF: album art embedded, title/artist header, clean typography, printable A4/Letter formatting with proper margins, graceful fallback when art is missing.
**Uses:** ReportLab layout API (Canvas or SimpleDocTemplate), Pillow image resizing and validation, yt-dlp metadata extraction (thumbnail URL, title, artist)
**Implements:** PDFGenerator component fully; metadata extraction in YouTubeDownloadManager
**Avoids:** Metadata extraction failure pitfall (try/except with album_art=None fallback), PDF OOM pitfall (validate transcript length before generation, set Docker `mem_limit: 2g`), missing art crash pitfall (validate image before embedding)

### Phase 4: CLI, Language Support, and Playlist Foundation
**Rationale:** Once the core product is stable and user-tested, expand the user base with low-effort features. CLI wraps existing logic at low implementation cost. Language selection is a single Whisper parameter exposed via a UI dropdown. Playlist support requires deliberate UX design (explicit warnings, confirmation flow) to avoid the sequential-download-hangs-for-hours pitfall.
**Delivers:** CLI tool (`python cli.py --url ... --output ...`), language selection in web UI, opt-in playlist processing with warning flow, plugin architecture directory structure established.
**Uses:** Click library for CLI, `--language` Whisper parameter, `yt-dlp` playlist URL detection, ThreadPoolExecutor for parallel playlist downloads (max_workers=3), abstract base classes in `app/plugins/`
**Avoids:** Playlist UX pitfall (detect playlist URLs, warn users about time, require confirmation), rate-limiting risk (limit parallel workers to 3)
**Research flag:** ThreadPoolExecutor vs. ProcessPoolExecutor memory trade-offs for parallel yt-dlp downloads may benefit from a quick spike before implementation.

### Phase 5: Verse/Chorus Labeling and Advanced Formatting
**Rationale:** The highest-value differentiator (section labels) is also the most complex because it requires external LLM API integration. This phase should only begin after the core product is stable. LLM-based labeling is recommended over heuristics (90%+ vs. 70-80% accuracy), but requires API credential management and cost consideration.
**Delivers:** Verse/chorus/bridge labels in PDF output, optional timestamp markers, custom font selection.
**Uses:** LLM API (Claude or OpenAI) for section detection, heuristic fallback (repeated-line pattern matching), transcript hash caching of section labels to avoid repeated API calls
**Avoids:** LLM API cost overruns (cache results), credential management complexity (dotenv only, never hardcode)
**Research flag:** NEEDS research-phase before implementation. Open questions: API selection and cost per song, accuracy benchmarking (LLM vs. heuristic), latency impact on user-perceived wait time, how to handle API unavailability gracefully.

### Phase 6: Distribution and Production Hardening
**Rationale:** Final phase prepares the tool for public sharing and team use. Multi-arch Docker images, GitHub releases, cache eviction strategy for long-running instances, and performance benchmarks complete the distribution story.
**Delivers:** Pre-built multi-arch Docker images (x86_64, ARM64), automated GitHub release pipeline, user documentation, cache eviction for long-running deployments.
**Avoids:** Image size bloat (verify multi-stage build output < 2.5GB), disk quota issues for long-running instances (implement cache eviction by age or size limit)
**Research flag:** Multi-arch builds (docker buildx) are standard GitHub Actions patterns; skip research. Cache eviction strategy needs design decision but no external research required.

### Phase Ordering Rationale

- Phases 1 and 2 are strictly sequential: the pipeline must exist and work before the web server wraps it. Testing the pipeline in isolation (Phase 1) catches audio format, binary caching, and subprocess timeout issues before they are obscured by web layer complexity.
- Phase 3 (PDF polish) is logically separate from Phase 2 (web server) because the API can deliver a working experience with plain-text output while PDF styling is iterated in parallel. However, it must precede Phase 4 because polish is more fundamental than extensibility.
- Phase 4 features (CLI, language, playlist) are largely independent of each other and could be parallelized if resources allow. Playlist support carries the most UX complexity and should be the last item in that group.
- Phase 5 (LLM labeling) is deliberately late. It has external API dependencies, requires a stable transcript pipeline to test against, is the only feature requiring external service integration, and is a differentiator rather than table stakes.
- Phase 6 is pure distribution work with no new features — it completes the project rather than extending it.

### Research Flags

Phases likely needing deeper research during planning:
- **Phase 4 (Playlist parallel processing):** ThreadPoolExecutor vs. ProcessPoolExecutor for parallel yt-dlp downloads; YouTube rate-limiting behavior under concurrent requests; memory implications of holding multiple audio files simultaneously
- **Phase 5 (LLM labeling):** API selection (Claude vs. OpenAI), cost per transcription (budget estimate needed), accuracy comparison between LLM and heuristic approaches, latency impact, caching strategy for section labels, graceful degradation when API is unavailable

Phases with standard, well-documented patterns (skip research-phase):
- **Phase 1:** whisper.cpp multi-stage Dockerfile patterns, yt-dlp subprocess API, and WAV format handling are all well-documented
- **Phase 2:** FastAPI BackgroundTasks, polling status endpoints, and Pydantic validation are standard FastAPI patterns
- **Phase 3:** ReportLab layout API (Canvas + Platypus) and Pillow image handling are stable and well-documented
- **Phase 6:** Multi-arch Docker builds via `docker buildx` are standard GitHub Actions patterns

## Confidence Assessment

| Area | Confidence | Notes |
|------|------------|-------|
| Stack | MEDIUM | Core technology choices (Python, FastAPI, yt-dlp, whisper.cpp, ReportLab) are well-established as of Feb 2025. Specific version numbers require re-verification at build time in 2026; exact Alpine package availability for whisper.cpp compilation is unverified. |
| Features | HIGH | Table stakes and differentiators align clearly with competitive analysis of music transcription tools. MVP scope is conservative and achievable. Anti-feature list reflects sound scope discipline. |
| Architecture | HIGH | Stateless pipeline + manager classes + FastAPI BackgroundTasks is a proven pattern for tools of this type. File organization follows standard Python project conventions. Async subprocess handling patterns are well-documented. |
| Pitfalls | HIGH | All five critical pitfalls are validated against real community issues (yt-dlp extractor breakage, whisper.cpp OOM reports, FastAPI blocking subprocess thread discussions). Mitigations are concrete and implementable from the start. |

**Overall confidence:** MEDIUM-HIGH

### Gaps to Address

- **whisper.cpp binary compilation on Alpine:** The multi-stage build assumption (Alpine 3.19 + gcc/cmake compiles whisper.cpp cleanly) should be verified in Phase 1. If Alpine build fails due to library incompatibility, fallback to `python:3.11-slim` base image adds ~165MB but eliminates build risk.
- **Docker image actual size:** Research estimates 1.6-2.5GB total (300MB runtime + 1.4GB model). Actual size depends on Alpine package graph and whisper.cpp build flags. Measure in Phase 1 and compare to estimate.
- **FastAPI BackgroundTasks vs. asyncio.to_thread():** Both approaches prevent event loop blocking, but behavior may differ for long-running subprocess calls. Validate with a benchmark in Phase 2 before committing to one pattern.
- **yt-dlp version at implementation time:** Pinned versions in research (`2025.01.*`) are based on Feb 2025 knowledge. At Phase 1 implementation, verify the latest stable minor version and update the pin accordingly.
- **LLM integration costs (Phase 5):** No cost analysis was performed in this research pass. Phase 5 planning requires a budget estimate for API calls per song before committing to LLM-based verse/chorus detection.

## Sources

### Primary (HIGH confidence)
- yt-dlp GitHub (https://github.com/yt-dlp/yt-dlp) — download API, metadata extraction, version release cadence, extractor breaking-change history
- whisper.cpp GitHub (https://github.com/ggerganov/whisper.cpp) — C++ implementation, model sizes, Dockerfile integration patterns, Python wrapper
- FastAPI Documentation (https://fastapi.tiangolo.com) — BackgroundTasks, async patterns, Pydantic v2 validation, OpenAPI integration
- ReportLab Documentation (https://www.reportlab.com/docs/reportlab-userguide.pdf) — layout API (Canvas, Platypus), PDF generation patterns, image embedding

### Secondary (MEDIUM confidence)
- Docker Official Python Images (https://hub.docker.com/_/python) — Alpine vs. slim base image trade-offs; multi-stage build patterns
- Python Official (https://www.python.org/downloads/) — version support timelines (3.11 LTS through 2027)
- FastAPI async patterns (https://fastapi.tiangolo.com/async-sql-databases/) — async/await best practices
- Community issues: yt-dlp/yt-dlp#7234, whisper.cpp memory exhaustion reports, FastAPI blocking subprocess thread discussions in GitHub issues

### Tertiary (LOW confidence)
- Competitive feature analysis of Genius, MusixMatch, Shazam — feature expectations inferred from product observation, not official documentation
- Docker image size estimates — based on training data through Feb 2025; actual build output in 2026 environment may differ by 20-30%
- LLM section detection accuracy estimates (90%+ figure) — based on general LLM capability observations, not a controlled benchmark for this specific use case

---
*Research completed: 2026-02-18*
*Ready for roadmap: yes*
