import asyncio
import subprocess
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from sse_starlette.sse import EventSourceResponse
import yt_dlp.utils

from pipeline import run_pipeline

OUTPUT_DIR = Path("/output")
app = FastAPI()

# ---------------------------------------------------------------------------
# Job state — module-level globals serialized by job_lock
# ---------------------------------------------------------------------------
job_lock = asyncio.Lock()
job_queue: Optional[asyncio.Queue] = None
job_pdf_path: Optional[Path] = None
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
# Background job runner
# ---------------------------------------------------------------------------
async def _run_job(url: str, language: str = "auto") -> None:
    """Run the pipeline in a thread pool and push progress events to job_queue."""
    global job_pdf_path, job_error_user, job_error_detail

    loop = asyncio.get_event_loop()

    def progress_cb(msg: str) -> None:
        loop.call_soon_threadsafe(job_queue.put_nowait, {"event": "progress", "data": msg})

    try:
        pdf_path = await loop.run_in_executor(None, lambda: run_pipeline(url, progress_cb, language=language))
        job_pdf_path = pdf_path
        job_queue.put_nowait({"event": "done", "data": Path(pdf_path).name})
    except Exception as exc:
        job_error_user = _map_error(exc, dev_mode=False)
        job_error_detail = _map_error(exc, dev_mode=True)
        # data=None signals SSE generator to substitute appropriate version
        job_queue.put_nowait({"event": "error", "data": None})
    finally:
        job_queue.put_nowait(None)  # sentinel — signals SSE generator to stop
        job_lock.release()


# ---------------------------------------------------------------------------
# Request body model
# ---------------------------------------------------------------------------
class ProcessRequest(BaseModel):
    url: str
    language: str = "auto"   # ISO 639-1 code or "auto"; validated by fixed UI dropdown


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------
@app.post("/process")
async def process(body: ProcessRequest) -> JSONResponse:
    """Accept a YouTube URL and start the pipeline asynchronously.

    Returns 409 if a job is already running, 200 with {"status": "started"} otherwise.
    """
    global job_queue, job_pdf_path, job_error_user, job_error_detail

    if job_lock.locked():
        return JSONResponse(status_code=409, content={"error": "A job is already running."})

    await job_lock.acquire()

    # Reset job state for the new run
    job_queue = asyncio.Queue()
    job_pdf_path = None
    job_error_user = None
    job_error_detail = None

    asyncio.create_task(_run_job(body.url, body.language))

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


# ---------------------------------------------------------------------------
# Static files — MUST be mounted LAST, after all API routes.
# Mounting at "/" before routes would shadow /process, /stream, /download.
# ---------------------------------------------------------------------------
app.mount("/", StaticFiles(directory="src/static", html=True), name="static")
