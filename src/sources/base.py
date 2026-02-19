from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path


@dataclass
class TrackMetadata:
    """Metadata for a single audio track."""
    title: str          # Filesystem-safe title used for PDF filename
    artist: str = ""
    duration_sec: int = 0


class AudioSource(ABC):
    """Plugin interface for all audio sources.

    To add a new source: subclass AudioSource, implement all three methods,
    and add an instance to SOURCES in src/main.py.
    """

    @abstractmethod
    def validate_url(self, url: str) -> bool:
        """Return True if this plugin handles the given URL."""
        ...

    @abstractmethod
    def download(self, url: str, dest_dir: Path) -> Path:
        """Download audio and convert to 16kHz mono 16-bit WAV.

        Returns: Path to the WAV file inside dest_dir.
        Raises: subprocess.CalledProcessError if ffmpeg/yt-dlp fails.
        """
        ...

    @abstractmethod
    def get_metadata(self, url: str) -> TrackMetadata:
        """Fetch track metadata without downloading audio.

        Returns: TrackMetadata with filesystem-safe title.
        """
        ...
