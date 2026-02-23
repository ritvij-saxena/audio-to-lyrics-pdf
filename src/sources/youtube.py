import subprocess
from pathlib import Path

import yt_dlp

from .base import AudioSource, TrackMetadata


def _safe_str(raw: str) -> str:
    """Keep only ASCII alphanumeric + space/hyphen/underscore.

    isascii() guard is required because str.isalnum() returns True for
    Devanagari and other Unicode letters, which NotoSans-Regular cannot render.
    """
    return "".join(c for c in raw if c.isascii() and (c.isalnum() or c in " -_")).strip()


def _meta_from_info(info: dict) -> TrackMetadata:
    """Build a sanitized TrackMetadata from a yt-dlp info dict."""
    title = info.get("title", "unknown") or "unknown"
    artist_raw = info.get("uploader", "") or ""
    return TrackMetadata(
        title=_safe_str(title) or "unknown",
        artist=_safe_str(artist_raw),
        duration_sec=int(info.get("duration", 0) or 0),
    )


class YouTubeSource(AudioSource):
    """Audio source plugin for YouTube URLs."""

    def validate_url(self, url: str) -> bool:
        return (
            "youtube.com/watch" in url
            or "youtu.be/" in url
            or "youtube.com/playlist" in url
        )

    def is_playlist(self, url: str) -> bool:
        """Return True if the URL is a YouTube playlist URL.

        Uses URL string matching — no yt-dlp API call needed.
        A URL with watch?v= is treated as a single video even if it has &list=
        (user copied URL while browsing a playlist; we process the video only).
        """
        return "youtube.com/playlist" in url

    def get_playlist_entries(self, url: str) -> list[dict]:
        """Return a list of entry dicts for each video in the playlist."""
        ydl_opts = {
            "quiet": True,
            "no_warnings": True,
            "extract_flat": "in_playlist",
        }
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=False)
        return list(info.get("entries", []))

    def get_metadata(self, url: str) -> TrackMetadata:
        ydl_opts = {"quiet": True, "no_warnings": True}
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=False)
        return _meta_from_info(info)

    def download(self, url: str, dest_dir: Path) -> Path:
        """Download best audio and convert to 16kHz mono WAV."""
        wav_path, _ = self._download_core(url, dest_dir)
        return wav_path

    def download_with_metadata(self, url: str, dest_dir: Path) -> tuple[Path, TrackMetadata]:
        """Download audio and return (wav_path, metadata) in a single yt-dlp call.

        yt-dlp fetches video info before downloading anyway — extract_info(download=True)
        captures that info dict at zero extra cost, eliminating the separate get_metadata()
        network round-trip (~5-15s saved).
        """
        return self._download_core(url, dest_dir)

    def _download_core(self, url: str, dest_dir: Path) -> tuple[Path, TrackMetadata]:
        """Single yt-dlp call: download audio + capture metadata."""
        raw_path = dest_dir / "raw_audio"
        ydl_opts = {
            "format": "bestaudio/best",
            "outtmpl": str(raw_path),
            "noplaylist": True,
            "quiet": True,
            "no_warnings": True,
        }
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=True)

        meta = _meta_from_info(info)

        raw_files = list(dest_dir.glob("raw_audio*"))
        if not raw_files:
            raise FileNotFoundError(f"yt-dlp produced no file in {dest_dir}")

        wav_path = dest_dir / "audio.wav"
        subprocess.run(
            ["ffmpeg", "-i", str(raw_files[0]),
             "-ar", "16000", "-ac", "1", "-c:a", "pcm_s16le", str(wav_path), "-y"],
            check=True,
            capture_output=True,
        )
        return wav_path, meta
