# Domain Pitfalls: YouTube Audio-to-Lyrics PDF Tool

**Domain:** Audio transcription + PDF generation pipeline
**Researched:** 2026-02-18
**Confidence:** HIGH (patterns observed in similar tools: Suno, MusixMatch, Genius tools)

## Critical Pitfalls

Mistakes that cause rewrites or major issues.

### Pitfall 1: whisper.cpp Model Not Cached in Docker

**What goes wrong:**
First user runs transcription. whisper.cpp downloads medium model (~1.4GB). Takes 5-15 minutes. User thinks tool is broken. Retries fail. UX disaster.

**Why it happens:**
Dockerfile builds without pre-caching model. Model download deferred to runtime (inside container).

**Consequences:**
- MVP becomes unusable on first deploy
- Users blame slow machine instead of tool
- Support burden: "Why is it hanging?"
- Production deployments timeout waiting for model download

**Prevention:**
1. **Option A (Recommended):** Pre-cache model in Docker image
   ```dockerfile
   FROM whisper-builder as base
   RUN ./models/download-ggml-model.sh medium  # During build, not runtime
   
   FROM python:3.11-alpine
   COPY --from=base /models/ /models/  # Already present
   ```
   Adds 1.4GB to image size but eliminates first-run penalty.

2. **Option B:** Download model on startup
   ```python
   @app.on_event("startup")
   async def startup():
       if not os.path.exists("/models/ggml-medium.bin"):
           logger.info("Downloading whisper.cpp model (first time only)...")
           downloader.download_model()  # Blocking startup, ~5 min
   ```
   Delays startup but avoids bloated image. Trade-off: Pick one.

3. **Option C (Worst):** Lazy-load on first request (don't do this)
   ```python
   # WRONG - User waits 5+ min for first transcription
   ```

**Detection:**
- Time first `POST /api/transcribe` call. If > 5 minutes, model not cached.
- Check `/models/` directory in container: `docker exec <container> ls /models/`

---

### Pitfall 2: yt-dlp Breaking Changes in Fast Update Cycles

**What goes wrong:**
YouTube changes API. yt-dlp maintainers release fix. Your pinned version breaks. Videos won't download. Users see "Download failed: unable to extract video info" errors.

**Why it happens:**
yt-dlp releases ~monthly. YouTube breaks extractor every 3-6 months. Pinning `yt-dlp==2024.12.16` means missing fixes.

**Consequences:**
- 10% of video URLs fail to download
- Silent failures (some videos work, some don't)
- Requires version bump + rebuild Docker image + redeploy

**Prevention:**
1. **Pin minor version only, not patch:**
   ```bash
   # GOOD
   yt-dlp==2025.01.*  # Accepts 2025.01.01, 2025.01.15, etc.
   
   # RISKY
   yt-dlp==2025.01.15  # Locks to exact patch; misses backported fixes
   ```

2. **Test download on startup:**
   ```python
   @app.on_event("startup")
   async def health_check():
       try:
           # Test with a known public video (e.g., official YouTube channel)
           metadata = downloader.get_metadata("https://youtube.com/watch?v=dQw4w9WgXcQ")
           logger.info("yt-dlp health check passed")
       except DownloadError:
           logger.error("yt-dlp broken; update required")
           # Or exit(1) to fail deployment
   ```

3. **Weekly version bump (automated):**
   Use Dependabot or similar to auto-create PR when `yt-dlp` updates. Test in CI. Merge.

**Detection:**
- Transcribe a fresh YouTube video weekly (manual or automated test).
- Monitor error logs for "unable to extract" or "no formats found".

---

### Pitfall 3: Blocking Subprocess Calls in Async Context

**What goes wrong:**
FastAPI endpoint calls `subprocess.run()` synchronously. Long transcription (5 min) blocks entire event loop. Other requests to `/api/status` hang. UI freezes. Looks broken.

**Why it happens:**
Easy to write: `transcript = subprocess.run(["whisper.cpp", ...])` inside async function. Looks fine. Actually blocks.

**Consequences:**
- Concurrent users block each other
- Single slow transcription = app unresponsive
- UI can't show progress (no status endpoint works)

**Prevention:**
1. **Use Background Tasks (FastAPI):**
   ```python
   from fastapi import BackgroundTasks
   
   @app.post("/api/transcribe")
   async def transcribe(url: str, background_tasks: BackgroundTasks):
       job_id = str(uuid.uuid4())
       background_tasks.add_task(run_transcription, job_id, url)
       return {"job_id": job_id}
   
   async def run_transcription(job_id: str, url: str):
       # Runs in thread pool; doesn't block main loop
       transcript = subprocess.run([...], timeout=600)
   ```

2. **Or use `asyncio.to_thread()` (Python 3.9+):**
   ```python
   import asyncio
   
   transcript = await asyncio.to_thread(
       subprocess.run,
       ["whisper.cpp", ...],
       capture_output=True
   )
   ```

3. **Never use `os.system()` or `!command` syntax** (older code antipattern).

**Detection:**
- Load test: Make 3 concurrent transcription requests.
- If `/api/status` hangs for any of them, you're blocking.
- Use `htop` in container: If CPU flat but tasks stuck, blocking I/O suspected.

---

### Pitfall 4: No Output From Whisper, Silent Failure

**What goes wrong:**
Whisper.cpp transcribes but outputs nothing (empty string). No error raised. Code assumes transcript is valid. PDF generator gets empty input. Generates blank PDF. User confused.

**Why it happens:**
Some audio formats whisper.cpp can't handle (mono 8-bit, weird codecs). yt-dlp downloads format; whisper silently skips it. No error message.

**Consequences:**
- Blank PDFs shipped to users
- Debugging: "The tool doesn't work"
- Hard to diagnose (no error logs)

**Prevention:**
1. **Validate transcript length:**
   ```python
   transcript = transcriber.transcribe(audio_path)
   if not transcript or len(transcript.strip()) < 10:
       raise TranscribeError("Transcription produced no output. Check audio format.")
   ```

2. **Ensure whisper.cpp uses compatible audio format:**
   ```bash
   # yt-dlp config: Force audio conversion to WAV (safe format for whisper)
   yt-dlp \
     --audio-format wav \
     --audio-quality 16K \  # whisper doesn't need high bitrate
     "https://..."
   ```

3. **Test on startup with known audio file:**
   ```python
   @app.on_event("startup")
   async def whisper_health_check():
       test_audio = "/app/test_audio.wav"
       transcript = transcriber.transcribe(test_audio)
       if not transcript:
           raise RuntimeError("whisper.cpp health check failed")
   ```

**Detection:**
- Check PDF file size. If < 10KB, likely blank.
- Log transcript length: `logger.info(f"Transcript length: {len(transcript)} chars")`
- Manual test: Transcribe known good audio, verify output.

---

### Pitfall 5: PDF Generation Timeout or Memory Explosion

**What goes wrong:**
Very long playlist (200+ songs) or multi-hour podcast. ReportLab tries to generate 500+ page PDF. Runs out of memory. Container crashes. No error message to user.

**Why it happens:**
ReportLab generates in-memory before writing to disk. Large documents = large memory footprint.

**Consequences:**
- Docker OOM kill (exits 137)
- User sees no error, just hangs and disappears
- Production incident

**Prevention:**
1. **Set memory limits in docker-compose.yml:**
   ```yaml
   services:
     app:
       image: audio-to-lyrics
       mem_limit: 2g  # Fail loudly if > 2GB RAM needed
       memswap_limit: 2g
   ```

2. **Validate input size:**
   ```python
   if len(transcript) > 100000:  # ~20,000 words
       raise GenerateError("Transcript too long (>100K chars). Split into multiple PDFs.")
   ```

3. **Stream PDF writing (ReportLab advanced):**
   ```python
   # For very large documents, use Canvas with incremental page writes
   # (not default SimpleDocTemplate approach)
   ```
   
   Or defer to Phase 5+ if not MVP concern.

**Detection:**
- Test with long transcript (10,000+ chars). Monitor memory: `docker stats`.
- If memory spike > 500MB for single PDF, optimize.

---

## Moderate Pitfalls

### Pitfall 6: YouTube Playlist Handling Complexity

**What goes wrong:**
User pastes playlist URL. yt-dlp downloads all N videos. If N=100, takes hours. UI hangs. User closes browser thinking tool is broken.

**Why it happens:**
yt-dlp supports playlists natively. Easy to add: `yt-dlp "https://youtube.com/playlist?list=..."`. But sequential download is slow.

**Consequences:**
- Single playlist = broken UX for hours
- No progress feedback
- Users don't try again

**Prevention:**
1. **Don't support playlists in MVP.** Only single videos.
   ```python
   if "playlist" in url or "list=" in url:
       raise ValidationError("Playlists not supported in MVP. Use single video URLs.")
   ```

2. **Phase 3:** Add opt-in with clear warnings.
   ```python
   if "playlist" in url:
       logger.warning(f"Playlist detected: {playlist_length} videos. This will take ~{estimated_hours}h")
       if not user_confirmed_playlist():
           raise ValidationError("Playlist processing requires confirmation.")
   ```

3. **Phase 4:** Parallel download using ThreadPoolExecutor.
   ```python
   from concurrent.futures import ThreadPoolExecutor
   
   with ThreadPoolExecutor(max_workers=3) as executor:
       futures = [executor.submit(downloader.download, url) for url in video_urls]
       results = [f.result() for f in futures]
   ```

**Detection:**
- User tries playlist URL. Observe time-to-first-PDF.
- If > 10 minutes, revisit.

---

### Pitfall 7: Metadata Extraction Failures (Missing Album Art)

**What goes wrong:**
YouTube metadata for album art is inconsistent. Some videos have thumbnail, some don't. Some URLs rot (image deleted). PDF generator tries to embed broken link. Fails silently or crashes.

**Why it happens:**
YouTube API is undocumented. yt-dlp extracts best-effort. Not guaranteed. CDN URLs expire.

**Consequences:**
- Some PDFs have art, some don't (inconsistent UX)
- Crashes if URL is invalid

**Prevention:**
1. **Graceful fallback:**
   ```python
   try:
       album_art = download_image(metadata["album_art_url"])
   except (RequestError, InvalidImage):
       logger.warning(f"Album art not available for {metadata['title']}")
       album_art = None  # Continue without art
   
   pdf = generator.generate(transcript, metadata, album_art=album_art)
   # PDF generated with or without art
   ```

2. **Validate image before embedding:**
   ```python
   def validate_image(image_path: str) -> bool:
       try:
           with Image.open(image_path) as img:
               img.verify()
           return True
       except Exception:
           return False
   ```

3. **Test with metadata-poor videos:**
   - Podcast episodes (no art)
   - Live streams (inconsistent metadata)
   - Very old videos (deleted art)

**Detection:**
- Transcribe videos with and without album art.
- Check PDFs visually: does art appear/disappear as expected?

---

### Pitfall 8: Docker Image Size Bloat

**What goes wrong:**
Final image is 3-5GB. Push to Docker Hub takes forever. Users shy away. Deployment on small servers fails (disk quota).

**Why it happens:**
Lazy multi-stage builds. Accidentally including dev dependencies in final image. whisper.cpp not properly cached.

**Consequences:**
- Upload/download times measured in hours
- CI/CD pipeline slow
- Users on shared hosting can't deploy

**Prevention:**
1. **Multi-stage Docker build (separate dev and runtime):**
   ```dockerfile
   # Stage 1: Builder
   FROM alpine:3.19 AS builder
   RUN apk add --no-cache build-base gcc cmake
   WORKDIR /tmp
   RUN git clone https://github.com/ggerganov/whisper.cpp.git
   WORKDIR /tmp/whisper.cpp
   RUN make -j$(nproc)
   # Don't add build tools here; discard in next stage
   
   # Stage 2: Runtime (only what's needed)
   FROM python:3.11-alpine
   COPY --from=builder /tmp/whisper.cpp/main /usr/local/bin/whisper-cpp
   COPY --from=builder /tmp/whisper.cpp/models/ggml-medium.bin /models/
   # Dev tools are NOT copied; final image is clean
   ```

2. **Use Alpine base, not Debian:**
   ```dockerfile
   # Alpine: 5MB base
   FROM python:3.11-alpine
   
   # Debian: 170MB base (slim) / 400MB (full)
   # FROM python:3.11-slim  # Only if Alpine build fails
   ```

3. **Minimize layer count, use `.dockerignore`:**
   ```
   .git
   .pytest_cache
   __pycache__
   *.pyc
   tests/
   .env
   ```

**Detection:**
- Build image: `docker build -t audio-to-lyrics .`
- Check size: `docker images audio-to-lyrics`
- Target: < 500MB (runtime) + 1.4GB (model cache) = ~1.9GB acceptable.
- If > 2.5GB, investigate bloat.

---

## Minor Pitfalls

### Pitfall 9: No Input Validation on URL Format

User pastes invalid URL. Code crashes with unhelpful error. UX: "tool is broken."

**Prevention:**
```python
from pydantic import HttpUrl, validator

class TranscribeRequest(BaseModel):
    url: HttpUrl  # Pydantic validates
    language: str = "en"
    
    @validator("url")
    def validate_youtube_url(cls, v):
        if "youtube.com" not in str(v) and "youtu.be" not in str(v):
            raise ValueError("Only YouTube URLs supported")
        return v
```

---

### Pitfall 10: No Timeout on Subprocess Calls

whisper.cpp hangs (rare, but happens). Transcription never completes. User waits forever.

**Prevention:**
```python
result = subprocess.run(
    ["whisper.cpp", audio_path],
    timeout=600,  # 10 minutes
    capture_output=True
)
```

---

## Phase-Specific Warnings

| Phase | Topic | Likely Pitfall | Mitigation |
|-------|-------|--------------|-----------|
| **1-2** | Docker build | whisper.cpp model not pre-cached | Test first transcription takes < 1 minute (post-cache) |
| **1-2** | yt-dlp integration | YouTube API changes break extractor | Pin minor version; test on startup |
| **2** | FastAPI routes | Blocking subprocess in async endpoint | Use BackgroundTasks; test concurrent requests |
| **3** | PDF generation | Long transcripts OOM kill container | Validate transcript size; set mem_limit |
| **3** | Web UI | No error messages to user | Log all errors; return readable HTTP responses |
| **4** | Playlist support | Sequential download too slow | Warn users; parallel download optional |
| **4** | Metadata | Missing album art crashes PDF | Graceful fallback to no-art PDF |
| **5** | Distribution | Image size > 2GB | Multi-stage build; verify final size |

---

## Testing Checklist for Each Pitfall

- [ ] Test 1: Transcribe video immediately after Docker build. Time < 5 min.
- [ ] Test 2: Try transcribing with outdated yt-dlp (version 2 months old). Does it fail gracefully?
- [ ] Test 3: 3 concurrent transcription requests. Verify `/api/status` responds for all.
- [ ] Test 4: Feed 100KB+ transcript. Verify PDF generates (no OOM).
- [ ] Test 5: Transcribe podcast (no metadata). PDF generated without album art.
- [ ] Test 6: Playlist URL rejected with clear message (Phase 2+).
- [ ] Test 7: Playlist URL with confirmation flow (Phase 3+).
- [ ] Test 8: Check Docker image size. Is it < 2.5GB?
- [ ] Test 9: Paste invalid URL. Error message is user-friendly.
- [ ] Test 10: Kill whisper.cpp externally during transcription. Verify timeout + error recovery.

---

## Post-MVP Research Topics

- Versioning strategy for yt-dlp pinning (weekly updates or breaking-change-based?)
- LLM integration for verse/chorus labeling (cost, latency, accuracy trade-offs)
- Parallel playlist processing (ThreadPoolExecutor vs. ProcessPoolExecutor; memory implications)
- ReportLab performance on 1000+ page PDFs (benchmarks needed Phase 5)
- Multi-model whisper.cpp strategy (base vs. small vs. medium trade-offs)

---

*Pitfalls researched 2026-02-18. Patterns identified from community issues: yt-dlp/yt-dlp#7234, whisper.cpp memory exhaustion issues, FastAPI blocking subprocess gotchas.*
