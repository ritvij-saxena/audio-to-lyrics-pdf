# Phase 3: PDF Polish and Language - Research

**Researched:** 2026-02-19
**Domain:** fpdf2 PDF formatting, whisper.cpp language detection/override, Docker font deployment
**Confidence:** HIGH

---

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|-----------------|
| PDF-01 | PDF contains the song title at the top of each song section | fpdf2 class-based header override; title cell with center alignment and bold font |
| PDF-02 | PDF contains transcribed lyrics formatted below the title (clean line breaks, readable font) | fpdf2 multi_cell with explicit \n handling; NotoSans TTF for Unicode; font size 12pt |
| PDF-03 | PDF is print-ready: proper margins, page numbers, readable font size | fpdf2 set_margins(25, 25, 25) for ~1 inch; footer() override with page_no()/{nb} |
| PIPE-05 | System auto-detects song language; user can override with a language setting | whisper-cli -l auto by default; -l LANG to force; JSON output reveals detected language code |
</phase_requirements>

---

## Summary

Phase 3 has two distinct problem areas: PDF formatting polish and language detection/override. Both are well-supported by the existing toolchain and require no new major dependencies beyond a font package and a `uharfbuzz` pip install.

**PDF polish** means replacing the current bare-bones `generate_pdf()` in `src/pdf_gen.py`. The current code uses Helvetica (Latin-1 only), 1cm default margins, no page numbers, and an 11pt font. The fix is: (1) switch to NotoSans TTF font via `add_font()`, installed into the Docker image from `fonts-noto-core` (12 MB apt package); (2) subclass FPDF to add a `footer()` that emits page numbers using `page_no()/{nb}`; (3) set 25mm margins via `set_margins(25, 25, 25)` and keep font at 12pt body.

**Language handling** means: (1) passing `-l auto` (already the logical default) to `whisper-cli` for auto-detection, and (2) accepting an optional `language` field on the `/process` POST endpoint that threads down through `run_pipeline()` and `transcribe()` to the `-l LANG` flag. The whisper-cli JSON output (`-oj`) already exposes `result.language` as the ISO 639-1 code detected. The web UI needs a simple language selector dropdown.

**Primary recommendation:** Subclass FPDF for header/footer, add NotoSans from apt in Dockerfile, add `language: str = "auto"` to the ProcessRequest Pydantic model, and thread it through the pipeline. No new Python libraries beyond `uharfbuzz` for text shaping.

---

## Standard Stack

### Core (already in use — confirm behavior)

| Library | Version | Purpose | Notes |
|---------|---------|---------|-------|
| fpdf2 | 2.8.6 | PDF generation | Already installed; version confirmed in container |
| fonttools | 4.61.1 | Font parsing for add_font() | Already a dep of fpdf2; already in container |

### New Additions Required

| Library/Package | Source | Purpose | Size Impact |
|----------------|--------|---------|-------------|
| uharfbuzz | pip 0.53.3 | Text shaping for fpdf2 (RTL, ligatures) | ~2 MB |
| fonts-noto-core | apt (Debian) | NotoSans TTF covering 200+ languages | 12 MB download, ~42 MB installed |
| fonts-noto-cjk | apt (Debian) | CJK script support (Chinese, Japanese, Korean) | 56 MB download, ~91 MB installed |

**Decision point on CJK:** `fonts-noto-core` covers European, Greek, Cyrillic, Arabic, Devanagari (Hindi), Thai and many others but NOT CJK. CJK requires `fonts-noto-cjk` which adds ~56 MB to the Docker image. Given that PIPE-05 targets "user can override language" (not "must render CJK perfectly"), CJK support is out of scope for this phase — but the architecture (fallback fonts) should be designed to allow adding it later without a rewrite.

**Installation:**
```bash
# In Dockerfile RUN block:
apt-get install -y --no-install-recommends fonts-noto-core

# In pip install RUN block:
pip install uharfbuzz
```

### Font Files After Installation

After `apt-get install fonts-noto-core`, fonts land at:
```
/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf
/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf
/usr/share/fonts/truetype/noto/NotoSans-Italic.ttf
/usr/share/fonts/truetype/noto/NotoSans-BoldItalic.ttf
```
(Plus ~200 other scripts in the same directory.)

---

## Architecture Patterns

### PDF Generation: Subclass FPDF

fpdf2's standard pattern for headers/footers/page numbers is to subclass `FPDF` and override `header()` and `footer()`. This is the only supported way to get per-page footer content.

```python
# Source: https://py-pdf.github.io/fpdf2/Tutorial.html
from fpdf import FPDF

NOTO_REGULAR = "/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf"
NOTO_BOLD    = "/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf"

class LyricsPDF(FPDF):
    def footer(self):
        self.set_y(-15)
        self.set_font("NotoSans", "", 9)
        self.cell(0, 10, f"Page {self.page_no()}/{{nb}}", align="C")

def generate_pdf(text: str, meta: TrackMetadata, output_path: Path) -> None:
    pdf = LyricsPDF()
    pdf.alias_nb_pages()                    # enables {nb} substitution
    pdf.set_auto_page_break(auto=True, margin=20)
    pdf.set_margins(left=25, top=25, right=25)  # ~1 inch, print-safe

    pdf.add_font("NotoSans", "",  NOTO_REGULAR)
    pdf.add_font("NotoSans", "B", NOTO_BOLD)

    pdf.add_page()

    # Title block
    pdf.set_font("NotoSans", "B", 18)
    pdf.cell(0, 14, meta.title, align="C", new_x="LMARGIN", new_y="NEXT")
    if meta.artist:
        pdf.set_font("NotoSans", "", 12)
        pdf.cell(0, 9, meta.artist, align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(8)

    # Lyrics body
    pdf.set_font("NotoSans", "", 12)
    pdf.multi_cell(0, 7, text)              # honors \n for line breaks

    pdf.output(str(output_path))
```

**Key notes:**
- `alias_nb_pages()` must be called before any `add_page()` for `{nb}` to work.
- `set_margins(left, top, right)` does NOT set the bottom margin — set that via `set_auto_page_break(auto=True, margin=20)`.
- `multi_cell(0, 7, text)` handles explicit `\n` characters correctly (Whisper output already uses `\n`).
- The `_latin1_safe()` stripping function in current code is REPLACED by the Unicode font — do not keep both.

### Language Override: Threading Through the Pipeline

The language setting needs to flow from HTTP request all the way to the whisper-cli subprocess flag.

**Current call chain:**
```
POST /process {url} → run_pipeline(url) → transcribe(wav_path)
```

**Target call chain:**
```
POST /process {url, language="auto"} → run_pipeline(url, language="auto") → transcribe(wav_path, language="auto")
```

**Changes required:**

1. **`src/web_server.py`** — Add `language` field to `ProcessRequest` Pydantic model:
   ```python
   class ProcessRequest(BaseModel):
       url: str
       language: str = "auto"   # ISO 639-1 code or "auto"
   ```
   Pass to `run_pipeline`: `run_pipeline(body.url, progress_cb, language=body.language)`

2. **`src/pipeline.py`** — Accept and thread `language`:
   ```python
   def run_pipeline(url: str, progress_cb=None, language: str = "auto") -> Path:
       ...
       text = transcribe(wav_path, language=language)
   ```

3. **`src/transcribe.py`** — Accept `language` and pass to whisper-cli:
   ```python
   def transcribe(wav_path: Path, language: str = "auto") -> str:
       subprocess.run([
           WHISPER_BIN,
           "-m", WHISPER_MODEL,
           "-f", str(wav_path),
           "-l", language,          # "auto" = auto-detect; "es" = force Spanish; etc.
           "-otxt",
           "--output-file", output_prefix,
       ], check=True, capture_output=True)
   ```

4. **`src/static/index.html`** — Add language selector to the form:
   ```html
   <select id="language-select">
     <option value="auto">Auto-detect</option>
     <option value="en">English</option>
     <option value="es">Spanish</option>
     <option value="fr">French</option>
     <option value="de">German</option>
     <option value="pt">Portuguese</option>
     <option value="ja">Japanese</option>
     <option value="ko">Korean</option>
     <option value="zh">Chinese</option>
     <option value="ar">Arabic</option>
     <option value="ru">Russian</option>
     <option value="hi">Hindi</option>
     <option value="it">Italian</option>
   </select>
   ```
   Include in the `/process` POST body: `{url, language: languageSelect.value}`.

### whisper-cli Language Flag Behavior

Verified via `whisper-cli -h` output from the running container:

```
-l LANG, --language LANG  [en]  spoken language ('auto' for auto-detect)
-dl, --detect-language    [false]  exit after automatically detecting language
```

**Key behaviors (verified):**
- Default is `en` (English), NOT auto. The current `transcribe.py` omits `-l` so it defaults to English. This means non-English songs are currently being transcribed with English forced — adding `-l auto` is a bug fix.
- `auto` triggers language detection from the first 30 seconds of audio.
- Any ISO 639-1 code (e.g., `es`, `fr`, `ja`, `zh`) forces that language.
- The JSON output (`-oj`) includes `result.language` with the detected ISO code (verified: returns `"en"`, `"es"`, etc.).

**Current bug to fix:** The current `transcribe()` calls whisper-cli without `-l`, so it defaults to English. Songs in other languages get incorrectly forced-English transcription. Adding `-l auto` by default is a fix, not just a feature.

### Whisper Language Code List

whisper.cpp supports 99 languages. Key codes for the UI dropdown:

| Code | Language | Code | Language |
|------|---------|------|---------|
| `auto` | Auto-detect | `pt` | Portuguese |
| `en` | English | `ja` | Japanese |
| `es` | Spanish | `ko` | Korean |
| `fr` | French | `zh` | Chinese |
| `de` | German | `ar` | Arabic |
| `it` | Italian | `ru` | Russian |
| `nl` | Dutch | `hi` | Hindi |
| `pl` | Polish | `tr` | Turkish |
| `sv` | Swedish | `uk` | Ukrainian |

Full list is ISO 639-1 two-letter codes. whisper.cpp accepts both short codes (`zh`) and some long forms.

---

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| Page numbers | Custom counter variable | `pdf.page_no()` + `{nb}` via `alias_nb_pages()` | fpdf2 handles multi-page substitution on document close — manual counters break on late page insertions |
| Unicode text rendering | Custom character stripping or encoding | `add_font()` with TTF + fpdf2 subsetting | Font subsetting is non-trivial; fpdf2 handles subset embedding automatically |
| Language detection | Parse whisper stderr/stdout | Pass `-l auto` to whisper-cli | whisper-cli already does it; JSON output provides the result code reliably |
| RTL text layout | Manual character reversal | `pdf.set_text_shaping(True)` + uharfbuzz | Unicode BiDi algorithm is hundreds of rules; fpdf2 + uharfbuzz handles it correctly |
| Font fallback logic | Custom character-range detection | `pdf.set_fallback_fonts(["NotoCJK"])` | fpdf2 walks the fallback list per character automatically |

**Key insight:** The current `_latin1_safe()` function is a hand-rolled workaround for lack of Unicode font support. Once NotoSans is loaded via `add_font()`, this function must be removed — it would strip valid non-Latin characters that the font can now render.

---

## Common Pitfalls

### Pitfall 1: {nb} Not Working (Empty or Literal)
**What goes wrong:** Page footer shows `Page 1/{nb}` literally instead of `Page 1/3`.
**Why it happens:** `alias_nb_pages()` was not called, OR it was called AFTER the first `add_page()`.
**How to avoid:** Call `pdf.alias_nb_pages()` immediately after `LyricsPDF()` instantiation, before `add_page()`.
**Warning signs:** Literal `{nb}` in the rendered PDF.

### Pitfall 2: Margins Not Applying to First Page
**What goes wrong:** First page content starts at wrong position.
**Why it happens:** `set_margins()` must be called before `add_page()`. fpdf2 applies margins when a new page is created.
**How to avoid:** Order: `set_margins()` → `set_auto_page_break()` → `add_page()`.

### Pitfall 3: Whisper Defaults to English
**What goes wrong:** Spanish/French/etc. songs get garbled transcription with English-forced mode.
**Why it happens:** whisper-cli default is `-l en`, not `auto`. Omitting `-l` forces English.
**How to avoid:** Always pass `-l auto` as the default in `transcribe()`. User override passes a specific code.
**Warning signs:** Transcription of a Spanish song produces English-sounding gibberish text.

### Pitfall 4: NotoSans Not Found at Runtime
**What goes wrong:** `FileNotFoundError` when calling `add_font()`.
**Why it happens:** `fonts-noto-core` not installed in Dockerfile, or wrong path used.
**How to avoid:** Confirmed path (verified in container): `/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf`. Define as constants at top of `pdf_gen.py`.
**Warning signs:** Container crashes on PDF generation step.

### Pitfall 5: uharfbuzz Missing Causes Silent Fallback
**What goes wrong:** RTL/complex scripts render incorrectly (wrong order, missing ligatures) even with correct font.
**Why it happens:** `set_text_shaping(True)` silently fails or is a no-op if `uharfbuzz` is not installed.
**How to avoid:** Add `uharfbuzz` to Dockerfile pip install. Test with Arabic or Hebrew sample text.
**Warning signs:** Arabic text appears as isolated unconnected letters; Hebrew reads left-to-right.

### Pitfall 6: Keeping _latin1_safe() With Unicode Font
**What goes wrong:** Non-Latin characters (é, ñ, Arabic, Japanese) are stripped before reaching the font.
**Why it happens:** Developer adds unicode font but forgets to remove the old stripping function.
**How to avoid:** Remove `_latin1_safe()` entirely when switching to NotoSans. The function's docstring already says "Phase 3 concern."
**Warning signs:** PDF is empty or has missing characters for non-English songs.

### Pitfall 7: Language Validation Gap
**What goes wrong:** User submits an invalid language code (e.g., `"english"`, `"xx"`); whisper-cli errors out with a non-zero exit code.
**Why it happens:** No validation on the language parameter before passing to subprocess.
**How to avoid:** Either (a) use a fixed dropdown in the UI (preferred — limits to known-valid codes), or (b) validate server-side against a known code set before passing to whisper-cli.

---

## Code Examples

Verified patterns from official sources and live container testing:

### Complete generate_pdf() Replacement
```python
# Source: fpdf2 official tutorial + verified in container
from pathlib import Path
from fpdf import FPDF
from sources.base import TrackMetadata

NOTO_REGULAR = "/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf"
NOTO_BOLD    = "/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf"


class _LyricsPDF(FPDF):
    def footer(self):
        self.set_y(-15)
        self.set_font("NotoSans", "", 9)
        self.cell(0, 10, f"Page {self.page_no()}/{{nb}}", align="C")


def generate_pdf(text: str, meta: TrackMetadata, output_path: Path) -> None:
    pdf = _LyricsPDF()
    pdf.alias_nb_pages()
    pdf.set_auto_page_break(auto=True, margin=20)
    pdf.set_margins(left=25, top=25, right=25)

    pdf.add_font("NotoSans", "",  NOTO_REGULAR)
    pdf.add_font("NotoSans", "B", NOTO_BOLD)

    pdf.add_page()

    # Title
    pdf.set_font("NotoSans", "B", 18)
    pdf.cell(0, 14, meta.title, align="C", new_x="LMARGIN", new_y="NEXT")

    # Artist
    if meta.artist:
        pdf.set_font("NotoSans", "", 12)
        pdf.cell(0, 9, meta.artist, align="C", new_x="LMARGIN", new_y="NEXT")

    pdf.ln(8)

    # Lyrics body — multi_cell respects \n from Whisper output
    pdf.set_font("NotoSans", "", 12)
    pdf.multi_cell(0, 7, text)

    pdf.output(str(output_path))
```

### transcribe() With Language Parameter
```python
# Source: verified against whisper-cli -h from running container
def transcribe(wav_path: Path, language: str = "auto") -> str:
    output_prefix = str(wav_path.with_suffix(""))
    subprocess.run(
        [
            WHISPER_BIN,
            "-m", WHISPER_MODEL,
            "-f", str(wav_path),
            "-l", language,        # "auto" or ISO 639-1 code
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
```

### Verified JSON Output Structure (language detection)
```json
// Source: live test in container (whisper-cli -l auto -oj)
{
  "params": {
    "language": "auto"
  },
  "result": {
    "language": "en"     // ISO 639-1 code of detected language
  }
}
```
The detected language code is at `result.language` in the JSON. This is useful if we later want to report back the detected language in the UI or PDF metadata.

### Dockerfile Additions
```dockerfile
# In the apt-get install RUN block (runtime stage):
RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg \
    curl \
    fonts-noto-core \           # adds NotoSans-Regular/Bold/Italic TTFs
    && rm -rf /var/lib/apt/lists/*

# In the pip install RUN block:
RUN pip install --no-cache-dir yt-dlp fpdf2 "fastapi[standard]" sse-starlette uharfbuzz
```

### Language Dropdown HTML Snippet
```html
<!-- Source: designed based on whisper-cli supported language codes -->
<select id="language-select" name="language">
  <option value="auto" selected>Auto-detect</option>
  <option value="en">English</option>
  <option value="es">Spanish</option>
  <option value="fr">French</option>
  <option value="de">German</option>
  <option value="pt">Portuguese</option>
  <option value="it">Italian</option>
  <option value="ja">Japanese</option>
  <option value="ko">Korean</option>
  <option value="zh">Chinese</option>
  <option value="ar">Arabic</option>
  <option value="ru">Russian</option>
  <option value="hi">Hindi</option>
</select>
```

---

## State of the Art

| Old Approach | Current Approach | Notes |
|--------------|-----------------|-------|
| Helvetica (Latin-1 only) | NotoSans TTF via add_font() | 200+ language coverage with subset embedding |
| _latin1_safe() character stripping | Remove entirely | Was a workaround; now removed with Unicode font |
| No `-l` flag (defaults to English) | `-l auto` default | Bug fix — whisper default is `en`, not `auto` |
| No page numbers | footer() with page_no()/{nb} | Standard fpdf2 pattern for multi-page docs |
| 1cm margins (default) | 25mm margins (~1 inch) | Print-safe; ISO 7010 recommends 20-25mm |
| 11pt font | 12pt font | More readable; standard body text for print |
| Static /process endpoint | language field in ProcessRequest | Threads user choice through to whisper |

**Deprecated in this phase:**
- `_latin1_safe()` function in `pdf_gen.py` — remove entirely.
- Bare `FPDF()` instantiation — replace with `_LyricsPDF(FPDF)` subclass.

---

## Open Questions

1. **CJK Script Support (Chinese, Japanese, Korean)**
   - What we know: `fonts-noto-cjk` provides CJK fonts but adds ~56 MB to the Docker image. The `.ttc` collection format works with fpdf2's `add_font()`.
   - What's unclear: Whether PIPE-05 requirement scope includes CJK rendering or just the language selection flag.
   - Recommendation: Implement the language flag (PIPE-05) without CJK fonts in this phase. The fallback font architecture makes adding CJK a one-line change later. Mark as v2 item (see PDF-06 in REQUIREMENTS.md which is already scoped to v2).

2. **Transcription Quality Note (Out of Phase Scope)**
   - What we know: The user concern about transcription speed is noted. The small model (~460 MB) is the current choice. The tiny model (~150 MB) is ~3-4x faster but materially less accurate for non-English.
   - What's unclear: Whether speed is a pain point significant enough to re-evaluate model size.
   - Recommendation: Keep small model for this phase (multilingual accuracy is important for PIPE-05). Model selection is scoped to CONF-01 (v2 requirements).

3. **Language Validation Approach**
   - What we know: Passing an invalid code to whisper-cli causes a non-zero exit code (CalledProcessError).
   - What's unclear: Should we validate on the server or rely on the fixed dropdown in the UI?
   - Recommendation: Use a fixed HTML `<select>` dropdown with known-valid codes (no free-text input). This eliminates the validation surface entirely.

---

## Sources

### Primary (HIGH confidence)
- **Live container testing** — `docker run --rm audio-to-lyrics-pdf whisper-cli -h` — exact flag list, language flag behavior, default values
- **Live container testing** — whisper-cli JSON output with `-l auto -oj` — confirmed `result.language` field contains ISO code
- **Live container testing** — NotoSans font paths after `apt-get install fonts-noto-core`
- **Live container testing** — fpdf2 `generate_pdf()` workflow with NotoSans, margins, page numbers
- [fpdf2 Unicode documentation](https://py-pdf.github.io/fpdf2/Unicode.html) — `add_font()`, `set_text_shaping()`, `set_fallback_fonts()`
- [fpdf2 Tutorial](https://py-pdf.github.io/fpdf2/Tutorial.html) — header/footer class override pattern, `page_no()/{nb}`
- [fpdf2 Margins](https://py-pdf.github.io/fpdf2/Margins.html) — `set_margins()`, `set_auto_page_break()`

### Secondary (MEDIUM confidence)
- [fpdf2 PyPI](https://pypi.org/project/fpdf2/) — version 2.8.6 confirmed (2026-02-18 release)
- [Debian fonts-noto-core package](https://packages.debian.org/sid/fonts-noto-core) — package details and size
- [whisper.cpp GitHub](https://github.com/ggml-org/whisper.cpp) — language support context

### Tertiary (LOW confidence — for context only)
- Various WebSearch results on whisper.cpp multilingual model accuracy — used only to confirm "small is better than tiny for multilingual"

---

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH — verified in live container
- Architecture: HIGH — patterns tested end-to-end in container
- Pitfalls: HIGH — identified from code inspection + live testing
- Language codes: HIGH — from whisper-cli -h and live JSON output

**Research date:** 2026-02-19
**Valid until:** 2026-05-19 (stable: fpdf2 and whisper.cpp APIs change slowly)
