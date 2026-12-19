"""
Event type constants for the common event layer.

All input sources publish events using these types.
The kiosk application subscribes to these events.
"""

# --- Gesture Events ---
GESTURE_CLICK = "GESTURE_CLICK"
GESTURE_RIGHT_CLICK = "GESTURE_RIGHT_CLICK"
GESTURE_SCROLL = "GESTURE_SCROLL"
GESTURE_DRAG_START = "GESTURE_DRAG_START"
GESTURE_DRAG_END = "GESTURE_DRAG_END"
GESTURE_MOVE = "GESTURE_MOVE"

# --- Voice Events (future) ---
VOICE_COMMAND = "VOICE_COMMAND"
VOICE_TEXT = "VOICE_TEXT"
VOICE_FORM_FILL = "VOICE_FORM_FILL"

# --- Face Auth Events (future) ---
FACE_AUTH_SUCCESS = "FACE_AUTH_SUCCESS"
FACE_AUTH_FAIL = "FACE_AUTH_FAIL"

# --- Air Keyboard Events (future) ---
TEXT_ENTERED = "TEXT_ENTERED"

# --- Gesture Password Events (future) ---
PASSWORD_SUCCESS = "PASSWORD_SUCCESS"
PASSWORD_FAIL = "PASSWORD_FAIL"

# --- Kiosk Events ---
KIOSK_STATE_CHANGE = "KIOSK_STATE_CHANGE"
KIOSK_TRANSACTION = "KIOSK_TRANSACTION"

# --- Assistant Events (future) ---
ASSISTANT_QUERY = "ASSISTANT_QUERY"
