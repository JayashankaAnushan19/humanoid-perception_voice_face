# Humanoid Perception: Voice & Face

The perception layer for a humanoid robot. It recognises people by face, learns new faces, speaks, and turns speech into text, all controlled from a web page in your browser. Everything runs offline on a laptop with a webcam and a microphone.

![The web interface](docs/screenshots/web-interface-desktop.png)

## Contents

- [Features](#features)
- [What it doesn't do](#what-it-doesnt-do)
- [Quick start (Windows)](#quick-start-windows)
- [Using the web interface](#using-the-web-interface)
- [Options for starting the server](#options-for-starting-the-server)
- [What's downloaded and what's committed](#whats-downloaded-and-whats-committed)
- [Manual setup (without run.bat)](#manual-setup-without-runbat)
- [Command-line tools](#command-line-tools)
- [Project layout](#project-layout)
- [How it works](#how-it-works)
- [HTTP API](#http-api)
- [Troubleshooting](#troubleshooting)
- [Roadmap](#roadmap)
- [Privacy](#privacy)

## Features

- **Face recognition:** recognises people it knows in the live camera view.
- **Learning new faces:** when it sees someone new, it asks for their name in the browser and remembers them from then on.
- **Greetings:** says "Hello, *name*!" to people it knows, at most once a minute each.
- **Speech-to-text:** offline speech recognition with [Vosk](https://alphacephei.com/vosk/), with live words, a transcript and a mic level meter.
- **Text-to-speech:** type a sentence and the robot says it out loud. Works offline with `pyttsx3`.
- **One-click start:** `run.bat` installs everything and opens the web interface.
- **No internet needed after setup:** no data leaves your computer.

### What it doesn't do

This is an experiment in perception, not a chatbot. **The robot doesn't hold a conversation.** It hears and writes down what people say, but nothing decides a reply. It speaks only:

- "Hello, *name*!" when it recognises someone
- "I see someone new. Please type their name on the screen." when it sees an unknown face
- "Nice to meet you, *name*!" after you name someone
- whatever you type in the **Speak** box

The models it uses each do one job: face recognition tells people apart, Vosk turns speech into text, and pyttsx3 reads text aloud. Talking back would need something extra to decide what to say, such as a language model or a set of fixed answers.

## Quick start (Windows)

1. Install **64-bit Python 3.10** from [python.org](https://www.python.org/downloads/release/python-31011/). During setup, tick **"Add python.exe to PATH"**.
2. Double-click **`run.bat`**.

The first run takes a few minutes. `run.bat`:

1. creates a Python environment in `humanoid_py310_env/`
2. installs everything in `requirements.txt`, including the prebuilt dlib in `wheels/`
3. downloads the offline speech model (about 40 MB) into `models/`
4. starts the web interface and opens it in your browser at **http://127.0.0.1:5000**

Later runs skip any step that's already done and start in a few seconds. Packages are reinstalled only when `requirements.txt` changes. To stop the server, press `Ctrl+C` in the black window or close it.

## Using the web interface

The page updates live: the camera view, the faces in view, what the microphone hears and what the robot says all appear without refreshing.

### Status bar

The top of the page shows four status lights:

| Light | Meaning |
|---|---|
| **Camera** | Green while the camera is running, with the camera number. |
| **Microphone** | Green while it's listening. |
| **Voice** | Blinks blue while the robot is speaking. |
| **Connected** | Green while the page is connected to the server. Red ("Reconnecting…") if the server stopped; the page reconnects by itself when it's back. |

### Vision

- Pick a camera number (`0` is the built-in webcam) and click **Start camera**. To change cameras, stop the camera first.
- Each face gets a box: **green with a name** for people it knows, **orange "Unknown"** for people it doesn't.
- **In view** lists who is in front of the camera right now. The number of frames per second is shown next to it.
- **Say hello to people I know:** says "Hello, *name*!" when someone it knows appears, at most once a minute per person.
- **Speak when I see someone new:** says "I see someone new. Please type their name on the screen." and, after you name them, "Nice to meet you, *name*!".

### Who is this?

This card appears, with an orange border, only when there are new faces to name.

- Each new face shows its picture. Type the person's name and click **Save**.
- **Use what I heard** fills in the last sentence the microphone recognised. Ask the person their name out loud, then click it.
- **Dismiss** throws the picture away. That face won't be asked about again until you restart the server.

To avoid false alarms, it asks about a face only after seeing it in 3 frames in a row. At most 8 faces wait for a name at once.

### Listening

- Choose a microphone (**System default** usually works) and click **Start listening**. Click **↻** to refresh the list after plugging in a mic.
- The **level meter** moves when the mic picks up sound.
- Words appear in *italics* while you're speaking. When you finish a sentence, it's added to the transcript, newest first.
- While the robot is talking, it ignores the microphone so it doesn't transcribe its own voice.
- If the speech model is missing, a warning tells you to run `run.bat` again.

### Speak

Type a sentence and press **Enter** or click **Say it**. The robot says it out loud.

### People I know

- Shows every saved face photo with the person's name.
- **Add a person:** type a name, choose a clear front-facing photo (JPG or PNG) with only that person, and click **Add person**.
- **Remove a photo:** click **✕** on it. If that was the person's only photo, they become unknown again.
- A photo marked **"No face found in this photo"** can't be used for recognition. Replace it with a clearer one.
- One person can have several photos (`Alice.jpg`, `Alice__2.jpg`, …), which helps recognition.

### Activity

A running log of what happened: camera and mic starting and stopping, sentences heard, things the robot said, new faces and errors. Errors also appear as a red pop-up message in the corner.

### On a phone or small screen

The page rearranges itself into one column on narrow screens. See [Options for starting the server](#options-for-starting-the-server) to open it from another device.

<img src="docs/screenshots/web-interface-mobile.png" alt="The web interface on a narrow screen" width="300">

### Saved settings

Your camera number, microphone and the two speech switches are saved in `settings.json` in the project folder, so they're kept between runs. This file isn't committed. To return to the defaults, delete it.

## Options for starting the server

`run.bat` passes any options on to the server, for example `run.bat --port 8080`.

| Option | Default | Meaning |
|---|---|---|
| `--port N` | `5000` | Port for the web interface. |
| `--host ADDRESS` | `127.0.0.1` | `127.0.0.1` accepts connections from this computer only. `0.0.0.0` lets other devices on your network open the page at `http://<this-computer's-IP>:5000`. |
| `--no-browser` | off | Don't open the browser automatically. |

> **Security:** with `--host 0.0.0.0`, anyone on the same network can see the camera and control the robot. Use it only on a network you trust.

## What's downloaded and what's committed

| Item | How you get it |
|---|---|
| Python packages | `pip install -r requirements.txt` |
| dlib | Installed from `wheels/dlib-19.24.1-cp310-cp310-win_amd64.whl` through `requirements.txt`. It's committed because building dlib from source needs CMake and Visual Studio. |
| Vosk speech model | `python scripts/download_model.py` downloads [`vosk-model-small-en-us-0.15`](https://alphacephei.com/vosk/models) into `models/`. It isn't committed because it's large. |
| Face photos | Created by the app in `known_faces/`. They aren't committed because they're personal data. |
| Settings | Created by the app in `settings.json`. Not committed. |

## Manual setup (without run.bat)

```powershell
py -3.10 -m venv humanoid_py310_env
.\humanoid_py310_env\Scripts\activate
pip install -r requirements.txt
python scripts/download_model.py
python -m webapp
```

## Command-line tools

These run without the browser. Run them from the project root with the environment active (`.\humanoid_py310_env\Scripts\activate`).

| Command | What it does |
|---|---|
| `python src/face_recognition_learner.py` | Face recognition in a desktop window. Asks for new people's names in the terminal. Press `q` to quit. |
| `python src/speech_to_text.py` | Speech-to-text in the terminal. Press `Ctrl+C` to stop. |
| `python tools/camera_test.py` | Shows the webcam feed, to check the camera works. |
| `python tools/face_detection_test.py` | Basic OpenCV face detection, with no recognition. |
| `python tools/text_to_speech_test.py` | Says a test sentence, to check the speakers work. |
| `python tools/list_audio_devices.py` | Lists every audio device and its number. |
| `python tools/check_mic_info.py` | Shows details for one audio device. |
| `python tools/mic_level_monitor.py` | Speech-to-text with a live volume bar. |
| `python scripts/download_model.py` | Downloads the speech model if it's missing. |

`src/speech_to_text.py`, `tools/mic_level_monitor.py` and `tools/check_mic_info.py` have the microphone settings written into the script: device `16`, `48000` Hz, `4` channels. Run `tools/list_audio_devices.py`, then change `DEVICE_INDEX`, `SAMPLE_RATE` and `CHANNELS` (or `device_index` in `check_mic_info.py`) at the top of the script to match your mic. The web interface works these out for you.

## Project layout

```
.
├── run.bat                       # One-click setup + launch
├── requirements.txt              # Python packages (includes the local dlib wheel)
├── webapp/                       # Web interface (Flask)
│   ├── __main__.py                   # Entry point: python -m webapp
│   ├── server.py                     # Web routes, live event stream, start options
│   ├── faces.py                      # Camera, face recognition, learning new faces
│   ├── speech.py                     # Offline speech-to-text (Vosk)
│   ├── tts.py                        # Text-to-speech (pyttsx3)
│   ├── events.py                     # Live updates sent to the browser
│   ├── config.py                     # Folder paths and saved settings
│   ├── templates/index.html          # The page
│   └── static/app.js, style.css      # Page behaviour and styling
├── scripts/download_model.py     # Downloads the Vosk speech model
├── src/                          # Command-line versions (no browser)
├── tools/                        # Hardware checks and diagnostics
├── legacy/                       # Earlier versions, kept for reference
├── docs/screenshots/             # Images used in this README
├── wheels/                       # Prebuilt dlib for Windows / Python 3.10
├── known_faces/                  # Face photos (not committed)
└── models/                       # Speech model (downloaded, not committed)
```

## How it works

```
 webcam ──► faces.py ──► recognise / track unknown faces ──► MJPEG video ──┐
                │                                                          │
                └──► tts.py (greetings, prompts)                           ├──► browser
 microphone ──► speech.py (Vosk) ──► words, transcript, level ─────────────┤    (index.html
                                                                           │     + app.js)
 browser buttons ──► server.py (HTTP API) ──► start/stop, names, settings ─┘
```

- **Face recognition** uses [`face_recognition`](https://github.com/ageitgey/face_recognition), which is built on dlib. To keep it fast, each frame is shrunk to half size before faces are found. A face counts as a match when its distance to a known face is 0.6 or less.
- **Live updates** go to the browser through one Server-Sent Events stream (`/api/events`). The video is an MJPEG stream (`/video_feed`).
- **Speech-to-text** opens the microphone in its own format (sample rate and channel count) and passes the first channel to Vosk.
- **Text-to-speech** runs on its own background thread, because `pyttsx3` can't be used from several threads at once.

## HTTP API

The web page uses these endpoints, and other programs (such as the robot's motion controller) can use them too. They all return JSON, except the images and streams.

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/status` | Camera, microphone and speech state, plus settings |
| GET | `/api/events` | Live events (Server-Sent Events): `faces_in_view`, `transcript`, `partial`, `mic_level`, `tts`, `pending_changed`, `known_changed`, `status`, `info`, `error` |
| GET | `/video_feed` | Live camera video with face boxes (MJPEG) |
| POST | `/api/camera/start` · `/api/camera/stop` | Start or stop the camera |
| POST | `/api/speech/start` · `/api/speech/stop` | Start or stop listening |
| GET | `/api/audio/devices` | Microphones you can choose from |
| POST | `/api/say` | Speak a sentence: `{"text": "Hello"}` |
| POST | `/api/settings` | Change `camera_index`, `mic_device`, `greet_known`, `speak_prompts` |
| GET | `/api/faces` | Known people's photos |
| POST | `/api/faces` | Add a person (form fields `name` and `photo`) |
| DELETE | `/api/faces/<file>` | Delete a photo |
| GET | `/api/faces/image/<file>` | A known person's photo |
| GET | `/api/pending` | New faces waiting for a name |
| GET | `/api/pending/<id>.jpg` | Picture of a waiting face |
| POST | `/api/pending/<id>/name` | Name a waiting face: `{"name": "Alice"}` |
| POST | `/api/pending/<id>/dismiss` | Dismiss a waiting face |

Example: make the robot speak from PowerShell:

```powershell
Invoke-RestMethod http://127.0.0.1:5000/api/say -Method Post -ContentType application/json -Body '{"text":"Hello!"}'
```

## Troubleshooting

| Problem | Fix |
|---|---|
| **"Python 3.10 was not found"** | Install 64-bit Python 3.10 (see [Quick start](#quick-start-windows)). Other versions won't work with the dlib wheel. |
| **"Could not open camera 0"** | Close other apps that use the camera (Zoom, Teams, the Camera app), or choose a different camera number. |
| **No speech is recognised** | Watch the level meter. If it doesn't move, choose another microphone. Windows lists each mic several times, once per audio system (MME, WASAPI and so on); the **MME** entries usually work best. |
| **The speech model is missing** | Run `run.bat` again, or `python scripts/download_model.py`. |
| **A photo shows "No face found"** | Use a clear, front-facing photo with some space around the face. |
| **It recognises the wrong person** | Add more photos of each person, in different lighting. |
| **The video is slow** | Good lighting helps. Each face in view adds work, so expect roughly 10 frames per second on a laptop. |
| **Port 5000 is in use** | Start with another port: `run.bat --port 8080`. |
| **Packages look broken** | Delete the `humanoid_py310_env` folder and run `run.bat` again. |

## Roadmap

- [x] Web interface for vision, listening and speech
- [x] Greet recognised people by name, without repeating
- [x] One-click setup and launch (`run.bat`)
- [ ] Ask an unknown person's name by voice and save it automatically
- [ ] Talk back: reply to what it hears (fixed answers or a language model)
- [ ] Voice commands
- [ ] Connect perception to the robot's motion control

## Privacy

Face photos in `known_faces/` are personal data, so `.gitignore` keeps them out of the repository. Only add photos of people who have agreed to it. Everything runs on this computer: no images or audio are sent anywhere.
