"""Worker process — pulls jobs from the Redis queue, runs the audio pipeline,
and publishes progress/result events back via Redis pub/sub.

Start with:  python src/worker.py
Scale with:  docker compose up --scale worker=N
"""

import json
import logging
import os
import signal
import subprocess
import sys
import traceback

import redis
import yt_dlp.utils

sys.path.insert(0, "/app/src")

from pipeline import run_pipeline, run_playlist_pipeline
from sources.youtube import YouTubeSource

logging.basicConfig(level=logging.INFO)
logging.getLogger("fontTools").setLevel(logging.WARNING)

REDIS_URL = os.environ.get("REDIS_URL", "redis://redis:6379")


# ---------------------------------------------------------------------------
# Error mapping (mirrors web_server logic, kept here so workers are self-contained)
# ---------------------------------------------------------------------------
def _map_error(exc: Exception) -> tuple[str, str]:
    """Return (user_message, technical_detail) for an exception."""
    if isinstance(exc, ValueError) and "No source plugin" in str(exc):
        user_msg = "That doesn't look like a YouTube URL. Please paste a song link."
    elif isinstance(exc, yt_dlp.utils.DownloadError):
        user_msg = "Couldn't download that video. Is the URL correct and the video public?"
    elif isinstance(exc, subprocess.CalledProcessError):
        user_msg = "Audio processing failed. Please try again."
    else:
        user_msg = "Something went wrong. Please try again."
    detail = f"{user_msg}\n\nTechnical detail: {type(exc).__name__}: {exc}"
    return user_msg, detail


# ---------------------------------------------------------------------------
# Job processor
# ---------------------------------------------------------------------------
def process_job(r: redis.Redis, job: dict) -> None:
    job_id   = job["job_id"]
    url      = job["url"]
    language = job.get("language", "auto")
    one_per_song = job.get("one_per_song", False)
    channel  = f"job:{job_id}"

    logging.info(
        "Job %s started: language=%s one_per_song=%s url=%s",
        job_id, language, one_per_song, url,
    )

    def _pub(event: str, data: str, detail: str | None = None) -> None:
        """Publish an SSE-style event and persist terminal events for late joiners."""
        payload = json.dumps({
            "event":  event,
            "data":   data,
            "detail": detail if detail is not None else data,
        })
        r.publish(channel, payload)
        if event in ("done", "error"):
            r.setex(f"job:{job_id}:result", 3600, payload)  # 1-hour TTL

    def progress_cb(msg: str) -> None:
        _pub("progress", msg)

    try:
        src   = YouTubeSource()
        is_pl = src.is_playlist(url)

        if is_pl:
            paths = run_playlist_pipeline(
                url, progress_cb, language=language, one_per_song=one_per_song
            )
            if one_per_song:
                filenames = [p.name for p in paths if p.exists()]
                # Store filenames so /download-zip can build the zip on demand
                r.setex(f"job:{job_id}:zip_files", 3600, json.dumps(filenames))
                _pub("done", json.dumps({"type": "playlist_zip", "count": len(filenames)}))
            else:
                _pub("done", paths[0].name)
        else:
            pdf_path = run_pipeline(url, progress_cb, language=language)
            _pub("done", pdf_path.name)

    except Exception as exc:
        logging.error("Job %s failed:\n%s", job_id, traceback.format_exc())
        user_msg, detail = _map_error(exc)
        _pub("error", user_msg, detail=detail)


# ---------------------------------------------------------------------------
# Main loop
# ---------------------------------------------------------------------------
def main() -> None:
    r = redis.Redis.from_url(REDIS_URL, decode_responses=True)

    running = True

    def handle_sigterm(*_):
        nonlocal running
        running = False

    signal.signal(signal.SIGTERM, handle_sigterm)

    logging.info("Worker ready. Listening on queue 'jobs'...")

    while running:
        # Blocking pop with timeout so SIGTERM is handled promptly
        result = r.brpop("jobs", timeout=5)
        if result is None:
            continue
        _, job_json = result
        try:
            process_job(r, json.loads(job_json))
        except Exception:
            logging.error("Unexpected worker crash:\n%s", traceback.format_exc())

    logging.info("Worker shut down cleanly.")


if __name__ == "__main__":
    main()
