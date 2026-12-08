import cv2
import face_recognition
import pyttsx3
import numpy as np
import os

engine = pyttsx3.init()

# Paths are relative to the project root, so the script runs from any folder
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KNOWN_FACES_DIR = os.path.join(BASE_DIR, "known_faces")

# Ensure known_faces folder exists
os.makedirs(KNOWN_FACES_DIR, exist_ok=True)

# Load known faces
known_face_encodings = []
known_face_names = []

def load_known_faces():
    known_face_encodings.clear()
    known_face_names.clear()
    for filename in os.listdir(KNOWN_FACES_DIR):
        if filename.lower().endswith(('.jpg', '.jpeg', '.png')):
            img_path = os.path.join(KNOWN_FACES_DIR, filename)
            img = face_recognition.load_image_file(img_path)
            encs = face_recognition.face_encodings(img)
            if encs:
                known_face_encodings.append(encs[0])
                known_face_names.append(os.path.splitext(filename)[0])

load_known_faces()

# To avoid asking name multiple times for same unknown face
unknown_faces_memory = []

cap = cv2.VideoCapture(0)
if not cap.isOpened():
    print("Error: Camera not accessible")
    exit()

while True:
    ret, frame = cap.read()
    if not ret:
        continue

    rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)  # dlib needs a contiguous RGB array
    face_locations = face_recognition.face_locations(rgb_frame)
    face_encodings = face_recognition.face_encodings(rgb_frame, face_locations)

    for face_encoding, face_location in zip(face_encodings, face_locations):
        name = "Unknown"
        if known_face_encodings:
            matches = face_recognition.compare_faces(known_face_encodings, face_encoding)
            distances = face_recognition.face_distance(known_face_encodings, face_encoding)
            if len(distances) > 0:
                best_idx = np.argmin(distances)
                if matches[best_idx]:
                    name = known_face_names[best_idx]

        top, right, bottom, left = face_location
        cv2.rectangle(frame, (left, top), (right, bottom), (0, 255, 0), 2)
        cv2.putText(frame, name, (left, top - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 0), 2)

        # Handle unknown face
        if name == "Unknown":
            # Check if this face is already asked
            match_to_memory = False
            for mem_enc in unknown_faces_memory:
                if face_recognition.compare_faces([mem_enc], face_encoding)[0]:
                    match_to_memory = True
                    break

            if not match_to_memory:
                # Store in memory so we don't ask again immediately
                unknown_faces_memory.append(face_encoding)

                # Take the best frame and ask name
                engine.say("Unknown face detected. Please type the name in CMD.")
                engine.runAndWait()
                user_name = input("Enter name for unknown face: ").strip()
                if user_name:
                    # Crop and save face
                    # Keep a margin around the face so it can be detected again on reload
                    mx, my = (right - left) // 2, (bottom - top) // 2
                    h, w = frame.shape[:2]
                    face_img = frame[max(0, top - my):min(h, bottom + my), max(0, left - mx):min(w, right + mx)]
                    save_path = os.path.join(KNOWN_FACES_DIR, f"{user_name}.jpg")
                    cv2.imwrite(save_path, face_img)
                    print(f"Saved {user_name} to known_faces folder.")
                    load_known_faces()  # Reload faces to include new one

    cv2.imshow("Face Recognition", frame)
    if cv2.waitKey(1) & 0xFF == ord('q'):
        break

cap.release()
cv2.destroyAllWindows()
