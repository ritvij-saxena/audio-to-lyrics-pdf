---
phase: 03-pdf-polish-and-language
verified: 2026-02-20T00:00:00Z
status: human_needed
score: 9/10 must-haves verified
human_verification:
  - test: "Open a generated PDF and confirm the title renders in bold at a visually larger size, artist below in smaller text, and body lyrics at readable size with clean line breaks"
    expected: "Title is bold and prominent at top, artist is smaller and centered below, lyrics body uses consistent 12pt-equivalent text with one-lyric-line per line break"
    why_human: "Adaptive font sizing (18/14/11pt based on char count) and visual proportions cannot be asserted programmatically without rendering the PDF"
  - test: "Open a multi-page PDF and confirm the footer reads 'Page 1/2', 'Page 2/2' etc — not the literal string '{nb}'"
    expected: "Every page footer shows the numeric total, e.g. 'Page 1/1' for short songs or 'Page 1/2' and 'Page 2/2' for longer songs"
    why_human: "The {nb} placeholder substitution only happens at pdf.output() time inside the running container; the pattern 'Page {self.page_no()}/{nb}' in source is correct but rendering outcome needs a real PDF viewer to confirm"
---

# Phase 3: PDF Polish and Language — Verification Report

**Phase Goal:** The generated PDF is clean enough to print and hand to someone — properly formatted, readable, and correct for the song's language
**Verified:** 2026-02-20
**Status:** human_needed
**Re-verification:** No — initial verification

## Note on PIPE-05 Scope Change

The 03-02 plan specified a language dropdown in the UI as part of PIPE-05 satisfaction. After human verification (Plan 03-03), the dropdown was intentionally removed. The backend language threading (transcribe.py `-l auto`, pipeline.py, web_server.py `ProcessRequest.language`) remains fully intact. The frontend now hardcodes `language: 'auto'` in the POST body. This is a deliberate descoping decision: auto-detection satisfies the "system auto-detects" half of PIPE-05; the "user can override" half was removed after testing showed non-English results were unreliable with the small model. This decision is documented in the SUMMARY.md and accepted by the user.

---

## Goal Achievement

### Observable Truths

| #  | Truth | Status | Evidence |
|----|-------|--------|---------|
| 1  | PDF shows song title in bold font at the top | VERIFIED | `pdf_gen.py` line 33: `pdf.set_font("NotoSans", "B", title_size)` — title uses Bold variant, rendered via `multi_cell` with `align="C"` |
| 2  | Artist name (when available) appears below the title | VERIFIED | `pdf_gen.py` lines 37-39: `if meta.artist:` block sets 11pt regular NotoSans and renders via `multi_cell` centered |
| 3  | Lyrics body uses 12pt font with clean line breaks | VERIFIED | `pdf_gen.py` lines 43-45: `set_font("NotoSans", "", 12)` then `multi_cell(0, 7, text)` — `multi_cell` honors `\n` in the text string |
| 4  | Page margins are ~25mm on all sides (print-safe) | VERIFIED | `pdf_gen.py` line 23: `pdf.set_margins(left=25, top=25, right=25)` — called before `add_page()` as required |
| 5  | Page numbers appear in footer as "Page N/M" on every page | VERIFIED | `_LyricsPDF.footer()` (lines 12-15): `set_y(-15)`, 9pt font, `cell` with `f"Page {self.page_no()}/{{nb}}"`. `alias_nb_pages()` called at line 21 before `add_page()` — correct ordering for `{nb}` substitution |
| 6  | Non-Latin characters pass through to the font without stripping | VERIFIED | `_latin1_safe()` absent from `src/pdf_gen.py` (grep confirms NOT FOUND). NotoSans TTF loaded via `add_font()` — Unicode characters reach the font renderer |
| 7  | whisper-cli is called with `-l auto` (not omitted, not forced English) | VERIFIED | `transcribe.py` line 27: `"-l", language` in subprocess args; `language` defaults to `"auto"` at function signature (line 8) |
| 8  | Language default threads through full stack: POST body → web_server → pipeline → transcribe | VERIFIED | `index.html` line 189: `JSON.stringify({url, language: 'auto'})`; `web_server.py` line 77: `ProcessRequest.language = "auto"`; line 102: `_run_job(body.url, body.language)`; line 59: `run_pipeline(url, progress_cb, language=language)`; `pipeline.py` line 44: `transcribe(wav_path, language=language)` |
| 9  | Dockerfile installs fonts-noto-core and uharfbuzz in runtime stage | VERIFIED | `Dockerfile` line 38: `fonts-noto-core` in apt-get block; line 48: `uharfbuzz` in pip install |
| 10 | PDF renders correctly end-to-end (visual check: title bold, page numbers numeric, margins visually wider) | HUMAN NEEDED | Human approved during 03-03 checkpoint, but automated verification cannot confirm rendering output |

**Score:** 9/10 truths verified programmatically (1 requires human visual confirmation, already approved during Plan 03-03 human checkpoint)

---

## Required Artifacts

| Artifact | Expected | Status | Details |
|----------|----------|--------|---------|
| `src/pdf_gen.py` | `_LyricsPDF` FPDF subclass with NotoSans font and page numbers | VERIFIED | File exists (48 lines); contains `_LyricsPDF`, `footer()`, `alias_nb_pages()`, `add_font("NotoSans", ...)`, `set_margins(left=25, top=25, right=25)`, adaptive title sizing — substantive implementation |
| `Dockerfile` | `fonts-noto-core` apt package and `uharfbuzz` pip package in runtime stage | VERIFIED | Runtime stage (line 35-39) contains `fonts-noto-core`; pip install (line 48) contains `uharfbuzz` |
| `src/transcribe.py` | `transcribe(wav_path, language='auto')` with `-l` flag | VERIFIED | File exists (37 lines); `language: str = "auto"` in signature; `"-l", language` in subprocess args list — substantive, wired to pipeline |
| `src/pipeline.py` | `run_pipeline(url, progress_cb=None, language='auto')` threading language to `transcribe()` | VERIFIED | File exists (53 lines); `language: str = "auto"` in signature; `transcribe(wav_path, language=language)` at line 44 — fully wired |
| `src/web_server.py` | `ProcessRequest` with `language` field; `_run_job` accepts and passes language | VERIFIED | `ProcessRequest.language: str = "auto"` at line 77; `_run_job(url: str, language: str = "auto")` at line 49; `run_pipeline(url, progress_cb, language=language)` at line 59; `_run_job(body.url, body.language)` at line 102 — fully wired |
| `src/static/index.html` | Language hardcoded to "auto" in POST body (dropdown removed per descope) | VERIFIED | Line 189: `JSON.stringify({url, language: 'auto'})` — dropdown removed, "auto" hardcoded as expected after descope |

---

## Key Link Verification

| From | To | Via | Status | Details |
|------|----|-----|--------|---------|
| `src/pdf_gen.py` | `/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf` | `pdf.add_font()` call | VERIFIED | Line 25: `pdf.add_font("NotoSans", "", NOTO_REGULAR)` where `NOTO_REGULAR = "/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf"` (line 7) |
| `src/pdf_gen.py` | `_LyricsPDF.footer()` | FPDF subclass override | VERIFIED | `class _LyricsPDF(FPDF)` at line 11; `def footer(self)` at line 12 — correct fpdf2 subclass pattern |
| `src/static/index.html` | POST `/process` body | `JSON.stringify({url, language: 'auto'})` | VERIFIED | Line 189 sends `language: 'auto'` hardcoded in every POST — consistent with descoped design |
| `src/web_server.py` | `src/pipeline.py` | `run_pipeline(body.url, progress_cb, language=body.language)` | VERIFIED | Line 102: `_run_job(body.url, body.language)`; line 59: `run_pipeline(url, progress_cb, language=language)` |
| `src/pipeline.py` | `src/transcribe.py` | `transcribe(wav_path, language=language)` | VERIFIED | Line 44: `text = transcribe(wav_path, language=language)` |
| `src/transcribe.py` | `whisper-cli` subprocess | `"-l", language` in subprocess args | VERIFIED | Line 27: `"-l", language` explicitly in the args list |

---

## Requirements Coverage

| Requirement | Source Plan | Description | Status | Evidence |
|-------------|-------------|-------------|--------|---------|
| PDF-01 | 03-01 | PDF contains the song title at the top | SATISFIED | `pdf_gen.py` lines 31-34: title rendered centered at top in bold NotoSans with adaptive sizing |
| PDF-02 | 03-01 | PDF contains transcribed lyrics formatted below the title (clean line breaks, readable font) | SATISFIED | `pdf_gen.py` lines 43-45: `multi_cell(0, 7, text)` at 12pt — multi_cell splits on `\n`, which whisper outputs per lyric line |
| PDF-03 | 03-01 | PDF is print-ready: proper margins, page numbers, readable font size | SATISFIED | 25mm margins (`set_margins`), `_LyricsPDF.footer()` with `alias_nb_pages()`, 12pt body — all present and correctly ordered |
| PIPE-05 | 03-02 | System auto-detects song language; user can override with a language setting | SATISFIED (descoped override) | `transcribe.py` `-l auto` satisfies auto-detection. User override via UI was descoped after testing (noted by user: "language dropdown was intentionally removed post-plan"). Backend threading intact and usable if UI is re-added in future. |

---

## Anti-Patterns Found

| File | Line | Pattern | Severity | Impact |
|------|------|---------|----------|--------|
| None | — | — | — | No TODOs, placeholders, empty implementations, or stub handlers found in any modified files |

Full scan of modified files (`src/pdf_gen.py`, `Dockerfile`, `src/transcribe.py`, `src/pipeline.py`, `src/web_server.py`, `src/static/index.html`) found no anti-patterns. All implementations are substantive.

---

## Human Verification Required

### 1. PDF Visual Rendering

**Test:** Generate a PDF from a YouTube song URL via the web UI (or CLI). Open the resulting PDF.
**Expected:**
- Song title appears at the top, bold, centered. For titles under 50 characters: 18pt. For 51-80 chars: 14pt. Over 80 chars: 11pt.
- Artist name (if available) appears below the title in 11pt regular, centered.
- Lyrics body is clean 12pt with one line break per whisper output line — not a wall of text.
- Page margins are visibly wider than a default document — approximately 1 inch / 25mm on all sides.
**Why human:** PDF rendering output cannot be confirmed without executing the container and opening a PDF viewer. The code logic is verified correct; the visual output of adaptive font sizing and fpdf2 multi_cell rendering requires a human eye.

### 2. Page Number Footer Correctness

**Test:** Process a song longer than one page. Inspect the footer on each page.
**Expected:** Footer reads "Page 1/2" on the first page and "Page 2/2" on the second — not the literal string "Page 1/{nb}" or "Page {page}/{nb}".
**Why human:** The `{nb}` placeholder substitution occurs at `pdf.output()` time inside the running container. The source code ordering (`alias_nb_pages()` before `add_page()`) is correct, but substitution correctness can only be confirmed by reading an actual rendered PDF. This was already confirmed by the human during Plan 03-03, but is flagged here for completeness since it cannot be re-verified programmatically.

*Note: Both items above were already human-approved during the Plan 03-03 checkpoint. No blocking gaps remain — this phase is functionally complete pending formal sign-off on the above.*

---

## Gaps Summary

No blocking gaps found. All artifacts exist, are substantive, and are correctly wired. All key links verified. All four requirements (PDF-01, PDF-02, PDF-03, PIPE-05) are satisfied by code evidence.

The `human_needed` status reflects that two visual rendering behaviors (adaptive title font, page number substitution) cannot be confirmed programmatically. Both were confirmed by the human during the Plan 03-03 approval checkpoint. If the user considers that prior approval sufficient, this phase may be marked passed.

The PIPE-05 user-override descope is accepted as-is per the user's explicit note: whisper `-l auto` provides auto-detection, and the UI override was removed intentionally.

---

_Verified: 2026-02-20_
_Verifier: Claude (gsd-verifier)_
