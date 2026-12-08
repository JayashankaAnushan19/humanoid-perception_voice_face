"""Flask web server: one page to control the camera, faces, microphone and voice."""
import argparse
import atexit
import logging
import queue
import threading
import webbrowser

from flask import Flask, Response, jsonify, render_template, request, send_from_directory

from .config import KNOWN_FACES_DIR, Settings
from .events import EventBus
from .faces import FaceEngine
from .speech import SpeechEngine
from .tts import Speaker


def fail(message, code=400):
    return jsonify(ok=False, error=message), code


def create_app():
    bus = EventBus()
    settings = Settings()
    speaker = Speaker(bus)
    faces = FaceEngine(bus, speaker, settings)
    speech = SpeechEngine(bus, settings, speaker)

    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = 10 * 1024 * 1024  # photo uploads

    def body():
        return request.get_json(silent=True) or {}

    # ------------------------------------------------------------------ page + live data

    @app.get("/")
    def index():
        return render_template("index.html")

    @app.get("/video_feed")
    def video_feed():
        return Response(faces.mjpeg_stream(), mimetype="multipart/x-mixed-replace; boundary=frame",
                        headers={"Cache-Control": "no-store"})

    @app.get("/api/events")
    def events():
        q = bus.subscribe()

        def stream():
            try:
                yield "retry: 2000\n\n"
                while True:
                    try:
                        yield f"data: {q.get(timeout=15)}\n\n"
                    except queue.Empty:
                        yield ": keep-alive\n\n"
            finally:
                bus.unsubscribe(q)

        return Response(stream(), mimetype="text/event-stream",
                        headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"})

    @app.get("/api/status")
    def status():
        return jsonify(
            ok=True,
            camera={"running": faces.running, "index": faces.camera_index,
                    "fps": round(faces.fps, 1), "in_view": list(faces.names_in_view)},
            speech={"running": speech.running, "device": speech.device, "device_name": speech.device_name,
                    "model_ready": speech.model_ready()},
            speaking=speaker.speaking,
            settings=settings.all(),
        )

    @app.post("/api/settings")
    def update_settings():
        data, changes = body(), {}
        if "camera_index" in data:
            try:
                changes["camera_index"] = max(0, min(9, int(data["camera_index"])))
            except (TypeError, ValueError):
                return fail("Camera must be a number.")
        if "mic_device" in data:
            value = data["mic_device"]
            if value in (None, ""):
                changes["mic_device"] = None
            else:
                try:
                    changes["mic_device"] = int(value)
                except (TypeError, ValueError):
                    return fail("Microphone must be a device number.")
        for key in ("greet_known", "speak_prompts"):
            if key in data:
                changes[key] = bool(data[key])
        return jsonify(ok=True, settings=settings.update(changes))

    # ------------------------------------------------------------------ camera

    @app.post("/api/camera/start")
    def camera_start():
        try:
            faces.start()
        except Exception as exc:
            return fail(str(exc))
        return jsonify(ok=True)

    @app.post("/api/camera/stop")
    def camera_stop():
        faces.stop()
        return jsonify(ok=True)

    # ------------------------------------------------------------------ known people

    @app.get("/api/faces")
    def known_faces():
        return jsonify(ok=True, faces=faces.list_known())

    @app.get("/api/faces/image/<path:filename>")
    def known_face_image(filename):
        return send_from_directory(KNOWN_FACES_DIR, filename, max_age=0)

    @app.post("/api/faces")
    def upload_face():
        photo = request.files.get("photo")
        if photo is None:
            return fail("Choose a photo to upload.")
        try:
            name = faces.add_photo(request.form.get("name", ""), photo.read())
        except ValueError as exc:
            return fail(str(exc))
        return jsonify(ok=True, name=name)

    @app.delete("/api/faces/<path:filename>")
    def delete_face(filename):
        try:
            faces.delete_known(filename)
        except FileNotFoundError:
            return fail("That photo no longer exists.", 404)
        except ValueError as exc:
            return fail(str(exc))
        return jsonify(ok=True)

    # ------------------------------------------------------------------ new faces waiting for a name

    @app.get("/api/pending")
    def pending():
        return jsonify(ok=True, pending=faces.list_pending())

    @app.get("/api/pending/<pid>.jpg")
    def pending_image(pid):
        jpeg = faces.pending_jpeg(pid)
        if jpeg is None:
            return fail("Not found.", 404)
        return Response(jpeg, mimetype="image/jpeg", headers={"Cache-Control": "no-store"})

    @app.post("/api/pending/<pid>/name")
    def name_pending(pid):
        try:
            name = faces.name_pending(pid, body().get("name", ""))
        except KeyError:
            return fail("That face is no longer waiting for a name.", 404)
        except ValueError as exc:
            return fail(str(exc))
        return jsonify(ok=True, name=name)

    @app.post("/api/pending/<pid>/dismiss")
    def dismiss_pending(pid):
        try:
            faces.dismiss_pending(pid)
        except KeyError:
            return fail("That face is no longer waiting for a name.", 404)
        return jsonify(ok=True)

    # ------------------------------------------------------------------ voice

    @app.get("/api/audio/devices")
    def audio_devices():
        try:
            return jsonify(ok=True, devices=speech.list_devices())
        except Exception as exc:
            return fail(f"Could not list audio devices: {exc}", 500)

    @app.post("/api/speech/start")
    def speech_start():
        try:
            speech.start()
        except Exception as exc:
            return fail(str(exc))
        return jsonify(ok=True)

    @app.post("/api/speech/stop")
    def speech_stop():
        speech.stop()
        return jsonify(ok=True)

    @app.post("/api/say")
    def say():
        text = str(body().get("text", "")).strip()
        if not text:
            return fail("Type something for the robot to say.")
        speaker.say(text)
        return jsonify(ok=True)

    def shutdown():
        faces.stop()
        speech.stop()

    atexit.register(shutdown)
    return app


def main():
    parser = argparse.ArgumentParser(description="Humanoid perception web interface")
    parser.add_argument("--host", default="127.0.0.1",
                        help="127.0.0.1 = this computer only (default); 0.0.0.0 = your whole network")
    parser.add_argument("--port", type=int, default=5000)
    parser.add_argument("--no-browser", action="store_true", help="don't open the browser automatically")
    args = parser.parse_args()

    print("Loading face recognition and known faces...")
    app = create_app()
    url = f"http://{'127.0.0.1' if args.host in ('0.0.0.0', '::') else args.host}:{args.port}"
    print(f"\n  Humanoid Perception is running at {url}\n  Press Ctrl+C to stop.\n")
    logging.getLogger("werkzeug").setLevel(logging.WARNING)
    if not args.no_browser:
        threading.Timer(1.0, webbrowser.open, args=(url,)).start()
    app.run(host=args.host, port=args.port, threaded=True, debug=False, use_reloader=False)
