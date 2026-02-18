# Architecture Patterns: YouTube Audio-to-Lyrics PDF Tool

**Domain:** Stateless audio transcription and document generation pipeline
**Researched:** 2026-02-18
**Confidence:** HIGH (patterns are proven in similar tools)

## Recommended Architecture

### High-Level Data Flow

```
User Input (URL/File)
    ↓
[Input Validation] (FastAPI endpoint)
    ↓
[Download Audio] (yt-dlp subprocess)
    ↓
[Cache Check] (avoid re-downloading)
    ↓
[Transcribe] (whisper.cpp subprocess)
    ↓
[Extract Metadata] (YouTube/ID3 tags)
    ↓
[Generate PDF] (ReportLab programmatic)
    ↓
[Return to User] (file download or web UI display)
```

### Component Boundaries

| Component | Responsibility | Communicates With | Technology |
|-----------|---------------|-------------------|------------|
| **Web API (FastAPI)** | HTTP handling, request/response, form validation, async orchestration | Download Manager, Transcriber, Generator | Python FastAPI + Pydantic |
| **Download Manager** | Orchestrates yt-dlp, caches audio files, extracts metadata | Subprocess (yt-dlp binary) | yt-dlp subprocess + requests lib |
| **Transcriber** | Calls whisper.cpp, parses output, handles errors | Subprocess (whisper.cpp binary) | whisper.cpp binary + subprocess |
| **PDF Generator** | Layouts lyrics, embeds album art, produces PDF | Pillow (image resizing), ReportLab (PDF) | ReportLab + Pillow |
| **Storage/Cache** | Persists downloaded audio, temporary files | Filesystem (Docker volumes) | os.path, tempfile |
| **Error Handler** | Catches exceptions, returns user-friendly messages | All components | Python logging + custom exceptions |

### Recommended System Diagram

```
┌─────────────────────────────────────────────────────────────┐
│                    Docker Container                         │
│  (Alpine Linux 3.19 + Python 3.11 + dependencies)           │
└─────────────────────────────────────────────────────────────┘
                            ↓
        ┌───────────────────────────────────────┐
        │    FastAPI Web Server (Port 5000)     │
        │   ├─ GET  / (UI landing page)         │
        │   ├─ POST /api/transcribe (handle URL)│
        │   ├─ GET  /api/download/{id}          │
        │   └─ GET  /api/status/{id}            │
        └───────────────────────────────────────┘
                    ↓        ↓        ↓
        ┌──────────┴────┬────────┴──────────┐
        ↓               ↓                   ↓
   [Download]    [Transcribe]         [Generate]
   Manager       Manager              Manager
        ↓               ↓                   ↓
   yt-dlp      whisper.cpp            ReportLab
  (binary)      (binary)              (Python lib)
        ↓               ↓                   ↓
   Audio.mp3    Transcript.txt        PDF output
        ↓               ↓                   ↓
   [Cache Vol]  [Temp Vol]            [Output Vol]

Legend:
  [Component] = Python class with clear API
  (tool) = External binary or library
  Vol = Docker volume mount
```

## Patterns to Follow

### Pattern 1: Manager Classes (Encapsulation)

**What:** Each external tool (yt-dlp, whisper.cpp, ReportLab) gets a wrapper class with clean methods.

**When:** Always. Decouples FastAPI endpoints from implementation details.

**Example:**

```python
# app/managers/downloader.py
class YouTubeDownloadManager:
    def __init__(self, cache_dir: str, yt_dlp_path: str):
        self.cache_dir = cache_dir
        self.yt_dlp_path = yt_dlp_path
    
    def download(self, url: str) -> str:
        """Download audio, return local file path."""
        # Call yt-dlp subprocess
        # Cache result
        # Return path or raise DownloadError
    
    def get_metadata(self, url: str) -> dict:
        """Extract title, artist, album art URL."""
        # Use yt-dlp info extraction
        # Return {"title", "artist", "album_art_url"}
```

**FastAPI usage:**

```python
from fastapi import FastAPI, HTTPException
from app.managers.downloader import YouTubeDownloadManager

app = FastAPI()
downloader = YouTubeDownloadManager(cache_dir="/cache", yt_dlp_path="/usr/bin/yt-dlp")

@app.post("/api/transcribe")
async def transcribe(url: str):
    try:
        audio_path = downloader.download(url)
        metadata = downloader.get_metadata(url)
        # ... continue
    except DownloadError as e:
        raise HTTPException(status_code=400, detail=str(e))
```

Benefits:
- Errors are caught at manager level, not in endpoint
- Testing: Mock managers, no subprocess calls
- Reusable: CLI and web API both use same managers

---

### Pattern 2: Async/Await with Background Tasks

**What:** Long-running tasks (transcribe, PDF generation) run in background; return job ID immediately.

**When:** Operations > 2 seconds (transcribe is 2-5 minutes).

**Example:**

```python
from fastapi import BackgroundTasks
import asyncio

job_store = {}  # Simple in-memory storage (in-prod, use Redis)

@app.post("/api/transcribe")
async def transcribe(url: str, background_tasks: BackgroundTasks):
    job_id = str(uuid.uuid4())
    job_store[job_id] = {"status": "queued"}
    
    # Enqueue background task
    background_tasks.add_task(run_transcription, job_id, url)
    
    return {"job_id": job_id, "status_url": f"/api/status/{job_id}"}

async def run_transcription(job_id: str, url: str):
    job_store[job_id]["status"] = "downloading"
    try:
        audio_path = downloader.download(url)
        job_store[job_id]["status"] = "transcribing"
        
        transcript = transcriber.transcribe(audio_path)
        job_store[job_id]["status"] = "generating_pdf"
        
        pdf_path = generator.generate(transcript)
        job_store[job_id]["status"] = "complete"
        job_store[job_id]["pdf_url"] = f"/download/{job_id}"
    except Exception as e:
        job_store[job_id]["status"] = "error"
        job_store[job_id]["error"] = str(e)

@app.get("/api/status/{job_id}")
async def status(job_id: str):
    if job_id not in job_store:
        raise HTTPException(status_code=404)
    return job_store[job_id]
```

Benefits:
- UI can poll `/api/status/{job_id}` to show progress
- No blocking; FastAPI handles other requests
- Simple polling instead of WebSocket complexity

**Alternative:** If transcription is < 30 seconds, block and return PDF directly. Simpler. Revisit in Phase 3 benchmarking.

---

### Pattern 3: Plugin/Abstract Base Classes (Extensibility)

**What:** Define abstract interfaces for downloader, transcriber, generator. Swap implementations.

**When:** Phase 4+. Not needed in MVP.

**Example:**

```python
# app/plugins/base.py
from abc import ABC, abstractmethod

class AbstractDownloader(ABC):
    @abstractmethod
    def download(self, source: str) -> str:
        """Return local audio file path."""
        pass
    
    @abstractmethod
    def get_metadata(self, source: str) -> dict:
        """Return {title, artist, album_art_url}."""
        pass

class AbstractTranscriber(ABC):
    @abstractmethod
    def transcribe(self, audio_path: str, language: str = "en") -> str:
        """Return raw transcript text."""
        pass

class AbstractGenerator(ABC):
    @abstractmethod
    def generate(self, transcript: str, metadata: dict) -> str:
        """Return PDF file path."""
        pass

# app/plugins/youtube.py
class YouTubeDownloader(AbstractDownloader):
    def download(self, source: str) -> str:
        # Implement yt-dlp logic
        pass

# app/plugins/whisper.py
class WhisperTranscriber(AbstractTranscriber):
    def transcribe(self, audio_path: str, language: str = "en") -> str:
        # Implement whisper.cpp logic
        pass

# Configuration
DOWNLOADER_CLASS = YouTubeDownloader  # Can be swapped
TRANSCRIBER_CLASS = WhisperTranscriber
GENERATOR_CLASS = ReportLabGenerator
```

Benefits:
- Phase 4: Add `LocalFileDownloader`, swap in config
- Phase 4: Add `WeasyPrintGenerator`, test both
- Users can fork and implement custom plugins

---

### Pattern 4: Error Handling Chain

**What:** Custom exceptions propagate cleanly through layers.

**When:** Always. Makes error messages user-friendly.

**Example:**

```python
# app/exceptions.py
class TranscriptionError(Exception):
    """Base exception for transcription pipeline."""
    pass

class DownloadError(TranscriptionError):
    """Audio download failed."""
    pass

class TranscribeError(TranscriptionError):
    """Transcription step failed."""
    pass

class GenerateError(TranscriptionError):
    """PDF generation failed."""
    pass

# Usage
@app.post("/api/transcribe")
async def transcribe(url: str):
    try:
        audio_path = downloader.download(url)  # May raise DownloadError
        transcript = transcriber.transcribe(audio_path)  # May raise TranscribeError
        pdf_path = generator.generate(transcript)  # May raise GenerateError
    except DownloadError as e:
        raise HTTPException(status_code=400, detail=f"Download failed: {e}")
    except TranscribeError as e:
        raise HTTPException(status_code=400, detail=f"Transcription failed: {e}")
    except GenerateError as e:
        raise HTTPException(status_code=500, detail=f"PDF generation failed: {e}")
```

Benefits:
- Specific error messages (user knows what went wrong)
- Easy to add retry logic per component
- CLI can catch same exceptions

---

## Anti-Patterns to Avoid

### Anti-Pattern 1: Synchronous File I/O in Async Context

**What:** Using `open()` / blocking I/O inside async functions.

```python
# WRONG
@app.post("/api/transcribe")
async def transcribe(url: str):
    with open("config.json") as f:  # BLOCKS! ❌
        config = json.load(f)
```

**Why bad:** Blocks event loop. Other requests stall.

**Instead:** Use `aiofiles` or move I/O to startup.

```python
# RIGHT
import aiofiles

@app.post("/api/transcribe")
async def transcribe(url: str):
    async with aiofiles.open("config.json") as f:
        config = json.load(await f.read())  # Non-blocking ✓
```

Or even better—load config at startup, not per-request.

---

### Anti-Pattern 2: Subprocess Calls Without Timeout

**What:** Calling `subprocess.run()` without timeout.

```python
# WRONG
result = subprocess.run(["yt-dlp", url], capture_output=True)  # No timeout ❌
# If yt-dlp hangs, process hangs forever
```

**Why bad:** Hung process = server stuck, no recovery.

**Instead:** Always set timeout.

```python
# RIGHT
try:
    result = subprocess.run(
        ["yt-dlp", url],
        capture_output=True,
        timeout=300,  # 5 minutes
        check=True
    )
except subprocess.TimeoutExpired:
    raise DownloadError(f"Download timeout after 5 minutes")
```

---

### Anti-Pattern 3: Storing Large Files in Memory

**What:** Reading entire audio file into memory.

```python
# WRONG
with open(audio_path, "rb") as f:
    audio_data = f.read()  # ❌ If 100MB file, uses 100MB RAM
```

**Why bad:** Large playlists = out of memory.

**Instead:** Stream or use file paths.

```python
# RIGHT
# Pass file path to whisper.cpp; it streams internally
transcript = transcriber.transcribe(audio_path)  # ✓ File path, not contents
```

---

### Anti-Pattern 4: No Cache / Re-downloading

**What:** Every request downloads the same YouTube URL again.

```python
# WRONG
def download(url: str) -> str:
    result = subprocess.run(["yt-dlp", url, "-o", "audio.mp3"])
    # No check: Is this already downloaded?
```

**Why bad:** Slow, wasted bandwidth, API rate-limiting risk.

**Instead:** Check cache before download.

```python
# RIGHT
def download(self, url: str) -> str:
    cache_file = f"{self.cache_dir}/{hash(url)}.mp3"
    if os.path.exists(cache_file):
        return cache_file  # ✓ Reuse
    
    # Download, cache, return
    result = subprocess.run(["yt-dlp", url, "-o", cache_file])
    return cache_file
```

---

## Scalability Considerations

| Concern | At 1 User (Local) | At 5 Concurrent (Small Team) | At 100+ Concurrent |
|---------|-------------------|-------------------------------|-------------------|
| **Memory** | 200-300MB (runtime + model) | 300-500MB (whisper.cpp not multi-threaded well) | Consider GPU offload |
| **Disk** | 2GB (model + cache) | 5GB (model + 10-20 cached songs) | 50GB+ (implement cache eviction) |
| **CPU** | 1 core (sequential) | 2-4 cores (if parallel playlists) | 8+ cores; consider async transcribe |
| **Network I/O** | Intermittent | Constant (YouTube downloads) | Rate-limit yt-dlp calls |
| **Architecture** | Single container | Docker Compose works | Scale to Kubernetes; use Redis for job queue |

**Recommendation for MVP:** Single container, no optimization. Revisit Phase 5.

---

## File Organization

```
audio-to-lyrics/
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
├── .env.example
├── README.md
├── CLAUDE.md
│
├── app/
│   ├── __init__.py
│   ├── main.py              # FastAPI app definition
│   ├── config.py            # Settings, env vars
│   ├── exceptions.py        # Custom exceptions
│   │
│   ├── managers/
│   │   ├── __init__.py
│   │   ├── downloader.py    # YouTubeDownloadManager
│   │   ├── transcriber.py   # WhisperTranscriber
│   │   └── generator.py     # PDFGenerator (ReportLab)
│   │
│   ├── plugins/             # Phase 4: Pluggable interfaces
│   │   ├── base.py
│   │   ├── youtube.py
│   │   └── local_file.py
│   │
│   ├── api/
│   │   ├── __init__.py
│   │   ├── routes.py        # FastAPI routes (/api/transcribe, etc.)
│   │   └── models.py        # Pydantic request/response models
│   │
│   ├── static/              # HTML, CSS, JS for web UI
│   │   ├── index.html
│   │   ├── style.css
│   │   └── app.js
│   │
│   └── templates/           # Jinja2 templates (optional, if using server-side rendering)
│
├── tests/
│   ├── __init__.py
│   ├── test_downloader.py
│   ├── test_transcriber.py
│   ├── test_generator.py
│   └── test_api.py
│
└── cache/                   # Docker volume mount
    ├── audio/               # Downloaded .mp3 files
    ├── transcripts/         # .txt transcriptions
    └── pdfs/                # Generated .pdf files
```

## Testing Strategy

### Unit Tests (Managers)

```python
# tests/test_downloader.py
def test_download_youtube_url():
    manager = YouTubeDownloadManager(cache_dir="/tmp")
    path = manager.download("https://youtube.com/watch?v=...")
    assert os.path.exists(path)
    assert path.endswith(".mp3")

def test_download_invalid_url():
    manager = YouTubeDownloadManager(cache_dir="/tmp")
    with pytest.raises(DownloadError):
        manager.download("invalid-url")

def test_download_cache_hit():
    # Call download twice, second should use cache
    manager = YouTubeDownloadManager(cache_dir="/tmp")
    path1 = manager.download(url)
    path2 = manager.download(url)
    assert path1 == path2  # Same file
```

### Integration Tests (API)

```python
# tests/test_api.py
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

def test_transcribe_endpoint():
    response = client.post("/api/transcribe", json={"url": "https://..."})
    assert response.status_code == 202  # Accepted
    assert "job_id" in response.json()

def test_invalid_url():
    response = client.post("/api/transcribe", json={"url": "invalid"})
    assert response.status_code == 400
```

### Mock Strategy

Mock all external processes (yt-dlp, whisper.cpp) in tests:

```python
from unittest.mock import patch

@patch("app.managers.downloader.subprocess.run")
def test_download_mock(mock_run):
    mock_run.return_value = MagicMock(returncode=0)
    manager = YouTubeDownloadManager(cache_dir="/tmp")
    # Test without actually calling yt-dlp
```

---

## Sources

- FastAPI async patterns: https://fastapi.tiangolo.com/async-sql-databases/
- yt-dlp Python API: https://github.com/yt-dlp/yt-dlp#embedding-yt-dlp
- whisper.cpp Python bindings: https://github.com/ggerganov/whisper.cpp#python-wrapper (if using)
- ReportLab layout patterns: https://www.reportlab.com/docs/reportlab-userguide.pdf
- Docker multi-stage builds: https://docs.docker.com/build/building/multi-stage/

*Architecture researched 2026-02-18. Patterns validated against FastAPI best practices and similar tools (Suno API, Hugging Face Spaces).*
