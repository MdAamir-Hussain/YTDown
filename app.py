from flask import Flask, request, jsonify, send_file, render_template
from flask_cors import CORS
import yt_dlp
import os
import threading
import uuid
import json

app = Flask(__name__)
CORS(app)

DOWNLOAD_DIR = os.path.join(os.path.dirname(__file__), "downloads")
os.makedirs(DOWNLOAD_DIR, exist_ok=True)

# Track download progress
progress_store = {}


def progress_hook(d, task_id):
    if d["status"] == "downloading":
        total = d.get("total_bytes") or d.get("total_bytes_estimate", 0)
        downloaded = d.get("downloaded_bytes", 0)
        speed = d.get("speed", 0)
        eta = d.get("eta", 0)
        percent = (downloaded / total * 100) if total else 0

        progress_store[task_id] = {
            "status": "downloading",
            "percent": round(percent, 1),
            "speed": format_speed(speed),
            "eta": format_eta(eta),
            "downloaded": format_bytes(downloaded),
            "total": format_bytes(total),
        }
    elif d["status"] == "finished":
        progress_store[task_id]["status"] = "processing"
        progress_store[task_id]["percent"] = 99


def format_speed(speed):
    if not speed:
        return "N/A"
    if speed > 1024 * 1024:
        return f"{speed / (1024 * 1024):.1f} MB/s"
    return f"{speed / 1024:.1f} KB/s"


def format_eta(eta):
    if not eta:
        return "N/A"
    m, s = divmod(int(eta), 60)
    return f"{m}m {s}s" if m else f"{s}s"


def format_bytes(b):
    if not b:
        return "0 B"
    if b > 1024 * 1024 * 1024:
        return f"{b / (1024**3):.2f} GB"
    if b > 1024 * 1024:
        return f"{b / (1024**2):.2f} MB"
    return f"{b / 1024:.2f} KB"


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/info", methods=["POST"])
def get_info():
    data = request.json
    url = data.get("url", "").strip()
    if not url:
        return jsonify({"error": "URL is required"}), 400

    try:
        ydl_opts = {
            "quiet": True,
            "no_warnings": True,
            "skip_download": True,
        }
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=False)

        # Get available formats
        formats = []
        seen = set()
        for f in info.get("formats", []):
            res = f.get("height")
            ext = f.get("ext")
            vcodec = f.get("vcodec", "none")
            acodec = f.get("acodec", "none")

            if res and vcodec != "none" and res not in seen:
                seen.add(res)
                size = f.get("filesize") or f.get("filesize_approx")
                formats.append({
                    "resolution": f"{res}p",
                    "height": res,
                    "ext": "mp4",
                    "size": format_bytes(size) if size else "~Unknown"
                })

        formats = sorted(formats, key=lambda x: x["height"], reverse=True)

        # Add audio-only option
        formats.append({"resolution": "Audio Only (MP3)", "height": 0, "ext": "mp3", "size": "~Varies"})

        return jsonify({
            "title": info.get("title", "Unknown"),
            "thumbnail": info.get("thumbnail", ""),
            "duration": format_eta(info.get("duration", 0)),
            "channel": info.get("uploader", "Unknown"),
            "views": f"{info.get('view_count', 0):,}",
            "formats": formats
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/download", methods=["POST"])
def download():
    data = request.json
    url = data.get("url", "").strip()
    resolution = data.get("resolution", "1080p")
    task_id = str(uuid.uuid4())

    if not url:
        return jsonify({"error": "URL is required"}), 400

    progress_store[task_id] = {"status": "starting", "percent": 0}

    def run_download():
        try:
            if resolution == "Audio Only (MP3)":
                ydl_opts = {
                    "format": "bestaudio/best",
                    "outtmpl": os.path.join(DOWNLOAD_DIR, "%(title)s.%(ext)s"),
                    "postprocessors": [{
                        "key": "FFmpegExtractAudio",
                        "preferredcodec": "mp3",
                        "preferredquality": "192",
                    }],
                    "quiet": True,
                    "progress_hooks": [lambda d: progress_hook(d, task_id)],
                }
            else:
                height = resolution.replace("p", "")
                ydl_opts = {
                    "format": f"bestvideo[height<={height}][ext=mp4]+bestaudio[ext=m4a]/bestvideo[height<={height}]+bestaudio/best[height<={height}]",
                    "outtmpl": os.path.join(DOWNLOAD_DIR, "%(title)s.%(ext)s"),
                    "merge_output_format": "mp4",
                    "quiet": True,
                    "progress_hooks": [lambda d: progress_hook(d, task_id)],
                }

            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(url, download=True)
                filename = ydl.prepare_filename(info)
                # Handle mp3 extension change
                if resolution == "Audio Only (MP3)":
                    filename = os.path.splitext(filename)[0] + ".mp3"

            progress_store[task_id] = {
                "status": "done",
                "percent": 100,
                "filename": os.path.basename(filename),
                "filepath": filename
            }
        except Exception as e:
            progress_store[task_id] = {"status": "error", "error": str(e)}

    thread = threading.Thread(target=run_download)
    thread.daemon = True
    thread.start()

    return jsonify({"task_id": task_id})


@app.route("/api/progress/<task_id>")
def get_progress(task_id):
    data = progress_store.get(task_id, {"status": "not_found"})
    return jsonify(data)


@app.route("/api/file/<task_id>")
def get_file(task_id):
    data = progress_store.get(task_id, {})
    if data.get("status") != "done":
        return jsonify({"error": "File not ready"}), 400

    filepath = data.get("filepath")
    if not filepath or not os.path.exists(filepath):
        return jsonify({"error": "File not found"}), 404

    return send_file(filepath, as_attachment=True)


@app.route("/api/files")
def list_files():
    files = []
    for f in os.listdir(DOWNLOAD_DIR):
        fp = os.path.join(DOWNLOAD_DIR, f)
        files.append({
            "name": f,
            "size": format_bytes(os.path.getsize(fp)),
            "path": fp
        })
    return jsonify(files)


if __name__ == "__main__":
    print("\n🎬 YouTube Downloader running at: http://localhost:5000\n")
    app.run(debug=True, port=5000)
