"""
CAREKIOSK Voice command parser — converts natural speech to kiosk commands.

Deterministic, no ML required.
"""

from common import commands as cmd


_RULES = [
    (cmd.BOOK_TICKET, [
        "book appointment",
        "book a ticket",
        "book ticket",
        "book an appointment",
        "i want to book",
        "book",
        "appointment",
    ]),
    (cmd.CHECK_STATUS, [
        "get token",
        "queue token",
        "get queue token",
        "check status",
        "check my status",
        "status",
        "token",
    ]),
    (cmd.HELP, [
        "help",
        "i need help",
        "i need some help",
        "assist",
        "assistance",
        "need assistance",
    ]),
    (cmd.BACK, [
        "back",
        "go back",
        "return",
        "previous",
    ]),
    (cmd.NEXT, [
        "next",
        "next option",
        "next one",
    ]),
    (cmd.SELECT, [
        "select",
        "select this",
        "choose",
        "choose this",
    ]),
    (cmd.CONFIRM, [
        "confirm",
        "yes",
        "proceed",
        "okay",
        "ok",
        "continue",
    ]),
    (cmd.CANCEL, [
        "cancel",
        "cancel transaction",
        "cancel this",
    ]),
    (cmd.EXIT, [
        "exit",
        "quit",
        "exit kiosk",
    ]),
    (cmd.SCROLL_UP, [
        "scroll up",
        "up",
    ]),
    (cmd.SCROLL_DOWN, [
        "scroll down",
        "down",
    ]),
]


class VoiceCommandParser:

    def parse(self, text):
        if not text:
            return None

        normalized = text.lower().strip()

        for command, phrases in _RULES:
            for phrase in phrases:
                if phrase in normalized:
                    return command

        return None
