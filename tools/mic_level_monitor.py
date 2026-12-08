import os
import sounddevice as sd
import queue
import json
import numpy as np
from vosk import Model, KaldiRecognizer

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODEL_PATH = os.path.join(BASE_DIR, "models", "vosk-model-small-en-us-0.15")

DEVICE_INDEX = 16
SAMPLE_RATE = 48000
CHANNELS = 4

q = queue.Queue()

def callback(indata, frames, time, status):
    if status:
        print(status)
    # Convert buffer to array
    arr = np.frombuffer(indata, dtype=np.int16)
    if CHANNELS > 1:
        arr = arr.reshape(-1, CHANNELS)
        arr = arr[:, 0]  # take first channel
    q.put(arr.tobytes())

model = Model(MODEL_PATH)
rec = KaldiRecognizer(model, SAMPLE_RATE)

print("🎤 Speak now (offline)...")

def volume_bar(arr):
    samples = np.frombuffer(arr, dtype=np.int16)
    # Use absolute mean to get bigger values
    vol = int(np.mean(np.abs(samples)) / 500)  
    vol = min(vol, 50)*10
    print("🔊 [" + "#"*vol + " "*(50-vol) + "]", end="\r")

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
        volume_bar(data)
        if rec.AcceptWaveform(data):
            result = json.loads(rec.Result())
            text = result.get("text", "")
            if text.strip():
                print("\n🗣 You said:", text)
