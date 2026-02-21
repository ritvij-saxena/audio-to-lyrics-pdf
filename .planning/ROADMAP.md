# Roadmap: Audio to Lyrics PDF

## Overview

Five phases from Docker foundation to multilingual lyrics tool. Phase 1 proves the download-transcribe-PDF pipeline runs reliably in Docker. Phase 2 wraps it in a browser-accessible UI with real-time progress feedback. Phase 3 makes the PDF output worth printing. Phase 4 extends the proven single-song pipeline to handle playlists. Phase 5 adds configurable Whisper model sizes and Hinglish romanization for Hindi songs.

## Phases

**Phase Numbering:**
- Integer phases (1, 2, 3): Planned milestone work
- Decimal phases (2.1, 2.2): Urgent insertions (marked with INSERTED)

Decimal phases appear between their surrounding integers in numeric order.

- [x] **Phase 1: Pipeline Foundation** - Docker environment + working download-transcribe-PDF pipeline for a single song
- [x] **Phase 2: Web UI and Progress** - Browser-accessible interface with real-time processing feedback and PDF download
- [x] **Phase 3: PDF Polish and Language** - Print-ready PDF output with clean formatting and language override support
- [x] **Phase 4: Playlist Support** - Batch processing of YouTube playlists with combined or per-song PDF output (completed 2026-02-20)
- [ ] **Phase 5: Model Config and Hinglish** - Configurable Whisper model via env var + volume, language selector restored, Hinglish romanization for Hindi songs

## Phase Details

### Phase 1: Pipeline Foundation
**Goal**: A single YouTube URL produces a PDF inside Docker — the full pipeline runs reliably end-to-end with zero host dependencies
**Depends on**: Nothing (first phase)
**Requirements**: SETUP-01, SETUP-02, ARCH-01, PIPE-01
**Success Criteria** (what must be TRUE):
  1. User runs `git clone` then `docker compose up` with no additional host-side installation steps
  2. User passes a single YouTube song URL and a PDF file appears in the output directory
  3. The whisper.cpp small model is bundled in the Docker image — first run does not trigger a multi-minute model download
  4. CLAUDE.md contains instructions sufficient for an AI agent to set up and run the project from scratch
  5. Source input is implemented as a plugin interface — YouTube is one plugin, not hardcoded logic
**Plans**: 4 plans

Plans:
- [x] 01-01-PLAN.md — Docker infrastructure: multi-stage Dockerfile + docker-compose.yml + run.sh
- [x] 01-02-PLAN.md — Python pipeline: AudioSource ABC + YouTubeSource + transcribe + pdf_gen + main.py
- [x] 01-03-PLAN.md — CLAUDE.md: complete setup and extension guide
- [x] 01-04-PLAN.md — End-to-end verification: build image and human-confirm PDF output

### Phase 2: Web UI and Progress
**Goal**: Non-technical users can process a YouTube URL entirely in the browser — paste, wait, download — with visible progress during transcription
**Depends on**: Phase 1
**Requirements**: UI-01, PIPE-04
**Success Criteria** (what must be TRUE):
  1. User opens a browser to localhost, pastes a YouTube URL, and clicks a button to start processing
  2. A progress indicator updates during transcription — the page does not appear frozen or unresponsive
  3. When processing completes, the user can download the PDF directly from the browser
  4. If the URL is invalid or processing fails, the user sees a readable error message (not a stack trace or silent hang)
**Plans**: 5 plans

Plans:
- [x] 02-01-PLAN.md — Pipeline extraction: shared src/pipeline.py + LOCKED underscore filename fix
- [x] 02-02-PLAN.md — Web server: FastAPI app with SSE streaming, /process, /stream, /download routes
- [x] 02-03-PLAN.md — Frontend: single-page index.html with URL input, step progress, and PDF download
- [x] 02-04-PLAN.md — Docker infrastructure: ENTRYPOINT removal, CMD uvicorn, ports, run.sh entrypoint override
- [x] 02-05-PLAN.md — End-to-end verification: build image and human-confirm full web UI flow

### Phase 3: PDF Polish and Language
**Goal**: The generated PDF is clean enough to print and hand to someone — properly formatted, readable, and correct for the song's language
**Depends on**: Phase 2
**Requirements**: PDF-01, PDF-02, PDF-03, PIPE-05
**Success Criteria** (what must be TRUE):
  1. The PDF shows the song title prominently at the top of each song section
  2. Lyrics are formatted with clean line breaks and a readable font — not a wall of raw text
  3. The PDF is print-ready: proper margins, page numbers, font size appropriate for reading on paper
  4. Whisper auto-detects the song language; user can override the language via a UI setting
**Plans**: 3 plans

Plans:
- [x] 03-01-PLAN.md — PDF polish: NotoSans font, 25mm margins, page numbers, remove _latin1_safe()
- [x] 03-02-PLAN.md — Language threading: -l auto bug fix + language dropdown in web UI
- [x] 03-03-PLAN.md — End-to-end verification: rebuild image and human-confirm PDF and language flow

### Phase 4: Playlist Support
**Goal**: Users can paste a YouTube playlist URL and receive a single combined PDF (or one-per-song, by choice) — the same zero-friction experience as single songs
**Depends on**: Phase 3
**Requirements**: PIPE-02, PIPE-03, UI-02, PDF-04
**Success Criteria** (what must be TRUE):
  1. User pastes a YouTube playlist URL and receives one combined PDF containing all songs in playlist order
  2. The combined PDF has clear section dividers between songs so individual tracks are easy to find
  3. User can toggle one-PDF-per-song mode in the web UI and download individual PDFs instead of a combined one
  4. The UI clearly communicates that playlist processing takes longer than a single song — users are not left waiting with no feedback
**Plans**: 5 plans

Plans:
- [x] 04-01-PLAN.md — Playlist pipeline backend: YouTubeSource playlist detection + generate_combined_pdf + run_playlist_pipeline
- [x] 04-02-PLAN.md — Web server routing: playlist/single dispatch, /download-zip, SSE keepalive
- [x] 04-03-PLAN.md — Frontend UI: English notice, one-per-song checkbox, flexible SSE progress, zip download
- [x] 04-05-PLAN.md — Launcher scripts: start.command (macOS) + start.bat (Windows)
- [x] 04-04-PLAN.md — End-to-end verification: rebuild image and human-confirm all playlist + regression flows

### Phase 5: Model Config and Hinglish
**Goal**: Users can select a larger Whisper model for better accuracy (especially for non-English songs) and get Hindi lyrics in readable Hinglish (romanized Latin script) rather than Devanagari
**Depends on**: Phase 4
**Requirements**: CONF-01, LANG-01, LANG-02
**Success Criteria** (what must be TRUE):
  1. User sets WHISPER_MODEL=large-v3-turbo in docker-compose.yml and gets that model used — no Docker rebuild required
  2. The model is downloaded once to a named Docker volume; subsequent starts reuse it instantly
  3. A language selector is available in the web UI with at minimum Auto, English, and Hindi options
  4. When Hindi is selected, the output PDF contains romanized Hinglish text (e.g. "pyaar", "dil") — not Devanagari
**Plans**: 3 plans

Plans:
- [ ] 05-01-PLAN.md — Docker infrastructure: entrypoint.sh model download + Dockerfile ENTRYPOINT + docker-compose.yml named volume + transcribe.py env var
- [ ] 05-02-PLAN.md — Language + Hinglish: language dropdown restored in index.html + romanize_hindi() in pipeline.py
- [ ] 05-03-PLAN.md — End-to-end verification: rebuild image and human-confirm model volume, language dropdown, Hinglish PDF

## Progress

**Execution Order:**
Phases execute in numeric order: 1 → 2 → 3 → 4 → 5

| Phase | Plans Complete | Status | Completed |
|-------|----------------|--------|-----------|
| 1. Pipeline Foundation | 4/4 | Complete | 2026-02-19 |
| 2. Web UI and Progress | 5/5 | Complete | 2026-02-19 |
| 3. PDF Polish and Language | 3/3 | Complete | 2026-02-19 |
| 4. Playlist Support | 5/5 | Complete | 2026-02-20 |
| 5. Model Config and Hinglish | 0/3 | Not started | - |
