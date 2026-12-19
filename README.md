# AI-Powered Gesture Control for Public Touchscreens

A Python-based touchless interaction project that explores controlling computer interfaces using hand gestures and webcam-based computer vision.

## Project Overview

This project was developed as an academic group project. I independently drove the implementation using AI-assisted coding tools, from generating and refining code to bringing the project components together.

The goal was to explore more accessible, touch-free interaction with public computer interfaces.

## Features

The project includes the following features and modules:

- **Hand Tracking:** Detects and tracks hand landmarks using a webcam.
- **Gesture-Based Cursor Control:** Moves the mouse cursor using hand movements.
- **Gesture Clicking:** Supports left-click and right-click gestures.
- **Kiosk Interface:** Provides a graphical interface for touchless public-kiosk interaction.
- **QR Code Generation:** Generates QR codes for kiosk-related information.
- **Face Authentication Module:** Includes face detection and authentication functionality.
- **Air Keyboard Module:** Includes an interface for gesture-based keyboard interaction.

Some modules were tested individually, while full integration and reliability across all features remain incomplete.

## Technologies Used

- Python
- OpenCV
- MediaPipe
- NumPy
- PyAutoGUI
- PyGetWindow
- SpeechRecognition
- PyAudio
- QRCode
- Pillow

## Project Structure

```text
AI-Gesture-Control/
│
├── air_keyboard/
├── assistant/
├── common/
├── face/
├── gesture_v3/
├── i18n/
├── kiosk/
├── storage/
├── voice/
│
├── main_v3.py
├── config.py
├── gesture_recognition.py
├── hand_tracking.py
├── mouse_control.py
├── requirements.txt
│
└── README.md
```

## Installation and Setup

### 1. Clone the repository

```bash
git clone https://github.com/YOUR-GITHUB-USERNAME/AI-Gesture-Control.git
cd AI-Gesture-Control
```

### 2. Install dependencies

```bash
pip install -r requirements.txt
```

### 3. Run the application

Make sure your webcam is connected and the required MediaPipe model file is present in the project root.

```bash
python main_v3.py
```

Press `Q` to quit the application, where supported by the running interface.

## Known Limitations

- Not all modules are fully integrated into the main application.
- Some features may behave inconsistently depending on the environment and hardware.
- Further testing, debugging and integration work are required.

## Development Approach

This project involved AI-assisted development. AI coding tools were used to generate and refine implementation code. The project was developed and tested through iterative experimentation.

## Future Improvements

- Improve gesture recognition accuracy and reliability.
- Complete integration of the individual modules.
- Improve face authentication and air keyboard workflows.
- Improve usability and accessibility.
- Add more robust testing and error handling.

---

**Academic Project | AI & Data Science**