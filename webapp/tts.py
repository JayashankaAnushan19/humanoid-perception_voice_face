"""Text-to-speech on a single background thread (pyttsx3 is not thread-safe)."""
import queue
import threading


class Speaker:
    def __init__(self, bus):
        self._bus = bus
        self._queue = queue.Queue()
        self.speaking = False
        threading.Thread(target=self._run, name="tts", daemon=True).start()

    def say(self, text):
        text = (text or "").strip()
        if text:
            self._queue.put(text[:500])

    def _run(self):
        try:  # SAPI5 on Windows needs COM initialised on this thread
            import pythoncom
            pythoncom.CoInitialize()
        except Exception:
            pass
        import pyttsx3

        engine = None
        while True:
            text = self._queue.get()
            try:
                if engine is None:
                    engine = pyttsx3.init()
                self._bus.publish("tts", text=text)
                self.speaking = True
                engine.say(text)
                engine.runAndWait()
            except Exception as exc:
                engine = None  # recreate the engine next time
                self._bus.publish("error", source="speech output", message=str(exc))
            finally:
                self.speaking = False
