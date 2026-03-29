"""
Background cleanup thread.

Periodically scans the downloads directory and removes files
older than the configured max age to prevent disk bloat.
"""

import os
import time
import shutil
import logging
import threading

logger = logging.getLogger(__name__)

DOWNLOAD_DIR = os.path.join(os.path.dirname(__file__), "downloads")


def _cleanup_loop(max_age_seconds: int, interval_seconds: int):
    """Run forever, deleting stale download folders."""
    while True:
        try:
            if not os.path.isdir(DOWNLOAD_DIR):
                time.sleep(interval_seconds)
                continue

            now = time.time()
            removed = 0

            for entry in os.listdir(DOWNLOAD_DIR):
                entry_path = os.path.join(DOWNLOAD_DIR, entry)

                # Only clean subdirectories (each is a shortcode folder)
                if not os.path.isdir(entry_path):
                    # Also clean stray files
                    if now - os.path.getmtime(entry_path) > max_age_seconds:
                        os.remove(entry_path)
                        removed += 1
                    continue

                # Check the newest file in the folder
                try:
                    newest = max(
                        os.path.getmtime(os.path.join(entry_path, f))
                        for f in os.listdir(entry_path)
                        if os.path.isfile(os.path.join(entry_path, f))
                    )
                except ValueError:
                    # Empty folder — remove it
                    shutil.rmtree(entry_path, ignore_errors=True)
                    removed += 1
                    continue

                if now - newest > max_age_seconds:
                    shutil.rmtree(entry_path, ignore_errors=True)
                    removed += 1

            if removed:
                logger.info("Cleanup: removed %d stale entries", removed)

        except Exception:
            logger.exception("Cleanup thread error")

        time.sleep(interval_seconds)


def start_cleanup_thread(
    max_age_seconds: int = 3600,
    interval_seconds: int = 600,
):
    """Start the cleanup daemon thread."""
    t = threading.Thread(
        target=_cleanup_loop,
        args=(max_age_seconds, interval_seconds),
        daemon=True,
        name="download-cleanup",
    )
    t.start()
    logger.info(
        "Cleanup thread started (max_age=%ds, interval=%ds)",
        max_age_seconds,
        interval_seconds,
    )
    return t
