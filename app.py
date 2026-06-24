from flask import Flask, request, jsonify
from yt_dlp import YoutubeDL
import tempfile
import subprocess
import os
import uuid
import base64
import shutil

app = Flask(__name__)


@app.route("/health", methods=["GET"])
def health():
    return jsonify({
        "status": "healthy"
    })


@app.route("/download", methods=["POST"])
def download_reel():
    temp_dir = None

    try:
        data = request.get_json()

        if not data:
            return jsonify({
                "status": "error",
                "message": "Request body is required"
            }), 400

        reel_url = data.get("url")

        if not reel_url:
            return jsonify({
                "status": "error",
                "message": "Instagram reel URL is required"
            }), 400

        temp_dir = tempfile.mkdtemp()

        unique_id = str(uuid.uuid4())

        downloaded_file = os.path.join(
            temp_dir,
            f"{unique_id}.%(ext)s"
        )

        final_file = os.path.join(
            temp_dir,
            f"{unique_id}_final.mp4"
        )

        ydl_opts = {
            "outtmpl": downloaded_file,
            "format": "bestvideo+bestaudio/best",
            "merge_output_format": "mp4",
            "quiet": True,
            "no_warnings": True,
        }

        with YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(
                reel_url,
                download=True
            )

        title = info.get("title", "instagram_reel")

        downloaded_mp4 = None

        for file in os.listdir(temp_dir):
            if file.endswith(".mp4") and "_final" not in file:
                downloaded_mp4 = os.path.join(
                    temp_dir,
                    file
                )
                break

        if not downloaded_mp4:
            raise Exception(
                "Downloaded video file not found"
            )

        subprocess.run(
            [
                "ffmpeg",
                "-i",
                downloaded_mp4,
                "-c:v",
                "libx264",
                "-c:a",
                "aac",
                "-b:a",
                "192k",
                "-movflags",
                "+faststart",
                "-y",
                final_file
            ],
            check=True,
            capture_output=True,
            text=True
        )

        with open(final_file, "rb") as f:
            video_bytes = f.read()

        video_base64 = base64.b64encode(
            video_bytes
        ).decode("utf-8")

        return jsonify({
            "status": "success",
            "file_name": f"{title}.mp4",
            "file_size": len(video_bytes),
            "data": video_base64
        })

    except subprocess.CalledProcessError as e:
        return jsonify({
            "status": "error",
            "message": "FFmpeg conversion failed",
            "details": e.stderr
        }), 500

    except Exception as e:
        return jsonify({
            "status": "error",
            "message": str(e)
        }), 500

    finally:
        if temp_dir and os.path.exists(temp_dir):
            shutil.rmtree(
                temp_dir,
                ignore_errors=True
            )


if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=5000,
        debug=True
    )
