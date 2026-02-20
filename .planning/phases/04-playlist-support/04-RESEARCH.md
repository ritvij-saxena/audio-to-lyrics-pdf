# Phase 4: Playlist Support - Research

**Researched:** 2026-02-20
**Domain:** yt-dlp playlist API, fpdf2 multi-section PDF, FastAPI zip serving, SSE progress streaming
**Confidence:** HIGH (yt-dlp, fpdf2, FastAPI zip) / MEDIUM (SSE per-song progress pattern)

---

## Summary

Phase 4 extends the existing single-song pipeline to handle YouTube playlist URLs. The codebase already has all the right seams: `YouTubeSource.validate_url` needs to recognise playlist URLs, `run_pipeline` needs a sibling `run_playlist_pipeline`, `generate_pdf` needs a multi-song combiner variant, and `web_server.py` needs a `/download-zip` endpoint and updated SSE progress events.

yt-dlp natively distinguishes playlists from single videos via the `_type` field returned by `extract_info`. With `'extract_flat': 'in_playlist'` set in `ydl_opts`, the call returns only lightweight entry stubs (title, url, id) for every song without downloading audio — this is the correct approach for metadata pre-fetching and song count. Individual song download proceeds entry-by-entry using each entry's `webpage_url`.

fpdf2 2.8.6 (current as of February 2026) supports arbitrary multi-section documents by calling `add_page()` before each song block, drawing a horizontal `line()` divider, then rendering title + lyrics normally. No external PDF-merge library is needed — everything stays in a single `FPDF` instance.

FastAPI's `StreamingResponse` + Python's built-in `zipfile.ZipFile` + `io.BytesIO` is the correct pattern for serving an in-memory zip of multiple PDFs. No additional library is needed.

**Primary recommendation:** Detect playlist via `_type == 'playlist'` in `extract_info`; loop songs sequentially (not concurrently — whisper-cli is CPU-bound); emit per-song SSE progress strings; build combined PDF in one `FPDF` instance using `add_page()` + divider; serve zip via `StreamingResponse(BytesIO, media_type="application/zip")`.

---

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|-----------------|
| PIPE-02 | Single song URL → one PDF; playlist URL → one combined PDF with all songs in order | yt-dlp `_type` detection + sequential loop + single FPDF instance with add_page() |
| PIPE-03 | User can opt into one PDF per song (UI toggle, off by default) | Pipeline returns list of Paths; web_server branches on `one_per_song` flag; zip endpoint serves all PDFs |
| UI-02 | User can opt into one-PDF-per-song mode in web UI (toggle, off by default) | HTML checkbox + POST body field; done-section shows zip download link or single PDF link |
| PDF-04 | Combined playlist PDF includes all songs in playlist order with clear section dividers | fpdf2 `add_page()` + `line()` divider before each song's title block |
</phase_requirements>

---

## Standard Stack

### Core (no new dependencies required)

| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| yt-dlp | latest (unpinned, per CLAUDE.md) | Playlist detection and per-song download | Already in codebase; `extract_flat` is its native playlist API |
| fpdf2 | 2.8.6 | Combined PDF with section dividers | Already in codebase; `add_page()` + `line()` handles multi-section docs natively |
| Python `zipfile` | stdlib | In-memory zip of multiple PDFs | No install needed; `ZipFile(BytesIO(), "w")` pattern is idiomatic |
| Python `io.BytesIO` | stdlib | In-memory buffer for zip | No install needed |
| FastAPI `StreamingResponse` | already present | Serve zip from memory | Already imported in web_server.py |

### No New pip Packages Needed

The entire feature can be implemented with the existing dependencies. Do not add `pypdf`, `pdfrw`, or any PDF-merge library — fpdf2's own `add_page()` handles multi-song documents in one pass.

**Installation:**
```bash
# No new packages — use existing dependencies
```

---

## Architecture Patterns

### Recommended Project Structure Changes

```
src/
├── pipeline.py          # add run_playlist_pipeline(); keep run_pipeline() unchanged
├── pdf_gen.py           # add generate_combined_pdf(songs: list[SongContent], path)
├── web_server.py        # add /download-zip endpoint; update /process to accept one_per_song flag
├── sources/
│   └── youtube.py       # extend validate_url to accept playlist URLs; add get_playlist_entries()
└── static/
    └── index.html       # add playlist toggle checkbox; update done-section for zip link
```

### Pattern 1: yt-dlp Playlist Detection

**What:** Check `info['_type'] == 'playlist'` after calling `extract_info` with `download=False`. This is the definitive yt-dlp signal — not URL string matching.

**When to use:** In `YouTubeSource.validate_url` (URL pattern check only) and in a new `is_playlist(url)` helper called by the pipeline router.

**YouTube playlist URL patterns (for `validate_url`):**
- `youtube.com/playlist?list=` — pure playlist URL (always a playlist)
- `youtube.com/watch?v=VIDEO_ID&list=PLAYLIST_ID` — single video in a playlist context (ambiguous — default behaviour is to download just the video; yt-dlp's `--no-playlist` flag is respected here)

**Implication:** `validate_url` should accept both patterns. The pipeline then calls `extract_info` to determine `_type`. If `_type == 'playlist'`, route to `run_playlist_pipeline`; otherwise route to `run_pipeline` (existing single-song path).

```python
# Source: yt-dlp official API / DeepWiki documentation
# In YouTubeSource

def validate_url(self, url: str) -> bool:
    return (
        "youtube.com/watch" in url
        or "youtu.be/" in url
        or "youtube.com/playlist" in url  # NEW
    )

def is_playlist(self, url: str) -> bool:
    """Return True if the URL resolves to a playlist rather than a single video."""
    ydl_opts = {"quiet": True, "no_warnings": True, "extract_flat": True}
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(url, download=False)
    return info.get("_type") in ("playlist", "multi_video")
```

### Pattern 2: Playlist Metadata Pre-fetch (extract_flat)

**What:** Use `'extract_flat': 'in_playlist'` to retrieve all entry stubs (title, url, id, duration) without downloading audio. This is fast — seconds, not minutes.

**When to use:** At the start of `run_playlist_pipeline` to get song count (for SSE "Song N of M" messages) and title list.

```python
# Source: yt-dlp GitHub issue #11511 + DeepWiki documentation
def get_playlist_entries(self, url: str) -> list[dict]:
    """Return lightweight entry stubs for all playlist items."""
    ydl_opts = {
        "quiet": True,
        "no_warnings": True,
        "extract_flat": "in_playlist",
    }
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(url, download=False)
    # info["entries"] may be a generator — materialise it
    return list(info.get("entries", []))
```

Each entry stub contains at minimum: `id`, `title`, `url` (or `webpage_url`). The `playlist_count` field may be present on the parent info dict but is not always populated; use `len(entries)` instead.

### Pattern 3: Sequential Per-Song Processing with Progress

**What:** Loop over entries one at a time, emitting an SSE progress event before each song. Process songs sequentially — do not use threads or asyncio tasks per song. whisper-cli is CPU-bound and parallelism would starve the machine.

**When to use:** Inside `run_playlist_pipeline`, driven by the playlist entry list.

```python
# Pattern derived from existing run_pipeline() structure
def run_playlist_pipeline(
    url: str,
    progress_cb=None,
    language: str = "auto",
    one_per_song: bool = False,
) -> list[Path]:
    source = ...  # dispatch as usual
    entries = source.get_playlist_entries(url)
    total = len(entries)
    results = []
    errors = []

    for idx, entry in enumerate(entries, start=1):
        song_url = entry.get("url") or entry.get("webpage_url")
        song_title = entry.get("title", f"Track {idx}")
        notify(f"Song {idx}/{total}: {song_title}")

        try:
            # Re-use existing single-song steps
            with tempfile.TemporaryDirectory() as tmp_dir:
                wav = source.download(song_url, Path(tmp_dir))
                text = transcribe(wav, language=language)
            meta = TrackMetadata(title=sanitise(song_title), ...)
            results.append((meta, text))
        except Exception as exc:
            errors.append((song_title, exc))
            notify(f"Skipped: {song_title} ({type(exc).__name__})")
            # Continue to next song — partial failure is acceptable

    if not results:
        raise RuntimeError("All songs in playlist failed to process")

    if one_per_song:
        return _write_individual_pdfs(results)
    else:
        return [_write_combined_pdf(results)]
```

### Pattern 4: Combined PDF with Section Dividers (fpdf2)

**What:** Build a single `FPDF` instance. For each song: call `add_page()` to start on a fresh page (gives clear visual separation), draw an optional horizontal divider at the top, render the song title block and lyrics. fpdf2 handles page numbering via `alias_nb_pages()` globally.

**When to use:** Combined-PDF mode (default, `one_per_song=False`).

```python
# Source: fpdf2 official docs - Tutorial + Shapes
from fpdf import FPDF
from sources.base import TrackMetadata

def generate_combined_pdf(
    songs: list[tuple[TrackMetadata, str]],
    output_path: Path,
) -> None:
    """Build a single PDF containing all songs with section dividers."""
    pdf = _LyricsPDF()          # existing subclass with footer()
    pdf.alias_nb_pages()
    pdf.set_auto_page_break(auto=True, margin=20)
    pdf.set_margins(left=25, top=25, right=25)
    pdf.add_font("NotoSans", "", NOTO_REGULAR)
    pdf.add_font("NotoSans", "B", NOTO_BOLD)

    for i, (meta, text) in enumerate(songs):
        pdf.add_page()  # each song starts on a new page

        # Playlist song number label
        pdf.set_font("NotoSans", "", 9)
        pdf.set_text_color(150, 150, 150)
        pdf.cell(0, 8, f"Track {i + 1} of {len(songs)}", align="R")
        pdf.ln(2)

        # Horizontal divider line
        pdf.set_draw_color(200)       # light grey
        pdf.set_line_width(0.5)
        pdf.line(x1=25, y1=pdf.get_y(), x2=185, y2=pdf.get_y())
        pdf.ln(6)

        # Title block (reuse existing sizing logic)
        title = meta.title
        title_size = 18 if len(title) <= 50 else 14 if len(title) <= 80 else 11
        pdf.set_text_color(0)
        pdf.set_font("NotoSans", "B", title_size)
        pdf.multi_cell(0, title_size * 0.8, title, align="C")

        if meta.artist:
            pdf.set_font("NotoSans", "", 11)
            pdf.multi_cell(0, 9, meta.artist, align="C")

        pdf.ln(8)
        pdf.set_font("NotoSans", "", 12)
        pdf.multi_cell(0, 7, text)

    pdf.output(str(output_path))
```

**Key detail:** `set_text_color` resets between songs — fpdf2 does NOT auto-restore draw/fill/text colours across `add_page()` calls the way it does for fonts. Always reset colours explicitly.

### Pattern 5: Zip Serving from Memory (FastAPI)

**What:** Build an in-memory zip with `io.BytesIO` + `zipfile.ZipFile`, then return `StreamingResponse`.

**When to use:** `/download-zip` endpoint, called only when `one_per_song=True` and multiple PDFs exist.

```python
# Source: FastAPI GitHub issue #456 + cloudbytes.dev pattern
from io import BytesIO
import zipfile
from fastapi.responses import StreamingResponse

@app.get("/download-zip/{job_id}")
async def download_zip(job_id: str) -> StreamingResponse:
    pdf_paths = job_pdf_paths  # list[Path] stored in job state

    zip_buffer = BytesIO()
    with zipfile.ZipFile(zip_buffer, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for pdf_path in pdf_paths:
            zf.write(pdf_path, arcname=pdf_path.name)
    zip_buffer.seek(0)

    return StreamingResponse(
        zip_buffer,
        media_type="application/zip",
        headers={"Content-Disposition": "attachment; filename=playlist.zip"},
    )
```

**Critical detail:** Call `zip_buffer.seek(0)` before passing to `StreamingResponse`. Forgetting this causes an empty download (FastAPI GitHub issue #2011 documents this exact bug — browsers get 0 bytes).

### Anti-Patterns to Avoid

- **Parallel whisper-cli calls:** Do not use `asyncio.gather` or `ThreadPoolExecutor` to run multiple whisper transcriptions concurrently. whisper-cli is CPU-bound and will saturate the container's CPU, causing all jobs to run slower and potentially OOM.
- **URL-only playlist detection:** Do not rely solely on `"playlist" in url` to determine if a URL is a playlist. A `watch?v=ID&list=ID` URL can be either. Always confirm via `extract_info` `_type`.
- **Using `noplaylist: True` in ydl_opts for playlist download:** `noplaylist` only prevents downloading the playlist when the URL is ambiguous (single video in playlist context). It is silently ignored for pure `playlist?list=` URLs.
- **pypdf / pdfrw for combining:** Do not introduce a new PDF library. fpdf2 can build multi-section documents natively; combining two separately-generated FPDF objects adds complexity with no benefit.
- **Storing PDFs in the `job_pdf_path` scalar:** The existing job state uses `job_pdf_path: Optional[Path]`. For playlists, extend to `job_pdf_paths: list[Path]`. Keep scalar and list as separate job state fields to avoid breaking the single-song path.

---

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| Playlist entry enumeration | Custom YouTube API calls / regex URL parsing | `yt-dlp extract_flat: 'in_playlist'` | yt-dlp handles pagination, private videos, age-gated content, regional blocks |
| PDF merging | Read/write raw PDF bytes, concatenate pages | fpdf2 `add_page()` in single instance | PDF cross-references and page trees are complex; a single FPDF instance is correct and simple |
| Zip file streaming | Manual chunked HTTP responses | `zipfile.ZipFile(BytesIO())` + `StreamingResponse` | stdlib handles deflate compression, directory entries, CRC correctly |
| Playlist count | Scraping the YouTube page or counting via regex | `len(entries)` from `extract_flat` result | yt-dlp resolves pagination and membership correctly |
| Per-song temp directory naming | UUID or timestamp scheme | Python `tempfile.TemporaryDirectory()` per song | Auto-cleanup on exception; no name collisions |

**Key insight:** yt-dlp's `extract_flat` is purpose-built for exactly this use case — cheap playlist enumeration without full video processing. Using it correctly avoids the most common trap of calling `extract_info` without `extract_flat` and accidentally triggering full video downloads.

---

## Common Pitfalls

### Pitfall 1: `playlist_count` Is Often None

**What goes wrong:** Code calls `info["playlist_count"]` for the "Song N of M" progress string, gets `None`, crashes with `TypeError: unsupported operand type(s) for /: 'NoneType' and 'int'`.

**Why it happens:** yt-dlp only populates `playlist_count` for playlists where YouTube returns the count in the initial API response. It is absent for many playlist types.

**How to avoid:** Always use `len(list(info.get("entries", [])))` as the source of truth for total count. Materialise the generator early and store the length.

**Warning signs:** `info.get("playlist_count")` returns `None` even for valid playlists.

---

### Pitfall 2: `entries` Is a Generator, Not a List

**What goes wrong:** Code iterates `entries` once for count, then iterates again for processing — second iteration yields nothing.

**Why it happens:** yt-dlp returns `entries` as a generator in some code paths (specifically `PlaylistEntries` with caching). Generators are exhausted after one pass.

**How to avoid:** Always materialise entries immediately: `entries = list(info.get("entries", []))`.

**Warning signs:** The first song processes fine, then subsequent songs produce empty results.

---

### Pitfall 3: `zip_buffer.seek(0)` Missing

**What goes wrong:** The `/download-zip` endpoint returns a `200 OK` with `Content-Length: 0` — browsers download an empty file.

**Why it happens:** After `ZipFile.__exit__` finalises the archive, the `BytesIO` cursor is at the end of the buffer. `StreamingResponse` starts reading from the current position, which is EOF.

**How to avoid:** Always call `zip_buffer.seek(0)` between closing the `ZipFile` context manager and passing the buffer to `StreamingResponse`.

**Warning signs:** Downloaded `.zip` file is 0 bytes or "archive is corrupt" — documented in FastAPI GitHub issue #2011.

---

### Pitfall 4: SSE Step Index Breaks for Playlists

**What goes wrong:** The existing UI maps SSE `progress` event data to step indices via `STEPS.indexOf(e.data)`. For playlists, progress messages like `"Song 2/8: Title Here"` don't match any `STEPS` entry, so `indexOf` returns `-1` and `setActiveStep(-1)` silently no-ops — the UI appears frozen.

**Why it happens:** The current UI progress handler expects a fixed vocabulary of three strings. Playlist progress is free-form text.

**How to avoid:** Update the UI JavaScript to treat any unrecognised progress message as a free-form status update, displayed in a status text element rather than mapped to a step. Keep the three-step list for single-song mode; switch to a text-based status display for playlist mode.

**Warning signs:** Progress bar appears to never advance during playlist processing.

---

### Pitfall 5: `noplaylist: True` in ydl_opts Silently Ignored for Pure Playlist URLs

**What goes wrong:** Developer adds `"noplaylist": True` to the existing single-song `download()` ydl_opts and assumes it prevents accidental playlist downloads. It does nothing for `youtube.com/playlist?list=` URLs.

**Why it happens:** yt-dlp documentation states `--no-playlist` applies only "if the URL refers to a video **and** a playlist" (ambiguous case only). Pure playlist URLs are not ambiguous.

**How to avoid:** Route playlist URLs to `run_playlist_pipeline` by detecting `_type` before calling `download()`. The `noplaylist` flag in `download()` can stay for safety on watch URLs that accidentally include `&list=`.

---

### Pitfall 6: Partial Playlist Failure Kills All Results

**What goes wrong:** One unavailable/private video raises an exception that propagates up, discarding all successfully-processed songs.

**Why it happens:** Default Python exception propagation — one failure exits the loop.

**How to avoid:** Wrap each per-song block in `try/except Exception`, collect failures in an `errors` list, continue processing. Raise only if `results` is empty (all songs failed). Emit an SSE `warning` event (new event type) per skipped song so the UI can show a count of skipped tracks.

**Warning signs:** A playlist with one private video produces no PDF at all instead of a PDF with the remaining songs.

---

### Pitfall 7: Large Playlists Exceed Docker Container Memory

**What goes wrong:** A 50-song playlist keeps all 50 WAV files in `/tmp` simultaneously (if using a single `TemporaryDirectory` for the whole playlist), consuming ~50×100MB = 5GB.

**Why it happens:** Naive implementation creates one temp directory for all songs.

**How to avoid:** Use a separate `tempfile.TemporaryDirectory()` context per song (as `with tempfile.TemporaryDirectory()` inside the loop). Each directory is cleaned up as soon as the song's transcription is done, before the next song is downloaded.

---

## Code Examples

Verified patterns from official sources:

### yt-dlp Playlist Detection and Entry Enumeration

```python
# Source: yt-dlp DeepWiki / GitHub issue #11511
import yt_dlp

def detect_and_enumerate(url: str):
    # Step 1: detect _type cheaply
    with yt_dlp.YoutubeDL({"quiet": True, "extract_flat": True}) as ydl:
        info = ydl.extract_info(url, download=False)

    if info.get("_type") not in ("playlist", "multi_video"):
        return None  # single video — use existing run_pipeline()

    # Step 2: materialise entries (always convert generator to list)
    entries = list(info.get("entries", []))
    total = len(entries)
    playlist_title = info.get("title", "Playlist")

    return playlist_title, total, entries

# Each entry dict contains at minimum:
# entry["id"]         — YouTube video ID
# entry["title"]      — video title (from flat extraction)
# entry["url"]        — watch URL for this entry
```

### fpdf2 Horizontal Line Divider

```python
# Source: py-pdf.github.io/fpdf2/Shapes.html
pdf.set_draw_color(200)          # light grey, grayscale shorthand
pdf.set_line_width(0.5)          # 0.5pt thin line
left_margin = 25
right_x = pdf.w - 25            # mirror of left margin
y = pdf.get_y()
pdf.line(x1=left_margin, y1=y, x2=right_x, y2=y)
pdf.ln(6)                        # space below line before title
```

### FastAPI Zip Streaming

```python
# Source: FastAPI GitHub issue #456 + io.BytesIO pattern
from io import BytesIO
import zipfile
from fastapi.responses import StreamingResponse
from pathlib import Path

def build_zip_response(pdf_paths: list[Path], zip_name: str = "playlist.zip") -> StreamingResponse:
    buf = BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for p in pdf_paths:
            zf.write(p, arcname=p.name)
    buf.seek(0)  # CRITICAL — must seek before StreamingResponse reads
    return StreamingResponse(
        buf,
        media_type="application/zip",
        headers={"Content-Disposition": f"attachment; filename={zip_name}"},
    )
```

### SSE Progress Event for Playlist (per-song)

```python
# Pattern: emit structured free-form progress messages
# In run_playlist_pipeline progress_cb calls:
notify(f"Song {idx}/{total}: Downloading — {song_title}")
notify(f"Song {idx}/{total}: Transcribing — {song_title}")
notify(f"Song {idx}/{total}: Done — {song_title}")
notify(f"Skipped ({idx}/{total}): {song_title} — unavailable")

# Final event:
# job_queue.put_nowait({"event": "done", "data": json.dumps({
#     "type": "playlist",
#     "filename": "playlist.pdf",   # or None if one_per_song
#     "zip_filename": "lyrics.zip", # or None if combined
#     "count": len(results),
#     "skipped": len(errors),
# })})
```

### UI: Detecting Playlist Mode and Showing Progress

```javascript
// In the SSE 'progress' event handler — updated for playlist support
evtSource.addEventListener('progress', (e) => {
  const idx = STEPS.indexOf(e.data);
  if (idx >= 0) {
    setActiveStep(idx);         // single-song: existing behaviour
  } else {
    setStatusText(e.data);      // playlist: show free-form text
  }
});

// New helper
function setStatusText(msg) {
  const el = document.getElementById('playlist-status');
  if (el) el.textContent = msg;
}
```

---

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| `youtube-dl` for playlist handling | `yt-dlp` with `extract_flat: 'in_playlist'` | 2021 (yt-dlp fork) | More reliable, faster flat extraction |
| `PyPDF2` for PDF merging | fpdf2 `add_page()` in single instance | N/A for this project | No merge library needed |
| whisper.cpp binary named `main` | Binary named `whisper-cli` | 2024 rename | Already handled in codebase |
| `--no-playlist` for ambiguous URLs | `noplaylist: True` in ydl_opts (same semantic) | N/A | Works for watch+list URLs only, not pure playlist URLs |

**Deprecated/outdated:**
- `youtube-dl`: Abandoned upstream; yt-dlp is the maintained fork with active YouTube compatibility fixes
- `PyPDF2`: Superseded by `pypdf` (maintained); neither is needed here since we build the combined PDF in one fpdf2 pass

---

## Open Questions

1. **Should one-per-song mode produce a zip immediately, or individual download links?**
   - What we know: A zip is the only way to offer multiple files in one browser action
   - What's unclear: Whether the UI should show a zip link or individual per-song links
   - Recommendation: Zip download for simplicity (PIPE-03 / UI-02 just say "one PDF per song" — a zip containing individual PDFs satisfies this)

2. **Maximum playlist size / timeout**
   - What we know: A 10-song playlist at 3 minutes transcription each = 30 minutes. Docker default has no timeout; FastAPI has no request timeout configured.
   - What's unclear: Whether the existing SSE connection stays alive for 30+ minutes (most browsers and proxies time out long-lived HTTP connections)
   - Recommendation: Investigate SSE keepalive pings (emit an empty `comment: \n\n` line periodically). For the planner: flag this as a verification step.

3. **Web UI language dropdown during playlist**
   - What we know: The current UI hardcodes `language: 'auto'` in the POST body
   - What's unclear: Whether Phase 4 should expose language selection for playlists
   - Recommendation: Keep `language: 'auto'` for all playlist processing; the existing Phase 3 language dropdown can stay for single songs. Out of scope unless requirements change.

---

## Sources

### Primary (HIGH confidence)
- yt-dlp DeepWiki (deepwiki.com/yt-dlp/yt-dlp/2.2-information-extraction-pipeline) — `_type` field semantics, playlist processing flow, entry structure
- yt-dlp GitHub issue #11511 — Python API `extract_flat: 'in_playlist'` pattern with working code
- yt-dlp GitHub issue #5215 — `--no-playlist` / `noplaylist` flag behaviour for pure vs ambiguous playlist URLs
- fpdf2 official docs (py-pdf.github.io/fpdf2) version 2.8.6 — `add_page()`, `line()`, `set_draw_color()`, `set_line_width()` signatures
- fpdf2 Shapes page (py-pdf.github.io/fpdf2/Shapes.html) — line drawing method signatures
- FastAPI GitHub issue #456 — zip download with BytesIO + StreamingResponse
- FastAPI GitHub issue #2011 — `seek(0)` requirement before StreamingResponse (documents the empty-file bug)

### Secondary (MEDIUM confidence)
- yt-dlp GitHub issue #4375 (various approaches to playlist JSON generation) — confirms `--flat-playlist --dump-single-json` as an alternative
- cloudbytes.dev snippet (FastAPI in-memory file serving) — confirms StreamingResponse as the idiomatic approach
- fpdf2 Tutorial (py-pdf.github.io/fpdf2/Tutorial.html) — chapter-based multi-section PDF pattern

### Tertiary (LOW confidence — flag for validation)
- WebSearch result: `playlist_count` may be None — verified as plausible from multiple yt-dlp issue threads, but not confirmed in official docs; validate in code with `len(entries)` fallback regardless

---

## Metadata

**Confidence breakdown:**
- yt-dlp playlist API (`_type`, `extract_flat`): HIGH — confirmed via DeepWiki (official source) and GitHub issues
- fpdf2 multi-section + line drawing: HIGH — confirmed via official docs, version 2.8.6 current as of Feb 2026
- FastAPI zip serving pattern: HIGH — confirmed via official FastAPI GitHub issues with maintainer responses
- SSE per-song progress pattern: MEDIUM — derived from existing codebase pattern + SSE specification; no playlist-specific example found
- Partial failure handling: MEDIUM — standard Python pattern, no playlist-specific official reference needed

**Research date:** 2026-02-20
**Valid until:** 2026-03-20 (yt-dlp changes frequently; re-verify `extract_flat` API if planning is delayed)
