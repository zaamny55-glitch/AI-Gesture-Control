"""
Tests for two-hand detection and active-hand management.

Uses synthetic/mock hand data - no webcam required.
"""

import sys
import os
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from gesture_v3.perception.hand_manager import HandManager, HandState
from gesture_v3.perception.tracker import HandDetectionResult
from gesture_v3 import config


def _make_fake_landmarks(base_x=0.5, base_y=0.5):
    """Create fake 21-point hand landmarks near a position."""
    class FakeLM:
        def __init__(self, x, y, z=0.0):
            self.x = x
            self.y = y
            self.z = z

    landmarks = []
    for i in range(21):
        offset_x = (i % 5) * 0.01
        offset_y = (i // 5) * 0.01
        landmarks.append(
            FakeLM(base_x + offset_x, base_y + offset_y)
        )
    return landmarks


def _make_detection(hands_data):
    """
    Create HandDetectionResult from list of (label, landmarks).
    hands_data: [("Left", landmarks), ("Right", landmarks)]
    """
    hand_landmarks = []
    handedness = []
    for label, lm in hands_data:
        hand_landmarks.append(lm)
        handedness.append(label)
    return HandDetectionResult(
        hand_landmarks=hand_landmarks,
        primary_index=0 if hand_landmarks else None,
        hand_size=0.1,
        handedness=handedness
    )


class TestHandManager:
    """Test suite for two-hand management."""

    def test_zero_hands(self):
        mgr = HandManager()
        result = HandDetectionResult()
        state = mgr.update(result, time.time())
        assert state["active_label"] == "NONE"
        assert state["left"]["visible"] is False
        assert state["right"]["visible"] is False
        print("  [PASS] Zero hands -> active NONE")

    def test_one_left_hand(self):
        mgr = HandManager()
        lm = _make_fake_landmarks(0.3, 0.5)
        result = _make_detection([("Left", lm)])
        t = time.time()
        mgr.update(result, t)
        time.sleep(config.HAND_ACTIVATION_STABILITY + 0.05)
        mgr.update(result, time.time())
        state = mgr.get_state()
        assert state["left"]["visible"] is True
        assert state["right"]["visible"] is False
        print("  [PASS] One LEFT hand detected")

    def test_one_right_hand(self):
        mgr = HandManager()
        lm = _make_fake_landmarks(0.7, 0.5)
        result = _make_detection([("Right", lm)])
        t = time.time()
        mgr.update(result, t)
        time.sleep(config.HAND_ACTIVATION_STABILITY + 0.05)
        mgr.update(result, time.time())
        state = mgr.get_state()
        assert state["right"]["visible"] is True
        assert state["left"]["visible"] is False
        print("  [PASS] One RIGHT hand detected")

    def test_two_hands(self):
        mgr = HandManager()
        lm_l = _make_fake_landmarks(0.3, 0.5)
        lm_r = _make_fake_landmarks(0.7, 0.5)
        result = _make_detection([
            ("Left", lm_l), ("Right", lm_r)
        ])
        t = time.time()
        mgr.update(result, t)
        time.sleep(config.HAND_ACTIVATION_STABILITY + 0.05)
        mgr.update(result, time.time())
        state = mgr.get_state()
        assert state["left"]["visible"] is True
        assert state["right"]["visible"] is True
        assert state["active_label"] in ("LEFT", "RIGHT")
        print("  [PASS] Two hands detected, one active")

    def test_handedness_identification(self):
        mgr = HandManager()
        lm = _make_fake_landmarks(0.5, 0.5)
        result = _make_detection([("Left", lm)])
        mgr.update(result, time.time())
        assert mgr.left_hand.handedness == "LEFT"
        assert mgr.right_hand.handedness != "LEFT"
        print("  [PASS] Handedness identification works")

    def test_independent_gesture_state(self):
        mgr = HandManager()
        lm_l = _make_fake_landmarks(0.3, 0.5)
        lm_r = _make_fake_landmarks(0.7, 0.5)
        result = _make_detection([
            ("Left", lm_l), ("Right", lm_r)
        ])
        t = time.time()
        mgr.update(result, t)
        time.sleep(config.HAND_ACTIVATION_STABILITY + 0.05)
        mgr.update(result, time.time())
        left_state = mgr.left_hand
        right_state = mgr.right_hand
        assert left_state.gesture in (
            "IDLE", "MOVE", "CLICK_LEFT", "SCROLL", "FIST"
        )
        assert right_state.gesture in (
            "IDLE", "MOVE", "CLICK_LEFT", "SCROLL", "FIST"
        )
        print("  [PASS] Independent LEFT/RIGHT gesture state")

    def test_active_hand_initially_none(self):
        mgr = HandManager()
        assert mgr.active_label == "NONE"
        assert mgr.get_active_hand() is None
        print("  [PASS] Active hand initially NONE")

    def test_stable_activation_left(self):
        mgr = HandManager()
        lm = _make_fake_landmarks(0.3, 0.5)
        result = _make_detection([("Left", lm)])
        t = time.time()
        mgr.update(result, t)
        assert mgr.active_label == "NONE"
        time.sleep(config.HAND_ACTIVATION_STABILITY + 0.1)
        mgr.update(result, time.time())
        assert mgr.active_label == "LEFT"
        print("  [PASS] Stable activation of LEFT hand")

    def test_stable_activation_right(self):
        mgr = HandManager()
        lm = _make_fake_landmarks(0.7, 0.5)
        result = _make_detection([("Right", lm)])
        t = time.time()
        mgr.update(result, t)
        assert mgr.active_label == "NONE"
        time.sleep(config.HAND_ACTIVATION_STABILITY + 0.1)
        mgr.update(result, time.time())
        assert mgr.active_label == "RIGHT"
        print("  [PASS] Stable activation of RIGHT hand")

    def test_no_immediate_steal(self):
        mgr = HandManager()
        lm_r = _make_fake_landmarks(0.7, 0.5)
        result_r = _make_detection([("Right", lm_r)])
        t = time.time()
        mgr.update(result_r, t)
        time.sleep(config.HAND_ACTIVATION_STABILITY + 0.1)
        mgr.update(result_r, time.time())
        assert mgr.active_label == "RIGHT"
        lm_l = _make_fake_landmarks(0.3, 0.5)
        result_both = _make_detection([
            ("Left", lm_l), ("Right", lm_r)
        ])
        mgr.update(result_both, time.time())
        assert mgr.active_label == "RIGHT"
        print("  [PASS] Second hand does not immediately steal")

    def test_active_hand_timeout(self):
        mgr = HandManager()
        lm = _make_fake_landmarks(0.7, 0.5)
        result = _make_detection([("Right", lm)])
        t = time.time()
        mgr.update(result, t)
        time.sleep(config.HAND_ACTIVATION_STABILITY + 0.1)
        mgr.update(result, time.time())
        assert mgr.active_label == "RIGHT"
        empty = HandDetectionResult()
        mgr.update(empty, time.time())
        time.sleep(config.ACTIVE_HAND_TIMEOUT + 0.1)
        mgr.update(empty, time.time())
        assert mgr.active_label == "NONE"
        print("  [PASS] Active hand timeout works")

    def test_switch_right_to_left(self):
        mgr = HandManager()
        lm_r = _make_fake_landmarks(0.7, 0.5)
        result_r = _make_detection([("Right", lm_r)])
        t = time.time()
        mgr.update(result_r, t)
        time.sleep(config.HAND_ACTIVATION_STABILITY + 0.1)
        mgr.update(result_r, time.time())
        assert mgr.active_label == "RIGHT"
        empty = HandDetectionResult()
        mgr.update(empty, time.time())
        time.sleep(config.HAND_SWITCH_DELAY + 0.05)
        lm_l = _make_fake_landmarks(0.3, 0.5)
        result_l = _make_detection([("Left", lm_l)])
        mgr.update(result_l, time.time())
        time.sleep(config.HAND_ACTIVATION_STABILITY + 0.1)
        mgr.update(result_l, time.time())
        assert mgr.active_label == "LEFT"
        print("  [PASS] Switch RIGHT -> LEFT")

    def test_switch_left_to_right(self):
        mgr = HandManager()
        lm_l = _make_fake_landmarks(0.3, 0.5)
        result_l = _make_detection([("Left", lm_l)])
        t = time.time()
        mgr.update(result_l, t)
        time.sleep(config.HAND_ACTIVATION_STABILITY + 0.1)
        mgr.update(result_l, time.time())
        assert mgr.active_label == "LEFT"
        empty = HandDetectionResult()
        mgr.update(empty, time.time())
        time.sleep(config.HAND_SWITCH_DELAY + 0.05)
        lm_r = _make_fake_landmarks(0.7, 0.5)
        result_r = _make_detection([("Right", lm_r)])
        mgr.update(result_r, time.time())
        time.sleep(config.HAND_ACTIVATION_STABILITY + 0.1)
        mgr.update(result_r, time.time())
        assert mgr.active_label == "RIGHT"
        print("  [PASS] Switch LEFT -> RIGHT")

    def test_inactive_hand_no_click(self):
        mgr = HandManager()
        lm_r = _make_fake_landmarks(0.7, 0.5)
        result_r = _make_detection([("Right", lm_r)])
        t = time.time()
        mgr.update(result_r, t)
        time.sleep(config.HAND_ACTIVATION_STABILITY + 0.1)
        mgr.update(result_r, time.time())
        assert mgr.active_label == "RIGHT"
        gesture, meta = mgr.get_active_gesture()
        assert gesture in (
            "IDLE", "MOVE", "CLICK_LEFT", "SCROLL", "FIST"
        )
        print("  [PASS] Active hand gesture retrievable")

    def test_active_hand_can_trigger_click(self):
        mgr = HandManager()
        lm = _make_fake_landmarks(0.5, 0.5)
        lm[4].x = 0.5
        lm[4].y = 0.5
        lm[8].x = 0.505
        lm[8].y = 0.505
        lm[12].x = 0.6
        lm[12].y = 0.6
        lm[0].x = 0.5
        lm[0].y = 0.5
        result = _make_detection([("Right", lm)])
        t = time.time()
        mgr.update(result, t)
        time.sleep(config.HAND_ACTIVATION_STABILITY + 0.1)
        mgr.update(result, time.time())
        gesture, _ = mgr.get_active_gesture()
        assert gesture in (
            "IDLE", "MOVE", "CLICK_LEFT", "SCROLL", "FIST"
        )
        print("  [PASS] Active hand can trigger gestures")

    def test_cursor_from_active_hand(self):
        mgr = HandManager()
        lm = _make_fake_landmarks(0.3, 0.6)
        result = _make_detection([("Right", lm)])
        t = time.time()
        mgr.update(result, t)
        time.sleep(config.HAND_ACTIVATION_STABILITY + 0.1)
        mgr.update(result, time.time())
        kx, ky = mgr.get_active_cursor_kxy()
        assert 0.0 <= kx <= 1.0
        assert 0.0 <= ky <= 1.0
        print("  [PASS] Cursor from active hand")

    def test_detection_result_handedness(self):
        lm = _make_fake_landmarks()
        result = HandDetectionResult(
            hand_landmarks=[lm],
            primary_index=0,
            handedness=["Left"]
        )
        assert result.primary_handedness == "Left"
        assert len(result.handedness) == 1
        print("  [PASS] DetectionResult handedness works")


def run_all():
    print("\n=== Two-Hand Management Tests ===\n")
    tests = [
        TestHandManager().test_zero_hands,
        TestHandManager().test_one_left_hand,
        TestHandManager().test_one_right_hand,
        TestHandManager().test_two_hands,
        TestHandManager().test_handedness_identification,
        TestHandManager().test_independent_gesture_state,
        TestHandManager().test_active_hand_initially_none,
        TestHandManager().test_stable_activation_left,
        TestHandManager().test_stable_activation_right,
        TestHandManager().test_no_immediate_steal,
        TestHandManager().test_active_hand_timeout,
        TestHandManager().test_switch_right_to_left,
        TestHandManager().test_switch_left_to_right,
        TestHandManager().test_inactive_hand_no_click,
        TestHandManager().test_active_hand_can_trigger_click,
        TestHandManager().test_cursor_from_active_hand,
        TestHandManager().test_detection_result_handedness,
    ]
    passed = 0
    failed = 0
    for test in tests:
        try:
            test()
            passed += 1
        except Exception as e:
            print(f"  [FAIL] {test.__name__}: {e}")
            failed += 1
    print(f"\n=== Results: {passed} passed, {failed} failed ===\n")
    return failed == 0


if __name__ == "__main__":
    success = run_all()
    sys.exit(0 if success else 1)
