"""
Lightweight local kiosk assistant.

Rule-based intent matching — no cloud, no API keys, no ML.
"""

import re


_INTENTS = [
    {
        "intent": "GREETING",
        "patterns": [
            r"\bhello\b", r"\bhi\b", r"\bhey\b",
            r"\bgood\s+morning\b", r"\bgood\s+afternoon\b",
            r"\bgood\s+evening\b", r"\bgreetings\b",
        ],
        "response": (
            "Hello! I am your kiosk assistant. I can help "
            "you book tickets, check status, or use the "
            "touchless features. What would you like to do?"
        ),
    },
    {
        "intent": "HELP",
        "patterns": [
            r"\bhelp\b", r"\bwhat\s+can\s+you\s+do\b",
            r"\bhow\s+can\s+you\s+help\b",
            r"\bwhat\s+do\s+you\s+do\b",
            r"\bi\s+need\s+help\b",
            r"\bsupport\b",
        ],
        "response": (
            "I can assist you with: booking tickets, "
            "checking your booking status, using the air "
            "keyboard, voice commands, and face "
            "authentication. Just ask me anything!"
        ),
    },
    {
        "intent": "BOOKING",
        "patterns": [
            r"\bbook\b", r"\bticket\b",
            r"\bhow\s+(do\s+i|can\s+i)\s+book\b",
            r"\bi\s+want\s+to\s+book\b",
            r"\bbooking\b", r"\breserve\b",
            r"\bpurchase\b",
        ],
        "response": (
            "To book a ticket: go to the Menu and select "
            "'Book Ticket'. You can enter your details "
            "using the touchless air keyboard or voice "
            "commands. Then confirm and authenticate "
            "with your face."
        ),
    },
    {
        "intent": "STATUS",
        "patterns": [
            r"\bcheck\s+(my\s+)?status\b",
            r"\bwhat\s+is\s+my\s+booking\b",
            r"\bbooking\s+status\b",
            r"\bmy\s+status\b", r"\bstatus\b",
        ],
        "response": (
            "To check your status: select 'Check Status' "
            "from the main menu. You can navigate using "
            "gestures, voice, or the keyboard controls."
        ),
    },
    {
        "intent": "SERVICES",
        "patterns": [
            r"\bwhat\s+services\b", r"\bservices?\s+available\b",
            r"\bshow\s+me\s+the\s+services\b",
            r"\bwhat\s+can\s+i\s+(book|do)\b",
            r"\bwhere\s+do\s+i\s+start\b",
            r"\boptions?\b", r"\bmenu\b",
        ],
        "response": (
            "This kiosk offers: Book Ticket, Check Status, "
            "and Help. Select an option from the menu to "
            "get started."
        ),
    },
    {
        "intent": "FACE_AUTH",
        "patterns": [
            r"\bface\s+auth\b", r"\bface\s+recognition\b",
            r"\bwhy\s+.*face\b", r"\bhow\s+.*face\b",
            r"\bauthenticate\b", r"\bface\s+scan\b",
            r"\bcamera\b",
        ],
        "response": (
            "Face authentication verifies your identity "
            "securely. Look at the camera when prompted. "
            "Your face data stays local and is never "
            "sent online."
        ),
    },
    {
        "intent": "AIR_KEYBOARD",
        "patterns": [
            r"\bair\s+keyboard\b", r"\bvirtual\s+keyboard\b",
            r"\bhow\s+do\s+i\s+type\b",
            r"\bhow\s+.*keyboard\b",
            r"\benter\s+text\b", r"\btyping\b",
            r"\bkeyboard\b",
        ],
        "response": (
            "The air keyboard lets you type without "
            "touching the screen. Move your index finger "
            "over a key and hold for 0.7 seconds to "
            "select it. Press [K] to toggle the keyboard."
        ),
    },
    {
        "intent": "VOICE",
        "patterns": [
            r"\bvoice\b", r"\bspeak\b", r"\btalk\b",
            r"\bhow\s+.*voice\b", r"\bmicrophone\b",
            r"\bvoice\s+command\b", r"\bsay\b",
        ],
        "response": (
            "You can use voice commands! Press [V] and "
            "speak clearly. Try saying 'book ticket', "
            "'check status', or 'help'."
        ),
    },
    {
        "intent": "CANCEL",
        "patterns": [
            r"\bcancel\b", r"\bgo\s+back\b",
            r"\bnever\s+mind\b", r"\bforget\s+it\b",
            r"\babort\b",
        ],
        "response": (
            "No problem. You can go back to the menu "
            "by pressing [R] or using a voice command."
        ),
    },
    {
        "intent": "THANKS",
        "patterns": [
            r"\bthank\b", r"\bthanks\b",
            r"\bthank\s+you\b", r"\bappreciate\b",
        ],
        "response": (
            "You are welcome! Let me know if you need "
            "anything else."
        ),
    },
]


_FALLBACK_RESPONSE = (
    "I am not sure about that. You can ask me about "
    "booking, services, status, face authentication, "
    "voice commands, or the air keyboard."
)


_STATE_HINTS = {
    "WELCOME": (
        "You are on the welcome screen. Press [M] or "
        "use a gesture to go to the Menu."
    ),
    "MENU": (
        "You are at the Menu. Choose a service: Book "
        "Ticket, Check Status, Help, or Exit."
    ),
    "INPUT": (
        "You are entering details. Use the touchless "
        "air keyboard [K] or voice [V] to type."
    ),
    "CONFIRM": (
        "You are confirming your transaction. Press "
        "[A] to authenticate or [R] to go back."
    ),
    "AUTHENTICATE": (
        "Look at the camera for face authentication, "
        "or press [F] to scan your face."
    ),
    "COMPLETE": (
        "Your transaction is complete! Press [R] to "
        "return to the Menu."
    ),
    "HELP": (
        "You are in the Help screen. Press [R] to "
        "return to the Menu."
    ),
}


class KioskAssistant:

    def __init__(self):
        pass

    def answer(self, query, context=None):
        """
        Process a user query and return a response.

        Args:
            query: string from the user
            context: optional dict with kiosk state info

        Returns:
            {"response": str, "intent": str, "confidence": float}
        """
        if not query or not isinstance(query, str):
            return self._handle_empty(query)

        normalized = re.sub(r"[^\w\s]", "", query.lower().strip())

        if not normalized:
            return self._handle_empty(query)

        for entry in _INTENTS:
            for pattern in entry["patterns"]:
                if re.search(pattern, normalized):
                    response = entry["response"]
                    state_hint = self._get_state_hint(context)
                    if state_hint:
                        response = response + " " + state_hint
                    return {
                        "response": response,
                        "intent": entry["intent"],
                        "confidence": 0.85,
                    }

        response = _FALLBACK_RESPONSE
        state_hint = self._get_state_hint(context)
        if state_hint:
            response = response + " " + state_hint
        return {
            "response": response,
            "intent": "UNKNOWN",
            "confidence": 0.3,
        }

    def _handle_empty(self, query):
        return {
            "response": (
                "Please ask me a question. I can help with "
                "booking, services, status, and using the "
                "kiosk features."
            ),
            "intent": "EMPTY",
            "confidence": 0.0,
        }

    def _get_state_hint(self, context):
        if not context:
            return None
        state = context.get("state")
        if state and state in _STATE_HINTS:
            return _STATE_HINTS[state]
        return None
