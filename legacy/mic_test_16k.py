# First code to test mic
# ---------------------------------
# import speech_recognition as sr

# r = sr.Recognizer()
# with sr.Microphone() as source:
#     print("Say something!")
#     audio = r.listen(source)
#     try:
#         print("You said: " + r.recognize_google(audio))
#     except sr.UnknownValueError:
#         print("Could not understand audio")



# For listout the mic list
# --------------------------------
# import speech_recognition as sr

# for index, name in enumerate(sr.Microphone.list_microphone_names()):
#     print(index, name)



# Vosk test at 16 kHz mono on the default mic (superseded by src/speech_to_text.py)
# --------------------------------
import os
import sounddevice as sd
import queue
import json
from vosk import Model, KaldiRecognizer

MODEL_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                          "models", "vosk-model-small-en-us-0.15")

q = queue.Queue()

def callback(indata, frames, time, status):
    q.put(bytes(indata))

model = Model(MODEL_PATH)
rec = KaldiRecognizer(model, 16000)

print("🎤 Speak now (offline)...")

with sd.RawInputStream(
    samplerate=16000,
    blocksize=8000,
    dtype='int16',
    channels=1,
    callback=callback
):
    while True:
        data = q.get()
        if rec.AcceptWaveform(data):
            result = json.loads(rec.Result())
            print("You said:", result.get("text"))
