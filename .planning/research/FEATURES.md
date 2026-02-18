# Feature Landscape: YouTube Audio-to-Lyrics PDF Tool

**Domain:** Self-contained transcription and document generation tool
**Researched:** 2026-02-18
**Confidence:** HIGH (features are well-established in music/transcription tools)

## Table Stakes

Features users expect. Missing = product feels incomplete.

| Feature | Why Expected | Complexity | Notes |
|---------|--------------|------------|-------|
| **YouTube URL Input** | Core use case. User pastes link, tool works. | Low | yt-dlp handles validation; UI validates format. |
| **Audio Download** | Can't transcribe without audio. | Low | yt-dlp is production-ready. Handles playlists, quality selection, caching. |
| **Transcription to Text** | Core use case. Lyrics are the output. | Low | whisper.cpp API is simple: pass audio file, get text back. |
| **PDF Output** | Deliverable must be readable/printable. | Medium | ReportLab handles layout; styling is non-trivial. |
| **Formatted Lyrics** | Raw text ≠ music lyrics PDF. Need structure (verse/chorus/bridge). | Medium | Whisper doesn't identify sections—parse manually or prompt via AI. See pitfalls. |
| **Song Metadata** | Title, artist, album art. Users expect this. | Low | YouTube metadata + ID3 tags from yt-dlp. |
| **Printable Output** | PDF should look good on paper (11x8.5", margins, font sizing). | Low | ReportLab handles margins; test on A4/Letter. |
| **Error Handling** | Tool shouldn't crash on invalid URLs or corrupted audio. | Medium | Validate input, graceful fallbacks (no album art → continue). |
| **Local Execution** | "Zero host dependencies" = runs in Docker. | Medium | Docker Compose simplifies setup; volumes handle persistence. |

## Differentiators

Features that set product apart. Not expected, but valued.

| Feature | Value Proposition | Complexity | Notes |
|---------|-------------------|------------|-------|
| **Album Art Embedded in PDF** | Aesthetic polish. Albums have iconic art; users want to print it. | Low | Pillow resizes, ReportLab embeds. Adds ~100KB per PDF. |
| **Verse/Chorus/Bridge Labels** | Professional-looking sheet music format. Whisper doesn't output this. | High | Requires post-processing (heuristic detection or prompt LLM). See pitfalls—defer to Phase 4. |
| **Playlist Batch Processing** | Download/transcribe entire playlist in one go. | Medium | yt-dlp supports playlists; orchestrate sequential or parallel (ThreadPoolExecutor). |
| **Lyrics Cleanup/Timestamps** | Whisper outputs raw text; lyrics PDFs often have [00:12] timestamp markers. | High | Post-processing via regex or LLM prompting. Deferred feature. |
| **Multiple Language Support** | Whisper handles 99 languages. Tool should leverage this. | Low | UI dropdown for language selection. Whisper parameter. |
| **CLI + Web UI** | Power users use CLI (`tool.py --url ... --output ...`); non-technical use web. | Low | Click library wraps core logic. Same pipeline, two interfaces. |
| **Shareable Links / PDF History** | Users remember what they've transcribed. | Medium | Session storage (temporary), no database needed. Deferred. |
| **Offline Mode** | No internet, still works (for local audio files). | Low | Abstract downloader; LocalFileDownloader in Phase 4. |

## Anti-Features

Features to explicitly NOT build.

| Anti-Feature | Why Avoid | What to Do Instead |
|--------------|-----------|-------------------|
| **Cloud Deployment (SaaS)** | Scope creep. Project is self-contained tool. Scaling, authentication, payment—not needed. | Document Docker Compose as "production-ready." Users deploy via Railway/Fly if they want cloud. |
| **Database (SQLite/Postgres)** | Unnecessary for stateless tool. Adds complexity, migration burden. | Use filesystem (cache dir) + in-memory session state. Purge cache periodically. |
| **User Authentication** | Local tool has one user (yourself). No multi-tenant. | Not applicable. Skip entirely. |
| **Real-Time Transcription Progress (WebSocket)** | Nice-to-have, adds complexity. Transcribe is fast (<5 min); polling or blocking is acceptable. | Simple progress endpoint (integer % done) polled every 1s. Simpler than WebSocket. |
| **Advanced NLP (Sentiment, Entity Recognition)** | Out of scope. Tool is transcription, not analysis. | Mention as future research; keep lyrics tool focused. |
| **Commercial Music License Compliance** | Legally murky. Tool is for personal use (educational/research). | Add disclaimer: "For personal/educational use only. Respect copyright." |
| **Integration with Spotify/Apple Music APIs** | Adds credential management, rate limits, complexity. | Start with YouTube only. Mention as Phase 4 plugin point. |

## Feature Dependencies

```
Core Pipeline:
  Input Validation → YouTube Download → Audio Extraction → Transcription → PDF Generation → Output

Detail Dependencies:
  YouTube Download
    ├─→ requires: yt-dlp config
    ├─→ produces: audio file + metadata

  Transcription
    ├─→ requires: audio file
    ├─→ optionally uses: language selection
    ├─→ produces: raw text transcript

  PDF Generation
    ├─→ requires: transcript + metadata
    ├─→ optionally uses: album art, formatting rules
    ├─→ produces: PDF file

Plugin Architecture (Phase 4):
  AbstractDownloader → [YouTubeDownloader, LocalFileDownloader, SpotifyDownloader?]
  AbstractTranscriber → [WhisperTranscriber, GoogleCloud?, ...]
  AbstractGenerator → [ReportLabGenerator, WeasyPrintGenerator]
  AbstractStorage → [FilesystemStorage, S3Storage?, ...]
```

## MVP Recommendation

**MVP must deliver:**
1. ✅ YouTube URL input (web UI or CLI)
2. ✅ Download audio via yt-dlp
3. ✅ Transcribe via whisper.cpp
4. ✅ Generate PDF with title, artist, lyrics
5. ✅ Album art (if available)
6. ✅ Docker Compose one-liner setup

**Explicitly NOT in MVP:**
- Verse/chorus labels (heuristic or LLM labeling—Phase 4)
- Timestamp markers [00:12] (Phase 4)
- Batch playlist processing (Phase 3)
- Multiple output formats (only PDF in MVP)
- Web UI polish (minimum viable design)
- Shareable links / history (Phase 5)
- CLI wrapper (Phase 3)

**Nice-to-have if time permits:**
- Album art embedding (+1-2 hours)
- Playlist processing (+3-4 hours, if parallelization is simple)
- Multi-language selector (+1 hour)

## Phased Feature Rollout

### Phase 1-2: MVP Foundation
- Single YouTube URL input
- Download + transcribe + PDF
- Docker containerization
- Basic error messages
- **Success metric:** Non-technical user pastes URL, gets PDF in < 5 minutes.

### Phase 2-3: Web UI Maturity
- File upload (local audio)
- Progress indicators (% transcribed)
- Download history (session-level)
- Better error messages with recovery hints
- Responsive design (mobile-friendly)
- **Success metric:** Users don't need terminal.

### Phase 3-4: Formatting & Polish
- Album art sizing optimization
- Custom font selection
- Verse/chorus detection (heuristic first)
- Timestamp preservation (if whisper supports it)
- PDF metadata (searchable text, embedded title)
- **Success metric:** PDFs look professional. Users want to print/share.

### Phase 4-5: Extensibility
- Plugin architecture (swappable downloaders/generators)
- CLI tool with options (`--language fr`, `--format epub`, etc.)
- Batch mode (playlists, local directories)
- Configuration file (`.lyrics.toml`)
- **Success metric:** Advanced users can fork and extend.

### Phase 5+: Distribution & Scale
- Pre-built Docker images (multi-arch: x86_64, ARM64)
- Helm chart for Kubernetes deployment
- GitHub releases with changelog
- Performance benchmarks (throughput, memory usage)
- **Success metric:** Tool is production-ready for teams.

## Feature Trade-offs

### Album Art: Include or Skip?

| Aspect | With Art | Without Art |
|--------|----------|------------|
| Visual appeal | High (iconic covers) | Lower (text-only) |
| File size | +100KB per PDF | Minimal |
| Complexity | Pillow resizing, ReportLab positioning | Skip entirely |
| Failure mode | Missing art = blank space (acceptable) | N/A |
| **Recommendation** | INCLUDE in MVP | If time-constrained, add Phase 2 |

Album art is low-effort (Pillow + ReportLab) and high-value. Include.

### Verse/Chorus Detection: ML or Heuristic?

| Approach | Method | Accuracy | Complexity | Cost |
|----------|--------|----------|------------|------|
| **LLM Prompting** | "Label sections" via Claude/ChatGPT API | 90%+ | Low code, medium API cost | $0.001-0.01 per song |
| **Heuristic** | Count blank lines, repeated patterns | 70-80% | Medium code, free | Free |
| **Manual** | User marks sections in UI | 100% | High UI code | User effort |
| **Skip MVP** | Raw lyrics only | N/A | N/A | Deferred |
| **Recommendation** | SKIP MVP, Phase 4 via LLM | — | — | **Deferred to Phase 4** |

Rationale: Verse/chorus labeling is nice-to-have. Heuristics are brittle. LLM is reliable but requires API integration (cost + credentials). Skip in MVP; add in Phase 4.

### Web vs. CLI: Build Both or One?

| Interface | Dev Time | MVP? | Phase? |
|-----------|----------|------|--------|
| **Web UI (FastAPI)** | 8-10 hours | YES | Phase 2 |
| **CLI (Click)** | 2-3 hours | NO | Phase 3 |
| **Desktop (Electron/Tauri)** | 20+ hours | NO | Phase 5+ |
| **Mobile (React Native)** | 30+ hours | NO | Not planned |

**Recommendation:** Web UI in MVP. CLI in Phase 3 (wraps same core logic). Desktop/mobile deferred indefinitely (scope creep risk).

---

## Success Metrics (By Phase)

| Metric | Phase 1 | Phase 2 | Phase 3 | Phase 4+ |
|--------|---------|---------|---------|----------|
| **Time to PDF** | < 10 min on CPU | < 5 min | < 2 min | < 1 min |
| **Error Recovery** | Fails with message | Suggests fixes | Prevents errors | Automatic fallbacks |
| **UI Usability** | CLI/compose only | Basic web UI | Responsive, polished | Customizable |
| **Extensibility** | Monolithic | Pluggable (docs) | Multiple generators | Plugin marketplace |

---

**Next Steps:**
- Phase 1: Validate yt-dlp + whisper.cpp integration time (estimate vs. reality)
- Phase 2: User testing with non-technical people (does web UI make sense?)
- Phase 3: PDF design review (does it look professional? Print well?)
- Phase 4: Research LLM integration for verse/chorus labeling (cost, latency)

*Features identified 2026-02-18. Research based on competitive analysis of music transcription tools (Genius, MusixMatch, Shazam)*
