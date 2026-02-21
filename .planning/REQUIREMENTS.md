# Requirements: Audio to Lyrics PDF

**Defined:** 2026-02-18
**Core Value:** Given a YouTube link, produce a formatted lyrics PDF — zero setup friction: git clone → docker compose up → done.

## v1 Requirements

### Pipeline

- [x] **PIPE-01**: User can paste a single YouTube song URL and receive a lyrics PDF
- [x] **PIPE-02**: Output is always one PDF by default — single song URL produces one PDF, playlist URL produces one combined PDF with all songs in order
- [x] **PIPE-03**: User can opt into one PDF per song (via flag or UI toggle) — only relevant for playlist input
- [x] **PIPE-04**: System shows real-time transcription progress during processing (not a silent hang)
- [x] **PIPE-05**: System auto-detects song language; user can override with a language setting

### Web UI

- [x] **UI-01**: User can access a local web UI served from Docker (paste URL, start processing, download PDF)
- [x] **UI-02**: User can opt into one-PDF-per-song mode in web UI (toggle, off by default)

### PDF Output

- [x] **PDF-01**: PDF contains the song title at the top of each song section
- [x] **PDF-02**: PDF contains transcribed lyrics formatted below the title (clean line breaks, readable font)
- [x] **PDF-03**: PDF is print-ready: proper margins, page numbers, readable font size
- [x] **PDF-04**: Combined playlist PDF includes all songs in playlist order with clear section dividers between songs

### Setup & Architecture

- [x] **SETUP-01**: Tool runs entirely via Docker — git clone + docker compose up produces a working local tool with no other host dependencies
- [x] **SETUP-02**: CLAUDE.md provides complete, step-by-step setup instructions sufficient for an AI agent (Claude) to set up the project from scratch
- [x] **ARCH-01**: Audio source input is abstracted via a plugin architecture — YouTube is implemented as one source plugin; the interface supports adding local audio files and other platforms later

## v1.1 Requirements (Phase 5)

### Configuration

- [x] **CONF-01**: Whisper model size is configurable via environment variable (small / medium / large-v3-turbo); model is downloaded to a named Docker volume at first run — no rebuild required to switch models

### Language & Transliteration

- [ ] **LANG-01**: Language selector is available in the web UI with at minimum Auto, English, and Hindi options — user can force transcription language per song
- [ ] **LANG-02**: When Hindi is selected, output is romanized (Hinglish) Latin script rather than Devanagari — implemented via indic-transliteration post-processing

## v2 Requirements

### Access

- **ACCESS-01**: CLI interface via docker run — power users can process a URL from the command line without the web UI
- **ACCESS-02**: Local audio file input — process a local .mp3/.wav/.m4a file as an alternative to a URL (first non-YouTube source plugin)

### PDF Enhancements

- **PDF-05**: Album art / YouTube thumbnail embedded on cover or song section header
- **PDF-06**: Unicode / multi-language font support for non-Latin scripts (Arabic, Chinese, Japanese, etc.)

## Out of Scope

| Feature | Reason |
|---------|--------|
| External lyrics API (Genius, AZLyrics) | Whisper-only keeps it simple — no API keys, works for any song |
| Cloud / SaaS hosting | Local-only tool by design |
| Mobile app | Docker/web-first; mobile is a separate product |
| Live stream / real-time audio | Fundamentally different pipeline, not a lyrics use case |
| User accounts / processing history | Single-user local tool, no auth needed |
| Verse/chorus labeling (LLM) | High complexity, LLM cost; defer post-v1 validation |
| Concurrent multi-user support | Local tool, single-user scope |

## Traceability

Which phases cover which requirements. Updated during roadmap creation.

| Requirement | Phase | Status |
|-------------|-------|--------|
| PIPE-01 | Phase 1 | Complete |
| PIPE-02 | Phase 4 | Complete |
| PIPE-03 | Phase 4 | Complete |
| PIPE-04 | Phase 2 | Complete |
| PIPE-05 | Phase 3 | Complete |
| UI-01 | Phase 2 | Complete |
| UI-02 | Phase 4 | Complete |
| PDF-01 | Phase 3 | Complete |
| PDF-02 | Phase 3 | Complete |
| PDF-03 | Phase 3 | Complete |
| PDF-04 | Phase 4 | Complete |
| SETUP-01 | Phase 1 | Complete |
| SETUP-02 | Phase 1 | Complete |
| ARCH-01 | Phase 1 | Complete |
| CONF-01 | Phase 5 | Planned |
| LANG-01 | Phase 5 | Planned |
| LANG-02 | Phase 5 | Planned |

**Coverage:**
- v1 requirements: 14 total, mapped: 14
- v1.1 requirements: 3 total, mapped: 3
- Unmapped: 0

---
*Requirements defined: 2026-02-18*
*Last updated: 2026-02-20 after Phase 3 Plan 02 completion (PIPE-05 marked complete)*
