import hmac
import mimetypes
import os
import re
import shutil
import tempfile
from urllib.parse import quote, urlparse

import yt_dlp
from flask import Flask, Response, jsonify, render_template, request

app = Flask(__name__)

# Temporary folder for downloads
DOWNLOAD_DIR = os.path.join(tempfile.gettempdir(), "clip_convert")
os.makedirs(DOWNLOAD_DIR, exist_ok=True)

# --- Optional password protection (set APP_PASSWORD when hosting) -------------
APP_PASSWORD = os.environ.get("APP_PASSWORD")


@app.before_request
def require_password():
    if not APP_PASSWORD or request.path == "/healthz":
        return None
    auth = request.authorization
    if auth and hmac.compare_digest(auth.password or "", APP_PASSWORD):
        return None
    return Response(
        "Password required.", 401,
        {"WWW-Authenticate": 'Basic realm="Clip Convert"'},
    )


@app.route("/healthz")
def healthz():
    return "ok"


ALLOWED_HOSTS = {
    "youtube.com", "www.youtube.com", "m.youtube.com",
    "music.youtube.com", "youtu.be",
}


def is_youtube_url(url):
    try:
        parsed = urlparse(url)
    except ValueError:
        return False
    return parsed.scheme in ("http", "https") and (parsed.hostname or "").lower() in ALLOWED_HOSTS


def js_runtimes():
    """yt-dlp needs a JavaScript runtime (Deno preferred) for YouTube."""
    deno = shutil.which("deno") or os.path.expanduser("~/.deno/bin/deno")
    if deno and os.path.exists(deno):
        return {"deno": {"path": deno}}
    node = shutil.which("node")
    if node:
        return {"node": {"path": node}}
    return None  # yt-dlp falls back to its default (deno on PATH)


def base_opts():
    opts = {"quiet": True, "no_warnings": True, "noplaylist": True}
    runtimes = js_runtimes()
    if runtimes:
        opts["js_runtimes"] = runtimes
    cookies = os.environ.get("CLIP_COOKIES_FILE")  # optional: exported cookies.txt
    if cookies:
        opts["cookiefile"] = cookies
    return opts


def clean_error(exc):
    msg = re.sub(r"\x1b\[[0-9;]*m", "", str(exc)).strip()
    if "Sign in to confirm" in msg:
        msg += " (Set CLIP_COOKIES_FILE to a cookies.txt exported from a logged-in browser.)"
    return msg


def safe_filename(title):
    name = re.sub(r'[\\/:*?"<>|\x00-\x1f]', "", title or "").strip(" .")
    return name[:120] or "clip_convert_video"


def build_format(quality):
    """quality is 'best' or a max height such as '720'."""
    if quality == "best":
        return "bv*[ext=mp4]+ba[ext=m4a]/bv*+ba/b"
    h = int(quality)
    return (
        f"bv*[height<={h}][ext=mp4]+ba[ext=m4a]/"
        f"bv*[height<={h}]+ba/b[height<={h}]/b"
    )


def get_video_info(url):
    """Return title, thumbnail and one entry per available resolution."""
    opts = base_opts()
    opts["skip_download"] = True
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(url, download=False)

    sizes = {}  # height -> largest known video size
    for f in info.get("formats", []):
        height = f.get("height")
        if not height or f.get("vcodec") in (None, "none"):
            continue
        size = f.get("filesize") or f.get("filesize_approx") or 0
        sizes[height] = max(sizes.get(height, 0), size)

    formats = [{"value": "best", "label": "Best available"}]
    for height in sorted(sizes, reverse=True):
        label = f"{height}p"
        if sizes[height]:
            label += f" – ~{sizes[height] / 1024 / 1024:.0f} MB"
        formats.append({"value": str(height), "label": label})

    return {
        "title": info.get("title"),
        "thumbnail": info.get("thumbnail"),
        "formats": formats,
    }


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/info", methods=["POST"])
def video_info():
    data = request.get_json(silent=True) or {}
    url = (data.get("url") or "").strip()
    if not url:
        return jsonify({"error": "Please provide a YouTube URL"}), 400
    if not is_youtube_url(url):
        return jsonify({"error": "That doesn't look like a YouTube link."}), 400
    try:
        return jsonify(get_video_info(url))
    except Exception as e:
        return jsonify({"error": clean_error(e)}), 500


@app.route("/api/download", methods=["POST"])
def download_video():
    data = request.get_json(silent=True) or {}
    url = (data.get("url") or "").strip()
    quality = str(data.get("quality", "best"))
    if not url:
        return jsonify({"error": "URL is required"}), 400
    if not is_youtube_url(url):
        return jsonify({"error": "That doesn't look like a YouTube link."}), 400
    if quality != "best" and not quality.isdigit():
        return jsonify({"error": "Invalid quality."}), 400

    work_dir = tempfile.mkdtemp(dir=DOWNLOAD_DIR)
    opts = base_opts()
    opts.update({
        "format": build_format(quality),
        "outtmpl": os.path.join(work_dir, "video.%(ext)s"),
        "merge_output_format": "mp4",
        "postprocessors": [{"key": "FFmpegVideoRemuxer", "preferedformat": "mp4"}],
    })

    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(url, download=True)
        files = [os.path.join(work_dir, f) for f in os.listdir(work_dir)]
        if not files:
            raise RuntimeError("Download finished but no file was produced. Is FFmpeg installed?")
        path = max(files, key=os.path.getsize)
    except Exception as e:
        shutil.rmtree(work_dir, ignore_errors=True)
        return jsonify({"error": clean_error(e)}), 500

    ext = os.path.splitext(path)[1] or ".mp4"
    filename = safe_filename(info.get("title")) + ext

    def stream_and_cleanup():
        try:
            with open(path, "rb") as fh:
                while chunk := fh.read(1024 * 1024):
                    yield chunk
        finally:
            # Delete the temp folder once sent (or if the client disconnects)
            shutil.rmtree(work_dir, ignore_errors=True)

    response = Response(
        stream_and_cleanup(),
        mimetype=mimetypes.guess_type(path)[0] or "application/octet-stream",
    )
    response.headers.set("Content-Disposition", "attachment", filename=filename)
    response.headers["Content-Length"] = str(os.path.getsize(path))
    response.headers["X-Filename"] = quote(filename)
    return response


if __name__ == "__main__":
    shutil.rmtree(DOWNLOAD_DIR, ignore_errors=True)  # clear leftovers from old runs
    os.makedirs(DOWNLOAD_DIR, exist_ok=True)
    if not shutil.which("ffmpeg"):
        print("WARNING: ffmpeg not found - merging video+audio will fail.")
    # 127.0.0.1 = only this machine can reach it. Set HOST=0.0.0.0 only if you must.
    app.run(
        host=os.environ.get("HOST", "127.0.0.1"),
        port=int(os.environ.get("PORT", "5000")),
        debug=False,
    )
