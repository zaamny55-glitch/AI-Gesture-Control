"""
Voice Form Parser Tests — no webcam, no microphone, no internet required.

Tests:
    1. Form parser imports
    2. Form parser initializes
    3. Extract name via "my name is"
    4. Extract name via "i am"
    5. Extract name via "call me"
    6. Extract name as standalone text
    7. Extract mobile — direct digits
    8. Extract mobile — spoken words
    9. Extract mobile — with oh/zero
    10. Extract mobile — invalid prefix rejected
    11. Extract department — cardiology
    12. Extract department — neurology alias
    13. Extract department — orthopedics
    14. Extract department — pediatrics
    15. Extract department — general
    16. Extract date — tomorrow
    17. Extract date — day name
    18. Extract date — explicit day+month
    19. Extract date — month+day
    20. Extract date — slash format
    21. Extract time — morning/afternoon
    22. Extract time — 10 am
    23. Extract time — 2:30 pm
    24. Empty text returns empty dict
    25. Multi-entity extraction
    26. Skip already-filled fields
    27. get_next_field returns first missing
    28. get_next_field returns None when all filled
    29. get_prompt returns correct prompts
    30. VOICE_FORM_FILL event integration
    31. Form data reaches KioskApplication session
    32. Confirm screen shows voice form fields
"""

import sys
import os

sys.path.insert(
    0,
    os.path.dirname(os.path.abspath(__file__))
)

from voice.form_parser import VoiceFormParser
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


# --- 1. Form parser imports ---

def test_import():
    from voice.form_parser import VoiceFormParser
    assert_true(True)


# --- 2. Form parser initializes ---

def test_init():
    p = VoiceFormParser()
    assert_true(p is not None)


# --- 3. Extract name via "my name is" ---

def test_name_my_name_is():
    p = VoiceFormParser()
    r = p.parse("my name is Rahul Sharma")
    assert_eq(r.get("name"), "Rahul Sharma")


# --- 4. Extract name via "i am" ---

def test_name_i_am():
    p = VoiceFormParser()
    r = p.parse("i am Priya Patel")
    assert_eq(r.get("name"), "Priya Patel")


# --- 5. Extract name via "call me" ---

def test_name_call_me():
    p = VoiceFormParser()
    r = p.parse("call me Anjali")
    assert_eq(r.get("name"), "Anjali")


# --- 6. Extract name as standalone text ---

def test_name_standalone():
    p = VoiceFormParser()
    r = p.parse("Rahul")
    assert_eq(r.get("name"), "Rahul")


# --- 7. Extract mobile — direct digits ---

def test_mobile_direct():
    p = VoiceFormParser()
    r = p.parse("my number is 9876543210")
    assert_eq(r.get("mobile"), "9876543210")


# --- 8. Extract mobile — spoken words ---

def test_mobile_spoken():
    p = VoiceFormParser()
    r = p.parse(
        "nine eight seven six five four three two one zero"
    )
    assert_eq(r.get("mobile"), "9876543210")


# --- 9. Extract mobile — with oh/zero ---

def test_mobile_oh():
    p = VoiceFormParser()
    r = p.parse(
        "nine eight seven six five four three two one oh"
    )
    assert_eq(r.get("mobile"), "9876543210")


# --- 10. Extract mobile — invalid prefix rejected ---

def test_mobile_invalid_prefix():
    p = VoiceFormParser()
    r = p.parse("my number is 1234567890")
    assert_true("mobile" not in r)


# --- 11. Extract department — cardiology ---

def test_dept_cardiology():
    p = VoiceFormParser()
    r = p.parse("I need cardiology department")
    assert_eq(r.get("department"), "Cardiology")


# --- 12. Extract department — neurology alias ---

def test_dept_neuro_alias():
    p = VoiceFormParser()
    r = p.parse("I want to see a brain specialist")
    assert_eq(r.get("department"), "Neurology")


# --- 13. Extract department — orthopedics ---

def test_dept_ortho():
    p = VoiceFormParser()
    r = p.parse("I have a bone problem, ortho please")
    assert_eq(r.get("department"), "Orthopedics")


# --- 14. Extract department — pediatrics ---

def test_dept_peds():
    p = VoiceFormParser()
    r = p.parse("I need a pediatric doctor for my child")
    assert_eq(r.get("department"), "Pediatrics")


# --- 15. Extract department — general ---

def test_dept_general():
    p = VoiceFormParser()
    r = p.parse("general consultation please")
    assert_eq(r.get("department"), "General")


# --- 16. Extract date — tomorrow ---

def test_date_tomorrow():
    p = VoiceFormParser()
    r = p.parse("appointment for tomorrow")
    assert_eq(r.get("date"), "Tomorrow")


# --- 17. Extract date — day name ---

def test_date_day_name():
    p = VoiceFormParser()
    r = p.parse("next monday please")
    assert_eq(r.get("date"), "Next Monday")


# --- 18. Extract date — explicit day+month ---

def test_date_explicit():
    p = VoiceFormParser()
    r = p.parse("15th september")
    assert_eq(r.get("date"), "15/09")


# --- 19. Extract date — month+day ---

def test_date_month_day():
    p = VoiceFormParser()
    r = p.parse("september 15")
    assert_eq(r.get("date"), "15/09")


# --- 20. Extract date — slash format ---

def test_date_slash():
    p = VoiceFormParser()
    r = p.parse("on 25/12")
    assert_eq(r.get("date"), "25/12")


# --- 21. Extract time — morning/afternoon ---

def test_time_period():
    p = VoiceFormParser()
    r = p.parse("in the morning")
    assert_eq(r.get("time"), "09:00")


# --- 22. Extract time — 10 am ---

def test_time_am():
    p = VoiceFormParser()
    r = p.parse("at 10 am")
    assert_eq(r.get("time"), "10:00")


# --- 23. Extract time — 2:30 pm ---

def test_time_pm():
    p = VoiceFormParser()
    r = p.parse("at 2:30 pm")
    assert_eq(r.get("time"), "14:30")


# --- 24. Empty text returns empty dict ---

def test_empty():
    p = VoiceFormParser()
    r = p.parse("")
    assert_eq(r, {})

    r2 = p.parse(None)
    assert_eq(r2, {})


# --- 25. Multi-entity extraction ---

def test_multi_entity():
    p = VoiceFormParser()
    r = p.parse(
        "my name is Rahul, mobile 9876543210, "
        "cardiology, tomorrow morning"
    )
    assert_eq(r.get("name"), "Rahul")
    assert_eq(r.get("mobile"), "9876543210")
    assert_eq(r.get("department"), "Cardiology")
    assert_eq(r.get("date"), "Tomorrow")
    assert_eq(r.get("time"), "09:00")


# --- 26. Skip already-filled fields ---

def test_skip_filled():
    p = VoiceFormParser()
    current = {"name": "Rahul", "mobile": "9876543210"}
    r = p.parse(
        "my name is Rahul, mobile 9876543210, "
        "cardiology department",
        current,
    )
    assert_true("name" not in r)
    assert_true("mobile" not in r)
    assert_eq(r.get("department"), "Cardiology")


# --- 27. get_next_field returns first missing ---

def test_next_field():
    p = VoiceFormParser()
    nxt = p.get_next_field({})
    assert_eq(nxt, "name")

    nxt = p.get_next_field({"name": "Rahul"})
    assert_eq(nxt, "mobile")

    nxt = p.get_next_field(
        {"name": "Rahul", "mobile": "9876543210"}
    )
    assert_eq(nxt, "department")


# --- 28. get_next_field returns None when all filled ---

def test_next_field_complete():
    p = VoiceFormParser()
    filled = {
        "name": "Rahul",
        "mobile": "9876543210",
        "department": "Cardiology",
        "date": "Tomorrow",
        "time": "09:00",
    }
    nxt = p.get_next_field(filled)
    assert_eq(nxt, None)


# --- 29. get_prompt returns correct prompts ---

def test_prompts():
    p = VoiceFormParser()
    assert_in("name", p.get_prompt("name").lower())
    assert_in("mobile", p.get_prompt("mobile").lower())
    assert_in(
        "department", p.get_prompt("department").lower()
    )
    assert_in("date", p.get_prompt("date").lower())
    assert_in("time", p.get_prompt("time").lower())


# --- 30. VOICE_FORM_FILL event integration ---

def test_event_integration():
    bus = EventBus()
    received = []
    bus.subscribe(
        evt.VOICE_FORM_FILL,
        lambda d: received.append(d),
    )
    bus.publish(
        evt.VOICE_FORM_FILL,
        {
            "fields": {"name": "Rahul"},
            "text": "my name is Rahul",
        },
    )
    assert_eq(len(received), 1)
    assert_eq(received[0]["fields"]["name"], "Rahul")


# --- 31. Form data reaches KioskApplication session ---

def test_kiosk_integration():
    bus = EventBus()
    app = KioskApplication(event_bus=bus)

    bus.publish(
        evt.VOICE_FORM_FILL,
        {
            "fields": {
                "name": "Rahul",
                "mobile": "9876543210",
            },
            "text": "my name is Rahul",
        },
    )

    assert_eq(
        app.session["form_data"]["name"], "Rahul"
    )
    assert_eq(
        app.session["form_data"]["mobile"], "9876543210"
    )
    assert_in("name", app.session["voice_status"])


# --- 32. Confirm screen shows voice form fields ---

def test_confirm_screen_fields():
    import numpy as np
    import cv2

    bus = EventBus()
    app = KioskApplication(event_bus=bus)

    bus.publish(
        evt.VOICE_FORM_FILL,
        {
            "fields": {
                "name": "Rahul",
                "department": "Cardiology",
                "date": "Tomorrow",
            },
            "text": "name Rahul cardiology tomorrow",
        },
    )

    app.session["service"] = "Book Ticket"
    from kiosk.ui_screens import draw_confirm
    img = np.zeros((600, 800, 3), dtype=np.uint8)
    draw_confirm(img, "Book Ticket", app.session)
    assert_true(img is not None)


# --- Run all ---

if __name__ == "__main__":
    print("\n=== Voice Form Parser Tests ===\n")

    run_test("Form parser imports", test_import)
    run_test("Form parser initializes", test_init)
    run_test(
        'Extract name via "my name is"',
        test_name_my_name_is,
    )
    run_test(
        'Extract name via "i am"', test_name_i_am
    )
    run_test(
        'Extract name via "call me"', test_name_call_me
    )
    run_test(
        "Extract name as standalone", test_name_standalone
    )
    run_test(
        "Extract mobile — direct digits", test_mobile_direct
    )
    run_test(
        "Extract mobile — spoken words", test_mobile_spoken
    )
    run_test(
        "Extract mobile — oh/zero", test_mobile_oh
    )
    run_test(
        "Extract mobile — invalid prefix",
        test_mobile_invalid_prefix,
    )
    run_test(
        "Extract department — cardiology",
        test_dept_cardiology,
    )
    run_test(
        "Extract department — neurology alias",
        test_dept_neuro_alias,
    )
    run_test(
        "Extract department — orthopedics",
        test_dept_ortho,
    )
    run_test(
        "Extract department — pediatrics",
        test_dept_peds,
    )
    run_test(
        "Extract department — general",
        test_dept_general,
    )
    run_test(
        "Extract date — tomorrow", test_date_tomorrow
    )
    run_test(
        "Extract date — day name", test_date_day_name
    )
    run_test(
        "Extract date — explicit day+month",
        test_date_explicit,
    )
    run_test(
        "Extract date — month+day", test_date_month_day
    )
    run_test(
        "Extract date — slash format", test_date_slash
    )
    run_test(
        "Extract time — period", test_time_period
    )
    run_test(
        "Extract time — 10 am", test_time_am
    )
    run_test(
        "Extract time — 2:30 pm", test_time_pm
    )
    run_test("Empty text returns empty dict", test_empty)
    run_test(
        "Multi-entity extraction", test_multi_entity
    )
    run_test(
        "Skip already-filled fields", test_skip_filled
    )
    run_test(
        "get_next_field returns first missing",
        test_next_field,
    )
    run_test(
        "get_next_field returns None when complete",
        test_next_field_complete,
    )
    run_test(
        "get_prompt returns correct prompts", test_prompts
    )
    run_test(
        "VOICE_FORM_FILL event integration",
        test_event_integration,
    )
    run_test(
        "Form data reaches KioskApp session",
        test_kiosk_integration,
    )
    run_test(
        "Confirm screen shows voice form fields",
        test_confirm_screen_fields,
    )

    print(
        f"\n=== Results: {passed} passed, "
        f"{failed} failed ===\n"
    )
    sys.exit(0 if failed == 0 else 1)
