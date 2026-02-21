import tempfile
from pathlib import Path

from sources.youtube import YouTubeSource
from transcribe import transcribe
from pdf_gen import generate_pdf, generate_combined_pdf

def romanize_hindi(text: str) -> str:
    """Convert Devanagari Hindi text to IAST Latin romanization (Hinglish).

    Only call this when language='hi'. Applying to non-Devanagari text (English,
    Auto-detected Latin) may corrupt ASCII segments — never call for 'auto' or 'en'.

    Uses indic-transliteration library: sanscript.DEVANAGARI → sanscript.IAST
    IAST produces Unicode Latin Extended diacritics (ā, ī, ū, ṭ, etc.) which
    fpdf2 + fonts-noto-core renders correctly.
    """
    from indic_transliteration import sanscript
    return sanscript.transliterate(text, sanscript.DEVANAGARI, sanscript.IAST)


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

    meta = source.get_metadata(url)

    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp = Path(tmp_dir)
        notify("Downloading audio...")
        wav_path = source.download(url, tmp)
        notify("Transcribing...")
        text = transcribe(wav_path, language=language)
        if language == "hi":
            text = romanize_hindi(text)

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
        c for c in playlist_title_raw if c.isalnum() or c in " -_"
    ).strip() or "Playlist"

    results: list[tuple] = []   # list of (TrackMetadata, str) tuples
    errors: list[tuple] = []    # list of (song_title, exc) tuples

    for idx, entry in enumerate(entries, start=1):
        song_url = entry.get("url") or entry.get("webpage_url", "")
        song_title = entry.get("title") or f"Track {idx}"
        notify(f"Song {idx}/{total}: Downloading — {song_title}")

        try:
            with tempfile.TemporaryDirectory() as tmp_dir:
                tmp = Path(tmp_dir)
                wav_path = source.download(song_url, tmp)
                notify(f"Song {idx}/{total}: Transcribing — {song_title}")
                text = transcribe(wav_path, language=language)
                if language == "hi":
                    text = romanize_hindi(text)

            # Sanitise title for use in PDF metadata
            safe_title = "".join(
                c for c in song_title if c.isalnum() or c in " -_"
            ).strip() or f"Track_{idx}"
            from sources.base import TrackMetadata
            meta = TrackMetadata(
                title=safe_title,
                artist=entry.get("uploader", "") or entry.get("channel", "") or "",
                duration_sec=int(entry.get("duration", 0) or 0),
            )
            results.append((meta, text))
            notify(f"Song {idx}/{total}: Done — {song_title}")

        except Exception as exc:
            errors.append((song_title, exc))
            notify(f"Skipped ({idx}/{total}): {song_title} — {type(exc).__name__}")
            # Continue to next song — partial failure is acceptable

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
