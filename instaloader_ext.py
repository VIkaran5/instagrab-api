"""
Instaloader-based extractor.

Works for public posts (images, videos, carousels).
Known limitations (2026): Instagram aggressively rate-limits;
this extractor may fail under heavy use. The pluggable architecture
allows swapping to a more reliable backend later.
"""

import os
import glob
import logging
import time
import random

import instaloader

from base import BaseExtractor, ExtractionResult, MediaItem

logger = logging.getLogger(__name__)

# Base directory for all downloads
DOWNLOAD_DIR = os.path.join(os.path.dirname(__file__), "downloads")
os.makedirs(DOWNLOAD_DIR, exist_ok=True)


class InstaloaderExtractor(BaseExtractor):
    """Extract media from public Instagram posts using instaloader."""

    def __init__(self):
        self._loader = instaloader.Instaloader(
            dirname_pattern=os.path.join(DOWNLOAD_DIR, "{shortcode}"),
            download_video_thumbnails=False,
            download_geotags=False,
            download_comments=False,
            save_metadata=False,
            compress_json=False,
            post_metadata_txt_pattern="",
        )

    @property
    def name(self) -> str:
        return "Instaloader"

    def extract(self, url: str) -> ExtractionResult:
        shortcode = self._parse_shortcode(url)
        if not shortcode:
            return ExtractionResult(
                success=False,
                error="Could not parse shortcode from URL.",
            )

        for attempt in range(3):
            try:
                # Randomized request delay + exponential backoff
                delay = random.uniform(1.0, 3.0) + (2 ** attempt) - 1
                if attempt > 0:
                    logger.debug("Attempt %d for %s (delay %.1fs)", attempt + 1, shortcode, delay)
                time.sleep(delay)

                post = instaloader.Post.from_shortcode(
                    self._loader.context, shortcode
                )

                # Download the post
                self._loader.download_post(post, target=shortcode)

                # Collect downloaded files
                post_dir = os.path.join(DOWNLOAD_DIR, shortcode)
                media_items = self._collect_media(post_dir, shortcode)

                if not media_items:
                    return ExtractionResult(
                        success=False,
                        shortcode=shortcode,
                        error="No downloadable media found in post.",
                    )

                return ExtractionResult(
                    success=True,
                    shortcode=shortcode,
                    media_items=media_items,
                    caption=post.caption or "",
                    owner_username=post.owner_username or "",
                )

            except instaloader.exceptions.InstaloaderException as e:
                logger.warning("Instaloader error for %s (attempt %d): %s", shortcode, attempt + 1, e)
                if attempt == 2:  # Last attempt
                    return ExtractionResult(
                        success=False,
                        shortcode=shortcode,
                        error=f"Extraction failed: {e}",
                    )
            except Exception as e:
                logger.exception("Unexpected error extracting %s (attempt %d)", shortcode, attempt + 1)
                if attempt == 2:
                    return ExtractionResult(
                        success=False,
                        shortcode=shortcode,
                        error="An unexpected error occurred. Please try again.",
                    )

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _parse_shortcode(url: str) -> str:
        """Extract the shortcode from an Instagram URL."""
        try:
            # Remove query params and trailing slash
            path = url.split("?")[0].strip("/")
            # The shortcode is always the last path segment after /p/ /reel/ /tv/
            parts = path.split("/")
            # Find the segment right after 'p', 'reel', or 'tv'
            for i, part in enumerate(parts):
                if part in ("p", "reel", "tv") and i + 1 < len(parts):
                    return parts[i + 1]
            # Fallback: last segment
            return parts[-1]
        except Exception:
            return ""

    @staticmethod
    def _collect_media(post_dir: str, shortcode: str) -> list:
        """Scan the download directory for media files."""
        items = []

        if not os.path.isdir(post_dir):
            return items

        # Videos (.mp4)
        for path in glob.glob(os.path.join(post_dir, "*.mp4")):
            filename = os.path.basename(path)
            items.append(MediaItem(
                filename=filename,
                filepath=path,
                media_type="video",
            ))

        # Images (.jpg, .png, .webp)
        for ext in ("*.jpg", "*.png", "*.webp"):
            for path in glob.glob(os.path.join(post_dir, ext)):
                filename = os.path.basename(path)
                items.append(MediaItem(
                    filename=filename,
                    filepath=path,
                    media_type="image",
                ))

        return items
