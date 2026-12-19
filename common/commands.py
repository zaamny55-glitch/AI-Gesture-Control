"""
Command constants.

Input events translate into commands that the kiosk processes.
For example:
    GESTURE_CLICK  -> CLICK
    VOICE_COMMAND("book ticket") -> BOOK_TICKET
"""

# --- Navigation ---
CLICK = "CLICK"
RIGHT_CLICK = "RIGHT_CLICK"
SCROLL_UP = "SCROLL_UP"
SCROLL_DOWN = "SCROLL_DOWN"
MOVE = "MOVE"
BACK = "BACK"
NEXT = "NEXT"
SELECT = "SELECT"
CONFIRM = "CONFIRM"
CANCEL = "CANCEL"

# --- Kiosk Service ---
BOOK_TICKET = "BOOK_TICKET"
CHECK_STATUS = "CHECK_STATUS"
HELP = "HELP"
EXIT = "EXIT"
