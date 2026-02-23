import json
import logging
import os
import uuid
from contextlib import asynccontextmanager
from io import BytesIO
from pathlib import Path
from typing import AsyncIterator
import zipfile

import redis.asyncio as aioredis
from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from sse_starlette.sse import EventSourceResponse

logging.basicConfig(level=logging.INFO)
logging.getLogger("fontTools").setLevel(logging.WARNING)

OUTPUT_DIR = Path("/output")
REDIS_URL   = os.environ.get("REDIS_URL", "redis://redis:6379")

_redis: aioredis.Redis | None = None


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    global _redis
    _redis = aioredis.from_url(REDIS_URL, decode_responses=True)
    yield
    await _redis.aclose()


app = FastAPI(lifespan=lifespan)


# ---------------------------------------------------------------------------
# Request model
# ---------------------------------------------------------------------------
class ProcessRequest(BaseModel):
    url: str
    language: str = "auto"
    one_per_song: bool = False


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------
@app.post("/process")
async def process(body: ProcessRequest) -> JSONResponse:
    """Enqueue a job and return its ID immediately.

    The client uses the job_id to open the SSE stream and later to download
    the result.  Multiple jobs can be in-flight simultaneously.
    """
    job_id = str(uuid.uuid4())
    await _redis.lpush("jobs", json.dumps({
        "job_id":      job_id,
        "url":         body.url,
        "language":    body.language,
        "one_per_song": body.one_per_song,
    }))
    logging.info("Enqueued job %s for %s", job_id, body.url)
    return JSONResponse(content={"job_id": job_id})


@app.get("/stream")
async def stream(request: Request, job_id: str, dev: int = 0) -> EventSourceResponse:
    """SSE endpoint: streams pipeline progress for a specific job.

    Subscribes to Redis pub/sub for the job channel.  If the job already
    finished before the client connected, the cached result is replayed
    immediately (prevents missed events on slow connections).

    Query param ?dev=1 exposes technical error detail.
    """
    async def event_generator():
        # Subscribe BEFORE checking the cache so we cannot miss a concurrent finish.
        pubsub = _redis.pubsub()
        await pubsub.subscribe(f"job:{job_id}")
        try:
            # Replay cached result if job finished before we subscribed.
            cached = await _redis.get(f"job:{job_id}:result")
            if cached:
                event = json.loads(cached)
                data = event.get("detail", event["data"]) if (dev and event["event"] == "error") else event["data"]
                yield {"event": event["event"], "data": data}
                return

            # Stream live events.
            async for message in pubsub.listen():
                if await request.is_disconnected():
                    break
                if message["type"] != "message":
                    continue
                event = json.loads(message["data"])
                data = event.get("detail", event["data"]) if (dev and event["event"] == "error") else event["data"]
                yield {"event": event["event"], "data": data}
                if event["event"] in ("done", "error"):
                    break
        finally:
            await pubsub.unsubscribe(f"job:{job_id}")
            await pubsub.aclose()

    # ping=15 sends SSE comment lines every 15 s to prevent proxy/browser timeout
    return EventSourceResponse(event_generator(), ping=15)


@app.get("/download/{filename}")
async def download(filename: str) -> FileResponse:
    """Serve a generated PDF.  Path traversal is prevented via Path.name."""
    safe_name = Path(filename).name
    pdf_path  = OUTPUT_DIR / safe_name
    if not pdf_path.exists():
        return JSONResponse(status_code=404, content={"error": "File not found."})
    return FileResponse(pdf_path, media_type="application/pdf", filename=safe_name)


@app.get("/download-zip")
async def download_zip(job_id: str) -> StreamingResponse:
    """Build and stream a zip of per-song PDFs for a playlist job.

    The worker stores the filenames in Redis; this endpoint reads them and
    streams the zip without writing it to disk.
    """
    raw = await _redis.get(f"job:{job_id}:zip_files")
    if not raw:
        return JSONResponse(status_code=404, content={"error": "No zip available for this job."})

    filenames  = json.loads(raw)
    zip_buffer = BytesIO()
    with zipfile.ZipFile(zip_buffer, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for name in filenames:
            pdf_path = OUTPUT_DIR / name
            if pdf_path.exists():
                zf.write(pdf_path, arcname=name)
    zip_buffer.seek(0)

    return StreamingResponse(
        zip_buffer,
        media_type="application/zip",
        headers={"Content-Disposition": "attachment; filename=playlist_lyrics.zip"},
    )


# ---------------------------------------------------------------------------
# Static files — MUST be mounted last, after all API routes.
# ---------------------------------------------------------------------------
app.mount("/", StaticFiles(directory="src/static", html=True), name="static")
