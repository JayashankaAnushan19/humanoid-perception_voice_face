import os
import sounddevice as sd
import queue
import json
import numpy as np
from vosk import Model, KaldiRecognizer

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODEL_PATH = os.path.join(BASE_DIR, "models", "vosk-model-small-en-us-0.15")

# Run tools/list_audio_devices.py to find the right values for your mic

DEVICE_INDEX = 16
SAMPLE_RATE = 48000
CHANNELS = 4  # your Realtek mic

q = queue.Queue()

def callback(indata, frames, time, status):
    if status:
        print(status)
    # Convert buffer to numpy array, reshape to (frames, channels)
    arr = np.frombuffer(indata, dtype=np.int16)
    if CHANNELS > 1:
        arr = arr.reshape(-1, CHANNELS)
        arr = arr[:, 0]  # take first channel for VOSK
    q.put(arr.tobytes())

model = Model(MODEL_PATH)
rec = KaldiRecognizer(model, SAMPLE_RATE)

print("🎤 Speak now (offline)...")

with sd.RawInputStream(
    samplerate=SAMPLE_RATE,
    blocksize=4000,
    device=DEVICE_INDEX,
    dtype='int16',
    channels=CHANNELS,
    callback=callback
):
    while True:
        data = q.get()
        if rec.AcceptWaveform(data):
            result = json.loads(rec.Result())
            text = result.get("text", "")
            if text.strip():
                print("🗣 You said:", text)
