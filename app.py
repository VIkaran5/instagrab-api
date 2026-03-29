"""
Instagram Downloader — Flask Backend (Render Edition)

Routes:
  GET  /               — Root health page
  POST /api/download   — Accept Instagram URL, extract media, return download links
  GET  /api/file/<id>/<filename> — Serve a downloaded file
  GET  /api/health      — Health check
"""

import os
import logging
import time

from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS

from instaloader_ext import InstaloaderExtractor
from validator import is_valid_instagram_url
from rate_limiter import RateLimiter
from cleanup import start_cleanup_thread

# ---------------------------------------------------------------------------
# Simple Memory Cache
# ---------------------------------------------------------------------------
_extraction_cache = {}
CACHE_TTL = 3600  # 1 hour

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

DOWNLOAD_DIR = os.path.join(os.path.dirname(__file__), "downloads")
os.makedirs(DOWNLOAD_DIR, exist_ok=True)

ALLOWED_ORIGINS = os.getenv("ALLOWED_ORIGINS", "*").split(",")
RATE_LIMIT_WINDOW = int(os.getenv("RATE_LIMIT_WINDOW", "60"))
RATE_LIMIT_MAX = int(os.getenv("RATE_LIMIT_MAX", "10"))
CLEANUP_MAX_AGE = int(os.getenv("CLEANUP_MAX_AGE_SECONDS", "3600"))
CLEANUP_INTERVAL = int(os.getenv("CLEANUP_INTERVAL_SECONDS", "600"))

# ---------------------------------------------------------------------------
# App
# ---------------------------------------------------------------------------
app = Flask(__name__)
CORS(app, origins=ALLOWED_ORIGINS)

# Initialize components
rate_limiter = RateLimiter(max_requests=RATE_LIMIT_MAX, window_seconds=RATE_LIMIT_WINDOW)
extractor = InstaloaderExtractor()

# Start background cleanup
start_cleanup_thread(max_age_seconds=CLEANUP_MAX_AGE, interval_seconds=CLEANUP_INTERVAL)


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@app.route("/", methods=["GET"])
def home():
    """Root route — confirms the API is alive."""
    return jsonify({
        "app": "InstaGrab API",
        "status": "running",
        "endpoints": {
            "health": "/api/health",
            "download": "/api/download (POST)",
        }
    })


@app.route("/api/health", methods=["GET"])
def health():
    """Health check endpoint."""
    return jsonify({
        "status": "ok",
        "extractor": extractor.name,
    })


@app.route("/api/download", methods=["POST"])
def download():
    """
    Accept an Instagram URL, extract media, return download links.

    Request body (JSON):
        { "url": "https://www.instagram.com/reel/XXXXX/" }
    """
    # --- Rate limiting ---
    client_ip = request.headers.get("X-Forwarded-For", request.remote_addr)
    if rate_limiter.is_rate_limited(client_ip):
        remaining = rate_limiter.remaining(client_ip)
        return jsonify({
            "status": "error",
            "message": "Too many requests. Please wait a moment and try again.",
            "retry_after": RATE_LIMIT_WINDOW,
            "remaining": remaining,
        }), 429

    # --- Parse body ---
    data = request.get_json(silent=True)
    if not data or not data.get("url"):
        return jsonify({
            "status": "error",
            "message": "Missing 'url' in request body.",
        }), 400

    url = data["url"].strip()

    # --- Validate URL ---
    if not is_valid_instagram_url(url):
        return jsonify({
            "status": "error",
            "message": "Invalid Instagram URL. Please provide a link to a post, reel, or IGTV.",
        }), 400

    # --- Check Cache ---
    now = time.time()
    if url in _extraction_cache:
        cached = _extraction_cache[url]
        if now - cached["time"] < CACHE_TTL:
            logger.info("Cache hit for: %s", url)
            result = cached["result"]
        else:
            del _extraction_cache[url]
            result = None
    else:
        result = None

    if not result:
        # --- Extract media ---
        logger.info("Extracting: %s (IP: %s)", url, client_ip)
        result = extractor.extract(url)

        if not result.success:
            return jsonify({
                "status": "error",
                "message": result.error or "Extraction failed. Please try again.",
            }), 500
            
        _extraction_cache[url] = {"result": result, "time": now}

    # --- Build response ---
    media_list = []
    for item in result.media_items:
        media_list.append({
            "filename": item.filename,
            "type": item.media_type,
            "download_url": f"/api/file/{result.shortcode}/{item.filename}",
        })

    return jsonify({
        "status": "success",
        "shortcode": result.shortcode,
        "media": media_list,
        "caption": result.caption[:300] if result.caption else "",
        "owner": result.owner_username,
    })


@app.route("/api/file/<shortcode>/<filename>", methods=["GET"])
def serve_file(shortcode, filename):
    """Serve a downloaded media file."""
    folder = os.path.join(DOWNLOAD_DIR, shortcode)

    if not os.path.isdir(folder):
        return jsonify({"status": "error", "message": "File not found."}), 404

    # Security: prevent path traversal
    safe_filename = os.path.basename(filename)
    filepath = os.path.join(folder, safe_filename)

    if not os.path.isfile(filepath):
        return jsonify({"status": "error", "message": "File not found."}), 404

    return send_from_directory(
        folder,
        safe_filename,
        as_attachment=True,
        download_name=safe_filename,
    )


# ---------------------------------------------------------------------------
# Entry point (local dev only — Render uses gunicorn)
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=False)
