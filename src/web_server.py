import asyncio
import subprocess
from io import BytesIO
import zipfile
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from sse_starlette.sse import EventSourceResponse
import yt_dlp.utils

from pipeline import run_pipeline, run_playlist_pipeline

OUTPUT_DIR = Path("/output")
app = FastAPI()

# ---------------------------------------------------------------------------
# Job state — module-level globals serialized by job_lock
# ---------------------------------------------------------------------------
job_lock = asyncio.Lock()
job_queue: Optional[asyncio.Queue] = None
job_pdf_path: Optional[Path] = None
job_pdf_paths: list = []   # populated for playlist jobs; empty for single-song jobs
job_error_user: Optional[str] = None
job_error_detail: Optional[str] = None


# ---------------------------------------------------------------------------
# Error mapping
# ---------------------------------------------------------------------------
def _map_error(exc: Exception, dev_mode: bool) -> str:
    if isinstance(exc, ValueError) and "No source plugin" in str(exc):
        user_msg = "That doesn't look like a YouTube URL. Please paste a song link."
    elif isinstance(exc, yt_dlp.utils.DownloadError):
        user_msg = "Couldn't download that video. Is the URL correct and the video public?"
    elif isinstance(exc, subprocess.CalledProcessError):
        user_msg = "Audio processing failed. Please try again."
    else:
        user_msg = "Something went wrong. Please try again."

    if dev_mode:
        return f"{user_msg}\n\nTechnical detail: {type(exc).__name__}: {exc}"
    return user_msg


# ---------------------------------------------------------------------------
# Keepalive — emit SSE comment pings to prevent proxy/browser timeout
# ---------------------------------------------------------------------------
async def _keepalive() -> None:
    """Emit SSE comment pings every 15 s to prevent proxy/browser SSE timeout."""
    try:
        while True:
            await asyncio.sleep(15)
            if job_queue is not None:
                job_queue.put_nowait({"event": "ping", "data": ""})
    except asyncio.CancelledError:
        pass


# ---------------------------------------------------------------------------
# Background job runner
# ---------------------------------------------------------------------------
async def _run_job(url: str, language: str = "auto", one_per_song: bool = False) -> None:
    """Run the pipeline in a thread pool and push progress events to job_queue."""
    global job_pdf_path, job_pdf_paths, job_error_user, job_error_detail

    loop = asyncio.get_event_loop()

    def progress_cb(msg: str) -> None:
        loop.call_soon_threadsafe(job_queue.put_nowait, {"event": "progress", "data": msg})

    # Keepalive: emit SSE comment ping every 15 s to prevent proxy timeout
    keepalive_task = asyncio.ensure_future(_keepalive())

    try:
        from sources.youtube import YouTubeSource
        _src = YouTubeSource()
        is_pl = await loop.run_in_executor(None, lambda: _src.is_playlist(url))

        if is_pl:
            paths = await loop.run_in_executor(
                None,
                lambda: run_playlist_pipeline(url, progress_cb, language=language, one_per_song=one_per_song)
            )
            job_pdf_paths = paths
            if one_per_song:
                # Signal zip download
                import json
                job_queue.put_nowait({"event": "done", "data": json.dumps({
                    "type": "playlist_zip",
                    "count": len(paths),
                })})
            else:
                # Single combined PDF
                combined = paths[0]
                job_pdf_path = combined
                job_queue.put_nowait({"event": "done", "data": combined.name})
        else:
            pdf_path = await loop.run_in_executor(None, lambda: run_pipeline(url, progress_cb, language=language))
            job_pdf_path = pdf_path
            job_queue.put_nowait({"event": "done", "data": Path(pdf_path).name})

    except Exception as exc:
        job_error_user = _map_error(exc, dev_mode=False)
        job_error_detail = _map_error(exc, dev_mode=True)
        job_queue.put_nowait({"event": "error", "data": None})
    finally:
        keepalive_task.cancel()
        job_queue.put_nowait(None)
        job_lock.release()


# ---------------------------------------------------------------------------
# Request body model
# ---------------------------------------------------------------------------
class ProcessRequest(BaseModel):
    url: str
    language: str = "auto"   # ISO 639-1 code or "auto"; validated by fixed UI dropdown
    one_per_song: bool = False


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------
@app.post("/process")
async def process(body: ProcessRequest) -> JSONResponse:
    """Accept a YouTube URL and start the pipeline asynchronously.

    Returns 409 if a job is already running, 200 with {"status": "started"} otherwise.
    """
    global job_queue, job_pdf_path, job_pdf_paths, job_error_user, job_error_detail

    if job_lock.locked():
        return JSONResponse(status_code=409, content={"error": "A job is already running."})

    await job_lock.acquire()

    # Reset job state for the new run
    job_queue = asyncio.Queue()
    job_pdf_path = None
    job_pdf_paths = []
    job_error_user = None
    job_error_detail = None

    asyncio.create_task(_run_job(body.url, body.language, body.one_per_song))

    return JSONResponse(content={"status": "started"})


@app.get("/stream")
async def stream(request: Request, dev: int = 0) -> EventSourceResponse:
    """SSE endpoint that streams pipeline progress events to the client.

    Query param ?dev=1 exposes technical error detail in error events.
    """
    if job_queue is None:
        async def no_job_generator():
            yield {"event": "error", "data": "No job is running."}
        return EventSourceResponse(no_job_generator())

    async def event_generator():
        while True:
            item = await job_queue.get()
            if item is None:
                # Sentinel received — stream is done
                break
            if item["event"] == "error" and item["data"] is None:
                # Substitute the appropriate error message based on dev param
                data = job_error_detail if dev else job_error_user
                yield {"event": "error", "data": data}
            else:
                yield {"event": item["event"], "data": item["data"]}

    return EventSourceResponse(event_generator())


@app.get("/download/{filename}")
async def download(filename: str) -> FileResponse:
    """Serve the generated PDF as a file download.

    Path traversal is prevented by extracting only the basename via Path.name.
    Returns 404 if the file does not exist.
    """
    safe_name = Path(filename).name  # strips any path components — guards against traversal
    pdf_path = OUTPUT_DIR / safe_name

    if not pdf_path.exists():
        return JSONResponse(status_code=404, content={"error": "File not found."})

    return FileResponse(pdf_path, media_type="application/pdf", filename=safe_name)


@app.get("/download-zip")
async def download_zip() -> StreamingResponse:
    """Serve a zip of all per-song PDFs for playlist jobs.

    Only valid after a completed playlist job with one_per_song=True.
    Returns 404 if no per-song PDFs are available.
    """
    if not job_pdf_paths:
        return JSONResponse(status_code=404, content={"error": "No zip available."})

    zip_buffer = BytesIO()
    with zipfile.ZipFile(zip_buffer, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for pdf_path in job_pdf_paths:
            if pdf_path.exists():
                zf.write(pdf_path, arcname=pdf_path.name)
    zip_buffer.seek(0)  # CRITICAL: seek to start before StreamingResponse reads — omitting produces 0-byte download

    return StreamingResponse(
        zip_buffer,
        media_type="application/zip",
        headers={"Content-Disposition": "attachment; filename=playlist_lyrics.zip"},
    )


# ---------------------------------------------------------------------------
# Static files — MUST be mounted LAST, after all API routes.
# Mounting at "/" before routes would shadow /process, /stream, /download.
# ---------------------------------------------------------------------------
app.mount("/", StaticFiles(directory="src/static", html=True), name="static")
