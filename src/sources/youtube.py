import subprocess
from pathlib import Path

import yt_dlp

from .base import AudioSource, TrackMetadata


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
        """Return a list of entry dicts for each video in the playlist.

        Uses extract_flat='in_playlist' for lightweight stubs (no download).
        Materialises the generator immediately — entries is consumed after one pass.
        Each dict contains at minimum 'title' and 'url' keys.
        """
        ydl_opts = {
            "quiet": True,
            "no_warnings": True,
            "extract_flat": "in_playlist",
        }
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=False)
        return list(info.get("entries", []))

    def get_metadata(self, url: str) -> TrackMetadata:
        ydl_opts = {
            "quiet": True,
            "no_warnings": True,
        }
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=False)

        title = info.get("title", "unknown") or "unknown"
        # Keep alphanumeric, spaces, hyphens, underscores — strip the rest
        safe_title = "".join(
            c for c in title if c.isalnum() or c in " -_"
        ).strip() or "unknown"

        return TrackMetadata(
            title=safe_title,
            artist=info.get("uploader", "") or "",
            duration_sec=int(info.get("duration", 0) or 0),
        )

    def download(self, url: str, dest_dir: Path) -> Path:
        """Download best audio, convert to 16kHz mono WAV required by whisper-cli."""
        raw_path = dest_dir / "raw_audio"

        ydl_opts = {
            "format": "bestaudio/best",
            "outtmpl": str(raw_path),
            "noplaylist": True,
            "quiet": True,
            "no_warnings": True,
        }
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            ydl.download([url])

        # Find the downloaded file (extension varies: .m4a, .opus, .webm, etc.)
        raw_files = list(dest_dir.glob("raw_audio*"))
        if not raw_files:
            raise FileNotFoundError(f"yt-dlp produced no file in {dest_dir}")
        raw_file = raw_files[0]

        # Convert to 16kHz mono 16-bit WAV — required by whisper-cli
        wav_path = dest_dir / "audio.wav"
        subprocess.run(
            [
                "ffmpeg",
                "-i", str(raw_file),
                "-ar", "16000",
                "-ac", "1",
                "-c:a", "pcm_s16le",
                str(wav_path),
                "-y",
            ],
            check=True,
            capture_output=True,
        )
        return wav_path
