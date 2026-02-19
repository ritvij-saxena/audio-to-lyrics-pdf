import sys
import tempfile
from pathlib import Path

from sources.youtube import YouTubeSource
from transcribe import transcribe
from pdf_gen import generate_pdf

# Registry of available source plugins — add new plugins here
SOURCES = [YouTubeSource()]

OUTPUT_DIR = Path("/output")


def main() -> None:
    if len(sys.argv) != 2:
        print("Usage: main.py <url>", file=sys.stderr)
        sys.exit(1)

    url = sys.argv[1]

    # Dispatch to the first plugin that recognises the URL
    source = next((s for s in SOURCES if s.validate_url(url)), None)
    if source is None:
        print(f"Error: no source plugin found for URL: {url}", file=sys.stderr)
        sys.exit(1)

    try:
        meta = source.get_metadata(url)

        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp = Path(tmp_dir)
            wav_path = source.download(url, tmp)
            text = transcribe(wav_path)

        OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        pdf_path = OUTPUT_DIR / f"{meta.title}.pdf"
        generate_pdf(text, meta, pdf_path)

        print(f"Done: output/{meta.title}.pdf")

    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
