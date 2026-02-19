# Audio to Lyrics PDF — Developer Guide

This guide is sufficient for an AI agent (Claude) or human developer to clone, build, run, and extend this project from scratch with no prior knowledge.

---

## Prerequisites

Only two tools are required on the host machine:

- **Docker** 20.10 or newer
- **Docker Compose** v2 or newer (`docker compose` — note: not `docker-compose`)

Nothing else. Python, ffmpeg, and whisper.cpp are all bundled inside Docker. Do not install them on the host.

**First build warning:** `docker compose build` takes **15–20 minutes** on first run. It compiles whisper.cpp from source and downloads the `ggml-medium.bin` model (~1.4 GB). Subsequent builds use Docker layer cache and are fast.

---

## Setup

```bash
# 1. Clone the repository
git clone <repo-url>
cd audio_to_lyrics_pdf

# 2. Build the Docker image
#    This compiles whisper.cpp from source and bakes the medium model into the image.
#    Takes ~15-20 minutes on first run. Subsequent builds use cache.
docker compose build

# 3. Create the output directory (if not already present)
mkdir -p output
```

After step 2 completes, the project is ready to use. No further setup is required.

---

## Usage

```bash
./run.sh "<youtube-url>"
```

**Example:**

```bash
./run.sh "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
```

**What happens:**

1. `run.sh` calls `docker run` with the URL as the argument
2. The pipeline downloads audio via yt-dlp, converts to WAV, transcribes via whisper-cli, and generates a PDF
3. On success, the terminal prints: `Done: output/{Song-Title}.pdf`
4. The PDF appears in `./output/` on the host (Docker volume mount)

**On failure:** Prints `Error: <message>` to stderr and exits with a non-zero exit code.

**Re-runs:** Overwrite existing output — there is no skip-if-exists behaviour.

**Transcription time:** Expect 1–5 minutes depending on song length.

---

## How to add a source plugin

New input sources (e.g., local audio files, SoundCloud, Bandcamp) are added by subclassing `AudioSource` and registering the plugin.

### Step 1 — Understand the interface

The interface is defined in `src/sources/base.py`:

```python
class AudioSource(ABC):
    def validate_url(self, url: str) -> bool:
        """Return True if this plugin handles the given URL."""

    def get_metadata(self, url: str) -> TrackMetadata:
        """Return track metadata (title, artist, duration) without downloading."""

    def download(self, url: str, dest_dir: Path) -> Path:
        """Download audio and convert to 16kHz mono 16-bit WAV.
        Return the Path to the WAV file inside dest_dir."""
```

`TrackMetadata` is a dataclass with `title: str`, `artist: str = ""`, `duration_sec: int = 0`. The `title` field is used as the PDF filename — make it filesystem-safe (no slashes, colons, etc.).

### Step 2 — Create your plugin file

```python
# src/sources/local_file.py
from pathlib import Path
from .base import AudioSource, TrackMetadata


class LocalFileSource(AudioSource):
    def validate_url(self, url: str) -> bool:
        return url.startswith("/") or url.startswith("file://")

    def get_metadata(self, url: str) -> TrackMetadata:
        path = Path(url)
        return TrackMetadata(title=path.stem)

    def download(self, url: str, dest_dir: Path) -> Path:
        # Convert local file to 16kHz mono WAV using ffmpeg
        import subprocess
        wav = dest_dir / "audio.wav"
        subprocess.run(
            ["ffmpeg", "-i", url, "-ar", "16000", "-ac", "1",
             "-c:a", "pcm_s16le", str(wav), "-y"],
            check=True, capture_output=True
        )
        return wav
```

### Step 3 — Register the plugin

Open `src/main.py` and add your plugin to the `SOURCES` list:

```python
from sources.youtube import YouTubeSource
from sources.local_file import LocalFileSource  # add this import

SOURCES = [YouTubeSource(), LocalFileSource()]   # add your instance here
```

**Plugin dispatch order:** The pipeline calls `validate_url` on each plugin in list order and uses the first one that returns `True`. Put more specific plugins (e.g., `LocalFileSource`) before more general ones if there is any URL ambiguity.

---

## Architecture overview

### Data flow

```
./run.sh <url>
  └─> docker run audio-to-lyrics-pdf <url>
        └─> src/main.py
              ├─> SOURCES dispatch (validate_url → first match wins)
              ├─> source.get_metadata(url)        → TrackMetadata
              ├─> source.download(url, tmp_dir)   → 16kHz mono WAV
              ├─> transcribe(wav_path)             → lyrics text
              └─> generate_pdf(text, meta, path)  → /output/{title}.pdf
                    (mounted to ./output/ on host)
```

### File map

| File | Purpose |
|------|---------|
| `Dockerfile` | Multi-stage build: builder stage compiles whisper.cpp + downloads model; runtime stage is clean `python:3.11-slim` with only the binary and model |
| `docker-compose.yml` | Service definition; mounts `./output` as a Docker volume |
| `run.sh` | Host entry point; wraps `docker run` with the correct volume mount and arguments |
| `src/main.py` | Pipeline orchestrator; dispatches URL to source plugin, coordinates download → transcribe → PDF |
| `src/sources/base.py` | `AudioSource` ABC + `TrackMetadata` dataclass — the plugin contract |
| `src/sources/youtube.py` | `YouTubeSource` plugin — uses yt-dlp to download and ffmpeg to convert to WAV |
| `src/transcribe.py` | whisper-cli subprocess wrapper; reads `.txt` output file |
| `src/pdf_gen.py` | fpdf2-based PDF generator; formats title and lyrics |
| `src/utils.py` | Filename sanitization helpers |
| `output/` | PDFs land here (Docker volume mount — files are accessible on the host) |

### Key technical notes

**whisper-cli input format:** whisper-cli requires exactly 16kHz mono 16-bit PCM WAV (`pcm_s16le`). The ffmpeg conversion step in each source plugin's `download` method is mandatory — not optional. Passing any other format produces silent or garbled transcription.

**Static linking:** whisper.cpp is compiled with `-DBUILD_SHARED_LIBS=0` (static linking). This lets the binary run in the lightweight runtime Docker stage without needing `libggml.so` or other shared libraries present.

**whisper-cli binary name:** The whisper.cpp project renamed the main binary from `main` to `whisper-cli` in 2024. The Dockerfile copies the binary using the new name. If you are referencing older documentation that says `./main`, use `whisper-cli` instead.

**yt-dlp version pinning:** yt-dlp is deliberately not pinned to a version. YouTube breaks yt-dlp regularly; upstream releases fixes within days. Pinning to a specific version causes breakage with no easy fix. Always use the latest release.

**Output naming:** Single song → `{Song-Title}.pdf` derived from yt-dlp metadata. Playlist support is planned for Phase 4 but not implemented yet.
