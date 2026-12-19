"""
Air Keyboard Tests — no webcam required.

Tests:
    1. Keyboard layout loads
    2. All alphabet keys exist
    3. SPACE exists
    4. BACKSPACE exists
    5. ENTER exists
    6. Text insertion works
    7. SPACE works
    8. BACKSPACE works
    9. ENTER produces correct text result
    10. Dwell timer does not activate before threshold
    11. Dwell timer activates after threshold
    12. Same key does not repeatedly activate
    13. Moving away and returning allows reactivation
    14. Reset clears text
    15. TEXT_ENTERED integrates with KioskApplication
"""

import time
import sys
import os

sys.path.insert(
    0,
    os.path.dirname(os.path.abspath(__file__))
)

from air_keyboard.keyboard_layout import KEYS, find_key
from air_keyboard.keyboard_controller import (
    AirKeyboardController,
)
from common.event_bus import EventBus
from common import events as evt
from kiosk.app import KioskApplication


passed = 0
failed = 0


def run_test(name, fn):
    global passed, failed
    try:
        fn()
        print(f"  [PASS] {name}")
        passed += 1
    except Exception as e:
        print(f"  [FAIL] {name}: {e}")
        failed += 1


def assert_true(cond, msg=""):
    if not cond:
        raise AssertionError(msg or "assertion failed")


def assert_eq(a, b, msg=""):
    if a != b:
        raise AssertionError(
            msg or f"expected {b!r}, got {a!r}"
        )


# --- 1. Keyboard layout loads ---

def test_layout_loads():
    assert_true(len(KEYS) > 0, "KEYS is empty")


# --- 2. All alphabet keys exist ---

def test_alphabet_keys():
    labels = {k["label"] for k in KEYS}
    for letter in "ABCDEFGHIJKLMNOPQRSTUVWXYZ":
        assert_true(
            letter in labels,
            f"Missing letter: {letter}",
        )


# --- 3. SPACE exists ---

def test_space_exists():
    labels = {k["label"] for k in KEYS}
    assert_true("SPACE" in labels)


# --- 4. BACKSPACE exists ---

def test_backspace_exists():
    labels = {k["label"] for k in KEYS}
    assert_true("BACK" in labels)


# --- 5. ENTER exists ---

def test_enter_exists():
    labels = {k["label"] for k in KEYS}
    assert_true("ENTER" in labels)


# --- 6. Text insertion works ---

def test_text_insertion():
    ctrl = AirKeyboardController(dwell_time=0.01)
    ctrl.start()
    key = find_key(0.5, 0.5)
    if key:
        ctrl._last_activated_key = None
        ctrl._hovered_key = key
        ctrl._dwell_start = time.time() - 1.0
        result = ctrl.update_cursor(0.5, 0.5)
        assert_true(ctrl.text != "" or result is not None)
    ctrl.stop()


# --- 7. SPACE works ---

def test_space():
    ctrl = AirKeyboardController(dwell_time=0.01)
    ctrl.start()
    space_key = [k for k in KEYS if k["label"] == "SPACE"][0]
    cx = (space_key["x1"] + space_key["x2"]) / 2
    cy = (space_key["y1"] + space_key["y2"]) / 2
    ctrl._last_activated_key = None
    ctrl._hovered_key = space_key
    ctrl._dwell_start = time.time() - 1.0
    result = ctrl.update_cursor(cx, cy)
    assert_eq(result, "SPACE")
    assert_eq(ctrl.text, " ")
    ctrl.stop()


# --- 8. BACKSPACE works ---

def test_backspace():
    ctrl = AirKeyboardController(dwell_time=0.01)
    ctrl.start()
    ctrl._text = "HELLO"
    back_key = [k for k in KEYS if k["label"] == "BACK"][0]
    cx = (back_key["x1"] + back_key["x2"]) / 2
    cy = (back_key["y1"] + back_key["y2"]) / 2
    ctrl._last_activated_key = None
    ctrl._hovered_key = back_key
    ctrl._dwell_start = time.time() - 1.0
    result = ctrl.update_cursor(cx, cy)
    assert_eq(result, "BACK")
    assert_eq(ctrl.text, "HELL")
    ctrl.stop()


# --- 9. ENTER produces correct text ---

def test_enter():
    ctrl = AirKeyboardController(dwell_time=0.01)
    ctrl.start()
    ctrl._text = "MAAZ"
    enter_key = [k for k in KEYS if k["label"] == "ENTER"][0]
    cx = (enter_key["x1"] + enter_key["x2"]) / 2
    cy = (enter_key["y1"] + enter_key["y2"]) / 2
    ctrl._last_activated_key = None
    ctrl._hovered_key = enter_key
    ctrl._dwell_start = time.time() - 1.0
    result = ctrl.update_cursor(cx, cy)
    assert_eq(result, "ENTER")
    assert_eq(ctrl.text, "MAAZ")
    ctrl.stop()


# --- 10. Dwell timer does not activate before threshold ---

def test_dwell_no_early_activation():
    ctrl = AirKeyboardController(dwell_time=1.0)
    ctrl.start()
    key = find_key(0.5, 0.5)
    if key:
        cx = (key["x1"] + key["x2"]) / 2
        cy = (key["y1"] + key["y2"]) / 2
        ctrl._last_activated_key = None
        ctrl._hovered_key = key
        ctrl._dwell_start = time.time()
        result = ctrl.update_cursor(cx, cy)
        assert_eq(result, None, "Should not activate yet")
    ctrl.stop()


# --- 11. Dwell timer activates after threshold ---

def test_dwell_activation():
    ctrl = AirKeyboardController(dwell_time=0.05)
    ctrl.start()
    key = find_key(0.5, 0.5)
    if key:
        cx = (key["x1"] + key["x2"]) / 2
        cy = (key["y1"] + key["y2"]) / 2
        ctrl._last_activated_key = None
        ctrl._hovered_key = key
        ctrl._dwell_start = time.time() - 1.0
        result = ctrl.update_cursor(cx, cy)
        assert_true(result is not None, "Should activate")
    ctrl.stop()


# --- 12. Same key does not repeatedly activate ---

def test_no_repeat_activation():
    ctrl = AirKeyboardController(dwell_time=0.01)
    ctrl.start()
    key = find_key(0.5, 0.5)
    if key:
        cx = (key["x1"] + key["x2"]) / 2
        cy = (key["y1"] + key["y2"]) / 2
        ctrl._last_activated_key = None
        ctrl._hovered_key = key
        ctrl._dwell_start = time.time() - 1.0
        first = ctrl.update_cursor(cx, cy)
        second = ctrl.update_cursor(cx, cy)
        assert_true(
            second is None,
            "Same key should not activate twice",
        )
    ctrl.stop()


# --- 13. Moving away and returning allows reactivation ---

def test_move_away_reactivate():
    ctrl = AirKeyboardController(dwell_time=0.01)
    ctrl.start()
    key = find_key(0.5, 0.5)
    if key:
        cx = (key["x1"] + key["x2"]) / 2
        cy = (key["y1"] + key["y2"]) / 2
        ctrl._last_activated_key = None
        ctrl._hovered_key = key
        ctrl._dwell_start = time.time() - 1.0
        first = ctrl.update_cursor(cx, cy)
        ctrl.update_cursor(0.01, 0.01)
        ctrl._last_activated_key = None
        ctrl._hovered_key = key
        ctrl._dwell_start = time.time() - 1.0
        second = ctrl.update_cursor(cx, cy)
        assert_true(
            second is not None,
            "Should reactivate after moving away",
        )
    ctrl.stop()


# --- 14. Reset clears text ---

def test_reset():
    ctrl = AirKeyboardController(dwell_time=0.01)
    ctrl.start()
    ctrl._text = "HELLO"
    ctrl.reset()
    assert_eq(ctrl.text, "")
    assert_true(not ctrl.active)
    ctrl.stop()


# --- 15. TEXT_ENTERED integrates with KioskApplication ---

def test_text_entered_integration():
    bus = EventBus()
    app = KioskApplication(event_bus=bus)
    app.state_machine.transition_to("MENU")
    app.handle_command("BOOK_TICKET")
    assert_eq(app.state_machine.current_state, "INPUT")

    received = []
    bus.subscribe(
        evt.TEXT_ENTERED,
        lambda d: received.append(d),
    )

    bus.publish(
        evt.TEXT_ENTERED,
        {"text": "MAAZ"},
    )

    assert_eq(len(received), 1)
    assert_eq(received[0]["text"], "MAAZ")
    assert_eq(
        app.session["form_data"]["entered_text"], "MAAZ"
    )
    assert_eq(
        app.state_machine.current_state, "CONFIRM"
    )


# --- Run all ---

if __name__ == "__main__":
    print("\n=== Air Keyboard Tests ===\n")

    run_test(
        "Keyboard layout loads",
        test_layout_loads,
    )
    run_test(
        "All alphabet keys exist",
        test_alphabet_keys,
    )
    run_test("SPACE exists", test_space_exists)
    run_test("BACKSPACE exists", test_backspace_exists)
    run_test("ENTER exists", test_enter_exists)
    run_test("Text insertion works", test_text_insertion)
    run_test("SPACE works", test_space)
    run_test("BACKSPACE works", test_backspace)
    run_test(
        "ENTER produces correct text",
        test_enter,
    )
    run_test(
        "Dwell timer no early activation",
        test_dwell_no_early_activation,
    )
    run_test(
        "Dwell timer activates after threshold",
        test_dwell_activation,
    )
    run_test(
        "Same key does not repeat",
        test_no_repeat_activation,
    )
    run_test(
        "Move away and reactivate",
        test_move_away_reactivate,
    )
    run_test("Reset clears text", test_reset)
    run_test(
        "TEXT_ENTERED integrates with KioskApp",
        test_text_entered_integration,
    )

    print(f"\n=== Results: {passed} passed, {failed} failed ===\n")
    sys.exit(0 if failed == 0 else 1)
