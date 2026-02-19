# Phase 2: Web UI and Progress - Context

**Gathered:** 2026-02-19
**Status:** Ready for planning

<domain>
## Phase Boundary

Wrap the existing Phase 1 CLI pipeline in a browser-accessible web UI served from Docker. User pastes a YouTube URL, watches real-time progress during transcription, and downloads the resulting PDF — all from the browser. No new pipeline logic. No playlist support. No PDF formatting changes.

</domain>

<decisions>
## Implementation Decisions

### PDF Filename Formatting (LOCKED)
- PDF filenames use `_` instead of spaces (e.g., `Never_Gonna_Give_You_Up.pdf`)
- The displayed song title inside the PDF remains unchanged — only the filename is affected
- This applies to all PDF output, including the Phase 1 `run.sh` path

### Progress Feedback
- Show text-based step names during processing — no progress bar, no percentage
- Steps to display: "Downloading audio...", "Transcribing...", "Generating PDF..."
- No cancel button — processing runs to completion once started
- Time estimate and done-state copy: Claude's discretion

### PDF Delivery
- PDF delivery method (auto-download vs button): Claude's discretion
- After a PDF is ready, user can process another song — input resets to accept a new URL
- PDF is written to both: served via browser download AND saved to `~/Downloads` on the host (consistent with Phase 1 `run.sh` behavior)
- No persistence across browser sessions — PDF is ephemeral; if tab is closed and reopened, user must reprocess

### Error Presentation
- Two error detail levels: **user mode** (plain English — "Couldn't download that video. Check the URL and try again.") and **dev mode** (full technical error detail)
- How dev mode is activated: Claude's discretion (env var, URL param, or similar — must be invisible to non-technical users)
- After an error, the input stays filled with the URL so the user can edit and retry without retyping
- Error placement and retry button: Claude's discretion

### Page Layout & Visual Style
- All layout decisions (density, color scheme, state transitions, branding): Claude's discretion
- Constraint: must be clean and approachable for non-technical users

### Claude's Discretion
- Visual style, color scheme, layout proportions
- Whether to show a time estimate during progress
- Done-state copy and button label
- Auto-download vs explicit download button
- Error message placement and retry UI
- Dev mode activation mechanism

</decisions>

<specifics>
## Specific Ideas

- The primary users are non-technical — the UI should feel usable without any instructions
- "Process another" flow is important: processing one song per session is not enough

</specifics>

<deferred>
## Deferred Ideas

- None — discussion stayed within phase scope

</deferred>

---

*Phase: 02-web-ui-and-progress*
*Context gathered: 2026-02-19*
