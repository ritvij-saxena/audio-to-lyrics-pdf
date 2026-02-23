import tempfile
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import re

from sources.youtube import YouTubeSource
from transcribe import transcribe, _romanize_devanagari
from lyrics_fetcher import fetch_lyrics
from pdf_gen import generate_pdf, generate_combined_pdf


def _auto_romanize(text: str) -> str:
    """Romanize text that contains Devanagari script, regardless of source.

    Applied to both API-fetched lyrics and Whisper transcription output so that
    Hindi text from any source is converted to Hinglish. If no Devanagari is
    detected the text is returned unchanged (safe for English/Hinglish inputs).
    """
    if re.search(r"[\u0900-\u097F]", text):
        return _romanize_devanagari(text)
    return text


SOURCES = [YouTubeSource()]
OUTPUT_DIR = Path("/output")


def run_pipeline(url: str, progress_cb=None, language: str = "auto") -> Path:
    """Run the full audio-to-PDF pipeline.

    Args:
        url: YouTube URL to process.
        progress_cb: Optional callable accepting a single string step message.
                     Called at each pipeline stage. Ignored if None.
        language: ISO 639-1 code (e.g. 'en', 'es', 'fr') or 'auto' for
                  whisper auto-detection. Defaults to 'auto'.

    Returns:
        Absolute Path of the generated PDF file.

    Raises:
        ValueError: If no source plugin matches the URL.
        Exception: Propagates any download/transcription/PDF errors to caller.
    """
    def notify(msg: str) -> None:
        if progress_cb is not None:
            progress_cb(msg)

    source = next((s for s in SOURCES if s.validate_url(url)), None)
    if source is None:
        raise ValueError(f"No source plugin found for URL: {url}")

    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp = Path(tmp_dir)
        notify("Downloading audio...")
        # download_with_metadata does one yt-dlp call for both audio + title/artist
        wav_path, meta = source.download_with_metadata(url, tmp)
        notify("Transcribing...")
        text = _auto_romanize(
            fetch_lyrics(meta.title, meta.artist) or transcribe(wav_path, language=language)
        )

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    pdf_filename = meta.title.replace(" ", "_") + ".pdf"
    pdf_path = OUTPUT_DIR / pdf_filename

    notify("Generating PDF...")
    generate_pdf(text, meta, pdf_path)

    return pdf_path


def run_playlist_pipeline(
    url: str,
    progress_cb=None,
    language: str = "auto",
    one_per_song: bool = False,
) -> list[Path]:
    """Process a YouTube playlist URL, producing PDFs for each song.

    Args:
        url: YouTube playlist URL.
        progress_cb: Optional callable(str) — called at each step with
                     free-form status strings like "Song 2/8: Downloading..."
        language: ISO 639-1 code or 'auto'.
        one_per_song: If True, return one PDF per song (zip intended by caller).
                      If False (default), return a single combined PDF.

    Returns:
        list[Path] — always a list. Combined mode: one element. Per-song: N elements.

    Raises:
        ValueError: No source matches the URL.
        RuntimeError: All songs in the playlist failed to process.
    """
    def notify(msg: str) -> None:
        if progress_cb is not None:
            progress_cb(msg)

    source = next((s for s in SOURCES if s.validate_url(url)), None)
    if source is None:
        raise ValueError(f"No source plugin found for URL: {url}")

    notify("Fetching playlist info...")
    entries = source.get_playlist_entries(url)
    total = len(entries)

    # Fetch playlist title for output filename
    import yt_dlp as _yt
    _ydl_opts = {"quiet": True, "no_warnings": True, "extract_flat": True}
    with _yt.YoutubeDL(_ydl_opts) as _ydl:
        _info = _ydl.extract_info(url, download=False)
    playlist_title_raw = _info.get("title", "Playlist") or "Playlist"
    playlist_title = "".join(
        c for c in playlist_title_raw if c.isascii() and (c.isalnum() or c in " -_")
    ).strip() or "Playlist"

    def _process_song(idx: int, entry: dict) -> tuple:
        """Fetch lyrics or download+transcribe one song. Returns (idx, meta, text).

        Tries the lyrics API first using the title/artist already known from
        the playlist entry — no audio download needed when lyrics are found.
        Only falls back to downloading + Whisper when the API has no match.
        """
        from sources.base import TrackMetadata
        song_url = entry.get("url") or entry.get("webpage_url", "")
        song_title = entry.get("title") or f"Track {idx}"
        artist_raw = entry.get("uploader", "") or entry.get("channel", "") or ""

        # Try lyrics API first — skips audio download entirely if found
        notify(f"Song {idx}/{total}: {song_title}")
        text = fetch_lyrics(song_title, artist_raw)

        if not text:
            # Lyrics not found: download audio and transcribe
            with tempfile.TemporaryDirectory() as tmp_dir:
                wav_path = source.download(song_url, Path(tmp_dir))
                text = transcribe(wav_path, language=language)

        text = _auto_romanize(text)

        safe_title = "".join(
            c for c in song_title if c.isascii() and (c.isalnum() or c in " -_")
        ).strip() or f"Track_{idx}"
        safe_artist = "".join(
            c for c in artist_raw if c.isascii() and (c.isalnum() or c in " -_")
        ).strip()
        meta = TrackMetadata(
            title=safe_title,
            artist=safe_artist,
            duration_sec=int(entry.get("duration", 0) or 0),
        )
        return idx, meta, text

    results_by_idx: dict[int, tuple] = {}
    errors: list[tuple] = []
    done_count = 0

    notify(f"Processing {total} songs in parallel...")
    with ThreadPoolExecutor(max_workers=3) as pool:
        futures = {
            pool.submit(_process_song, idx, entry): (idx, entry)
            for idx, entry in enumerate(entries, start=1)
        }
        for fut in as_completed(futures):
            idx, entry = futures[fut]
            song_title = entry.get("title") or f"Track {idx}"
            try:
                _, meta, text = fut.result()
                results_by_idx[idx] = (meta, text)
                done_count += 1
                notify(f"Done {done_count}/{total}: {song_title}")
            except Exception as exc:
                errors.append((song_title, exc))
                done_count += 1
                notify(f"Skipped {done_count}/{total}: {song_title}")

    # Restore playlist order before generating PDF
    results = [results_by_idx[i] for i in sorted(results_by_idx)]

    if not results:
        raise RuntimeError(
            f"All {total} songs in the playlist failed to process. "
            "Check that the playlist is public and contains available videos."
        )

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    if one_per_song:
        pdf_paths = []
        for meta, text in results:
            pdf_filename = meta.title.replace(" ", "_") + ".pdf"
            pdf_path = OUTPUT_DIR / pdf_filename
            generate_pdf(text, meta, pdf_path)
            pdf_paths.append(pdf_path)
        notify(f"Generated {len(pdf_paths)} PDFs.")
        return pdf_paths
    else:
        combined_filename = playlist_title.replace(" ", "_") + ".pdf"
        combined_path = OUTPUT_DIR / combined_filename
        notify("Generating combined PDF...")
        generate_combined_pdf(results, combined_path)
        return [combined_path]
