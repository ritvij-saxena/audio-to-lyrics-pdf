# Audio to Lyrics PDF

## What This Is

A platform-independent, Docker-based tool that takes a YouTube URL (single song or playlist) and produces a clean, print-ready PDF containing each song's title and transcribed lyrics. Non-technical users interact via a local web UI served inside Docker; power users can use the CLI. The tool uses yt-dlp to download audio and whisper.cpp to transcribe lyrics — no external APIs or internet-dependent services beyond the download itself.

## Core Value

Given a YouTube link, produce a formatted lyrics PDF — zero setup friction for end users: `git clone` → `docker run` → done.

## Requirements

### Validated

(None yet — ship to validate)

### Active

- [ ] User can paste a YouTube song URL and receive a lyrics PDF
- [ ] User can paste a YouTube playlist URL and receive lyrics PDFs (individual or combined — user's choice)
- [ ] Web UI served locally via Docker (paste URL, select options, download PDF)
- [ ] CLI interface also available (docker run ... [URL])
- [ ] Audio downloaded via yt-dlp
- [ ] Lyrics transcribed from audio via whisper.cpp (medium model by default)
- [ ] Language auto-detected by Whisper, user can override via setting
- [ ] PDF is clean + print-ready: song title, well-formatted lyrics, good margins, readable font, page numbers
- [ ] Source abstraction layer so other input types (local audio, other platforms) can be added later
- [ ] Setup driven by CLAUDE.md / AI-agent-friendly docs — no manual dependency installation

### Out of Scope

- External lyrics API (Genius, AZLyrics, etc.) — Whisper-only for now; no API key management
- Mobile app — Docker/web-first
- Cloud hosting / SaaS — local-only tool
- Non-YouTube input sources in v1 — architecture supports it, implementation deferred

## Context

- Target users: non-technical people who use AI coding agents (Claude) to set up and run the tool
- Setup flow: user runs Claude on the repo, Claude reads CLAUDE.md and handles all dependency installation and configuration
- Docker provides platform independence (macOS, Windows, Linux) — no host dependency management
- yt-dlp is the standard tool for YouTube audio extraction; whisper.cpp is the C++ port of OpenAI Whisper, faster and lighter than Python Whisper
- Whisper model size: medium by default (good accuracy/speed balance); user can override via env var or config

## Constraints

- **Platform**: Must run identically on macOS, Windows, Linux — Docker is the primary mechanism
- **Dependencies**: yt-dlp and whisper.cpp must be bundled/installed inside Docker, not on host
- **AI Setup**: CLAUDE.md must be sufficient for an AI agent to set up the project from scratch
- **Offline transcription**: Whisper runs locally — no cloud API calls for transcription
- **Extensibility**: Source input layer must be abstracted from day one (even if only YouTube is implemented)

## Key Decisions

| Decision | Rationale | Outcome |
|----------|-----------|---------|
| Whisper only (no lyrics API) | Simpler, works for any song, no API keys | — Pending |
| Web UI over CLI-only | Non-technical users need GUI; CLI still available via Docker | — Pending |
| whisper.cpp over Python Whisper | Better performance in Docker, no Python dependency | — Pending |
| Docker as primary delivery | Zero host setup, platform-independent | — Pending |
| Plugin-ready source architecture | YouTube first, but extensible to local audio, other platforms | — Pending |
| Medium Whisper model default | Good accuracy/speed tradeoff; user-overridable | — Pending |

---
*Last updated: 2026-02-18 after initialization*
