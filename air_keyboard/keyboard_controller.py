"""
Air keyboard controller — dwell-based touchless key selection.

Manages:
    - text buffer
    - current hovered key
    - dwell timer
    - key activation with repeat guard
"""

import time

from air_keyboard.keyboard_layout import find_key

DWELL_TIME = 0.7


class AirKeyboardController:

    def __init__(self, dwell_time=None):
        self._active = False
        self._text = ""
        self._dwell = dwell_time or DWELL_TIME

        self._hovered_key = None
        self._dwell_start = 0.0
        self._last_activated_key = None

    @property
    def active(self):
        return self._active

    @property
    def text(self):
        return self._text

    @property
    def hovered_key(self):
        return self._hovered_key

    @property
    def dwell_progress(self):
        if self._hovered_key is None:
            return 0.0
        elapsed = time.time() - self._dwell_start
        return min(1.0, elapsed / self._dwell)

    def start(self):
        self._active = True
        self._reset_tracking()

    def stop(self):
        self._active = False
        self._reset_tracking()

    def toggle(self):
        if self._active:
            self.stop()
        else:
            self.start()
        return self._active

    def clear(self):
        self._text = ""
        self._reset_tracking()

    def reset(self):
        self._text = ""
        self._active = False
        self._reset_tracking()

    def _reset_tracking(self):
        self._hovered_key = None
        self._dwell_start = 0.0
        self._last_activated_key = None

    def update_cursor(self, nx, ny):
        """
        Update cursor position in normalized coords (0.0-1.0).
        Returns activated key label or None.
        """
        if not self._active:
            return None

        key = find_key(nx, ny)

        if key is None or key["label"] != (
            self._hovered_key["label"]
            if self._hovered_key else None
        ):
            self._hovered_key = key
            self._dwell_start = time.time()
            self._last_activated_key = None
            return None

        if key is None:
            return None

        elapsed = time.time() - self._dwell_start

        if elapsed < self._dwell:
            return None

        if self._last_activated_key == key["label"]:
            return None

        self._last_activated_key = key["label"]
        self._hovered_key = key
        self._dwell_start = time.time()

        return self._activate(key)

    def _activate(self, key):
        label = key["label"]

        if label == "SPACE":
            self._text += " "
            return "SPACE"
        elif label == "BACK":
            if self._text:
                self._text = self._text[:-1]
            return "BACK"
        elif label == "ENTER":
            return "ENTER"
        else:
            self._text += label
            return label
