import os
import subprocess
from pathlib import Path

# ── whisper.cpp backend ────────────────────────────────────────────────────
WHISPER_BIN = "whisper-cli"
MODEL_NAME = os.environ.get("WHISPER_MODEL", "large-v3-turbo")
WHISPER_MODEL = f"/models/ggml-{MODEL_NAME}.bin"


# ── Public API ─────────────────────────────────────────────────────────────

def transcribe(wav_path: Path, language: str = "auto") -> str:
    """Transcribe a 16kHz mono WAV file to text.

    For Hindi ('hi'): whisper-cli produces Devanagari, then indic_transliteration
    romanizes it to Hinglish. All other languages go through whisper-cli directly.
    """
    return _transcribe_whisper_cpp(wav_path, language)


def _romanize_devanagari(text: str) -> str:
    """Convert Devanagari script to natural-looking Hinglish.

    Pipeline: Devanagari → ITRANS (via indic_transliteration) → Hinglish cleanup.
    Handles mixed-script text (e.g. Devanagari words interspersed with Latin/English)
    by splitting on script boundaries and only transliterating Devanagari runs.
    Lazy import so missing library degrades gracefully (returns Devanagari as-is).
    """
    import re
    try:
        from indic_transliteration import sanscript
        from indic_transliteration.sanscript import transliterate

        # Split into alternating Devanagari and non-Devanagari segments.
        # transliterate() is designed for pure Devanagari — passing Latin chars
        # through it produces garbled output. Process each segment independently.
        segments = re.split(r"([\u0900-\u097F]+)", text)
        parts = []
        for seg in segments:
            if re.fullmatch(r"[\u0900-\u097F]+", seg):
                itrans = transliterate(seg, sanscript.DEVANAGARI, sanscript.ITRANS)
                parts.append(_itrans_to_hinglish(itrans))
            else:
                parts.append(seg)
        return "".join(parts)
    except Exception:
        return text  # fallback: return as-is if romanization fails


def _itrans_to_hinglish(text: str) -> str:
    """Convert ITRANS notation to natural Hinglish romanization.

    ITRANS uses uppercase for long vowels (I=ī, A=ā, U=ū), M for anusvara,
    and uppercase for retroflex consonants (T, D, N). These look unnatural in
    Hinglish. This function converts to everyday romanization conventions.
    """
    import re
    s = text

    # Long-vowel digraphs — normalize before single-char passes
    s = s.replace("ii", "i")    # ई → i  (e.g. "nahin" not "nahiin")
    s = s.replace("uu", "oo")   # ऊ → oo (e.g. "bhool", "doob")

    # Aspirated retroflex (must precede single-char replacements)
    s = s.replace("Th", "th")
    s = s.replace("Dh", "dh")
    s = s.replace("Ch", "chh")  # aspirated palatal
    s = s.replace("Sh", "sh")   # retroflex sibilant

    # Retroflex consonants → simple equivalents (common in Hinglish writing)
    s = s.replace("T", "t")
    s = s.replace("D", "d")
    s = s.replace("N", "n")
    s = s.replace("L", "l")

    # Uppercase vowels → lowercase Hinglish equivalents
    s = s.replace("A", "a")     # ā / schwa → a  (e.g. "kA" → "ka", "jAo" → "jao")
    s = s.replace("I", "i")     # ī → i           (e.g. "dostI" → "dosti")
    s = s.replace("U", "oo")    # ū → oo          (e.g. "bhUt" → "bhoot")

    # Anusvara (M): labial context → m, elsewhere → n
    s = re.sub(r"M([bBpPmM])", r"m\1", s)  # raMbo → rambo
    s = s.replace("M", "n")                  # raMg → rang, meM → men

    # Clean up ITRANS artifacts rarely seen in output but worth stripping
    s = re.sub(r"[~|]", "", s)
    s = s.replace(".n", "n").replace(".N", "n")
    s = s.replace("H", "")      # visarga — silent in modern Hindi

    # Collapse multiple spaces
    s = re.sub(r" {2,}", " ", s)
    return s.strip()


def _transcribe_whisper_cpp(wav_path: Path, language: str = "auto") -> str:
    """whisper-cli subprocess for English and auto-detect."""
    output_prefix = str(wav_path.with_suffix(""))
    result = subprocess.run(
        [
            WHISPER_BIN,
            "-m", WHISPER_MODEL,
            "-f", str(wav_path),
            "-l", language,
            "--prompt", "Song lyrics",
            "-otxt",
            "--output-file", output_prefix,
        ],
        capture_output=True,
    )
    if result.returncode != 0:
        stderr = result.stderr.decode("utf-8", errors="replace")
        raise subprocess.CalledProcessError(result.returncode, WHISPER_BIN, stderr=result.stderr)
    txt_path = Path(output_prefix + ".txt")
    if not txt_path.exists():
        stderr = result.stderr.decode("utf-8", errors="replace")
        raise FileNotFoundError(
            f"whisper-cli exited 0 but did not produce {txt_path}\nstderr: {stderr}"
        )
    return txt_path.read_text(encoding="utf-8").strip()
