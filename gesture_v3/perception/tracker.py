import mediapipe as mp
import math
import numpy as np
import time
import os
from mediapipe.tasks import python
from mediapipe.tasks.python import vision


try:
    from .. import config
except ImportError:
    import config


class HandDetectionResult:

    def __init__(self, hand_landmarks=None, primary_index=None,
                 hand_size=0.0, handedness=None):

        self.hand_landmarks = hand_landmarks or []
        self.handedness = handedness or []

        self.primary_index = primary_index

        self.primary_hand = (
            self.hand_landmarks[self.primary_index]
            if self.hand_landmarks and self.primary_index is not None
            else None
        )

        self.primary_handedness = (
            self.handedness[self.primary_index]
            if self.handedness and self.primary_index is not None
            else None
        )

        self.hand_size = hand_size


class HandTracker:
    """
    Wrapper for MediaPipe Hand Landmarker.
    Uses VIDEO mode for temporal consistency.
    """

    def __init__(self, model_path="hand_landmarker.task"):

        self.model_path = model_path

        if not os.path.exists(self.model_path):

            # Try looking one level up if not found
            if os.path.exists("../" + model_path):

                self.model_path = "../" + model_path

            else:
                raise FileNotFoundError(f"Model not found at {model_path}")

        base_options = python.BaseOptions(
            model_asset_path=self.model_path
        )

        options = vision.HandLandmarkerOptions(

            base_options=base_options,

            running_mode=vision.RunningMode.VIDEO,

            num_hands=config.MAX_DETECTED_HANDS,

            min_hand_detection_confidence=0.5,

            min_hand_presence_confidence=0.5,

            min_tracking_confidence=0.5
        )

        self.landmarker = vision.HandLandmarker.create_from_options(options)

       

        self.locked_hand_center = None

        self.lock_timeout = 2.0

        self.last_seen_time = time.time()

    def process(self, image_rgb, timestamp_ms):

        """
        Process frame and return primary hand.
        """

        mp_image = mp.Image(
            image_format=mp.ImageFormat.SRGB,
            data=image_rgb
        )

        result = self.landmarker.detect_for_video(
            mp_image,
            int(timestamp_ms)
        )

        if not result or not getattr(result, 'hand_landmarks', None):

            return HandDetectionResult()

        hands = []
        handedness_list = []

        for hand in result.hand_landmarks:

            landmarks = [lm for lm in hand]

            hands.append(landmarks)

        if getattr(result, 'handedness', None):
            for hand_h in result.handedness:
                if hand_h and len(hand_h) > 0:
                    handedness_list.append(
                        hand_h[0].category_name
                    )
                else:
                    handedness_list.append("Unknown")

        primary_index, primary_size = self._select_primary_hand(hands)

        return HandDetectionResult(
            hand_landmarks=hands,
            primary_index=primary_index,
            hand_size=primary_size,
            handedness=handedness_list
        )

    def _select_primary_hand(self, hands):

        current_time = time.time()

        best_score = -999

        best_index = None

        best_size = 0.0

        best_center = None

        for index, landmarks in enumerate(hands):

            hand_size = self._estimate_hand_size(landmarks)

            center_x = sum(lm.x for lm in landmarks) / len(landmarks)

            center_y = sum(lm.y for lm in landmarks) / len(landmarks)

            center_distance = math.hypot(
                center_x - 0.5,
                center_y - 0.5
            )

            score = (
                hand_size * 2.0
                - center_distance * config.HAND_SELECTION_CENTER_WEIGHT
            )

    

            if self.locked_hand_center is not None:

                locked_x, locked_y = self.locked_hand_center

                distance_to_locked = math.hypot(
                    center_x - locked_x,
                    center_y - locked_y
                )

                # Higher score for nearby locked hand
                score += max(0, 2.0 - distance_to_locked * 10)

            if score > best_score:

                best_score = score

                best_index = index

                best_size = hand_size

                best_center = (center_x, center_y)

     

        if best_center is not None:

            self.locked_hand_center = best_center

            self.last_seen_time = current_time

        # Remove lock if hand disappears
        if current_time - self.last_seen_time > self.lock_timeout:

            self.locked_hand_center = None

        return best_index, best_size

    def _estimate_hand_size(self, landmarks):

        xs = [lm.x for lm in landmarks]

        ys = [lm.y for lm in landmarks]

        width = max(xs) - min(xs)

        height = max(ys) - min(ys)

        wrist = landmarks[0]

        middle_tip = landmarks[12]

        wrist_middle_span = math.hypot(
            wrist.x - middle_tip.x,
            wrist.y - middle_tip.y
        )

        return max(width, height, wrist_middle_span)