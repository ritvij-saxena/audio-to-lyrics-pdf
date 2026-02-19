# Phase 2: Web UI and Progress - Research

**Researched:** 2026-02-19
**Domain:** FastAPI web server, Server-Sent Events (SSE), Docker port exposure, browser PDF download
**Confidence:** HIGH

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions

#### PDF Filename Formatting (LOCKED)
- PDF filenames use `_` instead of spaces (e.g., `Never_Gonna_Give_You_Up.pdf`)
- The displayed song title inside the PDF remains unchanged — only the filename is affected
- This applies to all PDF output, including the Phase 1 `run.sh` path

#### Progress Feedback
- Show text-based step names during processing — no progress bar, no percentage
- Steps to display: "Downloading audio...", "Transcribing...", "Generating PDF..."
- No cancel button — processing runs to completion once started
- Time estimate and done-state copy: Claude's discretion

#### PDF Delivery
- PDF delivery method (auto-download vs button): Claude's discretion
- After a PDF is ready, user can process another song — input resets to accept a new URL
- PDF is written to both: served via browser download AND saved to `~/Downloads` on the host (consistent with Phase 1 `run.sh` behavior)
- No persistence across browser sessions — PDF is ephemeral; if tab is closed and reopened, user must reprocess

#### Error Presentation
- Two error detail levels: **user mode** (plain English) and **dev mode** (full technical error detail)
- How dev mode is activated: Claude's discretion (env var, URL param, or similar — must be invisible to non-technical users)
- After an error, the input stays filled with the URL so the user can edit and retry without retyping
- Error placement and retry button: Claude's discretion

#### Page Layout & Visual Style
- All layout decisions (density, color scheme, state transitions, branding): Claude's discretion
- Constraint: must be clean and approachable for non-technical users

### Claude's Discretion
- Visual style, color scheme, layout proportions
- Whether to show a time estimate during progress
- Done-state copy and button label
- Auto-download vs explicit download button
- Error message placement and retry UI
- Dev mode activation mechanism

### Deferred Ideas (OUT OF SCOPE)
- None — discussion stayed within phase scope
</user_constraints>

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|-----------------|
| UI-01 | User can access a local web UI served from Docker (paste URL, start processing, download PDF) | FastAPI + StaticFiles serves static HTML; FileResponse delivers PDF; Docker port mapping exposes 8000 to host |
| PIPE-04 | System shows real-time transcription progress during processing (not a silent hang) | SSE via `sse-starlette` EventSourceResponse streams step-name events; frontend EventSource receives them; whisper-cli is a blocking subprocess run in a thread so SSE events are yielded between pipeline steps |
</phase_requirements>

---

## Summary

Phase 2 wraps the existing Phase 1 pipeline (a Python CLI) in a FastAPI web server that accepts a YouTube URL, runs the pipeline, and streams real-time progress to the browser via Server-Sent Events (SSE). The frontend is a single static HTML page (no build step, no npm, no framework) served by FastAPI itself. PDF delivery happens via a `FileResponse` endpoint that sets `Content-Disposition: attachment` so the browser downloads the file directly.

The key architectural challenge is that the Phase 1 pipeline is synchronous and blocking (yt-dlp download + ffmpeg conversion + whisper-cli subprocess + fpdf2 write). FastAPI is async-first. The solution is to run the pipeline steps in a `ThreadPoolExecutor` via `asyncio.run_in_executor`, yielding SSE step-name events between steps. This keeps the event loop free so SSE streaming continues to work while the blocking work runs in a thread. No Celery, Redis, or external queue is needed — a single `asyncio.Lock` serializes job requests (one transcription at a time), and an in-memory state dict tracks the current job.

The Dockerfile gains a second `CMD` (the original CLI entrypoint becomes a library called from the web server), exposes port 8000, and runs `uvicorn`. Docker Compose gains a `ports` mapping. The `run.sh` script stays for CLI use. All existing pipeline modules remain unchanged; only `main.py` is replaced/supplemented.

**Primary recommendation:** Use FastAPI + sse-starlette 3.2.0 + a single static HTML file. Run the pipeline in a thread executor, yield SSE events between steps. Use `FileResponse` for PDF download. One `asyncio.Lock` prevents concurrent jobs.

---

## Standard Stack

### Core

| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| fastapi | 0.129.0 (latest as of 2026-02-19) | ASGI web framework: HTTP routes, static file serving, JSON | De facto Python async API standard; built-in StaticFiles, FileResponse, StreamingResponse |
| uvicorn[standard] | latest (matches fastapi[standard]) | ASGI server that runs FastAPI in Docker | Required ASGI server; `[standard]` adds uvloop for better async performance |
| sse-starlette | 3.2.0 (released 2026-01-17) | `EventSourceResponse` class for SSE | W3C-compliant SSE implementation for Starlette/FastAPI; handles disconnect detection automatically |

### Supporting

| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| Python standard `asyncio` | stdlib | `asyncio.Lock`, `run_in_executor` | Serialize job requests; run blocking pipeline in thread |
| Python standard `concurrent.futures.ThreadPoolExecutor` | stdlib | Thread pool for blocking pipeline work | Required because pipeline is 100% blocking (yt-dlp, ffmpeg, whisper-cli) |
| Python standard `asyncio.Queue` | stdlib | Yield progress events from thread to SSE generator | Thread-safe bridge between thread (blocking work) and async (SSE stream) |

### Alternatives Considered

| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| sse-starlette | Raw `StreamingResponse` with `text/event-stream` | sse-starlette handles client disconnect, reconnect, W3C formatting automatically; raw StreamingResponse requires manual implementation of all of these |
| sse-starlette | WebSockets | WebSockets are bidirectional; SSE is simpler for unidirectional server-to-client progress; SSE works over plain HTTP; no upgrade handshake |
| FastAPI | Flask | Flask is synchronous by default; streaming SSE requires Flask-SSE + Redis + background threads, more complexity; FastAPI async is purpose-built for streaming |
| asyncio.Lock (single job) | Celery + Redis queue | Celery/Redis overkill for a single-user local Docker tool; `asyncio.Lock` is zero-dependency and sufficient |
| Static HTML (no build) | React / Vue | A build step means npm in Docker, significantly more complexity; single static HTML is appropriate for this simple 1-page UI |

**Installation (additions to existing Dockerfile):**
```bash
pip install "fastapi[standard]" sse-starlette
```

This installs: `fastapi`, `uvicorn[standard]` (via extras), `starlette`, `sse-starlette`.

---

## Architecture Patterns

### Recommended Project Structure

```
src/
├── web_server.py        # FastAPI app, routes, SSE endpoint, job state
├── static/
│   └── index.html       # Single-page UI — all HTML, CSS, JS inline or together
├── main.py              # Existing CLI entrypoint (unchanged; kept for run.sh)
├── pipeline.py          # NEW: extracted pipeline function called by both CLI and web
├── transcribe.py        # Existing (unchanged)
├── pdf_gen.py           # Existing (unchanged)
├── sources/
│   ├── __init__.py
│   ├── base.py          # Existing (unchanged)
│   └── youtube.py       # Existing (unchanged)
└── utils.py             # Existing (unchanged)
```

**Key insight:** Extract the pipeline logic from `main.py` into `pipeline.py` (a `run_pipeline(url, output_dir, progress_callback)` function). Both `main.py` (CLI) and `web_server.py` (web) call `pipeline.py`. This avoids duplicating the pipeline logic.

### Pattern 1: SSE Endpoint with Thread-Executed Blocking Pipeline

**What:** A FastAPI `GET /process` endpoint returns an `EventSourceResponse`. The async generator that feeds it acquires a lock, submits the pipeline to a thread pool, and yields SSE step events as the pipeline progresses. The pipeline calls a `progress_callback` to communicate steps back across the thread boundary via an `asyncio.Queue`.

**When to use:** Any time a blocking subprocess pipeline needs to stream progress to a browser.

**How the thread-to-async bridge works:**
- The async generator creates an `asyncio.Queue`
- It submits the blocking pipeline function to `loop.run_in_executor()`
- The pipeline function calls `loop.call_soon_threadsafe(queue.put_nowait, event)` to post events
- The async generator does `await queue.get()` to receive events and yield them as SSE

**Example:**
```python
# Source: FastAPI docs (fastapi.tiangolo.com/async/) + sse-starlette docs (pypi.org/project/sse-starlette/)
import asyncio
from fastapi import FastAPI, Request
from sse_starlette import EventSourceResponse

app = FastAPI()
_job_lock = asyncio.Lock()

def _run_pipeline_blocking(url: str, output_dir, loop, queue: asyncio.Queue) -> str:
    """Runs in a thread. Calls loop.call_soon_threadsafe to post progress events."""
    def emit(step: str):
        loop.call_soon_threadsafe(queue.put_nowait, {"event": "progress", "data": step})

    emit("Downloading audio...")
    wav_path = source.download(url, tmp_dir)  # blocking

    emit("Transcribing...")
    text = transcribe(wav_path)               # blocking subprocess

    emit("Generating PDF...")
    pdf_filename = title.replace(" ", "_") + ".pdf"
    generate_pdf(text, meta, output_path)     # blocking

    loop.call_soon_threadsafe(queue.put_nowait, {"event": "done", "data": pdf_filename})
    return pdf_filename

@app.get("/process")
async def process(request: Request, url: str):
    async def event_generator():
        async with _job_lock:
            queue = asyncio.Queue()
            loop = asyncio.get_running_loop()
            future = loop.run_in_executor(None, _run_pipeline_blocking, url, OUTPUT_DIR, loop, queue)
            while True:
                event = await queue.get()
                yield event
                if event.get("event") in ("done", "error"):
                    break
            await future  # re-raise any exception from the thread
    return EventSourceResponse(event_generator())
```

### Pattern 2: PDF Delivery via FileResponse

**What:** A `GET /download/{filename}` endpoint returns the PDF file from the output directory with `Content-Disposition: attachment`.

**When to use:** After the SSE `done` event fires, the frontend calls this endpoint to trigger a browser download.

**Example:**
```python
# Source: fastapi.tiangolo.com/advanced/custom-response/
from fastapi.responses import FileResponse

@app.get("/download/{filename}")
async def download_pdf(filename: str):
    # Sanitize filename to prevent path traversal
    safe_name = Path(filename).name  # strips any directory components
    pdf_path = OUTPUT_DIR / safe_name
    if not pdf_path.exists():
        raise HTTPException(status_code=404, detail="File not found")
    return FileResponse(
        path=pdf_path,
        filename=safe_name,
        media_type="application/pdf",
    )
```

The `filename` parameter causes FastAPI to set `Content-Disposition: attachment; filename="..."` automatically (verified: fastapi.tiangolo.com/advanced/custom-response/).

### Pattern 3: Static HTML Frontend — SSE Client

**What:** A single `index.html` with inline JavaScript using the browser's native `EventSource` API to connect to the SSE endpoint.

**SSE wire format from server:**
```
event: progress\n
data: Downloading audio...\n
\n
event: progress\n
data: Transcribing...\n
\n
event: done\n
data: Never_Gonna_Give_You_Up.pdf\n
\n
```

**Client-side EventSource pattern:**
```javascript
// Source: MDN Web Docs — developer.mozilla.org/en-US/docs/Web/API/Server-sent_events/Using_server-sent_events
const evtSource = new EventSource(`/process?url=${encodeURIComponent(url)}`);

evtSource.addEventListener("progress", (e) => {
    statusEl.textContent = e.data;  // "Downloading audio...", "Transcribing...", etc.
});

evtSource.addEventListener("done", (e) => {
    evtSource.close();
    const filename = e.data;
    // Trigger browser download
    const a = document.createElement("a");
    a.href = `/download/${encodeURIComponent(filename)}`;
    a.download = filename;
    a.click();
    // Reset UI for next song
    urlInput.value = "";
    showReadyState();
});

evtSource.addEventListener("error", (e) => {
    evtSource.close();
    const err = JSON.parse(e.data);
    showError(err.user_message, err.detail);  // detail only in dev mode
});
```

**Important:** Call `evtSource.close()` when done or on error, or the browser auto-reconnects (SSE reconnects by default).

### Pattern 4: Dev Mode via URL Query Parameter

**What:** Check for `?dev=1` in the URL on page load. If present, show technical error details. This is invisible to non-technical users (they never append query params) but trivial for developers.

**Example:**
```javascript
const DEV_MODE = new URLSearchParams(window.location.search).has("dev");

function showError(userMessage, technicalDetail) {
    errorEl.textContent = userMessage;
    if (DEV_MODE && technicalDetail) {
        errorDetailEl.textContent = technicalDetail;
        errorDetailEl.style.display = "block";
    }
}
```

### Pattern 5: PDF Filename — Spaces to Underscores

**What:** The locked decision requires PDF filenames use `_` instead of spaces. This change happens in the pipeline when constructing the output path.

**Implementation point:** In `pipeline.py` (or wherever the output path is constructed):
```python
# The title already strips unsafe chars (see YouTubeSource.get_metadata)
# Just replace spaces with underscores for the filename
pdf_filename = meta.title.replace(" ", "_") + ".pdf"
pdf_path = OUTPUT_DIR / pdf_filename
```

This affects `main.py` (CLI) and `web_server.py` (web) equally — both call the same pipeline function.

### Docker Changes

**Dockerfile additions:**
```dockerfile
# In runtime stage, after existing pip install line:
RUN pip install --no-cache-dir yt-dlp fpdf2 "fastapi[standard]" sse-starlette

# Copy static files
COPY src/static/ /app/src/static/

# EXPOSE port (documentation + Compose port mapping)
EXPOSE 8000

# Change entrypoint from CLI to web server
# CMD replaces ENTRYPOINT for the web server mode
# Use exec form (list syntax) so uvicorn receives SIGTERM directly
CMD ["uvicorn", "src.web_server:app", "--host", "0.0.0.0", "--port", "8000"]
```

**Existing `ENTRYPOINT ["python", "src/main.py"]` must be removed** — it would override CMD.

**docker-compose.yml additions:**
```yaml
services:
  pipeline:
    build: .
    image: audio-to-lyrics-pdf
    ports:
      - "8000:8000"
    volumes:
      - ${HOME}/Downloads:/output
```

**`run.sh`:** Keep as-is for CLI use, but since the Dockerfile entrypoint changes, `run.sh` will need to override with `--entrypoint python`:
```bash
docker run --rm \
    -v "${OUTPUT_DIR}:/output" \
    --entrypoint python \
    audio-to-lyrics-pdf \
    src/main.py \
    "$URL"
```

Alternatively, keep `run.sh` calling the same Docker image via `docker compose run` with an override. This is a decision for the planner.

### Anti-Patterns to Avoid

- **Calling blocking pipeline functions directly in `async def` endpoints:** This blocks the event loop and prevents SSE events from being sent. Always use `run_in_executor`.
- **Using `asyncio.Lock` in a `def` (non-async) function:** Use `asyncio.Lock` only in `async def`; for sync code, use `threading.Lock`.
- **Starting EventSource without closing it on completion/error:** EventSource reconnects automatically after the connection closes, causing repeated pipeline runs. Always call `evtSource.close()`.
- **Shell form CMD in Dockerfile:** `CMD uvicorn ...` (shell form) means uvicorn runs as a child of `/bin/sh` and never receives SIGTERM. Use exec form: `CMD ["uvicorn", ...]`.
- **Path traversal in `/download/{filename}`:** The filename comes from the SSE `done` event. Sanitize with `Path(filename).name` to strip any `../` components before constructing the output path.
- **Mounting StaticFiles at `/` before defining API routes:** FastAPI processes routes in order. API routes (`/process`, `/download`) must be defined before `app.mount("/", StaticFiles(...))`, or the static mount intercepts API calls.

---

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| SSE wire format + disconnect detection | Custom `StreamingResponse` with `text/event-stream` headers and manual keepalive pings | `sse-starlette` `EventSourceResponse` | sse-starlette handles the `data:` / `event:` / `\n\n` format, client disconnect, and graceful close; hand-rolling misses edge cases |
| Browser download trigger | Custom fetch+blob teardown code | `FileResponse(path=..., filename=...)` on server + `<a href download>` click on client | FileResponse sets Content-Disposition header correctly; browser handles the actual download dialog |
| Thread-to-async communication | Shared global dict polled by async generator | `asyncio.Queue` with `loop.call_soon_threadsafe` | asyncio.Queue is the standard thread-safe bridge between sync threads and the async event loop |
| URL validation on the server | Custom regex | Existing `YouTubeSource.validate_url()` (already in codebase) | Already written and tested; reuse it |
| Job serialization | Custom state machine | `asyncio.Lock` | One-liner; zero dependencies; correct for a single-process single-worker server |

**Key insight:** sse-starlette 3.2.0 is a thin wrapper around Starlette's `StreamingResponse` that handles all SSE protocol details. Writing raw SSE is only a few lines, but handling client disconnect cleanly is subtle — sse-starlette does it right out of the box.

---

## Common Pitfalls

### Pitfall 1: Blocking the Event Loop During Transcription

**What goes wrong:** The SSE connection opens, "Downloading audio..." is displayed, then the browser freezes — no further events arrive during the ~1-2 minute whisper-cli run.

**Why it happens:** If `transcribe()` is called directly inside `async def`, it runs on the event loop thread and blocks it. SSE events can only be sent when the event loop is running.

**How to avoid:** Run the entire pipeline (or each step) in `loop.run_in_executor(None, blocking_fn)`. Use `asyncio.Queue` to relay progress events from the thread back to the async generator.

**Warning signs:** Progress updates arrive for the first step only, then the page hangs until the job is completely done, at which point all remaining events arrive at once.

### Pitfall 2: EventSource Auto-Reconnect Loop

**What goes wrong:** After the PDF is delivered, the browser reconnects to the SSE endpoint and starts another transcription run automatically.

**Why it happens:** The `EventSource` specification requires browsers to automatically reconnect when the connection closes, unless the server returns HTTP 204 or the client calls `evtSource.close()`. The FastAPI SSE endpoint closes normally after the generator is exhausted — that looks like a network drop to the browser.

**How to avoid:** Always call `evtSource.close()` in the `done` and `error` JavaScript event listeners before any other action.

**Warning signs:** Repeat transcription jobs with no user action; server logs show new connections immediately after job completion.

### Pitfall 3: Multiple Concurrent Jobs Corrupting Shared State

**What goes wrong:** Two browser tabs (or rapid double-clicks) start two jobs simultaneously. They race on the temp directory, the output file, or the `asyncio.Queue`.

**Why it happens:** The pipeline uses temp directories and a shared `/output` mount. Concurrent runs can overwrite each other's files.

**How to avoid:** `asyncio.Lock` at the `/process` endpoint. If the lock is already held, return an SSE `error` event immediately with a "Processing in progress, please wait" user message, then close the stream.

**Warning signs:** Garbled PDF output; two jobs finishing at the same time; transcription text mixed from two songs.

### Pitfall 4: ENTRYPOINT Overriding CMD in Dockerfile

**What goes wrong:** The Dockerfile has both `ENTRYPOINT ["python", "src/main.py"]` (from Phase 1) and `CMD ["uvicorn", ...]`. Docker behavior: if ENTRYPOINT is set, CMD becomes arguments to ENTRYPOINT. So uvicorn args are passed as positional args to `python src/main.py`, which fails.

**Why it happens:** Phase 1 Dockerfile uses `ENTRYPOINT`. Phase 2 needs `CMD` for the web server.

**How to avoid:** Replace `ENTRYPOINT` with `CMD` for the web server. Preserve CLI access by overriding with `--entrypoint` in `run.sh`.

**Warning signs:** Container starts but immediately exits with a Python argument error; `docker logs` shows "Usage: main.py <url>".

### Pitfall 5: Static Route Conflict with API Routes

**What goes wrong:** The PDF download endpoint (`/download/Song.pdf`) returns the `index.html` page instead of the file, or returns a 404.

**Why it happens:** `app.mount("/", StaticFiles(directory="src/static", html=True))` intercepts ALL requests including `/download/...`, because the mount happens before FastAPI checks the API routes.

**How to avoid:** Define all API routes (`@app.get("/process")`, `@app.get("/download/{filename}")`) before the `app.mount("/", StaticFiles(...))` call. FastAPI route matching checks registered routes first; the static mount is a fallback.

**Warning signs:** Browser receives HTML when clicking download; Swagger docs (`/docs`) returns HTML.

### Pitfall 6: whisper-cli stderr Not Parseable for Step Progress

**What goes wrong:** Trying to parse whisper-cli stderr to extract granular progress (e.g., percentage complete) is fragile and implementation-dependent.

**Why it happens:** whisper-cli writes timing/debug lines to stderr (`whisper_print_timings: ...`) and the transcript content to the `.txt` file via `-otxt`. The stderr format is not a documented API and changes between whisper.cpp versions.

**How to avoid:** Do not attempt to parse whisper-cli stderr for progress. Instead, yield the step-name SSE event ("Transcribing...") immediately before calling `transcribe()`, and yield "Generating PDF..." immediately after it returns. The three step names are enough to show the pipeline is active. The existing `transcribe.py` uses `capture_output=True`, which suppresses all stderr anyway.

**Warning signs:** Progress display shows internal whisper timing lines to the user; parsing breaks after a whisper.cpp update.

---

## Code Examples

Verified patterns from official sources:

### FastAPI App with SSE, Static Files, and File Download

```python
# Source: fastapi.tiangolo.com/tutorial/static-files/ + fastapi.tiangolo.com/advanced/custom-response/
#         sse-starlette pypi.org/project/sse-starlette/ + fastapi.tiangolo.com/async/
import asyncio
from pathlib import Path
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sse_starlette import EventSourceResponse

app = FastAPI()
_job_lock = asyncio.Lock()
OUTPUT_DIR = Path("/output")

# API routes FIRST, static mount LAST
@app.get("/process")
async def process(request: Request, url: str):
    async def event_generator():
        if _job_lock.locked():
            yield {"event": "error", "data": '{"user_message": "Already processing a song. Please wait."}'}
            return
        async with _job_lock:
            queue: asyncio.Queue = asyncio.Queue()
            loop = asyncio.get_running_loop()
            # Run blocking pipeline in thread pool
            future = loop.run_in_executor(None, _blocking_pipeline, url, loop, queue)
            try:
                while True:
                    event = await queue.get()
                    yield event
                    if event.get("event") in ("done", "error"):
                        break
            finally:
                await future  # surface exceptions
    return EventSourceResponse(event_generator())

@app.get("/download/{filename}")
async def download(filename: str):
    safe_name = Path(filename).name  # prevent path traversal
    path = OUTPUT_DIR / safe_name
    if not path.exists() or path.suffix != ".pdf":
        raise HTTPException(status_code=404)
    return FileResponse(path=path, filename=safe_name, media_type="application/pdf")

# Static mount LAST — catches everything else including "/"
app.mount("/", StaticFiles(directory="src/static", html=True), name="static")
```

### Thread-to-Async Queue Bridge

```python
# Source: Python asyncio docs (docs.python.org/3/library/asyncio-queue.html)
#         + fastapi.tiangolo.com/async/ (run_in_executor pattern)
def _blocking_pipeline(url: str, loop: asyncio.AbstractEventLoop, queue: asyncio.Queue):
    """Runs in a ThreadPoolExecutor thread. Posts events back to the async loop."""
    def emit(event_type: str, data: str):
        loop.call_soon_threadsafe(queue.put_nowait, {"event": event_type, "data": data})

    try:
        emit("progress", "Downloading audio...")
        # ... download + convert ...

        emit("progress", "Transcribing...")
        # ... whisper-cli ...

        emit("progress", "Generating PDF...")
        pdf_filename = meta.title.replace(" ", "_") + ".pdf"
        # ... generate PDF ...

        emit("done", pdf_filename)
    except Exception as e:
        emit("error", json.dumps({
            "user_message": _user_friendly_error(e),
            "detail": str(e),
        }))
```

### JavaScript EventSource Client (Critical Parts)

```javascript
// Source: MDN Web Docs — developer.mozilla.org/en-US/docs/Web/API/Server-sent_events/Using_server-sent_events
function startProcessing(url) {
    const evtSource = new EventSource(`/process?url=${encodeURIComponent(url)}`);

    evtSource.addEventListener("progress", (e) => {
        showStep(e.data);
    });

    evtSource.addEventListener("done", (e) => {
        evtSource.close();  // CRITICAL: prevent auto-reconnect
        triggerDownload(e.data);
        resetUI();
    });

    evtSource.addEventListener("error", (e) => {
        evtSource.close();  // CRITICAL: prevent auto-reconnect
        const err = JSON.parse(e.data);
        showError(err.user_message, DEV_MODE ? err.detail : null);
    });
}

function triggerDownload(filename) {
    const a = document.createElement("a");
    a.href = `/download/${encodeURIComponent(filename)}`;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
}
```

### Docker Compose with Web Port

```yaml
# Source: docs.docker.com/compose/compose-file/05-services/
services:
  pipeline:
    build: .
    image: audio-to-lyrics-pdf
    ports:
      - "8000:8000"       # host:container
    volumes:
      - ${HOME}/Downloads:/output
```

### Dockerfile Changes (runtime stage)

```dockerfile
# Replace existing pip install line with:
RUN pip install --no-cache-dir yt-dlp fpdf2 "fastapi[standard]" sse-starlette

# Copy static frontend files
COPY src/static/ /app/src/static/

EXPOSE 8000

# Remove ENTRYPOINT — replace with CMD exec form for signal forwarding
CMD ["uvicorn", "src.web_server:app", "--host", "0.0.0.0", "--port", "8000"]
```

---

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| Flask + threads for streaming | FastAPI + `sse-starlette` | 2020-2022 | Async-native; no extra background thread infrastructure |
| WebSockets for progress updates | SSE (Server-Sent Events) | 2019+ | SSE is simpler for unidirectional progress; no upgrade handshake; plain HTTP |
| Celery + Redis for background jobs | `asyncio.Lock` + `run_in_executor` for single-user tools | 2022+ | Zero external dependencies for local tools; appropriate for single concurrent job |
| `ENTRYPOINT` for all Docker services | `CMD` with exec form | Always correct, widely misunderstood | Ensures PID 1 = uvicorn, so SIGTERM reaches the process for graceful shutdown |

**Deprecated/outdated:**
- `flask-sse`: Requires Redis even for simple local use — overkill for this project.
- `subprocess.run` with `capture_output=True` inside `async def`: Blocks event loop — never do this in async handlers.

---

## Open Questions

1. **Should `run.sh` use `--entrypoint` override or should the image support dual mode?**
   - What we know: The Dockerfile will change its CMD from `python src/main.py` to `uvicorn ...`. Phase 1's `run.sh` uses `docker run audio-to-lyrics-pdf "$URL"` which relies on the old entrypoint.
   - What's unclear: Whether to (a) update `run.sh` to use `--entrypoint python src/main.py`, or (b) keep a separate CLI image tag, or (c) add a `--mode cli/web` argument to the server.
   - Recommendation: Simplest is to update `run.sh` to add `--entrypoint python` and `src/main.py` as the command. This requires no new logic. Planner should decide.

2. **Where should the in-progress job's PDF be stored temporarily?**
   - What we know: The PDF must be in `/output` (mounted to `~/Downloads`) so it's accessible for browser download AND saved to host. The SSE `done` event carries the filename. The browser then fetches `/download/{filename}` which serves from `/output`.
   - What's unclear: If the user closes the tab after the SSE `done` event fires but before clicking download, can they re-download? Currently no — "no persistence across browser sessions" is a locked decision.
   - Recommendation: Write to `/output` directly. No cleanup needed for the session; file persists in `~/Downloads` for the user.

3. **What user-friendly error messages map to which exceptions?**
   - What we know: Errors come from yt-dlp (invalid URL, private video, age-restricted), ffmpeg (conversion failure), whisper-cli (CalledProcessError), and fpdf2 (rare).
   - What's unclear: Exact exception types and messages from yt-dlp for common failure cases.
   - Recommendation: Catch broad categories: `yt_dlp.utils.DownloadError` → "Couldn't download that video. Is the URL correct and the video public?"; `subprocess.CalledProcessError` → "Processing failed. Please try again."; generic `Exception` → "Something went wrong." Planner should define the error map explicitly.

---

## Sources

### Primary (HIGH confidence)
- FastAPI official docs (fastapi.tiangolo.com/tutorial/static-files/) — StaticFiles mounting, html=True behavior
- FastAPI official docs (fastapi.tiangolo.com/advanced/custom-response/) — FileResponse filename parameter, Content-Disposition
- FastAPI official docs (fastapi.tiangolo.com/async/) — run_in_executor, def vs async def threading
- FastAPI official docs (fastapi.tiangolo.com/deployment/docker/) — CMD exec form, uvicorn command
- FastAPI official docs (fastapi.tiangolo.com/deployment/manually/) — uvicorn --host 0.0.0.0 for Docker
- MDN Web Docs (developer.mozilla.org/en-US/docs/Web/API/Server-sent_events/Using_server-sent_events) — EventSource API, SSE wire format, auto-reconnect behavior
- sse-starlette PyPI (pypi.org/project/sse-starlette/) — version 3.2.0 (released 2026-01-17), EventSourceResponse API

### Secondary (MEDIUM confidence)
- Multiple WebSearch results cross-referencing asyncio.Lock for serializing FastAPI jobs — consistent across FastAPI GitHub discussions and blog posts
- Python asyncio docs pattern for `loop.call_soon_threadsafe` with `queue.put_nowait` — standard Python stdlib pattern, multiple sources agree
- Docker signal handling for exec form CMD — confirmed in uvicorn GitHub issue #1215 and Docker documentation

### Tertiary (LOW confidence)
- whisper-cli stderr output format (`whisper_print_timings: ...`) — found via WebSearch, single source; exact format may vary by whisper.cpp version. This is why research recommends NOT parsing it.

---

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH — FastAPI, uvicorn, sse-starlette versions verified via PyPI and official docs
- Architecture: HIGH — patterns verified against FastAPI official docs and MDN; sse-starlette EventSourceResponse confirmed at 3.2.0
- Pitfalls: HIGH — EventSource reconnect behavior verified from MDN; ENTRYPOINT/CMD issue verified from uvicorn GitHub issues; run_in_executor necessity verified from FastAPI docs
- whisper-cli stderr format: LOW — do not rely on it; use step-name events instead

**Research date:** 2026-02-19
**Valid until:** 2026-03-19 (30 days; FastAPI and sse-starlette are stable; SSE/EventSource API is a W3C standard)
