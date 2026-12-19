"""
CAREKIOSK State Machine — Hospital kiosk flow.

States:
    WELCOME -> MENU -> DEPARTMENT -> APPOINTMENT_DETAILS
    -> CONFIRM -> TOKEN -> COMPLETE -> MENU

    MENU -> SERVICE_FINDER -> SERVICE_DETAILS -> MENU
    MENU -> ASSISTANCE -> MENU
    MENU -> ACCESSIBILITY -> MENU
    MENU -> GET_TOKEN -> TOKEN -> MENU
"""


VALID_STATES = [
    "WELCOME",
    "MENU",
    "DEPARTMENT",
    "APPOINTMENT_DETAILS",
    "CONFIRM",
    "TOKEN",
    "COMPLETE",
    "SERVICE_FINDER",
    "SERVICE_DETAILS",
    "ASSISTANCE",
    "ACCESSIBILITY",
    "GET_TOKEN",
]

VALID_TRANSITIONS = {
    "WELCOME": ["MENU"],
    "MENU": [
        "DEPARTMENT", "GET_TOKEN", "SERVICE_FINDER",
        "ASSISTANCE", "ACCESSIBILITY",
    ],
    "DEPARTMENT": ["APPOINTMENT_DETAILS", "MENU"],
    "APPOINTMENT_DETAILS": ["CONFIRM", "DEPARTMENT"],
    "CONFIRM": ["TOKEN", "APPOINTMENT_DETAILS"],
    "TOKEN": ["COMPLETE", "MENU"],
    "COMPLETE": ["MENU"],
    "SERVICE_FINDER": ["SERVICE_DETAILS", "MENU"],
    "SERVICE_DETAILS": ["SERVICE_FINDER", "MENU"],
    "ASSISTANCE": ["MENU"],
    "ACCESSIBILITY": ["MENU"],
    "GET_TOKEN": ["TOKEN", "MENU"],
}


class StateMachine:

    def __init__(self, initial_state="WELCOME"):
        self._state = initial_state
        self._history = []
        self._scroll_offset = 0

    @property
    def current_state(self):
        return self._state

    @property
    def scroll_offset(self):
        return self._scroll_offset

    def can_transition(self, target_state):
        allowed = VALID_TRANSITIONS.get(self._state, [])
        return target_state in allowed

    def transition_to(self, target_state):
        if not self.can_transition(target_state):
            return False
        self._history.append(self._state)
        self._state = target_state
        self._scroll_offset = 0
        return True

    def scroll(self, direction, max_items=4):
        if direction == "UP":
            self._scroll_offset = max(
                0, self._scroll_offset - 1
            )
        elif direction == "DOWN":
            self._scroll_offset = min(
                max_items - 1, self._scroll_offset + 1
            )
        return self._scroll_offset

    def reset(self):
        self._history.clear()
        self._state = "WELCOME"
        self._scroll_offset = 0

    def get_history(self):
        return list(self._history)
