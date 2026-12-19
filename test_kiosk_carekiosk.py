"""
CAREKIOSK Tests — Hospital kiosk features.
Run: python test_kiosk_carekiosk.py
No camera or external services required.
"""

import sys
import os
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def test_state_machine_transitions():
    from kiosk.state_machine import StateMachine

    sm = StateMachine()
    assert sm.current_state == "WELCOME"

    assert sm.transition_to("MENU") is True
    assert sm.current_state == "MENU"

    assert sm.transition_to("DEPARTMENT") is True
    assert sm.current_state == "DEPARTMENT"

    assert sm.transition_to("APPOINTMENT_DETAILS") is True
    assert sm.current_state == "APPOINTMENT_DETAILS"

    assert sm.transition_to("CONFIRM") is True
    assert sm.current_state == "CONFIRM"

    assert sm.transition_to("TOKEN") is True
    assert sm.current_state == "TOKEN"

    assert sm.transition_to("COMPLETE") is True
    assert sm.current_state == "COMPLETE"

    assert sm.transition_to("MENU") is True
    assert sm.current_state == "MENU"

    sm.reset()
    assert sm.current_state == "WELCOME"

    print("  [PASS] State transitions: full appointment flow")


def test_back_navigation():
    from kiosk.state_machine import StateMachine

    sm = StateMachine()
    sm.transition_to("MENU")
    sm.transition_to("DEPARTMENT")
    sm.transition_to("APPOINTMENT_DETAILS")
    sm.transition_to("CONFIRM")

    assert sm.can_transition("APPOINTMENT_DETAILS") is True
    sm.transition_to("APPOINTMENT_DETAILS")
    assert sm.current_state == "APPOINTMENT_DETAILS"

    assert sm.can_transition("DEPARTMENT") is True
    sm.transition_to("DEPARTMENT")
    assert sm.current_state == "DEPARTMENT"

    sm.reset()
    sm.transition_to("MENU")
    sm.transition_to("SERVICE_FINDER")
    assert sm.can_transition("MENU") is True
    sm.transition_to("MENU")
    assert sm.current_state == "MENU"

    print("  [PASS] Back navigation: all states")


def test_department_selection():
    from kiosk.app import KioskApplication
    from common.event_bus import EventBus
    from common import commands as cmd

    bus = EventBus()
    kiosk = KioskApplication(bus)

    kiosk.handle_command(cmd.SELECT)
    assert kiosk.state_machine.current_state == "MENU"

    kiosk.handle_command(cmd.BOOK_TICKET)
    assert kiosk.state_machine.current_state == "DEPARTMENT"

    kiosk.session["department"] = "Cardiology"
    kiosk.state_machine.transition_to("APPOINTMENT_DETAILS")
    assert kiosk.state_machine.current_state == "APPOINTMENT_DETAILS"
    assert kiosk.session["department"] == "Cardiology"

    kiosk.reset()
    print("  [PASS] Department selection")


def test_appointment_flow():
    from kiosk.app import KioskApplication
    from common.event_bus import EventBus
    from common import commands as cmd

    bus = EventBus()
    kiosk = KioskApplication(bus)

    kiosk.handle_command(cmd.SELECT)
    kiosk.handle_command(cmd.BOOK_TICKET)
    assert kiosk.state_machine.current_state == "DEPARTMENT"

    kiosk.session["department"] = "Cardiology"
    kiosk.state_machine.transition_to("APPOINTMENT_DETAILS")
    kiosk.state_machine.transition_to("CONFIRM")
    assert kiosk.state_machine.current_state == "CONFIRM"

    kiosk._confirm_appointment()
    assert kiosk.state_machine.current_state == "TOKEN"
    assert kiosk.session["token_data"] is not None
    assert kiosk.session["transaction_id"] is not None

    kiosk.state_machine.transition_to("COMPLETE")
    assert kiosk.state_machine.current_state == "COMPLETE"

    kiosk.state_machine.transition_to("MENU")
    assert kiosk.state_machine.current_state == "MENU"

    kiosk.reset()
    print("  [PASS] Appointment flow: full cycle with token")


def test_queue_token_generation():
    from kiosk.queue_manager import QueueManager

    qm = QueueManager()
    token_data = qm.generate_token("Cardiology")

    assert "token" in token_data
    assert token_data["department"] == "Cardiology"
    assert token_data["people_ahead"] >= 2
    assert token_data["estimated_wait_min"] > 0
    assert token_data["counter"] >= 1
    assert "appointment_id" in token_data
    assert token_data["appointment_id"].startswith("APT-")

    print("  [PASS] Queue token generation")


def test_qr_payload():
    from kiosk.qr_generator import build_appointment_payload

    payload = build_appointment_payload(
        "APT-48271", "C-127", "Cardiology",
        "25-09-2026", "10:30"
    )

    assert "CAREKIOSK" in payload
    assert "APT=APT-48271" in payload
    assert "TOKEN=C-127" in payload
    assert "DEPT=Cardiology" in payload
    assert "DATE=25-09-2026" in payload
    assert "TIME=10:30" in payload

    print("  [PASS] QR payload generation")


def test_qr_generation():
    from kiosk.qr_generator import generate_qr

    qr = generate_qr("CAREKIOSK\nAPT-48271\nTOKEN=C-127", 200)
    if qr is not None:
        assert qr.shape[0] == 200
        assert qr.shape[1] == 200
        assert qr.shape[2] == 3
    else:
        print("    [INFO] qrcode not installed, QR test skipped")

    print("  [PASS] QR code generation")


def test_accessibility_mode():
    from kiosk.app import KioskApplication
    from common.event_bus import EventBus
    from kiosk.state_machine import StateMachine

    bus = EventBus()
    kiosk = KioskApplication(bus)

    assert kiosk.session["accessibility_mode"] is False

    kiosk.session["accessibility_mode"] = True
    assert kiosk.session["accessibility_mode"] is True

    acc_state = kiosk.session.get("accessibility_state", {})
    assert acc_state.get("voice_guidance", False) is True
    assert acc_state.get("large_text", False) is True

    kiosk.reset()
    assert kiosk.session["accessibility_mode"] is False

    print("  [PASS] Accessibility mode")


def test_language_switching():
    from kiosk.app import KioskApplication
    from common.event_bus import EventBus

    bus = EventBus()
    kiosk = KioskApplication(bus)

    assert kiosk.translator.current_language == "English"
    assert kiosk.translator.t("app_title") == "CAREKIOSK"

    kiosk.translator.set_language("Hindi")
    assert kiosk.translator.current_language == "Hindi"
    assert kiosk.translator.t("app_title") == "CAREKIOSK"
    assert kiosk.translator.t("welcome") != "WELCOME"

    kiosk.translator.set_language("Marathi")
    assert kiosk.translator.current_language == "Marathi"
    assert kiosk.translator.t("welcome") != "WELCOME"

    kiosk.translator.set_language("English")
    assert kiosk.translator.current_language == "English"

    result = kiosk.translator.set_language("Invalid")
    assert result is False

    print("  [PASS] Language switching: EN/HI/MR")


def test_service_finder():
    from kiosk.app import KioskApplication
    from common.event_bus import EventBus
    from common import commands as cmd

    bus = EventBus()
    kiosk = KioskApplication(bus)

    kiosk.handle_command(cmd.SELECT)
    assert kiosk.state_machine.current_state == "MENU"

    kiosk.state_machine.transition_to("SERVICE_FINDER")
    assert kiosk.state_machine.current_state == "SERVICE_FINDER"

    kiosk.session["selected_service"] = "Laboratory"
    kiosk.state_machine.transition_to("SERVICE_DETAILS")
    assert kiosk.state_machine.current_state == "SERVICE_DETAILS"
    assert kiosk.session["selected_service"] == "Laboratory"

    kiosk.state_machine.transition_to("SERVICE_FINDER")
    assert kiosk.state_machine.current_state == "SERVICE_FINDER"

    kiosk.state_machine.transition_to("MENU")
    assert kiosk.state_machine.current_state == "MENU"

    kiosk.reset()
    print("  [PASS] Service finder flow")


def test_voice_command_parsing():
    from voice.command_parser import VoiceCommandParser
    from common import commands as cmd

    parser = VoiceCommandParser()

    cases = [
        ("book appointment", cmd.BOOK_TICKET),
        ("book a ticket", cmd.BOOK_TICKET),
        ("get token", cmd.CHECK_STATUS),
        ("queue token", cmd.CHECK_STATUS),
        ("help", cmd.HELP),
        ("need assistance", cmd.HELP),
        ("back", cmd.BACK),
        ("go back", cmd.BACK),
        ("confirm", cmd.CONFIRM),
        ("yes", cmd.CONFIRM),
        ("cancel", cmd.CANCEL),
        ("exit", cmd.EXIT),
        ("scroll up", cmd.SCROLL_UP),
        ("scroll down", cmd.SCROLL_DOWN),
    ]

    for text, expected in cases:
        result = parser.parse(text)
        assert result == expected, (
            f"parse('{text}') = {result}, expected {expected}"
        )

    assert parser.parse("hello world") is None
    assert parser.parse("") is None
    assert parser.parse(None) is None

    print("  [PASS] Voice command parsing: all phrases")


def test_error_fallback():
    from kiosk.qr_generator import generate_qr
    from kiosk.qr_generator import _QR_AVAILABLE

    qr = generate_qr("test", 100)
    if not _QR_AVAILABLE:
        assert qr is None
    else:
        assert qr is not None

    from voice.recognizer import VoiceRecognizer
    rec = VoiceRecognizer()
    assert rec.last_status in (
        "READY", "MICROPHONE UNAVAILABLE", "NOT_AVAILABLE"
    )

    from i18n.translations import TranslationManager
    tm = TranslationManager()
    missing = tm.t("nonexistent_key_xyz")
    assert missing == "nonexistent_key_xyz"

    print("  [PASS] Error fallback: QR, voice, translations")


def test_full_carekiosk_flow():
    from kiosk.app import KioskApplication
    from common.event_bus import EventBus
    from common import commands as cmd

    bus = EventBus()
    kiosk = KioskApplication(bus)

    kiosk.handle_command(cmd.SELECT)
    assert kiosk.state_machine.current_state == "MENU"

    kiosk.handle_command(cmd.BOOK_TICKET)
    assert kiosk.state_machine.current_state == "DEPARTMENT"

    kiosk.session["department"] = "Neurology"
    kiosk.state_machine.transition_to("APPOINTMENT_DETAILS")
    assert kiosk.session["department"] == "Neurology"

    kiosk.state_machine.transition_to("CONFIRM")
    assert kiosk.state_machine.current_state == "CONFIRM"

    kiosk._confirm_appointment()
    assert kiosk.state_machine.current_state == "TOKEN"
    assert kiosk.session["token_data"]["department"] == "Neurology"
    assert kiosk.session["token_data"]["token"].startswith("N-")

    kiosk.state_machine.transition_to("COMPLETE")
    assert kiosk.state_machine.current_state == "COMPLETE"

    kiosk.state_machine.transition_to("MENU")
    assert kiosk.state_machine.current_state == "MENU"

    kiosk.reset()
    assert kiosk.state_machine.current_state == "WELCOME"

    print("  [PASS] Full CAREKIOSK flow: Welcome -> Menu -> Dept -> Details -> Confirm -> Token -> Complete -> Menu")


def test_queue_token_flow():
    from kiosk.app import KioskApplication
    from common.event_bus import EventBus
    from common import commands as cmd

    bus = EventBus()
    kiosk = KioskApplication(bus)

    kiosk.handle_command(cmd.SELECT)
    assert kiosk.state_machine.current_state == "MENU"

    kiosk.state_machine.transition_to("GET_TOKEN")
    assert kiosk.state_machine.current_state == "GET_TOKEN"

    kiosk.session["department"] = "Pediatrics"
    kiosk._confirm_appointment()
    assert kiosk.state_machine.current_state == "TOKEN"
    assert kiosk.session["token_data"]["department"] == "Pediatrics"
    assert kiosk.session["token_data"]["token"].startswith("P-")

    kiosk.reset()
    print("  [PASS] Queue token flow: Menu -> Get Token -> Token")


def main():
    print("\n=== CAREKIOSK Tests ===\n")

    tests = [
        test_state_machine_transitions,
        test_back_navigation,
        test_department_selection,
        test_appointment_flow,
        test_queue_token_generation,
        test_qr_payload,
        test_qr_generation,
        test_accessibility_mode,
        test_language_switching,
        test_service_finder,
        test_voice_command_parsing,
        test_error_fallback,
        test_full_carekiosk_flow,
        test_queue_token_flow,
    ]

    passed = 0
    failed = 0

    for test in tests:
        try:
            test()
            passed += 1
        except Exception as e:
            print(f"  [FAIL] {test.__name__}: {e}")
            import traceback
            traceback.print_exc()
            failed += 1

    print(f"\n=== Results: {passed} passed, {failed} failed ===\n")
    return failed == 0


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
