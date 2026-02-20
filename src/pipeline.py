import tempfile
from pathlib import Path

from sources.youtube import YouTubeSource
from transcribe import transcribe
from pdf_gen import generate_pdf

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

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    pdf_filename = meta.title.replace(" ", "_") + ".pdf"
    pdf_path = OUTPUT_DIR / pdf_filename

    notify("Generating PDF...")
    generate_pdf(text, meta, pdf_path)

    return pdf_path
