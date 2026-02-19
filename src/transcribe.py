import subprocess
from pathlib import Path

WHISPER_BIN = "whisper-cli"
WHISPER_MODEL = "/models/ggml-medium.bin"


def transcribe(wav_path: Path) -> str:
    """Run whisper-cli on a 16kHz mono WAV file, return plain text transcript.

    Uses -otxt to write a .txt file then reads it back — more reliable than
    capturing stdout (whisper-cli mixes progress logs with transcript on stdout).
    """
    # --output-file sets the output prefix; -otxt appends .txt to produce <prefix>.txt
    output_prefix = str(wav_path.with_suffix(""))  # strip .wav
    subprocess.run(
        [
            WHISPER_BIN,
            "-m", WHISPER_MODEL,
            "-f", str(wav_path),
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
