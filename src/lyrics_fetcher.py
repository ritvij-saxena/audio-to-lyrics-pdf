import re

# YouTube video title noise — phrases that appear in music video titles
# but are not part of the actual song name.
_YOUTUBE_NOISE = re.compile(
    r"\b("
    r"Full Video Song|Full Video|Full Song|Full Album|Full Audio"
    r"|Official Music Video|Official Video|Official Audio|Official"
    r"|Lyric Video|Lyrics Video|Music Video|Audio Song|Video Song"
    r"|HD Video|4K Video|HD|4K|8K"
    r"|ft\.|feat\.|Feat\.|Ft\."
    r")\b",
    re.IGNORECASE,
)


def fetch_lyrics(title: str, artist: str = "") -> str | None:
    """Fetch lyrics from online sources (Musixmatch, Lrclib, Genius) via syncedlyrics.

    Tries progressively shorter/cleaner queries so noisy YouTube video titles
    (e.g. "T-Series Ullu Ka Pattha Full Video Song  Jagga Jasoos  Ranbir...")
    still find the right song.

    Returns plain-text lyrics string if found, None if not found or on any error.
    Caller should fall back to Whisper transcription when None is returned.
    """
    if not title:
        return None

    try:
        import syncedlyrics
        for query in _build_queries(title, artist):
            lrc = syncedlyrics.search(query, providers=["Musixmatch", "Lrclib", "Genius"])
            if lrc:
                text = _process_lyrics(lrc)
                if text:
                    return text
    except Exception:
        pass
    return None


def _build_queries(title: str, artist: str) -> list[str]:
    """Return a list of search queries, from most specific to shortest.

    YouTube video titles are noisy (e.g. "T-Series Ullu Ka Pattha Full Video Song
    Jagga Jasoos  Ranbir Katrina  Pritam Amitabh B Arijit Singh"). We try:
      1. artist + cleaned title  (noise words removed)
      2. artist + first 4 words of cleaned title  (movie/cast names stripped)
      3. first 4 words of cleaned title alone  (in case artist is a channel name)
    """
    # Step 1: strip YouTube noise phrases
    cleaned = _YOUTUBE_NOISE.sub("", title)
    # Step 2: collapse extra whitespace left by removals
    cleaned = re.sub(r"\s{2,}", " ", cleaned).strip()

    # First 4 words of the cleaned title — usually the actual song name
    words = cleaned.split()
    short = " ".join(words[:4]) if len(words) > 4 else cleaned

    candidates = []
    if artist:
        candidates.append(f"{artist} {cleaned}")   # artist + cleaned full title
        candidates.append(f"{artist} {short}")      # artist + short title
    candidates.append(cleaned)                      # cleaned full title alone
    candidates.append(short)                        # short title alone

    # Deduplicate while preserving order
    seen: set[str] = set()
    queries: list[str] = []
    for q in candidates:
        q = q.strip()
        if q and q not in seen:
            seen.add(q)
            queries.append(q)
    return queries


def _process_lyrics(raw: str) -> str:
    """Dispatch to the correct cleaner based on format.

    syncedlyrics returns LRC (timestamps) from Musixmatch/Lrclib, or
    plain text from Genius. Detect by presence of LRC timestamp pattern.
    """
    if re.search(r"^\[\d+:\d+\.\d+\]", raw, re.MULTILINE):
        return _lrc_to_plain(raw)
    else:
        return _clean_genius_plain(raw)


def _lrc_to_plain(lrc: str) -> str:
    """Strip LRC timestamps and metadata tags, return plain text.

    LRC format: [mm:ss.xx]Lyric line
    Metadata tags: [ti:title], [ar:artist], [offset:0], etc.
    """
    lines = []
    for line in lrc.splitlines():
        # Strip timestamp: [mm:ss.xx] or [mm:ss.xxx]
        clean = re.sub(r"^\[\d+:\d+\.\d+\]", "", line).strip()
        # Skip LRC metadata tags like [ti:title], [ar:artist], [offset:0]
        if clean and not re.match(r"^\[", clean):
            lines.append(clean)
    text = "\n".join(lines)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _clean_genius_plain(text: str) -> str:
    """Clean Genius plain-text lyrics: strip contributor header and embed footer.

    Genius page structure:
      N Contributors
      Translations / language list
      <Song Title> Lyrics        ← actual lyrics start here
      ...lyrics...
      You might also like        ← footer starts here
      NNNEmbed
    """
    lines = text.splitlines()

    # Find where actual lyrics start: first line ending with "Lyrics"
    start = 0
    for i, line in enumerate(lines):
        if re.search(r"\bLyrics\b", line):
            start = i + 1
            break

    # Skip optional description paragraph that ends with "Read More"
    for i, line in enumerate(lines[start:], start):
        if line.strip() == "Read More":
            start = i + 1
            break
        # Stop looking for "Read More" once we hit what looks like a lyric line
        # (description is typically a single long paragraph before a blank line)
        if i > start + 6:
            break

    # Find where footer begins: "You might also like" or "NNNEmbed"
    end = len(lines)
    for i, line in enumerate(lines[start:], start):
        stripped = line.strip()
        if (stripped == "You might also like"
                or re.match(r"^\d+Embed", stripped)
                or stripped == "Embed"):
            end = i
            break

    # Strip Genius section headers like [Verse 1], [Chorus] from lyric lines
    result_lines = []
    for line in lines[start:end]:
        clean = re.sub(r"^\[.*?\]\s*", "", line)
        result_lines.append(clean)

    text = "\n".join(result_lines)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()
