# Humanoid Perception: Voice & Face

The perception layer for a humanoid robot. It recognises people by face, learns new faces, speaks, and turns speech into text, all controlled from a web page in your browser. Everything runs offline on a laptop with a webcam and a microphone.

## Quick start (Windows)

1. Install **64-bit Python 3.10** from [python.org](https://www.python.org/downloads/release/python-31011/). During setup, tick **"Add python.exe to PATH"**.
2. Double-click **`run.bat`**.

The first run takes a few minutes. `run.bat`:

1. creates a Python environment in `humanoid_py310_env/`
2. installs everything in `requirements.txt`, including the prebuilt dlib in `wheels/`
3. downloads the offline speech model (about 40 MB) into `models/`
4. starts the web interface and opens it in your browser at http://127.0.0.1:5000

Later runs skip any step that's already done and start in a few seconds. To stop the server, press `Ctrl+C` in the black window or close it.

## The web interface

| Panel | What it does |
|---|---|
| **Vision** | Starts and stops the camera and shows the live view, with a green box for people it knows and an orange box for people it doesn't. It can say hello to people it knows (at most once a minute each) and speak up when it sees someone new. |
| **Who is this?** | Appears when it sees a new face. Type the person's name, or click **Use what I heard** to fill in the last thing the microphone heard, then click **Save**. From then on it recognises them. |
| **Listening** | Pick a microphone and start offline speech recognition. Shows a live level meter, words as they're being recognised, and a list of finished sentences. It ignores the microphone while the robot is speaking, so it doesn't transcribe its own voice. |
| **Speak** | Type a sentence for the robot to say out loud. |
| **People I know** | Every saved face photo. Add a person by uploading a photo, or delete a photo. |
| **Activity** | A log of what happened and any errors. |

Your choices of camera, microphone and the two speech switches are saved in `settings.json`, which isn't committed.

> The server only accepts connections from this computer. To open the page from another device on your network, run `humanoid_py310_env\Scripts\python -m webapp --host 0.0.0.0`. Anyone on that network can then see the camera, so do this only on a network you trust.

## Project layout

```
.
├── run.bat                       # One-click setup + launch
├── requirements.txt              # Python packages (includes the local dlib wheel)
├── webapp/                       # Web interface (Flask)
│   ├── server.py                     # Routes and live event stream
│   ├── faces.py                      # Camera, face recognition, learning new faces
│   ├── speech.py                     # Offline speech-to-text (Vosk)
│   ├── tts.py                        # Text-to-speech (pyttsx3)
│   ├── events.py, config.py          # Live events, paths and settings
│   ├── templates/index.html
│   └── static/app.js, style.css
├── scripts/download_model.py     # Downloads the Vosk speech model
├── src/                          # Command-line versions (no browser)
│   ├── face_recognition_learner.py
│   └── speech_to_text.py
├── tools/                        # Hardware checks and diagnostics
├── legacy/                       # Earlier versions, kept for reference
├── wheels/                       # Prebuilt dlib for Windows / Python 3.10
├── known_faces/                  # Face photos (not committed)
└── models/                       # Speech model (downloaded, not committed)
```

## What's downloaded and what's committed

| Item | How you get it |
|---|---|
| Python packages | `pip install -r requirements.txt` |
| dlib | Installed from `wheels/dlib-19.24.1-cp310-cp310-win_amd64.whl` through `requirements.txt`. It's committed because building dlib from source needs CMake and Visual Studio. |
| Vosk speech model | `python scripts/download_model.py` downloads [`vosk-model-small-en-us-0.15`](https://alphacephei.com/vosk/models). It isn't committed because it's large. |
| Face photos | Created by the app in `known_faces/`. They aren't committed because they're personal data. |

## Manual setup (without run.bat)

```powershell
py -3.10 -m venv humanoid_py310_env
.\humanoid_py310_env\Scripts\activate
pip install -r requirements.txt
python scripts/download_model.py
python -m webapp
```

## Command-line tools

These run without the browser. Run them from the project root with the environment active.

```powershell
python src/face_recognition_learner.py   # face recognition in a window; asks names in the terminal (q to quit)
python src/speech_to_text.py             # speech-to-text in the terminal (Ctrl+C to stop)

python tools/camera_test.py              # check the webcam
python tools/face_detection_test.py      # basic OpenCV face detection
python tools/text_to_speech_test.py      # check speech output
python tools/list_audio_devices.py       # list microphones and their numbers
python tools/check_mic_info.py           # details of one audio device
python tools/mic_level_monitor.py        # speech-to-text with a volume bar
```

`src/speech_to_text.py` and `tools/mic_level_monitor.py` have the microphone settings written into the script: device `16`, `48000` Hz, `4` channels. Change `DEVICE_INDEX`, `SAMPLE_RATE` and `CHANNELS` at the top to match your mic. The web interface works these out for you.

## Troubleshooting

- **"Python 3.10 was not found"**: install 64-bit Python 3.10 (see Quick start). Other versions won't work with the dlib wheel.
- **"Could not open camera 0"**: close other apps that use the camera (Zoom, Teams, the Camera app), or choose a different camera number.
- **No speech is recognised**: try another microphone in the list. Windows lists each mic several times, once per audio system (MME, WASAPI and so on). The **MME** entries usually work best.
- **A photo shows "No face found"**: use a clear, front-facing photo with some space around the face.

## Roadmap

- [x] Web interface for vision, listening and speech
- [x] Greet recognised people by name, without repeating
- [ ] Ask an unknown person's name by voice and save it automatically
- [ ] Voice commands
- [ ] Connect perception to the robot's motion control

## Privacy

Face photos in `known_faces/` are personal data, so `.gitignore` keeps them out of the repository. Only add photos of people who have agreed to it.
