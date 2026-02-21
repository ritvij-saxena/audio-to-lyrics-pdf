import os
import subprocess
from pathlib import Path

WHISPER_BIN = "whisper-cli"
MODEL_NAME = os.environ.get("WHISPER_MODEL", "small")
WHISPER_MODEL = f"/models/ggml-{MODEL_NAME}.bin"


def transcribe(wav_path: Path, language: str = "auto") -> str:
    """Run whisper-cli on a 16kHz mono WAV file, return plain text transcript.

    Args:
        wav_path: Path to a 16kHz mono 16-bit PCM WAV file.
        language: ISO 639-1 code (e.g. 'en', 'es', 'fr') or 'auto' for
                  auto-detection from the first 30 seconds of audio.
                  Defaults to 'auto' — bug fix over the previous omission
                  which caused whisper-cli to default to English.

    Uses -otxt to write a .txt file then reads it back — more reliable than
    capturing stdout (whisper-cli mixes progress logs with transcript on stdout).
    """
    output_prefix = str(wav_path.with_suffix(""))  # strip .wav
    subprocess.run(
        [
            WHISPER_BIN,
            "-m", WHISPER_MODEL,
            "-f", str(wav_path),
            "-l", language,          # "auto" = detect; ISO code = force language
            "-otxt",
            "--output-file", output_prefix,
        ],
        check=True,
        capture_output=True,
    )
    txt_path = Path(output_prefix + ".txt")
    if not txt_path.exists():
        raise FileNotFoundError(f"whisper-cli did not produce {txt_path}")
    return txt_path.read_text(encoding="utf-8").strip()
