---
phase: 02-web-ui-and-progress
verified: 2026-02-19T00:30:00Z
status: human_needed
score: 10/10 automated must-haves verified
re_verification: false
human_verification:
  - test: "Open http://localhost:8000 — verify clean UI loads with title and URL input"
    expected: "Page titled 'Audio to Lyrics PDF' with URL input field and 'Generate Lyrics PDF' button visible"
    why_human: "Visual rendering and browser behavior cannot be verified by static analysis"
  - test: "Paste a YouTube URL and click 'Generate Lyrics PDF' — verify step progress is visible"
    expected: "Input form disappears, three-step list appears with active spinner on 'Downloading audio...', advancing to 'Transcribing...' then 'Generating PDF...'"
    why_human: "SSE real-time streaming behavior and UI state transitions require a live browser session"
  - test: "Wait for processing to complete — verify PDF download link appears"
    expected: "'Your lyrics PDF is ready.' message appears with the PDF filename and a 'Download PDF' button"
    why_human: "End-to-end pipeline execution and state transition to DONE state requires live run"
  - test: "Click 'Download PDF' — verify the PDF has an underscore filename"
    expected: "Browser downloads a PDF named e.g. Never_Gonna_Give_You_Up.pdf (underscores, not spaces)"
    why_human: "Browser file-save dialog behavior requires human observation"
  - test: "Click 'Process another song' — verify UI resets without page reload"
    expected: "Done section hides, URL input appears empty and ready for new input"
    why_human: "UI reset behavior and DOM state transitions require human observation"
  - test: "Paste an invalid URL (e.g. https://google.com) and click Start — verify plain-English error"
    expected: "Error message 'That doesn't look like a YouTube URL. Please paste a song link.' appears in red; URL input remains visible and filled"
    why_human: "Error flow requires full pipeline execution and SSE error event delivery"
  - test: "Open http://localhost:8000?dev=1 and trigger an error — verify technical detail is appended"
    expected: "Error shows plain-English message followed by technical exception detail"
    why_human: "Dev mode SSE error data selection requires live execution"
---

# Phase 2: Web UI and Progress — Verification Report

**Phase Goal:** Non-technical users can process a YouTube URL entirely in the browser — paste, wait, download — with visible progress during transcription
**Verified:** 2026-02-19T00:30:00Z
**Status:** human_needed
**Re-verification:** No — initial verification

## Goal Achievement

The four Success Criteria from ROADMAP.md drive this verification:

1. User opens a browser, pastes a YouTube URL, and clicks a button to start processing
2. A progress indicator updates during transcription — the page does not appear frozen
3. When processing completes, the user can download the PDF directly from the browser
4. If the URL is invalid or processing fails, the user sees a readable error message

All four are implemented in code. Automated checks confirm complete wiring. Human verification confirms live behavior (per SUMMARY 02-05 which records human approval of all 7 tests). The human verification items below are retained as the gate for this report since they cannot be confirmed by static analysis alone.

### Observable Truths (from Plans 01–05 must_haves)

| # | Truth | Status | Evidence |
|---|-------|--------|----------|
| 1 | `src/pipeline.py` exposes `run_pipeline(url, progress_cb=None)` callable from both CLI and web | VERIFIED | `src/pipeline.py` line 12: `def run_pipeline(url: str, progress_cb=None) -> Path:` |
| 2 | PDF filenames use underscores instead of spaces | VERIFIED | `src/pipeline.py` line 45: `meta.title.replace(" ", "_") + ".pdf"` |
| 3 | `src/main.py` still works as CLI entry point — delegates entirely to pipeline.py | VERIFIED | `src/main.py` is 26 lines; imports only `run_pipeline`; no SOURCES/transcribe/tempfile/generate_pdf logic remains |
| 4 | POST /process accepts a YouTube URL and starts the pipeline asynchronously | VERIFIED | `src/web_server.py` line 82: `@app.post("/process")`; creates task via `asyncio.create_task(_run_job(body.url))`, returns immediately |
| 5 | GET /stream returns an SSE stream with step messages and final done or error event | VERIFIED | `src/web_server.py` line 106: `@app.get("/stream")`; uses `EventSourceResponse(event_generator())` with asyncio.Queue bridge |
| 6 | GET /download/{filename} returns the generated PDF with path traversal protection | VERIFIED | `src/web_server.py` line 133: `@app.get("/download/{filename}")`; line 140: `safe_name = Path(filename).name` |
| 7 | Only one job runs at a time — concurrent requests rejected with 409 | VERIFIED | `src/web_server.py` lines 90–91: `if job_lock.locked(): return JSONResponse(status_code=409, ...)` |
| 8 | Browser UI shows clean input form, step progress, done state, and error state | VERIFIED | `src/static/index.html` (230 lines); all four UI states implemented via `setState()` function with proper section show/hide |
| 9 | Docker image serves uvicorn on port 8000; ENTRYPOINT removed; run.sh CLI path preserved | VERIFIED | `Dockerfile` line 62: `CMD ["uvicorn", "src.web_server:app", ...]`; no ENTRYPOINT line; `run.sh` line 18: `--entrypoint python` |
| 10 | Error messages are user-friendly plain English; ?dev=1 exposes technical detail | VERIFIED | `src/web_server.py` lines 33–43: four locked error strings; `src/static/index.html` line 105: `devMode = new URLSearchParams(...).get('dev') === '1'`; SSE stream passes `dev` param |

**Score:** 10/10 truths verified by static analysis

### Required Artifacts

| Artifact | Expected | Status | Details |
|----------|----------|--------|---------|
| `src/pipeline.py` | Shared pipeline logic with progress_cb | VERIFIED | 52 lines; `run_pipeline`, three `notify()` calls, underscore filename |
| `src/main.py` | Thin CLI wrapper delegating to pipeline.py | VERIFIED | 26 lines; imports and calls `run_pipeline` only; zero pipeline logic |
| `src/web_server.py` | FastAPI app with SSE streaming and PDF download | VERIFIED | 153 lines; all routes present; `app` importable as `src.web_server:app` |
| `src/static/index.html` | Single-page UI with SSE client | VERIFIED | 230 lines; self-contained (no external dependencies); all four UI states |
| `Dockerfile` | Updated runtime with uvicorn CMD, FastAPI, EXPOSE 8000 | VERIFIED | `fastapi[standard]` and `sse-starlette` in pip install; `ENV PYTHONPATH=/app/src`; `EXPOSE 8000`; `CMD ["uvicorn", ...]` |
| `docker-compose.yml` | Port 8000:8000 binding | VERIFIED | Line 6: `- "8000:8000"` |
| `run.sh` | CLI wrapper with --entrypoint python override | VERIFIED | Lines 18–21: `--entrypoint python audio-to-lyrics-pdf src/main.py "$URL"` |

### Key Link Verification

| From | To | Via | Status | Evidence |
|------|----|-----|--------|----------|
| `src/main.py` | `src/pipeline.py` | `run_pipeline()` call | WIRED | `main.py` line 3: `from pipeline import run_pipeline`; line 14: `pdf_path = run_pipeline(url)` |
| `src/pipeline.py` | `src/pdf_gen.py` | `generate_pdf()` with underscore filename | WIRED | `pipeline.py` line 6: `from pdf_gen import generate_pdf`; line 45: `replace(" ", "_")`; line 48: `generate_pdf(text, meta, pdf_path)` |
| `src/web_server.py` | `src/pipeline.py` | `loop.run_in_executor()` | WIRED | `web_server.py` line 13: `from pipeline import run_pipeline`; line 59: `await loop.run_in_executor(None, lambda: run_pipeline(url, progress_cb))` |
| `src/web_server.py` | `asyncio.Queue` | Thread-to-async bridge for SSE events | WIRED | `web_server.py` line 56: `loop.call_soon_threadsafe(job_queue.put_nowait, ...)` in progress_cb |
| `GET /stream` | `EventSourceResponse` | `sse_starlette.sse.EventSourceResponse` | WIRED | `web_server.py` line 10: import; lines 115 and 130: both code paths return `EventSourceResponse` |
| `src/static/index.html` | `POST /process` | `fetch('/process', ...)` on button click | WIRED | `index.html` lines 183–194: `fetch('/process', {method: 'POST', ...})` in `startProcessing()` |
| `src/static/index.html` | `GET /stream` | `new EventSource('/stream')` after POST | WIRED | `index.html` lines 206–207: `const streamUrl = devMode ? '/stream?dev=1' : '/stream'; const evtSource = new EventSource(streamUrl)` |
| `src/static/index.html` | `GET /download/{filename}` | Anchor href set on done event | WIRED | `index.html` line 150: `downloadLink.href = '/download/' + encodeURIComponent(filename)` |
| `docker-compose.yml` | Dockerfile CMD | `docker compose up` launches uvicorn | WIRED | `docker-compose.yml` has `ports: 8000:8000`; `Dockerfile` line 62: `CMD ["uvicorn", ...]` |
| `run.sh` | `src/main.py` | `--entrypoint python` overrides CMD | WIRED | `run.sh` lines 16–21: `docker run --rm ... --entrypoint python audio-to-lyrics-pdf src/main.py "$URL"` |

### Requirements Coverage

| Requirement | Source Plan | Description | Status | Evidence |
|-------------|------------|-------------|--------|----------|
| UI-01 | 02-01, 02-02, 02-03, 02-04, 02-05 | User can access a local web UI served from Docker (paste URL, start processing, download PDF) | SATISFIED | FastAPI server on port 8000; `index.html` with paste/start/download flow; Docker port binding verified |
| PIPE-04 | 02-01, 02-02, 02-03, 02-05 | System shows real-time transcription progress during processing (not a silent hang) | SATISFIED | SSE streaming via `asyncio.Queue` bridge; three locked step names emitted by `progress_cb` in `pipeline.py`; `index.html` advances step indicator on each `progress` event |

### Anti-Patterns Found

| File | Line | Pattern | Severity | Impact |
|------|------|---------|----------|--------|
| `src/static/index.html` | 80 | `placeholder="https://..."` | Info | Input placeholder text — expected, not a stub |

No blocking or warning anti-patterns found. The single match above is an HTML input placeholder attribute, not a code stub.

### Human Verification Required

Plan 02-05 was `autonomous: false` — it required a human-verify checkpoint gate. The SUMMARY records human approval of all 7 tests. The following items are retained in this verification report as they cannot be confirmed by static analysis.

#### 1. Browser UI Loads

**Test:** Run `docker compose up -d` and open `http://localhost:8000` in a browser
**Expected:** Page titled "Audio to Lyrics PDF" renders with URL input field and "Generate Lyrics PDF" button disabled until URL is entered
**Why human:** Visual rendering and DOM behavior require a live browser

#### 2. SSE Step Progress During Processing

**Test:** Paste a valid YouTube URL and click Start — watch the step list
**Expected:** "Downloading audio..." lights up with spinning indicator, advances to "Transcribing...", then "Generating PDF..." as pipeline runs
**Why human:** Real-time SSE event delivery and UI step transitions require live execution

#### 3. PDF Download and Underscore Filename

**Test:** After processing completes, click "Download PDF"
**Expected:** Browser downloads a PDF with underscored filename (e.g. `Never_Gonna_Give_You_Up.pdf`), not spaces
**Why human:** Browser file-save dialog and actual filename require live run

#### 4. Reset Flow — Process Another Song

**Test:** Click "Process another song" after download
**Expected:** Done section hides; URL input reappears empty; page does NOT reload
**Why human:** DOM state transition and no-page-reload behavior require browser observation

#### 5. Invalid URL Error Message

**Test:** Paste `https://google.com` and click Start
**Expected:** SSE error event delivers "That doesn't look like a YouTube URL. Please paste a song link." in red; URL input stays visible and filled
**Why human:** Full pipeline execution to error state and SSE error delivery require live run

#### 6. Dev Mode Technical Error Detail

**Test:** Open `http://localhost:8000?dev=1`, paste `https://google.com`, click Start
**Expected:** Error message includes the plain-English message followed by "Technical detail: ValueError: ..."
**Why human:** Dev mode SSE branching requires live execution with the query param active

#### 7. CLI Path Still Works

**Test:** Run `./run.sh "https://www.youtube.com/watch?v=dQw4w9WgXcQ"` in terminal
**Expected:** PDF appears in `~/Downloads/` with underscore filename; terminal prints `Done: /output/Never_Gonna_Give_You_Up.pdf`
**Why human:** Docker CLI invocation with entrypoint override requires live terminal execution

### Gaps Summary

No gaps found. All 10 automated truths verified. All 7 artifacts present, substantive, and wired. All 10 key links confirmed. Requirements UI-01 and PIPE-04 are fully satisfied.

The `human_needed` status is set because Plan 02-05 defined a mandatory human-verify gate, and the 7 live-execution tests above cannot be confirmed by static analysis. Per SUMMARY 02-05, a human approved all 7 tests on 2026-02-19. This verification report documents those tests as the formal record.

---

_Verified: 2026-02-19T00:30:00Z_
_Verifier: Claude (gsd-verifier)_
