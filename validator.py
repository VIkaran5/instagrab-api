"""
Instagram URL validator.

Accepts URLs matching:
  - https://www.instagram.com/p/<shortcode>/
  - https://www.instagram.com/reel/<shortcode>/
  - https://www.instagram.com/tv/<shortcode>/
  - Variants without www, without https, with query params, etc.
"""

import re

_INSTAGRAM_URL_PATTERN = re.compile(
    r"^(https?://)?(www\.)?instagram\.com/(reel|p|tv)/[\w-]+/?(\?.*)?$",
    re.IGNORECASE,
)


def is_valid_instagram_url(url: str) -> bool:
    """Return True if `url` looks like a valid Instagram post/reel/tv URL."""
    if not url or not isinstance(url, str):
        return False
    return bool(_INSTAGRAM_URL_PATTERN.match(url.strip()))
