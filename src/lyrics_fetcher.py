import os
import re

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
    if not title:
        return None

    genius_token = os.environ.get("GENIUS_TOKEN", "").strip()
    if genius_token:
        result = _fetch_lyricsgenius(title, artist, genius_token)
        if result:
            return result

    try:
        import syncedlyrics
        for query in _build_queries(title, artist):
            lrc = syncedlyrics.search(query, providers=["Musixmatch", "Genius"])
            if lrc:
                text = _process_lyrics(lrc)
                if text:
                    return text
    except Exception:
        pass
    return None


def _fetch_lyricsgenius(title: str, artist: str, token: str) -> str | None:
    try:
        import lyricsgenius
        genius = lyricsgenius.Genius(
            token,
            quiet=True,
            skip_non_songs=True,
            retries=1,
            timeout=10,
        )
        for query_artist in ([artist, ""] if artist else [""]):
            song = genius.search_song(title, query_artist)
            if song and song.lyrics:
                return _clean_lyricsgenius_output(song.lyrics)
    except Exception:
        pass
    return None


def _clean_lyricsgenius_output(text: str) -> str:
    text = re.sub(r"\[.*?\]", "\n", text)
    text = re.sub(r"\d+EmbedShare.*$", "", text, flags=re.DOTALL)
    text = re.sub(r"You might also like.*$", "", text, flags=re.DOTALL)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _build_queries(title: str, artist: str) -> list[str]:
    cleaned = title.replace("|", " ")
    cleaned = _YOUTUBE_NOISE.sub("", cleaned)
    cleaned = re.sub(r"\s{2,}", " ", cleaned).strip()

    words = cleaned.split()
    short = " ".join(words[:4]) if len(words) > 4 else cleaned
    core = cleaned.split(" - ")[0].strip() if " - " in cleaned else ""

    candidates = []
    if artist:
        candidates.append(f"{artist} {cleaned}")
        candidates.append(f"{artist} {short}")
    candidates.append(cleaned)
    candidates.append(short)
    if core and core != short:
        candidates.append(core)

    seen: set[str] = set()
    queries: list[str] = []
    for q in candidates:
        q = q.strip()
        if q and q not in seen:
            seen.add(q)
            queries.append(q)
    return queries


def _process_lyrics(raw: str) -> str:
    if re.search(r"^\[\d+:\d+\.\d+\]", raw, re.MULTILINE):
        return _lrc_to_plain(raw)
    else:
        return _clean_genius_plain(raw)


def _lrc_to_plain(lrc: str) -> str:
    lines = []
    for line in lrc.splitlines():
        clean = re.sub(r"^\[\d+:\d+\.\d+\]", "", line).strip()
        if clean and not re.match(r"^\[", clean):
            lines.append(clean)
    text = "\n".join(lines)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _clean_genius_plain(text: str) -> str:
    lines = text.splitlines()

    start = 0
    for i, line in enumerate(lines):
        if re.search(r"\bLyrics\b", line):
            start = i + 1
            break

    for i, line in enumerate(lines[start:], start):
        if line.strip() == "Read More":
            start = i + 1
            break
        if i > start + 6:
            break

    end = len(lines)
    for i, line in enumerate(lines[start:], start):
        stripped = line.strip()
        if (stripped == "You might also like"
                or re.match(r"^\d+Embed", stripped)
                or stripped == "Embed"):
            end = i
            break

    result_lines = []
    for line in lines[start:end]:
        clean = re.sub(r"^\[.*?\]\s*", "", line)
        result_lines.append(clean)

    text = "\n".join(result_lines)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()
