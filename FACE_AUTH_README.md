# Face Authentication — Demo Setup

## How to Enroll a Demo User

### Method 1: Webcam Enrollment (recommended)

Run the enrollment script:

```bash
python -m face.enroll_demo
```

This will:
1. Open your webcam
2. Detect your face
3. Capture and save the face template
4. Enroll you as "demo_user"

Press SPACE to capture, Q to quit.

### Method 2: Kiosk Enrollment (during demo)

1. Start the kiosk: `python main_v3.py`
2. Navigate to AUTHENTICATE state (Menu → Book Ticket → Confirm)
3. Press `F` to attempt face authentication
4. If no users are enrolled, you'll see "NO ENROLLED USERS"

## How Authentication Works

1. User navigates to AUTHENTICATE state
2. Press `F` (or gesture/voice triggers auth)
3. Camera captures current frame
4. Face is detected using Haar cascade
5. Detected face is compared to enrolled templates
6. FACE_AUTH_SUCCESS or FACE_AUTH_FAIL is published
7. On success, kiosk transitions to COMPLETE

## Technical Details

- **Detection**: OpenCV Haar Cascade (frontal face)
- **Comparison**: Histogram correlation + pixel MSE
- **Storage**: Local numpy arrays in `data/faces/`
- **No cloud**: Everything runs locally
- **No images stored**: Only mathematical templates

## Files

- `data/faces/*.npy` — Enrolled face templates
- `data/faces/_enrollments.json` — Enrollment metadata
