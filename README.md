# Audio to Lyrics PDF

Convert any YouTube song or playlist into a clean lyrics PDF — no accounts, no API keys required.

The tool fetches lyrics automatically from Musixmatch and Genius. If lyrics aren't found, it falls back to transcribing the audio with [whisper.cpp](https://github.com/ggml-org/whisper.cpp). Hindi songs are automatically romanized to Hinglish.

Everything runs inside Docker. Nothing needs to be installed on your machine beyond Docker itself.

---

## Requirements

- Docker 20.10+
- Docker Compose v2+ (`docker compose`)

---

## Setup

```bash
git clone https://github.com/ritvij-saxena/audio-to-lyrics-pdf.git
cd audio-to-lyrics-pdf
docker compose build
```

First build takes 10–15 minutes (compiles whisper.cpp from source). Subsequent builds use cache.

---

## Usage

### Web UI

```bash
docker compose up
```

Open [http://localhost:8000](http://localhost:8000) in your browser. Paste a YouTube URL and click **Generate PDF**. The PDF downloads automatically when ready.

### Single song

Paste a YouTube video URL in the web UI.

### Playlist

Paste a YouTube playlist URL. Songs are processed in parallel. The result is a single combined PDF with all lyrics, or one PDF per song (toggle in the UI).

---

## Language support

The **Language hint** dropdown is optional. Leave it on **Auto-detect** for most songs — whisper.cpp identifies the language automatically.

Select **Hindi** if you want to force Hindi detection. Hindi output is always romanized to Hinglish regardless of the setting.

---

## Optional: Genius API token

Lyrics are fetched for free without any account. If you want higher-quality results from the Genius API, create a free account at [genius.com/api-clients](https://genius.com/api-clients) and set your token:

```bash
GENIUS_TOKEN=your_token docker compose up
```

Or add it to a `.env` file:

```
GENIUS_TOKEN=your_token
```

---

## Whisper model

The default transcription model is `large-v3-turbo` (best quality, ~800 MB). To use a smaller/faster model:

```bash
WHISPER_MODEL=small docker compose up
```

Available models: `tiny`, `base`, `small`, `medium`, `large-v3`, `large-v3-turbo`

Models are downloaded on first use and cached in a Docker volume (`whisper-models`).

---

## Output

PDFs are saved to `~/Downloads/` on your host machine.

---

## Architecture

```
Browser → FastAPI (api) → Redis job queue → Worker
                                               ├── fetch_lyrics()   ← Musixmatch / Genius
                                               │    └── fallback: whisper.cpp transcription
                                               ├── _auto_romanize() ← Devanagari → Hinglish
                                               └── generate_pdf()   → ~/Downloads/{title}.pdf
```

| File | Purpose |
|------|---------|
| `src/web_server.py` | FastAPI app — job submission, SSE progress stream |
| `src/worker.py` | Redis worker — dequeues jobs, runs pipeline |
| `src/pipeline.py` | Orchestrates download → lyrics/transcribe → PDF |
| `src/lyrics_fetcher.py` | Lyrics API (syncedlyrics + lyricsgenius) |
| `src/transcribe.py` | whisper-cli subprocess wrapper + Hinglish romanization |
| `src/pdf_gen.py` | fpdf2-based PDF layout |
| `src/sources/youtube.py` | yt-dlp download + ffmpeg WAV conversion |
| `Dockerfile` | Multi-stage: compiles whisper.cpp, installs Python deps |
| `docker-compose.yml` | Three services: redis, api, worker |

---

## How to add a source plugin

Subclass `AudioSource` in `src/sources/base.py` and register it in `src/pipeline.py`:

```python
class MySource(AudioSource):
    def validate_url(self, url: str) -> bool: ...
    def get_metadata(self, url: str) -> TrackMetadata: ...
    def download(self, url: str, dest_dir: Path) -> Path: ...
```

See `CLAUDE.md` for the full guide.
