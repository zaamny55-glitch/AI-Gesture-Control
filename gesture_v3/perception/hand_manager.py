"""
Two-hand management module.

Handles:
- Per-hand independent state (smoothing, classification, position)
- Active hand selection with stability/hysteresis
- Hand switching with configurable delay
- Preventing inactive hand from triggering kiosk events
"""

import time
import math
from gesture_v3 import config
from gesture_v3.perception.smoothing import OneEuroFilter
from gesture_v3.intent.classifier import GestureClassifier


class HandState:
    """Independent state for a single hand."""

    def __init__(self, label):
        self.label = label
        self.landmarks = None
        self.handedness = "Unknown"
        self.gesture = "IDLE"
        self.gesture_confidence = 0.0
        self.gesture_meta = {}
        self.index_tip_x = 0.0
        self.index_tip_y = 0.0
        self.prev_index_x = None
        self.prev_index_y = None
        self.smoothed_x = 0.5
        self.smoothed_y = 0.5
        self.last_seen_time = 0.0
        self.is_visible = False
        self.smoother = OneEuroFilter(
            time.time(),
            [0.5, 0.5],
            min_cutoff=config.ONE_EURO_MIN_CUTOFF,
            beta=config.ONE_EURO_BETA
        )
        self.classifier = GestureClassifier()
        self.prev_gesture = "IDLE"
        self.activation_start = None
        self.stable_since = None

    def update(self, landmarks, handedness, current_time):
        """Update this hand's state from new landmarks."""
        self.landmarks = landmarks
        self.handedness = handedness
        self.is_visible = True
        self.last_seen_time = current_time

        if landmarks:
            raw_x = landmarks[5].x
            raw_y = landmarks[5].y
            filtered = self.smoother(
                current_time, [raw_x, raw_y]
            )
            self.smoothed_x = filtered[0]
            self.smoothed_y = filtered[1]

            self.index_tip_x = landmarks[8].x
            self.index_tip_y = landmarks[8].y

            self.prev_gesture = self.gesture
            self.gesture, self.gesture_meta = (
                self.classifier.process(landmarks)
            )
            self.gesture_confidence = self.gesture_meta.get(
                "confidence", 0.0
            )

    def mark_not_visible(self, current_time):
        """Mark hand as no longer detected."""
        if self.is_visible:
            self.is_visible = False
            self.landmarks = None
            self.gesture = "IDLE"
            self.gesture_confidence = 0.0
            self.gesture_meta = {}
            self.classifier.process(None)

    def get_delta(self):
        """Get position delta since last frame."""
        if self.prev_index_x is None:
            return 0.0, 0.0
        dx = self.smoothed_x - self.prev_index_x
        dy = self.smoothed_y - self.prev_index_y
        return dx, dy

    def store_prev_position(self):
        """Store current position for next frame delta."""
        self.prev_index_x = self.smoothed_x
        self.prev_index_y = self.smoothed_y

    def has_stable_gesture(self, min_duration=None):
        """Check if hand has held a non-IDLE gesture stably."""
        if min_duration is None:
            min_duration = config.HAND_ACTIVATION_STABILITY
        if self.gesture == "IDLE":
            self.stable_since = None
            return False
        now = time.time()
        if self.stable_since is None:
            self.stable_since = now
        return (now - self.stable_since) >= min_duration


class HandManager:
    """
    Manages two hands with active-hand selection.

    Only the ACTIVE hand generates kiosk interaction events.
    The inactive hand is tracked but does not trigger clicks,
    scrolls, or cursor movement.
    """

    def __init__(self):
        self.left_hand = HandState("LEFT")
        self.right_hand = HandState("RIGHT")
        self.active_label = "NONE"
        self.last_switch_time = 0.0
        self.hand_labels = ["LEFT", "RIGHT"]

    def update(self, detection_result, current_time):
        """
        Update both hands from detection result.

        Returns dict with per-hand info and active hand label.
        """
        detected_labels = set()

        if detection_result.hand_landmarks:
            for i, landmarks in enumerate(
                detection_result.hand_landmarks
            ):
                label = "Unknown"
                if i < len(detection_result.handedness):
                    label = detection_result.handedness[i]
                    if label == "Left":
                        label = "LEFT"
                    elif label == "Right":
                        label = "RIGHT"

                if label == "LEFT":
                    self.left_hand.update(
                        landmarks, label, current_time
                    )
                    detected_labels.add("LEFT")
                elif label == "RIGHT":
                    self.right_hand.update(
                        landmarks, label, current_time
                    )
                    detected_labels.add("RIGHT")
                else:
                    if not self.left_hand.is_visible:
                        self.left_hand.update(
                            landmarks, label, current_time
                        )
                        detected_labels.add("LEFT")
                    elif not self.right_hand.is_visible:
                        self.right_hand.update(
                            landmarks, label, current_time
                        )
                        detected_labels.add("RIGHT")

        if "LEFT" not in detected_labels:
            self.left_hand.mark_not_visible(current_time)
        if "RIGHT" not in detected_labels:
            self.right_hand.mark_not_visible(current_time)

        self._select_active_hand(current_time)

        return self.get_state()

    def _select_active_hand(self, current_time):
        """Select which hand is active with stability checks."""
        left_ok = (
            self.left_hand.is_visible
            and self.left_hand.has_stable_gesture()
        )
        right_ok = (
            self.right_hand.is_visible
            and self.right_hand.has_stable_gesture()
        )

        if self.active_label == "NONE":
            if left_ok and not right_ok:
                self.active_label = "LEFT"
                self.last_switch_time = current_time
            elif right_ok and not left_ok:
                self.active_label = "RIGHT"
                self.last_switch_time = current_time
            elif left_ok and right_ok:
                if self.left_hand.gesture not in ("IDLE",):
                    self.active_label = "LEFT"
                else:
                    self.active_label = "RIGHT"
                self.last_switch_time = current_time

        elif self.active_label == "LEFT":
            if not left_ok and right_ok:
                delay = current_time - self.last_switch_time
                if delay >= config.HAND_SWITCH_DELAY:
                    self.active_label = "RIGHT"
                    self.last_switch_time = current_time
            elif not left_ok and not right_ok:
                timeout = (
                    current_time
                    - self.left_hand.last_seen_time
                )
                if timeout > config.ACTIVE_HAND_TIMEOUT:
                    self.active_label = "NONE"

        elif self.active_label == "RIGHT":
            if not right_ok and left_ok:
                delay = current_time - self.last_switch_time
                if delay >= config.HAND_SWITCH_DELAY:
                    self.active_label = "LEFT"
                    self.last_switch_time = current_time
            elif not right_ok and not left_ok:
                timeout = (
                    current_time
                    - self.right_hand.last_seen_time
                )
                if timeout > config.ACTIVE_HAND_TIMEOUT:
                    self.active_label = "NONE"

    def get_active_hand(self):
        """Return the active HandState, or None."""
        if self.active_label == "LEFT":
            return self.left_hand
        elif self.active_label == "RIGHT":
            return self.right_hand
        return None

    def get_state(self):
        """Return full state dict for all hands."""
        return {
            "active_label": self.active_label,
            "left": {
                "visible": self.left_hand.is_visible,
                "handedness": self.left_hand.handedness,
                "gesture": self.left_hand.gesture,
                "confidence": self.left_hand.gesture_confidence,
                "index_x": self.left_hand.smoothed_x,
                "index_y": self.left_hand.smoothed_y,
                "last_seen": self.left_hand.last_seen_time,
            },
            "right": {
                "visible": self.right_hand.is_visible,
                "handedness": self.right_hand.handedness,
                "gesture": self.right_hand.gesture,
                "confidence": self.right_hand.gesture_confidence,
                "index_x": self.right_hand.smoothed_x,
                "index_y": self.right_hand.smoothed_y,
                "last_seen": self.right_hand.last_seen_time,
            },
        }

    def get_active_cursor_kxy(self):
        """Get cursor position from active hand in kiosk coords."""
        active = self.get_active_hand()
        if active is None or not active.is_visible:
            return 0.5, 0.5
        kx = 1.0 - active.smoothed_x
        ky = active.smoothed_y
        return kx, ky

    def get_active_delta(self):
        """Get position delta from active hand."""
        active = self.get_active_hand()
        if active is None:
            return 0.0, 0.0
        return active.get_delta()

    def get_active_gesture(self):
        """Get gesture state from active hand."""
        active = self.get_active_hand()
        if active is None:
            return "IDLE", {}
        return active.gesture, active.gesture_meta

    def store_active_prev_position(self):
        """Store active hand position for next frame."""
        active = self.get_active_hand()
        if active is not None:
            active.store_prev_position()
