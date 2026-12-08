# Humanoid Perception: Voice & Face

The perception layer for a humanoid robot. It recognises people by face, learns new faces, speaks, and turns speech into text. Everything runs offline on a laptop with a webcam and a microphone.

## Features

- **Face recognition and learning.** Recognises known people from photos in `known_faces/`. When it sees a new face, it asks for the person's name and saves the face so it recognises them next time.
- **Text-to-speech.** Speaks through `pyttsx3`, with no internet connection needed.
- **Speech-to-text.** Transcribes microphone input with [Vosk](https://alphacephei.com/vosk/), also offline.

## Project layout

```
.
├── src/                          # Main programs
│   ├── face_recognition_learner.py   # Recognise faces, learn unknown ones
│   └── speech_to_text.py             # Live offline speech recognition (Vosk)
├── tools/                        # Hardware checks and diagnostics
│   ├── camera_test.py                # Show the webcam feed
│   ├── face_detection_test.py        # Basic OpenCV Haar-cascade face detection
│   ├── text_to_speech_test.py        # Say a test sentence
│   ├── list_audio_devices.py         # List microphones and their indexes
│   ├── check_mic_info.py             # Show details for one audio device
│   └── mic_level_monitor.py          # Speech-to-text with a live volume bar
├── legacy/                       # Earlier versions, kept for reference
├── known_faces/                  # Face photos (not committed)
├── models/                       # Vosk model (not committed)
├── wheels/                       # Prebuilt dlib wheel for Windows / Python 3.10
└── requirements.txt
```

## Setup

You need **Python 3.10** (64-bit).

1. **Create a virtual environment**

   ```powershell
   python -m venv humanoid_py310_env
   .\humanoid_py310_env\Scripts\activate
   ```

2. **Install dlib.** Building dlib from source on Windows needs CMake and Visual Studio, so use the prebuilt wheel instead:

   ```powershell
   pip install wheels\dlib-19.24.1-cp310-cp310-win_amd64.whl
   ```

3. **Install the other packages**

   ```powershell
   pip install numpy==1.25.2 opencv-python==4.10.0.84 face_recognition==1.3.0 pyttsx3==2.90 sounddevice==0.5.2 vosk==0.3.45 matplotlib==3.7.2
   ```

   `requirements.txt` has the same versions. It also pins dlib, so use it only if you can build dlib yourself.

4. **Download the Vosk model.** Get [`vosk-model-small-en-us-0.15`](https://alphacephei.com/vosk/models) and unzip it so that this folder exists:

   ```
   models/vosk-model-small-en-us-0.15/
   ```

5. **Add known faces (optional).** Put clear, front-facing photos in `known_faces/`, named after each person, for example `known_faces/Alice.jpg`. You can also let the main program learn faces as it runs.

## Usage

Run these from the project root, with the virtual environment active.

```powershell
# Face recognition: press q to quit
python src/face_recognition_learner.py

# Offline speech-to-text: press Ctrl+C to stop
python src/speech_to_text.py
```

### Configuring the microphone

`src/speech_to_text.py` is set up for one particular mic: device `16`, `48000` Hz, `4` channels. To find the right values for your machine, run:

```powershell
python tools/list_audio_devices.py
```

Then update `DEVICE_INDEX`, `SAMPLE_RATE` and `CHANNELS` at the top of the script.

## Roadmap

- [ ] Ask an unknown person's name by voice instead of typing it
- [ ] Greet recognised people by name, without repeating
- [ ] Combine face and voice into one interaction loop
- [ ] Connect perception to the robot's motion control

## Privacy

Face photos in `known_faces/` are personal data, so `.gitignore` keeps them out of the repository. Only add photos of people who have agreed to it.
