"""Camera capture, face recognition, and learning new faces."""
import os
import re
import threading
import time
import uuid

import cv2
import face_recognition
import numpy as np

from .config import IMAGE_EXTENSIONS, KNOWN_FACES_DIR

DETECT_SCALE = 0.5        # detect on a half-size frame: much faster, still accurate up close
MATCH_TOLERANCE = 0.6     # lower = stricter matching (face_recognition's default is 0.6)
CONFIRM_FRAMES = 3        # an unknown face must be seen this many times before asking its name
CANDIDATE_TIMEOUT = 2.0   # seconds before a half-confirmed unknown face is forgotten
GREET_COOLDOWN = 60.0     # seconds between greetings for the same person
MAX_PENDING = 8           # most new faces waiting for a name at once
CROP_MARGIN = 0.5         # extra space around a saved face, so it can be detected again later

GREEN = (90, 200, 120)
ORANGE = (0, 165, 255)


def display_name(filename):
    """'Alice.jpg' and 'Alice__2.jpg' are both photos of 'Alice'."""
    return os.path.splitext(filename)[0].split("__")[0]


def clean_name(raw):
    name = re.sub(r"[^\w\- ]", "", raw or "")
    name = re.sub(r"\s+", " ", name).replace("__", "_").strip(" -_")
    return name[:40]


class FaceEngine:
    def __init__(self, bus, speaker, settings):
        self.bus = bus
        self.speaker = speaker
        self.settings = settings

        self._model_lock = threading.Lock()   # dlib models are shared between threads
        self._data_lock = threading.Lock()    # known faces, pending faces, memory
        self._state_lock = threading.Lock()   # start / stop
        self._frame_cond = threading.Condition()

        self._running = False
        self._thread = None
        self._jpeg = None
        self._frame_id = 0
        self.camera_index = None
        self.fps = 0.0
        self.names_in_view = ()

        self._known = []          # [{"file", "name", "encoding"}]
        self._pending = {}        # id -> {"encoding", "jpeg", "created"}
        self._asked = []          # encodings we already asked about (no repeat questions)
        self._candidates = []     # unknown faces seen recently, not yet confirmed
        self._last_greeted = {}

        KNOWN_FACES_DIR.mkdir(exist_ok=True)
        self.reload_known_faces()

    # ------------------------------------------------------------------ known faces

    def reload_known_faces(self):
        known = []
        for filename in sorted(os.listdir(KNOWN_FACES_DIR)):
            if not filename.lower().endswith(IMAGE_EXTENSIONS):
                continue
            try:
                image = face_recognition.load_image_file(KNOWN_FACES_DIR / filename)
                with self._model_lock:
                    encodings = face_recognition.face_encodings(image)
                    if not encodings:  # try harder for small faces
                        locations = face_recognition.face_locations(image, number_of_times_to_upsample=2)
                        encodings = face_recognition.face_encodings(image, locations)
                    h, w = image.shape[:2]
                    if not encodings and 0.75 <= w / h <= 1.33:
                        # A tight face crop (as older versions saved) has no margin for the
                        # detector, but the whole image *is* the face box.
                        encodings = face_recognition.face_encodings(image, [(0, w, h, 0)])
            except Exception:
                encodings = []
            known.append({
                "file": filename,
                "name": display_name(filename),
                "encoding": encodings[0] if encodings else None,
            })
        with self._data_lock:
            self._known = known

    def list_known(self):
        with self._data_lock:
            return [{"file": k["file"], "name": k["name"], "ok": k["encoding"] is not None}
                    for k in self._known]

    def add_photo(self, raw_name, image_bytes):
        """Add a known person from an uploaded photo."""
        name = clean_name(raw_name)
        if not name:
            raise ValueError("Please enter a name (letters, numbers, spaces or dashes).")
        bgr = cv2.imdecode(np.frombuffer(image_bytes, np.uint8), cv2.IMREAD_COLOR)
        if bgr is None:
            raise ValueError("That file isn't an image I can read. Use a JPG or PNG.")
        rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
        with self._model_lock:
            locations = face_recognition.face_locations(rgb)
            encodings = face_recognition.face_encodings(rgb, locations)
        if not encodings:
            raise ValueError("I couldn't find a face in that photo. Try a clear, front-facing one.")
        if len(encodings) > 1:
            raise ValueError("That photo has more than one face. Use a photo of just one person.")
        ok, buf = cv2.imencode(".jpg", bgr, [cv2.IMWRITE_JPEG_QUALITY, 92])
        filename = self._save_image(name, buf.tobytes())
        self._remember(filename, name, encodings[0])
        return name

    def delete_known(self, filename):
        if (os.path.basename(filename) != filename
                or not filename.lower().endswith(IMAGE_EXTENSIONS)):
            raise ValueError("Invalid file name.")
        path = KNOWN_FACES_DIR / filename
        if not path.is_file():
            raise FileNotFoundError(filename)
        path.unlink()
        with self._data_lock:
            self._known = [k for k in self._known if k["file"] != filename]
        self.bus.publish("known_changed")

    def _save_image(self, name, jpeg_bytes):
        filename, n = f"{name}.jpg", 2
        while (KNOWN_FACES_DIR / filename).exists():
            filename, n = f"{name}__{n}.jpg", n + 1
        # write_bytes (not cv2.imwrite) so names in any language work on Windows
        (KNOWN_FACES_DIR / filename).write_bytes(jpeg_bytes)
        return filename

    def _remember(self, filename, name, encoding):
        with self._data_lock:
            self._known.append({"file": filename, "name": name, "encoding": encoding})
        self._last_greeted[name] = time.time()  # don't greet them right after introducing them
        self.bus.publish("known_changed")
        self.bus.publish("info", message=f"Learned a new face: {name}")

    def _match(self, encoding):
        with self._data_lock:
            known = [k for k in self._known if k["encoding"] is not None]
        if not known:
            return None
        distances = face_recognition.face_distance([k["encoding"] for k in known], encoding)
        best = int(np.argmin(distances))
        return known[best]["name"] if distances[best] <= MATCH_TOLERANCE else None

    # ------------------------------------------------------------------ new faces

    def list_pending(self):
        with self._data_lock:
            return [{"id": pid, "created": p["created"]}
                    for pid, p in sorted(self._pending.items(), key=lambda kv: kv[1]["created"])]

    def pending_jpeg(self, pid):
        with self._data_lock:
            item = self._pending.get(pid)
            return item["jpeg"] if item else None

    def name_pending(self, pid, raw_name):
        name = clean_name(raw_name)
        if not name:
            raise ValueError("Please enter a name (letters, numbers, spaces or dashes).")
        with self._data_lock:
            item = self._pending.pop(pid, None)
        if item is None:
            raise KeyError(pid)
        filename = self._save_image(name, item["jpeg"])
        self._remember(filename, name, item["encoding"])
        self.bus.publish("pending_changed")
        if self.settings.get("speak_prompts"):
            self.speaker.say(f"Nice to meet you, {name}!")
        return name

    def dismiss_pending(self, pid):
        with self._data_lock:
            if self._pending.pop(pid, None) is None:
                raise KeyError(pid)
        self.bus.publish("pending_changed")

    def _track_unknown(self, encoding, clean_frame, box):
        now = time.time()
        with self._data_lock:
            if self._asked and any(face_recognition.compare_faces(self._asked, encoding, MATCH_TOLERANCE)):
                return
            self._candidates = [c for c in self._candidates if now - c["last"] < CANDIDATE_TIMEOUT]
            for cand in self._candidates:
                if face_recognition.compare_faces([cand["encoding"]], encoding, MATCH_TOLERANCE)[0]:
                    cand["count"] += 1
                    cand["last"] = now
                    break
            else:
                cand = {"encoding": encoding, "count": 1, "last": now}
                self._candidates.append(cand)
            if cand["count"] < CONFIRM_FRAMES or len(self._pending) >= MAX_PENDING:
                return
            self._candidates.remove(cand)
            self._asked.append(encoding)
            pid = uuid.uuid4().hex[:10]
            self._pending[pid] = {
                "encoding": encoding,
                "jpeg": self._crop_jpeg(clean_frame, box),
                "created": now,
            }
        self.bus.publish("pending_changed")
        self.bus.publish("info", message="New face detected. Waiting for a name.")
        if self.settings.get("speak_prompts"):
            self.speaker.say("I see someone new. Please type their name on the screen.")

    @staticmethod
    def _crop_jpeg(frame, box):
        top, right, bottom, left = box
        h, w = frame.shape[:2]
        mx, my = int((right - left) * CROP_MARGIN), int((bottom - top) * CROP_MARGIN)
        crop = frame[max(0, top - my):min(h, bottom + my), max(0, left - mx):min(w, right + mx)]
        ok, buf = cv2.imencode(".jpg", crop, [cv2.IMWRITE_JPEG_QUALITY, 92])
        return buf.tobytes()

    def _greet(self, name):
        if not self.settings.get("greet_known"):
            return
        now = time.time()
        if now - self._last_greeted.get(name, 0) >= GREET_COOLDOWN:
            self._last_greeted[name] = now
            self.speaker.say(f"Hello {name}!")

    # ------------------------------------------------------------------ camera

    @property
    def running(self):
        return self._running

    def start(self, camera_index=None):
        with self._state_lock:
            if self._running:
                return
            index = int(self.settings.get("camera_index") if camera_index is None else camera_index)
            cap = self._open_camera(index)
            if cap is None:
                raise RuntimeError(f"Could not open camera {index}. Is it connected, or used by another app?")
            self.camera_index = index
            self._running = True
            self._thread = threading.Thread(target=self._loop, args=(cap,), name="camera", daemon=True)
            self._thread.start()
        self.bus.publish("status")
        self.bus.publish("info", message=f"Camera {index} started.")

    def stop(self):
        with self._state_lock:
            if not self._running:
                return
            self._running = False
            thread = self._thread
        with self._frame_cond:
            self._frame_cond.notify_all()
        thread.join(timeout=5)

    @staticmethod
    def _open_camera(index):
        backends = [cv2.CAP_DSHOW, cv2.CAP_ANY] if os.name == "nt" else [cv2.CAP_ANY]
        for backend in backends:
            cap = cv2.VideoCapture(index, backend)
            if cap.isOpened():
                return cap
            cap.release()
        return None

    def _loop(self, cap):
        failures = 0
        last = time.time()
        try:
            while self._running:
                ok, frame = cap.read()
                if not ok:
                    failures += 1
                    if failures >= 30:
                        self.bus.publish("error", source="camera", message="The camera stopped sending pictures.")
                        break
                    time.sleep(0.05)
                    continue
                failures = 0
                self._process(frame)
                ok, buf = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 80])
                now = time.time()
                if now > last:
                    self.fps = 0.9 * self.fps + 0.1 * (1.0 / (now - last)) if self.fps else 1.0 / (now - last)
                last = now
                with self._frame_cond:
                    self._jpeg = buf.tobytes()
                    self._frame_id += 1
                    self._frame_cond.notify_all()
        except Exception as exc:
            self.bus.publish("error", source="camera", message=str(exc))
        finally:
            cap.release()
            self._running = False
            self.fps = 0.0
            self.names_in_view = ()
            with self._frame_cond:
                self._jpeg = None
                self._frame_cond.notify_all()
            self.bus.publish("faces_in_view", names=[])
            self.bus.publish("status")
            self.bus.publish("info", message="Camera stopped.")

    def _process(self, frame):
        clean = frame.copy()
        small = cv2.resize(frame, (0, 0), fx=DETECT_SCALE, fy=DETECT_SCALE)
        rgb = cv2.cvtColor(small, cv2.COLOR_BGR2RGB)  # contiguous RGB copy, as dlib requires
        with self._model_lock:
            locations = face_recognition.face_locations(rgb)
            encodings = face_recognition.face_encodings(rgb, locations)

        names = []
        for encoding, location in zip(encodings, locations):
            box = tuple(int(v / DETECT_SCALE) for v in location)
            name = self._match(encoding)
            if name:
                self._greet(name)
                color, label = GREEN, name
            else:
                self._track_unknown(encoding, clean, box)
                color, label = ORANGE, "Unknown"
            names.append(label)
            self._draw_label(frame, box, label, color)

        in_view = tuple(sorted(names))
        if in_view != self.names_in_view:
            self.names_in_view = in_view
            self.bus.publish("faces_in_view", names=list(in_view))

    @staticmethod
    def _draw_label(frame, box, label, color):
        top, right, bottom, left = box
        cv2.rectangle(frame, (left, top), (right, bottom), color, 2)
        (tw, th), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.6, 1)
        y = max(top, th + 10)
        cv2.rectangle(frame, (left, y - th - 10), (left + tw + 10, y), color, cv2.FILLED)
        cv2.putText(frame, label, (left + 5, y - 6), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (20, 20, 20), 1, cv2.LINE_AA)

    def mjpeg_stream(self):
        with self._frame_cond:
            last = self._frame_id
        while True:
            with self._frame_cond:
                self._frame_cond.wait_for(lambda: self._frame_id != last or not self._running, timeout=2)
                if not self._running:
                    return
                if self._frame_id == last or self._jpeg is None:
                    continue
                jpeg, last = self._jpeg, self._frame_id
            yield (b"--frame\r\nContent-Type: image/jpeg\r\nContent-Length: "
                   + str(len(jpeg)).encode() + b"\r\n\r\n" + jpeg + b"\r\n")
