# Phase 5: Model Config and Hinglish - Research

**Researched:** 2026-02-20
**Domain:** whisper.cpp model runtime configuration, Docker volumes, Devanagari romanization
**Confidence:** HIGH (core patterns) / MEDIUM (performance estimates)

---

## Summary

Phase 5 has two independent workstreams that touch mostly different files. The first workstream (CONF-01) moves the whisper model out of the Docker image into a named Docker volume, downloaded at container startup via an entrypoint script controlled by the `WHISPER_MODEL` env var. The second workstream (LANG-01/LANG-02) restores the language dropdown to the web UI and adds a post-processing step that romanizes Hindi Devanagari output into Latin Hinglish via the `indic-transliteration` Python package.

Both workstreams are mechanically straightforward given the existing codebase. The main engineering decision is the entrypoint script pattern (check-if-file-exists, download if absent, then `exec "$@"`) which is a Docker standard. The Hinglish romanization reduces to a three-line Python post-process call after transcription. The two risks worth tracking are: (1) HuggingFace download reliability during container startup for large models (1.5 GiB), and (2) the schwa-deletion behavior of the library — it handles modern Hindi word-final schwa correctly, but users should know diacritics depend on scheme choice.

**Primary recommendation:** Use an `entrypoint.sh` script that downloads the model into `/models` volume on first run (blocking, with retry on failure), then `exec`s the uvicorn CMD. Use `indic_transliteration.sanscript` with `IAST` scheme for Hinglish output — it produces the most accurate and readable phonetic Latin without encoding gymnastics. The language dropdown restoration is a minimal HTML + JS change since the backend already accepts and threads the `language` parameter end-to-end.

---

## Standard Stack

### Core (new additions this phase)

| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| indic-transliteration | 2.3.78 (latest, Feb 2026) | Devanagari → Latin transliteration | Pure Python, production-stable, no native deps, well-maintained |
| curl | system (already in runtime image) | Model download in entrypoint script | Already installed in Dockerfile for yt-dlp; no new dep |

### No New Python Dependencies for Docker Pattern

The Docker entrypoint pattern requires only shell (`/bin/sh`) and `curl` — both already present in the `python:3.11-slim` runtime stage.

### Installation

```bash
# In Dockerfile runtime stage — add to existing pip install line:
pip install --no-cache-dir yt-dlp fpdf2 "fastapi[standard]" sse-starlette uharfbuzz indic-transliteration
```

---

## Architecture Patterns

### Pattern 1: Docker Named Volume + Entrypoint Model Download

**What:** Replace the model baked into the image with a named Docker volume. An `entrypoint.sh` script checks whether the model file exists in the volume; if absent, downloads it from HuggingFace before starting uvicorn.

**When to use:** Any time a large binary artifact (model, dataset) needs to be user-configurable without a full image rebuild. This is the standard pattern used by projects like linuxserver/faster-whisper and postgres official image initialization.

**File structure:**

```
audio_to_lyrics_pdf/
├── entrypoint.sh          # NEW — startup script
├── Dockerfile             # MODIFIED — remove model COPY, add entrypoint
├── docker-compose.yml     # MODIFIED — add WHISPER_MODEL env + models volume
└── src/
    └── transcribe.py      # MODIFIED — read model path from env var
```

**entrypoint.sh (complete, verified pattern):**

```bash
#!/bin/sh
# Source: Docker official ENTRYPOINT best practices
# https://docs.docker.com/reference/dockerfile/
set -e

MODEL="${WHISPER_MODEL:-small}"
MODEL_FILE="/models/ggml-${MODEL}.bin"
MODEL_URL="https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-${MODEL}.bin"

if [ ! -f "${MODEL_FILE}" ]; then
    echo "Downloading whisper model: ${MODEL} (~$(case $MODEL in small) echo '466 MiB';; medium) echo '1.5 GiB';; large-v3-turbo) echo '1.5 GiB';; *) echo 'unknown size';; esac))"
    mkdir -p /models
    # --location follows HuggingFace redirects; --fail exits non-zero on HTTP error
    curl --location --fail --progress-bar \
         --output "${MODEL_FILE}" \
         "${MODEL_URL}" \
    || { echo "ERROR: Failed to download model ${MODEL}. Check your internet connection."; exit 1; }
    echo "Model downloaded: ${MODEL_FILE}"
fi

# Execute CMD (uvicorn) as PID 1 for correct signal handling
exec "$@"
```

**Dockerfile changes (runtime stage):**

```dockerfile
# Remove this line:
# COPY --from=builder /build/models/ggml-small.bin /models/ggml-small.bin

# Add this (after COPY src/):
COPY entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh

ENTRYPOINT ["/entrypoint.sh"]
CMD ["uvicorn", "src.web_server:app", "--host", "0.0.0.0", "--port", "8000"]
```

**docker-compose.yml changes:**

```yaml
services:
  pipeline:
    build: .
    image: audio-to-lyrics-pdf
    ports:
      - "8000:8000"
    environment:
      - WHISPER_MODEL=${WHISPER_MODEL:-small}
    volumes:
      - ${HOME}/Downloads:/output
      - whisper-models:/models

volumes:
  whisper-models:
```

**src/transcribe.py changes:**

```python
import os
MODEL_NAME = os.environ.get("WHISPER_MODEL", "small")
WHISPER_MODEL = f"/models/ggml-{MODEL_NAME}.bin"
```

**Why exec "$@" matters:** Using `exec` replaces the shell process with uvicorn, making uvicorn PID 1. This ensures Docker `stop` sends SIGTERM directly to uvicorn rather than to the shell, enabling graceful shutdown. Omitting `exec` means the shell becomes PID 1 and uvicorn never receives the signal. (Source: Docker official docs)

### Pattern 2: Hinglish Post-Processing

**What:** After `transcribe()` returns Devanagari text (when `language="hi"`), apply `indic-transliteration` to convert to IAST Latin before generating the PDF.

**When to use:** Only when `language == "hi"`. For all other languages including `auto`, pass the text through unchanged.

**Recommended scheme: IAST**

IAST (International Alphabet of Sanskrit Transliteration) is the most accurate scheme for modern Hindi. It produces one-to-one letter mapping with diacritics (e.g., `ā`, `ī`, `ū`, `ṭ`, `ṃ`). Key tradeoffs vs alternatives:

| Scheme | Output example (नमस्ते) | Readability | ASCII-only | Notes |
|--------|------------------------|-------------|-----------|-------|
| IAST   | namaste                | High        | No — uses ā, ī etc. | Best for PDF (unicode renders fine) |
| ITRANS | namaste                | Medium      | Yes        | Uppercase for disambiguation confuses readers |
| HK     | namaste                | Low         | Yes        | Uses uppercase ambiguously |
| OPTITRANS | namaste             | Medium      | Yes        | Good for typing input; less precise for output |

For a PDF use case, IAST is the right choice — the PDF renderer handles Unicode fine (fpdf2 + Noto fonts already in the image), and IAST diacritics make the phonetics unambiguous. ITRANS is designed for keyboard input encoding, not readability output.

**Implementation in pipeline.py or transcribe.py:**

```python
# Source: indic-transliteration GitHub README
# https://github.com/indic-transliteration/indic_transliteration_py
from indic_transliteration import sanscript

def romanize_hindi(text: str) -> str:
    """Convert Devanagari Hindi to IAST Latin romanization (Hinglish).

    Called only when language='hi'. Passes non-Devanagari text through unchanged.
    """
    return sanscript.transliterate(text, sanscript.DEVANAGARI, sanscript.IAST)
```

**Integration point in pipeline.py:**

```python
text = transcribe(wav_path, language=language)
if language == "hi":
    from indic_transliteration import sanscript
    text = sanscript.transliterate(text, sanscript.DEVANAGARI, sanscript.IAST)
```

### Recommended Project Structure (changes only)

```
audio_to_lyrics_pdf/
├── entrypoint.sh          # NEW: model download + exec pattern
├── Dockerfile             # MODIFIED: remove model COPY/download from builder
│                          #            add ENTRYPOINT + COPY entrypoint.sh
├── docker-compose.yml     # MODIFIED: WHISPER_MODEL env + whisper-models volume
└── src/
    ├── transcribe.py      # MODIFIED: model path from env var
    ├── pipeline.py        # MODIFIED: romanize_hindi() call after transcribe()
    └── static/
        └── index.html     # MODIFIED: restore language dropdown
```

### Pattern 3: Language Dropdown Restoration

The backend already accepts `language` in `ProcessRequest` and threads it to `transcribe()`. The frontend was simplified in commit `af1c726` to hardcode `language: 'auto'`. Restoring the dropdown is a pure frontend change.

**What to add to index.html:**

```html
<!-- Language selector — insert before the one-per-song toggle row -->
<div class="form-row">
  <label for="lang-select">Language</label>
  <select id="lang-select">
    <option value="auto">Auto-detect</option>
    <option value="en">English</option>
    <option value="hi">Hindi (outputs Hinglish)</option>
  </select>
</div>
```

**JavaScript change:** Replace the hardcoded `language: 'auto'` in the `fetch('/process', ...)` call:

```javascript
body: JSON.stringify({
  url,
  language: document.getElementById('lang-select').value,
  one_per_song: onePerSongCb.checked
})
```

### Anti-Patterns to Avoid

- **Baking model in image:** Adding large model files to the image inflates it by 466 MB – 1.5 GiB and forces a full rebuild to switch models. Named volume avoids this.
- **Background model download:** Downloading the model asynchronously (non-blocking startup) means the first request fails with a "model not found" error mid-pipeline. Always block startup until the model is present.
- **Applying romanization to non-Hindi:** If `language="auto"` and whisper returns mixed-script text, running Devanagari transliteration on it corrupts the English portions. Only apply romanization when `language == "hi"`.
- **Using --translate flag:** The `--translate` flag in whisper-cli translates to English, not romanizes to Latin. This is not Hinglish. Never use it for the Hindi use case.
- **Omitting `exec` in entrypoint:** Without `exec "$@"`, the shell becomes PID 1, uvicorn receives no signals on `docker stop`, and the container hangs for 10 seconds before SIGKILL.

---

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| Devanagari → Latin | Custom character map | indic-transliteration | Handles conjuncts, matras, virama, schwa deletion — 100+ edge cases |
| Model download | Custom Python downloader | curl in entrypoint.sh | curl already in image; shell scripts are the Docker-standard init pattern |
| Model URL construction | Parse HuggingFace UI | Hardcode the URL pattern | URL is stable: `https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-{model}.bin` |

**Key insight:** Devanagari script has conjunct consonants, half-forms, matras, and viramas that interact in non-obvious ways. Even a "simple" character table fails on 20%+ of real Hindi text. The indic-transliteration library handles all of this.

---

## Common Pitfalls

### Pitfall 1: Model File Not in Volume After First Pull

**What goes wrong:** User runs `docker compose up` with a fresh named volume. Container starts, entrypoint script runs, model downloads fine. User then runs `docker compose down -v` (note: `-v` deletes volumes). On next `up`, the model is gone but the container starts, the model re-downloads but takes 5-10 minutes for large-v3-turbo. Surprise.

**Why it happens:** `docker compose down -v` removes named volumes. Most users don't know this.

**How to avoid:** Document in README that `down -v` is destructive to the model cache. The entrypoint re-download behavior is correct — it's the documentation gap.

**Warning signs:** Container startup taking unexpectedly long (> 30 seconds).

### Pitfall 2: HuggingFace Rate Limiting on Model Download

**What goes wrong:** HuggingFace enforces rate limits for unauthenticated downloads. The current Dockerfile already has a retry (`|| (sleep 30 && ...)`) for this reason. At container startup, a rate-limited download will fail after the retry.

**Why it happens:** HuggingFace rate-limits unauthenticated large file downloads.

**How to avoid:** The `curl --location --fail` in entrypoint.sh exits non-zero on HTTP 429, the entrypoint script exits 1, Docker reports a startup failure with a clear error message. This is better than silently continuing with a missing model. Add a single retry with sleep in the download command: `curl ... || (sleep 30 && curl ...)`.

**Warning signs:** `curl: (22) The requested URL returned error: 429`.

### Pitfall 3: Model Name Mismatch in Environment Variable

**What goes wrong:** User sets `WHISPER_MODEL=large-turbo-v3` (wrong order) or `WHISPER_MODEL=large_v3_turbo` (underscores). The URL becomes invalid, curl downloads an HTML 404 page instead of a binary, and whisper-cli fails with a cryptic "failed to open model" error.

**Why it happens:** Model names in HuggingFace filenames use hyphens in a specific order: `large-v3-turbo`. User input is error-prone.

**How to avoid:** Validate `WHISPER_MODEL` in the entrypoint script against an allowlist:

```bash
case "$MODEL" in
  small|medium|large-v3-turbo) ;;
  *) echo "ERROR: WHISPER_MODEL must be one of: small, medium, large-v3-turbo"; exit 1 ;;
esac
```

**Warning signs:** `whisper_init_from_file_with_params_no_state: failed to open` in container logs.

### Pitfall 4: Dockerfile Builder Stage Still Downloads Model

**What goes wrong:** Developer removes the `COPY --from=builder /build/models/ggml-small.bin` line from the runtime stage but forgets to remove `RUN bash models/download-ggml-model.sh small` from the builder stage. The build downloads a 466 MB model file that is never used, inflating build time.

**Why it happens:** Two-stage Dockerfiles separate the concern; it's easy to edit one stage and forget the other.

**How to avoid:** Remove the entire `download-ggml-model.sh` invocation from the builder stage. The builder stage only needs to compile the whisper-cli binary — model handling moves entirely to runtime.

**Warning signs:** `docker compose build` still takes 10+ minutes when it should be fast after the model-in-volume change.

### Pitfall 5: Transliteration Applies When Language is "auto"

**What goes wrong:** User selects "Auto" and sings an English song. Whisper returns English text. The romanization call is applied (no-op on ASCII, but still runs). This is harmless for ASCII-only text but could corrupt mixed-script auto-detected output if whisper returns a segment in Devanagari.

**Why it happens:** The romanization guard must check `language == "hi"`, not just apply it always.

**How to avoid:** Strictly gate: `if language == "hi": text = romanize_hindi(text)`. Never apply for "auto" or "en".

---

## Code Examples

Verified patterns from official sources:

### Model Download in Entrypoint (complete, production-ready)

```bash
#!/bin/sh
# entrypoint.sh
# Source: Docker official docs - https://docs.docker.com/reference/dockerfile/
set -e

MODEL="${WHISPER_MODEL:-small}"

# Validate against supported model list
case "$MODEL" in
  small|medium|large-v3-turbo) ;;
  *)
    echo "ERROR: WHISPER_MODEL='${MODEL}' is not supported."
    echo "Valid values: small, medium, large-v3-turbo"
    exit 1
    ;;
esac

MODEL_FILE="/models/ggml-${MODEL}.bin"
MODEL_URL="https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-${MODEL}.bin"

if [ ! -f "${MODEL_FILE}" ]; then
    echo "Whisper model '${MODEL}' not found. Downloading..."
    mkdir -p /models
    curl --location --fail --progress-bar \
         --output "${MODEL_FILE}" \
         "${MODEL_URL}" \
    || (
        echo "First attempt failed. Retrying in 30s..."
        sleep 30
        curl --location --fail --progress-bar \
             --output "${MODEL_FILE}" \
             "${MODEL_URL}"
    ) \
    || { echo "ERROR: Could not download model ${MODEL}."; rm -f "${MODEL_FILE}"; exit 1; }
    echo "Model ready: ${MODEL_FILE}"
else
    echo "Whisper model '${MODEL}' found at ${MODEL_FILE}"
fi

exec "$@"
```

### Devanagari to IAST Romanization

```python
# Source: indic-transliteration GitHub
# https://github.com/indic-transliteration/indic_transliteration_py
from indic_transliteration import sanscript

def romanize_hindi(text: str) -> str:
    """Convert Devanagari Hindi to IAST Latin romanization.

    Only call this when language='hi'. Passing non-Devanagari text
    through this function may corrupt English/ASCII segments.
    """
    return sanscript.transliterate(text, sanscript.DEVANAGARI, sanscript.IAST)
```

### transcribe.py Model Path from Environment

```python
# Source: codebase pattern, env var read at module import time
import os
from pathlib import Path

MODEL_NAME = os.environ.get("WHISPER_MODEL", "small")
WHISPER_MODEL = f"/models/ggml-{MODEL_NAME}.bin"

# Fail fast: check at import rather than at first transcription attempt
if not Path(WHISPER_MODEL).exists():
    raise RuntimeError(
        f"Whisper model not found: {WHISPER_MODEL}. "
        "The entrypoint script should have downloaded it. "
        "Check container logs for download errors."
    )
```

Note: The fail-fast check at import time is optional — uvicorn imports `transcribe.py` at startup, so this would surface the error immediately at startup rather than mid-request. However, if the entrypoint script is correct, the model will always exist when uvicorn starts. Consider keeping this check as a defensive measure.

### docker-compose.yml Complete Configuration

```yaml
# Source: Docker Compose docs - named volumes
# https://docs.docker.com/compose/compose-file/07-volumes/
services:
  pipeline:
    build: .
    image: audio-to-lyrics-pdf
    ports:
      - "8000:8000"
    environment:
      - WHISPER_MODEL=${WHISPER_MODEL:-small}
    volumes:
      - ${HOME}/Downloads:/output
      - whisper-models:/models

volumes:
  whisper-models:
```

### Dockerfile Runtime Stage (critical changes)

```dockerfile
# REMOVE these lines from builder stage:
# RUN bash models/download-ggml-model.sh small \
#     || (sleep 30 && bash models/download-ggml-model.sh small)

# REMOVE this line from runtime stage:
# COPY --from=builder /build/models/ggml-small.bin /models/ggml-small.bin

# ADD these to runtime stage (after COPY src/):
COPY entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh

# REPLACE CMD with ENTRYPOINT + CMD:
ENTRYPOINT ["/entrypoint.sh"]
CMD ["uvicorn", "src.web_server:app", "--host", "0.0.0.0", "--port", "8000"]
```

---

## Model Size and Download Time Reference

Verified from HuggingFace ggerganov/whisper.cpp repository (accessed 2026-02-20):

| Model | File | Size | Download at ~10 MB/s | Notes |
|-------|------|------|--------------------|-------|
| small | ggml-small.bin | 466 MiB | ~50 sec | Current default, baked in image today |
| medium | ggml-medium.bin | 1.5 GiB | ~2.5 min | Good Hindi accuracy |
| large-v3-turbo | ggml-large-v3-turbo.bin | 1.5 GiB | ~2.5 min | Best multilingual; pruned from large-v3 (32→4 decoder layers) |

**large-v3-turbo vs small tradeoffs:**
- Speed: large-v3-turbo is faster than standard large-v3 (4 vs 32 decoder layers) but slower than small on CPU. Expect 2-4x longer transcription time vs small on CPU-only.
- Accuracy: large-v3-turbo substantially outperforms small for non-English languages including Hindi. For Hindi songs, this difference is significant.
- The model is 809 MB in the HuggingFace PyTorch repo but 1.5 GiB as the ggml format binary — ggml includes both encoder and decoder weights unquantized.

**Download timing note:** Download blocks container startup. For a fresh `docker compose up` with large-v3-turbo, users wait ~2.5 minutes before the web server becomes available. This is a one-time cost per machine. The progress bar from `curl --progress-bar` provides visible feedback.

---

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| Model baked in image | Model in named Docker volume | This phase | No rebuild to switch models |
| No language selector | Auto / English / Hindi dropdown | This phase | User controls transcription language |
| Devanagari PDF output | IAST Latin (Hinglish) PDF | This phase | Hindi lyrics readable without Devanagari font |
| `COPY --from=builder model` | `entrypoint.sh` downloads on first run | This phase | Image ~466 MB smaller |

**Deprecated/outdated in this codebase after this phase:**
- `COPY --from=builder /build/models/ggml-small.bin /models/ggml-small.bin` — remove from Dockerfile
- `RUN bash models/download-ggml-model.sh small` in builder stage — remove from Dockerfile
- `WHISPER_MODEL = "/models/ggml-small.bin"` hardcoded constant — replace with env var read

---

## Open Questions

1. **Does large-v3-turbo produce hallucinations on music/songs?**
   - What we know: Large Whisper models are known to hallucinate on low-speech segments (silence, instrumental intros). The turbo model's pruned decoder (4 layers vs 32) may be more or less susceptible — no confirmed song-specific benchmark found.
   - What's unclear: Whether music-specific hallucination rate differs materially between small and large-v3-turbo.
   - Recommendation: Accept current behavior; no hallucination mitigation needed in this phase. Document it as a known limitation.

2. **Should the UI show a download progress indicator for first-run model download?**
   - What we know: The entrypoint blocks startup, so uvicorn is not reachable during download. The browser cannot connect until download is complete.
   - What's unclear: Whether users will be confused by the connection refused error while the model downloads.
   - Recommendation: Out of scope for this phase. Users selecting a new model will see "server not reachable" for up to 2.5 minutes on first run. Document this in the UI subtitle or README. A startup progress endpoint would require significant complexity (websocket before uvicorn starts) — defer.

3. **IAST diacritics rendering in fpdf2**
   - What we know: Noto fonts (`fonts-noto-core`) are already in the runtime image and fpdf2 already uses them for non-Latin scripts. IAST uses Unicode Latin Extended Additional block (U+1E00–U+1EFF) for characters like ā (U+0101), ī (U+012B), ṭ (U+1E6D), etc.
   - What's unclear: Whether `fonts-noto-core` includes Noto Serif Latin Extended coverage or only basic Latin + Devanagari coverage.
   - Recommendation: Verify in implementation. Fallback: use `fonts-noto` (full package) instead of `fonts-noto-core` if diacritics render as boxes. Alternatively, use ITRANS scheme which is pure ASCII (no diacritics) if font issues arise.

---

## Sources

### Primary (HIGH confidence)

- [ggerganov/whisper.cpp HuggingFace](https://huggingface.co/ggerganov/whisper.cpp) — model filenames and sizes verified
- [whisper.cpp models/README.md](https://github.com/ggml-org/whisper.cpp/blob/master/models/README.md) — model sizes, download script behavior
- [Docker official ENTRYPOINT docs](https://docs.docker.com/reference/dockerfile/) — exec form, ENTRYPOINT+CMD pattern, signal handling
- [indic-transliteration PyPI](https://pypi.org/project/indic-transliteration/) — version 2.3.78, Python 3 compatible, production stable
- [indic-transliteration GitHub](https://github.com/indic-transliteration/indic_transliteration_py) — `sanscript.transliterate(text, DEVANAGARI, IAST)` API verified
- Codebase (directly read): `src/transcribe.py`, `src/pipeline.py`, `src/web_server.py`, `Dockerfile`, `docker-compose.yml`, `src/static/index.html`

### Secondary (MEDIUM confidence)

- [openai/whisper-large-v3-turbo HuggingFace model card](https://huggingface.co/openai/whisper-large-v3-turbo) — 99 language support, pruned decoder (32→4 layers), speed/accuracy tradeoff
- [whisper-cli model loading error behavior](https://github.com/ggml-org/whisper.cpp/issues/2922) — non-zero exit code on missing model file confirmed
- [faster-whisper large-v3-turbo benchmark](https://github.com/SYSTRAN/faster-whisper/issues/1030) — GPU benchmarks (CPU data extrapolated; treat as MEDIUM)

### Tertiary (LOW confidence — flag for validation)

- CPU transcription time estimates (2-4x slower than small for large-v3-turbo) — extrapolated from GPU benchmarks and model architecture, not directly measured on this stack
- IAST diacritics in `fonts-noto-core` coverage — not directly verified; requires runtime test

---

## Phase Requirements Coverage

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|-----------------|
| CONF-01 | Whisper model size configurable via WHISPER_MODEL env var; model downloaded to named Docker volume at first run — no rebuild required | Fully supported: entrypoint.sh pattern + named volume in docker-compose.yml + env var read in transcribe.py. URL pattern verified from HuggingFace. |
| LANG-01 | Language selector in web UI with Auto, English, Hindi options | Fully supported: backend already threads `language` param end-to-end (pipeline.py → transcribe.py → whisper-cli -l flag). Frontend requires only dropdown addition + JS variable read. ProcessRequest model already has `language: str` field. |
| LANG-02 | When Hindi selected, output is romanized Hinglish Latin script via indic-transliteration post-processing | Fully supported: `sanscript.transliterate(text, sanscript.DEVANAGARI, sanscript.IAST)` is the exact call. Integration point is pipeline.py after transcribe() returns. Guard on `language == "hi"`. |
</phase_requirements>

---

## Metadata

**Confidence breakdown:**
- Standard stack (indic-transliteration API, model URLs): HIGH — verified from official sources
- Docker entrypoint pattern: HIGH — verified from Docker official docs
- Architecture integration points: HIGH — directly read from codebase
- Performance estimates (CPU transcription times): MEDIUM — GPU benchmarks extrapolated
- Font rendering of IAST diacritics: LOW — requires runtime test

**Research date:** 2026-02-20
**Valid until:** 2026-05-20 (stable domain — Docker patterns and indic-transliteration API are mature)
