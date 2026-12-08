"""Offline speech recognition with Vosk."""
import json
import queue
import threading

import numpy as np
import sounddevice as sd

from .config import VOSK_MODEL_DIR


class SpeechEngine:
    def __init__(self, bus, settings, speaker):
        self.bus = bus
        self.settings = settings
        self.speaker = speaker
        self._model = None
        self._queue = queue.Queue(maxsize=200)
        self._state_lock = threading.Lock()
        self._running = False
        self._thread = None
        self.device = None
        self.device_name = None
        self.samplerate = None
        self.channels = None

    @property
    def running(self):
        return self._running

    @staticmethod
    def model_ready():
        return VOSK_MODEL_DIR.is_dir()

    @staticmethod
    def list_devices():
        try:
            default_input = sd.query_devices(kind="input")["index"]
        except Exception:
            default_input = None
        hostapis = sd.query_hostapis()
        devices = []
        for d in sd.query_devices():
            if d["max_input_channels"] > 0:
                devices.append({
                    "index": d["index"],
                    "name": d["name"],
                    "hostapi": hostapis[d["hostapi"]]["name"],
                    "channels": d["max_input_channels"],
                    "samplerate": int(d["default_samplerate"]),
                    "default": d["index"] == default_input,
                })
        return devices

    def _load_model(self):
        if self._model is None:
            if not self.model_ready():
                raise RuntimeError("The speech model is missing. Run run.bat (or "
                                   "python scripts/download_model.py) to download it.")
            from vosk import Model, SetLogLevel
            SetLogLevel(-1)
            self._model = Model(str(VOSK_MODEL_DIR))
        return self._model

    def start(self, device=None):
        with self._state_lock:
            if self._running:
                return
            from vosk import KaldiRecognizer

            model = self._load_model()
            if device is None:
                device = self.settings.get("mic_device")
            info = sd.query_devices(device, "input")
            samplerate = int(info["default_samplerate"])
            recognizer = KaldiRecognizer(model, samplerate)
            self._queue = queue.Queue(maxsize=200)

            # Use the device's own format (some Windows drivers refuse anything else),
            # then fall back to mono. Only the first channel goes to Vosk.
            stream, error = None, None
            for channels in dict.fromkeys([max(1, int(info["max_input_channels"])), 1]):
                try:
                    stream = sd.InputStream(device=info["index"], samplerate=samplerate, channels=channels,
                                            dtype="int16", blocksize=int(samplerate * 0.1),
                                            callback=self._on_audio)
                    stream.start()
                    break
                except Exception as exc:
                    stream, error = None, exc
            if stream is None:
                raise RuntimeError(f"Could not open the microphone: {error}")

            self.device, self.device_name = info["index"], info["name"]
            self.samplerate, self.channels = samplerate, channels
            self._running = True
            self._thread = threading.Thread(target=self._loop, args=(stream, recognizer),
                                            name="speech", daemon=True)
            self._thread.start()
        self.bus.publish("status")
        self.bus.publish("info", message=f"Listening on: {self.device_name}")

    def stop(self):
        with self._state_lock:
            if not self._running:
                return
            self._running = False
            thread = self._thread
        thread.join(timeout=3)

    def _on_audio(self, indata, frames, time_info, status):
        try:
            self._queue.put_nowait(indata[:, 0].copy())
        except queue.Full:
            pass

    def _loop(self, stream, recognizer):
        last_partial = ""
        try:
            while self._running:
                try:
                    mono = self._queue.get(timeout=0.5)
                except queue.Empty:
                    continue
                rms = float(np.sqrt(np.mean(mono.astype(np.float32) ** 2))) / 32768.0
                self.bus.publish("mic_level", level=round(min(1.0, rms * 8), 3))

                if self.speaker.speaking:
                    continue  # don't transcribe the robot's own voice
                if recognizer.AcceptWaveform(mono.tobytes()):
                    text = json.loads(recognizer.Result()).get("text", "").strip()
                    last_partial = ""
                    self.bus.publish("partial", text="")
                    if text:
                        self.bus.publish("transcript", text=text)
                else:
                    partial = json.loads(recognizer.PartialResult()).get("partial", "").strip()
                    if partial != last_partial:
                        last_partial = partial
                        self.bus.publish("partial", text=partial)
            text = json.loads(recognizer.FinalResult()).get("text", "").strip()
            if text:
                self.bus.publish("transcript", text=text)
        except Exception as exc:
            self.bus.publish("error", source="microphone", message=str(exc))
        finally:
            try:
                stream.stop()
                stream.close()
            except Exception:
                pass
            self._running = False
            self.bus.publish("partial", text="")
            self.bus.publish("mic_level", level=0)
            self.bus.publish("status")
            self.bus.publish("info", message="Stopped listening.")
