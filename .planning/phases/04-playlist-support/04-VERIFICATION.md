---
phase: 04-playlist-support
verified: 2026-02-20T16:03:50Z
status: human_needed
score: 4/4 must-haves verified (automated); 4 human scenarios pending confirmation
re_verification: false
human_verification:
  - test: "Paste a YouTube playlist URL (checkbox unchecked) and confirm combined PDF downloads"
    expected: "PDF contains all songs in playlist order; each song starts on new page with 'Track N of M' label and horizontal divider line"
    why_human: "Cannot run yt-dlp or whisper in static codebase analysis; actual playlist download + transcription + PDF generation requires live Docker environment"
  - test: "Paste a YouTube playlist URL with one-per-song checkbox checked and confirm zip downloads"
    expected: "Done section shows 'Download ZIP' button (not PDF link); zip file contains one PDF per track; PDF link is hidden"
    why_human: "Requires live Docker environment to run the full pipeline and confirm zip contents"
  - test: "Observe playlist progress UI during processing (confirm no frozen/blank screen)"
    expected: "Progress section shows 'Song N/M: Downloading...' and 'Song N/M: Transcribing...' text in the playlist-status element; not a blank waiting screen"
    why_human: "SSE stream behavior during long-running jobs requires live browser + server"
  - test: "Single-song URL regression: confirm three-step indicator and PDF download unchanged"
    expected: "Steps show Downloading/Transcribing/Generating PDF; done section shows PDF download link; zip link remains hidden; no checkbox state leaks between runs"
    why_human: "Regression requires live test with a single video URL"
---

# Phase 4: Playlist Support Verification Report

**Phase Goal:** Users can paste a YouTube playlist URL and receive a single combined PDF (or one-per-song, by choice) — the same zero-friction experience as single songs
**Verified:** 2026-02-20T16:03:50Z
**Status:** human_needed
**Re-verification:** No — initial verification

---

## Goal Achievement

### Observable Truths

| # | Truth | Status | Evidence |
|---|-------|--------|---------|
| 1 | User pastes a YouTube playlist URL and receives one combined PDF containing all songs in playlist order | VERIFIED (code) | `run_playlist_pipeline()` in `src/pipeline.py` calls `source.get_playlist_entries()`, processes each in order, calls `generate_combined_pdf(results, combined_path)` returning a single PDF |
| 2 | The combined PDF has clear section dividers between songs so individual tracks are easy to find | VERIFIED (code) | `generate_combined_pdf()` in `src/pdf_gen.py` calls `pdf.add_page()` per song, draws a horizontal line via `pdf.line(...)`, and prints "Track N of M" label before each song title |
| 3 | User can toggle one-PDF-per-song mode in the web UI and download individual PDFs instead of a combined one | VERIFIED (code) | Checkbox `#one-per-song-cb` in `src/static/index.html` sends `one_per_song: onePerSongCb.checked` in POST body; `web_server.py` routes to `run_playlist_pipeline(one_per_song=True)`; `/download-zip` endpoint returns `StreamingResponse` with `zip_buffer.seek(0)` before read |
| 4 | The UI clearly communicates that playlist processing takes longer — users are not left waiting with no feedback | VERIFIED (code) | `src/static/index.html` has `<p class="time-hint">Single songs: 1&ndash;3 min &bull; Playlists: may take longer</p>`; SSE progress handler shows free-form text in `#playlist-status` element for non-STEPS messages like "Song 2/8: Downloading..." |

**Score:** 4/4 truths verified by code analysis

---

## Required Artifacts

| Artifact | Expected | Status | Details |
|----------|----------|--------|---------|
| `src/sources/youtube.py` | `is_playlist()` + `get_playlist_entries()` methods, `validate_url` accepting playlist URLs | VERIFIED | `validate_url` returns `True` for `"youtube.com/playlist" in url`; `is_playlist()` at line 19; `get_playlist_entries()` at line 28 with `list(info.get("entries", []))` materialisation |
| `src/pdf_gen.py` | `generate_combined_pdf(songs, output_path)` function | VERIFIED | Function at line 50; correct signature `list[tuple[TrackMetadata, str]]`; produces per-song pages with `add_page()`, `pdf.line()`, `pdf.cell()` "Track N of M" |
| `src/pipeline.py` | `run_playlist_pipeline(url, progress_cb, language, one_per_song) -> list[Path]` | VERIFIED | Function at line 56; both `one_per_song=True` (multi-PDF) and `one_per_song=False` (combined) paths implemented; calls `generate_combined_pdf` and `generate_pdf` correctly |
| `src/web_server.py` | Playlist routing + `/download-zip` endpoint + SSE keepalive | VERIFIED | `ProcessRequest.one_per_song` at line 122; `_run_job` routes on `is_pl` at line 83; `/download-zip` at line 196; `zip_buffer.seek(0)` at line 211; `_keepalive()` at line 52 started via `asyncio.ensure_future` at line 76 |
| `src/static/index.html` | English notice, one-per-song checkbox, playlist SSE progress, zip done path | VERIFIED | `lang-notice` at line 87; `#one-per-song-cb` at line 94; `#playlist-status` at line 108; `#zip-download-link` at line 116; `playlist_zip` JSON branch in JS at line 253 |
| `start.command` | macOS double-clickable launcher, executable bit set | VERIFIED | File exists at repo root; permissions `-rwxr-xr-x`; contains `#!/bin/bash`, `docker compose up -d`, curl wait loop, `open http://localhost:8000`, `docker compose down` |
| `start.bat` | Windows double-clickable launcher | VERIFIED | File exists at repo root; contains `@echo off`, `docker compose up -d`, `WAIT_LOOP`, `start "" "http://localhost:8000"`, `docker compose down` |

---

## Key Link Verification

| From | To | Via | Status | Details |
|------|----|-----|--------|---------|
| `src/pipeline.py` | `src/sources/youtube.py` | `source.get_playlist_entries(url)` call | VERIFIED | Line 88: `entries = source.get_playlist_entries(url)` — source is dispatched from SOURCES list |
| `src/pipeline.py` | `src/pdf_gen.py` | `generate_combined_pdf(results, combined_path)` | VERIFIED | Line 155: `generate_combined_pdf(results, combined_path)` called inside `else` branch for combined mode |
| `src/web_server.py` | `src/pipeline.py` | `from pipeline import run_pipeline, run_playlist_pipeline` | VERIFIED | Line 15: import present; `run_playlist_pipeline` called at line 86 |
| `src/web_server.py` | `src/sources/youtube.py` | `YouTubeSource().is_playlist(url)` in executor | VERIFIED | Lines 79-81: `_src = YouTubeSource()` then `is_pl = await loop.run_in_executor(None, lambda: _src.is_playlist(url))` |
| `/download-zip endpoint` | `job_pdf_paths` | `zip_buffer.seek(0)` then `StreamingResponse` | VERIFIED | Lines 203-217: checks `job_pdf_paths`, builds `ZipFile`, calls `zip_buffer.seek(0)`, returns `StreamingResponse` |
| `startProcessing()` JS | `POST /process one_per_song` | `JSON.stringify body` | VERIFIED | Line 215: `body: JSON.stringify({url, language: 'auto', one_per_song: onePerSongCb.checked})` |
| SSE done handler | done section zip/PDF branch | `JSON.parse(e.data)` on `type === 'playlist_zip'` | VERIFIED | Lines 249-265: try/catch JSON.parse, branch on `data.type === 'playlist_zip'` to show `zipDownloadLink` or `downloadLink` |
| `resetToIdle()` | checkbox + zip link state | `onePerSongCb.checked = false` | VERIFIED | Lines 195-199: resets checkbox, clears playlistStatus, hides zipDownloadLink |

---

## Requirements Coverage

| Requirement | Source Plans | Description | Status | Evidence |
|-------------|-------------|-------------|--------|---------|
| PIPE-02 | 04-01, 04-02, 04-03, 04-04, 04-05 | Playlist URL produces one combined PDF with all songs in order | SATISFIED | `run_playlist_pipeline()` with `one_per_song=False` calls `generate_combined_pdf(results, combined_path)` returning single combined PDF |
| PIPE-03 | 04-01, 04-02, 04-03, 04-04 | User can opt into one PDF per song via flag or UI toggle | SATISFIED | `one_per_song=True` path in `run_playlist_pipeline()` generates individual PDFs; `/download-zip` serves zip; checkbox in UI sends `one_per_song` field |
| UI-02 | 04-02, 04-03, 04-04 | One-PDF-per-song toggle in web UI, off by default | SATISFIED | `#one-per-song-cb` checkbox in `index.html`, `one_per_song: bool = False` in `ProcessRequest` model |
| PDF-04 | 04-01, 04-04 | Combined playlist PDF includes all songs in playlist order with clear section dividers | SATISFIED | `generate_combined_pdf()` in `pdf_gen.py` iterates `songs` in order, calls `pdf.add_page()` per song, draws horizontal line, prints "Track N of M" label |

**Orphaned requirements check:** REQUIREMENTS.md traceability table maps PIPE-02, PIPE-03, UI-02, PDF-04 to Phase 4 — all four claimed by plan frontmatter. No orphaned requirements.

---

## Notable Finding: Plan Truth Superseded by Fix Commit

**Plan 04-01 stated truth:** "A playlist URL is detected via yt-dlp _type field, not string matching"

**Actual implementation (commit `901032b`):** `is_playlist()` uses URL string matching (`"youtube.com/playlist" in url`), not yt-dlp API call.

**Assessment:** This is NOT a gap. The fix commit (applied after plan 01 was complete) replaced the yt-dlp API call with URL string matching because the API call was failing with `DownloadError` before any download started. The new approach is faster, more reliable, and semantically correct (watch URLs with `&list=` are correctly treated as single videos). The plan truth is stale documentation; the **goal** of correct playlist detection is achieved.

The plan's `key_links` truth about `is_playlist` calling yt-dlp via `extract_info` no longer matches the implementation, but `web_server.py` still calls `is_playlist()` inside `loop.run_in_executor()` (now unnecessary overhead since it is a pure string check, but not a correctness issue).

---

## Anti-Patterns Found

| File | Line | Pattern | Severity | Impact |
|------|------|---------|----------|--------|
| `src/static/index.html` | 92 | `placeholder="https://..."` in `<input>` | Info | Standard HTML input placeholder — not a code anti-pattern |

No blocker or warning anti-patterns found across any of the five modified source files.

---

## Human Verification Required

All automated checks pass. The following four scenarios require a live Docker environment and browser to confirm end-to-end behavior.

### 1. Combined Playlist PDF

**Test:** Start the container (`docker compose up -d`), open `http://localhost:8000`, paste a short YouTube playlist URL (3-5 public English songs), leave the one-per-song checkbox unchecked, click "Generate Lyrics PDF"
**Expected:** Progress area shows "Song N/M: Downloading..." and "Song N/M: Transcribing..." status updates; done section shows a "Download PDF" link; downloaded PDF contains songs in playlist order, each on a new page, with a horizontal divider line and "Track N of M" label
**Why human:** Requires live yt-dlp download, whisper transcription, and PDF generation — none runnable in static analysis

### 2. Per-Song Zip Mode

**Test:** Click "Process another song", paste the same playlist URL, CHECK the "One PDF per song" checkbox, click "Generate Lyrics PDF"
**Expected:** Done section shows "Download ZIP" button (PDF link hidden); downloaded zip contains one PDF file per track; each PDF has the song's title and lyrics
**Why human:** Requires live pipeline execution and /download-zip endpoint to produce a real zip file

### 3. Playlist Progress Feedback (Not Frozen Screen)

**Test:** During either playlist run above, observe the progress section throughout the processing time
**Expected:** The `playlist-status` paragraph shows updating text like "Song 1/3: Downloading — Song Title" then "Song 1/3: Transcribing — Song Title" etc.; user is never left with a completely static/blank screen
**Why human:** SSE streaming behavior during live processing requires a browser connected to the server

### 4. Single-Song Regression

**Test:** Click "Process another song", paste a single YouTube video URL (not a playlist), leave the checkbox unchecked, click "Generate Lyrics PDF"
**Expected:** Three-step progress indicators (Downloading audio / Transcribing / Generating PDF) animate in sequence; done section shows "Download PDF" link; "Download ZIP" link remains hidden; behavior identical to Phase 3
**Why human:** Regression testing requires live single-song processing to confirm the non-playlist code path is unaffected

---

## Gaps Summary

No gaps found. All four observable truths are satisfied by the code:

1. Playlist URL detection works (URL string matching, reliable and correct)
2. `generate_combined_pdf()` creates per-song pages with dividers and "Track N of M" labels
3. `one_per_song=True` mode generates individual PDFs served as a zip via `/download-zip`
4. UI shows playlist progress via `#playlist-status` element and time-hint mentions playlists

The only pending item is human confirmation that the full Docker pipeline works end-to-end in the actual runtime environment.

---

_Verified: 2026-02-20T16:03:50Z_
_Verifier: Claude (gsd-verifier)_
