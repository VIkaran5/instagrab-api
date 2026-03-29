"""
Abstract base extractor interface.

All extraction backends (instaloader, yt-dlp, RapidAPI, etc.)
must implement this interface so the app can swap them without
changing any route logic.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import List, Optional


@dataclass
class MediaItem:
    """A single downloadable media file."""
    filename: str
    filepath: str
    media_type: str          # "video" | "image"
    thumbnail_url: Optional[str] = None


@dataclass
class ExtractionResult:
    """Result returned by any extractor."""
    success: bool
    shortcode: str = ""
    media_items: List[MediaItem] = field(default_factory=list)
    error: str = ""
    caption: str = ""
    owner_username: str = ""


class BaseExtractor(ABC):
    """
    Every extractor must implement `extract(url) -> ExtractionResult`.
    This enables hot-swapping backends without touching routes.
    """

    @abstractmethod
    def extract(self, url: str) -> ExtractionResult:
        """
        Given an Instagram URL, download the media and return
        an ExtractionResult with file paths.
        """
        ...

    @property
    @abstractmethod
    def name(self) -> str:
        """Human-readable name of this extractor (for logging)."""
        ...
