"""Project paths and user settings (saved to settings.json)."""
import json
import threading
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
KNOWN_FACES_DIR = ROOT_DIR / "known_faces"
MODELS_DIR = ROOT_DIR / "models"
VOSK_MODEL_NAME = "vosk-model-small-en-us-0.15"
VOSK_MODEL_DIR = MODELS_DIR / VOSK_MODEL_NAME
SETTINGS_FILE = ROOT_DIR / "settings.json"
IMAGE_EXTENSIONS = (".jpg", ".jpeg", ".png")

DEFAULT_SETTINGS = {
    "camera_index": 0,      # 0 = the computer's default webcam
    "mic_device": None,     # None = the system's default microphone
    "greet_known": True,    # say "Hello <name>" when a known person appears
    "speak_prompts": True,  # speak when a new face needs a name
}


class Settings:
    def __init__(self, path=SETTINGS_FILE):
        self._path = path
        self._lock = threading.Lock()
        self._data = dict(DEFAULT_SETTINGS)
        if path.exists():
            try:
                loaded = json.loads(path.read_text(encoding="utf-8"))
                self._data.update({k: v for k, v in loaded.items() if k in DEFAULT_SETTINGS})
            except (OSError, ValueError):
                pass

    def get(self, key):
        with self._lock:
            return self._data[key]

    def all(self):
        with self._lock:
            return dict(self._data)

    def update(self, changes):
        with self._lock:
            for key, value in changes.items():
                if key in DEFAULT_SETTINGS:
                    self._data[key] = value
            try:
                self._path.write_text(json.dumps(self._data, indent=2), encoding="utf-8")
            except OSError:
                pass
            return dict(self._data)
