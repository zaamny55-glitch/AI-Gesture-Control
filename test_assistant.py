"""
Assistant Tests — no webcam, no microphone, no internet required.

Tests:
    1. Assistant imports
    2. Assistant initializes
    3. Greeting query
    4. Help query
    5. Booking query
    6. Status query
    7. Services query
    8. Face-auth query
    9. Air-keyboard query
    10. Voice query
    11. Cancel query
    12. Thanks query
    13. Unknown query
    14. Empty query
    15. Context-aware query in INPUT
    16. Context-aware query in AUTHENTICATE
    17. ASSISTANT_QUERY event integration
    18. Assistant response reaches KioskApplication/session
"""

import sys
import os

sys.path.insert(
    0,
    os.path.dirname(os.path.abspath(__file__))
)

from assistant.assistant_engine import KioskAssistant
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


def assert_in(sub, s, msg=""):
    if sub not in s:
        raise AssertionError(
            msg or f"{sub!r} not in {s!r}"
        )


# --- 1. Assistant imports ---

def test_import():
    from assistant.assistant_engine import KioskAssistant
    assert_true(True)


# --- 2. Assistant initializes ---

def test_init():
    a = KioskAssistant()
    assert_true(a is not None)


# --- 3. Greeting query ---

def test_greeting():
    a = KioskAssistant()
    r = a.answer("hello")
    assert_eq(r["intent"], "GREETING")
    assert_true(r["confidence"] > 0.5)
    assert_in("assistant", r["response"].lower())


# --- 4. Help query ---

def test_help():
    a = KioskAssistant()
    r = a.answer("help")
    assert_eq(r["intent"], "HELP")
    assert_in("book", r["response"].lower())


# --- 5. Booking query ---

def test_booking():
    a = KioskAssistant()
    r = a.answer("how do I book a ticket")
    assert_eq(r["intent"], "BOOKING")
    assert_in("book", r["response"].lower())


# --- 6. Status query ---

def test_status():
    a = KioskAssistant()
    r = a.answer("check my status")
    assert_eq(r["intent"], "STATUS")
    assert_in("status", r["response"].lower())


# --- 7. Services query ---

def test_services():
    a = KioskAssistant()
    r = a.answer("what services are available")
    assert_eq(r["intent"], "SERVICES")
    assert_in("ticket", r["response"].lower())


# --- 8. Face-auth query ---

def test_face_auth():
    a = KioskAssistant()
    r = a.answer("how does face authentication work")
    assert_eq(r["intent"], "FACE_AUTH")
    assert_in("face", r["response"].lower())


# --- 9. Air-keyboard query ---

def test_air_keyboard():
    a = KioskAssistant()
    r = a.answer("how do I use the air keyboard")
    assert_eq(r["intent"], "AIR_KEYBOARD")
    assert_in("keyboard", r["response"].lower())


# --- 10. Voice query ---

def test_voice():
    a = KioskAssistant()
    r = a.answer("how do I use voice commands")
    assert_eq(r["intent"], "VOICE")
    assert_in("voice", r["response"].lower())


# --- 11. Cancel query ---

def test_cancel():
    a = KioskAssistant()
    r = a.answer("cancel")
    assert_eq(r["intent"], "CANCEL")
    assert_in("back", r["response"].lower())


# --- 12. Thanks query ---

def test_thanks():
    a = KioskAssistant()
    r = a.answer("thank you")
    assert_eq(r["intent"], "THANKS")
    assert_in("welcome", r["response"].lower())


# --- 13. Unknown query ---

def test_unknown():
    a = KioskAssistant()
    r = a.answer("quantum physics is fascinating")
    assert_eq(r["intent"], "UNKNOWN")
    assert_true(r["confidence"] < 0.5)


# --- 14. Empty query ---

def test_empty():
    a = KioskAssistant()
    r = a.answer("")
    assert_eq(r["intent"], "EMPTY")
    assert_eq(r["confidence"], 0.0)

    r2 = a.answer(None)
    assert_eq(r2["intent"], "EMPTY")


# --- 15. Context-aware query in INPUT ---

def test_context_input():
    a = KioskAssistant()
    ctx = {"state": "INPUT"}
    r = a.answer("what should I do now", ctx)
    assert_in("keyboard", r["response"].lower())


# --- 16. Context-aware query in AUTHENTICATE ---

def test_context_auth():
    a = KioskAssistant()
    ctx = {"state": "AUTHENTICATE"}
    r = a.answer("what should I do now", ctx)
    assert_in("camera", r["response"].lower())


# --- 17. ASSISTANT_QUERY event integration ---

def test_event_integration():
    bus = EventBus()
    received = []
    bus.subscribe(
        evt.ASSISTANT_QUERY,
        lambda d: received.append(d),
    )
    bus.publish(
        evt.ASSISTANT_QUERY,
        {"query": "hello", "context": {}},
    )
    assert_eq(len(received), 1)
    assert_eq(received[0]["query"], "hello")


# --- 18. Assistant response reaches KioskApplication ---

def test_kiosk_integration():
    bus = EventBus()
    app = KioskApplication(event_bus=bus)

    bus.publish(
        evt.ASSISTANT_QUERY,
        {
            "query": "help me",
            "context": {"state": "MENU"},
        },
    )

    assert_eq(
        app.session["assistant_query"], "help me"
    )
    assert_true(
        len(app.session["assistant_response"]) > 0
    )
    assert_eq(
        app.session["assistant_intent"], "HELP"
    )


# --- Run all ---

if __name__ == "__main__":
    print("\n=== Assistant Tests ===\n")

    run_test("Assistant imports", test_import)
    run_test("Assistant initializes", test_init)
    run_test("Greeting query", test_greeting)
    run_test("Help query", test_help)
    run_test("Booking query", test_booking)
    run_test("Status query", test_status)
    run_test("Services query", test_services)
    run_test("Face-auth query", test_face_auth)
    run_test("Air-keyboard query", test_air_keyboard)
    run_test("Voice query", test_voice)
    run_test("Cancel query", test_cancel)
    run_test("Thanks query", test_thanks)
    run_test("Unknown query", test_unknown)
    run_test("Empty query", test_empty)
    run_test(
        "Context-aware query in INPUT",
        test_context_input,
    )
    run_test(
        "Context-aware query in AUTHENTICATE",
        test_context_auth,
    )
    run_test(
        "ASSISTANT_QUERY event integration",
        test_event_integration,
    )
    run_test(
        "Assistant response reaches KioskApp",
        test_kiosk_integration,
    )

    print(
        f"\n=== Results: {passed} passed, "
        f"{failed} failed ===\n"
    )
    sys.exit(0 if failed == 0 else 1)
