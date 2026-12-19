"""
Tests for the common event bus, state machine, kiosk application,
and voice command parser.
Run: python test_kiosk_core.py
No camera or external services required.
"""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def test_event_bus():
    from common.event_bus import EventBus

    bus = EventBus()
    received = []

    def on_click(data):
        received.append(("click", data))

    def on_scroll(data):
        received.append(("scroll", data))

    bus.subscribe("CLICK", on_click)
    bus.subscribe("SCROLL", on_scroll)

    bus.publish("CLICK", {"x": 100})
    bus.publish("SCROLL", {"direction": "UP"})
    bus.publish("CLICK", {"x": 200})

    assert len(received) == 3, f"Expected 3, got {len(received)}"
    assert received[0] == ("click", {"x": 100})
    assert received[1] == ("scroll", {"direction": "UP"})
    assert received[2] == ("click", {"x": 200})

    bus.unsubscribe("CLICK", on_click)
    bus.publish("CLICK", {"x": 300})
    assert len(received) == 3, "Unsubscribe failed"

    log = bus.get_event_log()
    assert len(log) == 4, f"Expected 4 log entries, got {len(log)}"
    assert log[0][1] == "CLICK"

    bus.clear_log()
    assert len(bus.get_event_log()) == 0

    print("  [PASS] EventBus: publish, subscribe, unsubscribe, log")


def test_events_constants():
    from common import events as evt

    assert hasattr(evt, "GESTURE_CLICK")
    assert hasattr(evt, "GESTURE_RIGHT_CLICK")
    assert hasattr(evt, "GESTURE_SCROLL")
    assert hasattr(evt, "GESTURE_DRAG_START")
    assert hasattr(evt, "GESTURE_DRAG_END")
    assert hasattr(evt, "GESTURE_MOVE")
    assert hasattr(evt, "VOICE_COMMAND")
    assert hasattr(evt, "FACE_AUTH_SUCCESS")
    assert hasattr(evt, "TEXT_ENTERED")
    assert hasattr(evt, "PASSWORD_SUCCESS")
    assert hasattr(evt, "KIOSK_STATE_CHANGE")
    assert hasattr(evt, "KIOSK_TRANSACTION")
    assert hasattr(evt, "ASSISTANT_QUERY")

    print("  [PASS] Event constants defined")


def test_commands_constants():
    from common import commands as cmd

    assert hasattr(cmd, "CLICK")
    assert hasattr(cmd, "RIGHT_CLICK")
    assert hasattr(cmd, "SCROLL_UP")
    assert hasattr(cmd, "SCROLL_DOWN")
    assert hasattr(cmd, "MOVE")
    assert hasattr(cmd, "BACK")
    assert hasattr(cmd, "NEXT")
    assert hasattr(cmd, "SELECT")
    assert hasattr(cmd, "CONFIRM")
    assert hasattr(cmd, "CANCEL")
    assert hasattr(cmd, "BOOK_TICKET")
    assert hasattr(cmd, "CHECK_STATUS")
    assert hasattr(cmd, "HELP")
    assert hasattr(cmd, "EXIT")

    print("  [PASS] Command constants defined")


def test_state_machine():
    from kiosk.state_machine import StateMachine

    sm = StateMachine()

    assert sm.current_state == "WELCOME"

    assert sm.can_transition("MENU") is True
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

    assert sm.can_transition("COMPLETE") is False
    assert sm.transition_to("COMPLETE") is False
    assert sm.current_state == "MENU"

    history = sm.get_history()
    assert history[0] == "WELCOME"
    assert history[-1] == "COMPLETE"

    sm.reset()
    assert sm.current_state == "WELCOME"
    assert len(sm.get_history()) == 0

    print("  [PASS] StateMachine: transitions, invalid, history, reset")


def test_kiosk_application():
    from common.event_bus import EventBus
    from common import events as evt
    from common import commands as cmd
    from kiosk.app import KioskApplication

    bus = EventBus()
    kiosk = KioskApplication(bus)

    assert kiosk.state_machine.current_state == "WELCOME"
    assert kiosk.session["language"] == "English"
    assert kiosk.session["patient_name"] == "Maaz Khan"

    kiosk.handle_command(cmd.SELECT)
    assert kiosk.state_machine.current_state == "MENU"

    kiosk.handle_command(cmd.BOOK_TICKET)
    assert kiosk.state_machine.current_state == "DEPARTMENT"

    kiosk.session["department"] = "Cardiology"
    kiosk.state_machine.transition_to("APPOINTMENT_DETAILS")
    assert kiosk.state_machine.current_state == "APPOINTMENT_DETAILS"

    kiosk.state_machine.transition_to("CONFIRM")
    assert kiosk.state_machine.current_state == "CONFIRM"

    kiosk._confirm_appointment()
    assert kiosk.state_machine.current_state == "TOKEN"

    kiosk.state_machine.transition_to("COMPLETE")
    assert kiosk.state_machine.current_state == "COMPLETE"

    kiosk.state_machine.transition_to("MENU")
    assert kiosk.state_machine.current_state == "MENU"

    kiosk.reset()
    assert kiosk.state_machine.current_state == "WELCOME"
    assert kiosk.session["department"] == ""

    kiosk.state_machine.reset()
    assert kiosk.state_machine.current_state == "WELCOME"
    bus.publish(evt.GESTURE_CLICK)
    assert kiosk.state_machine.current_state == "MENU"

    print("  [PASS] KioskApplication: commands, events, session, reset")


def test_full_demo_flow():
    from common.event_bus import EventBus
    from common import commands as cmd
    from kiosk.app import KioskApplication

    bus = EventBus()
    kiosk = KioskApplication(bus)

    kiosk.handle_command(cmd.SELECT)
    kiosk.handle_command(cmd.BOOK_TICKET)
    assert kiosk.state_machine.current_state == "DEPARTMENT"

    kiosk.session["department"] = "Cardiology"
    kiosk.state_machine.transition_to("APPOINTMENT_DETAILS")
    kiosk.state_machine.transition_to("CONFIRM")
    kiosk._confirm_appointment()
    assert kiosk.state_machine.current_state == "TOKEN"

    kiosk.state_machine.transition_to("COMPLETE")
    kiosk.state_machine.transition_to("MENU")
    assert kiosk.state_machine.current_state == "MENU"

    history = kiosk.state_machine.get_history()
    expected = [
        "WELCOME", "MENU", "DEPARTMENT",
        "APPOINTMENT_DETAILS", "CONFIRM", "TOKEN",
        "COMPLETE",
    ]
    assert history == expected, f"History mismatch: {history}"

    print("  [PASS] Full demo flow: WELCOME -> MENU -> DEPARTMENT -> DETAILS -> CONFIRM -> TOKEN -> COMPLETE -> MENU")


def test_voice_command_parser():
    from voice.command_parser import VoiceCommandParser
    from common import commands as cmd

    parser = VoiceCommandParser()

    cases = [
        ("book appointment", cmd.BOOK_TICKET),
        ("book a ticket", cmd.BOOK_TICKET),
        ("get token", cmd.CHECK_STATUS),
        ("queue token", cmd.CHECK_STATUS),
        ("help", cmd.HELP),
        ("i need help", cmd.HELP),
        ("back", cmd.BACK),
        ("go back", cmd.BACK),
        ("next", cmd.NEXT),
        ("select", cmd.SELECT),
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
    assert parser.parse("asdfghjkl") is None

    print("  [PASS] VoiceCommandParser: all phrases + unknown")


def test_voice_event_integration():
    from common.event_bus import EventBus
    from common import events as evt
    from common import commands as cmd
    from kiosk.app import KioskApplication
    from voice.command_parser import VoiceCommandParser

    bus = EventBus()
    kiosk = KioskApplication(bus)
    parser = VoiceCommandParser()

    assert kiosk.state_machine.current_state == "WELCOME"
    bus.publish(evt.GESTURE_CLICK)
    assert kiosk.state_machine.current_state == "MENU"

    text = "book appointment"
    command = parser.parse(text)

    bus.publish(evt.VOICE_TEXT, {"text": text})
    assert kiosk.session["voice_text"] == text

    bus.publish(evt.VOICE_COMMAND, {"text": text, "command": command})
    assert kiosk.state_machine.current_state == "DEPARTMENT"

    print("  [PASS] Voice event integration: speech -> event -> kiosk state")


def test_voice_recognizer_import():
    from voice.recognizer import VoiceRecognizer

    recognizer = VoiceRecognizer()
    assert recognizer.last_status in (
        "READY", "MICROPHONE UNAVAILABLE", "NOT_AVAILABLE"
    )

    print("  [PASS] VoiceRecognizer: imports and initializes safely")


def main():
    print("\n=== Kiosk Core Tests ===\n")

    tests = [
        test_event_bus,
        test_events_constants,
        test_commands_constants,
        test_state_machine,
        test_kiosk_application,
        test_full_demo_flow,
        test_voice_command_parser,
        test_voice_event_integration,
        test_voice_recognizer_import,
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
    success = main()
    sys.exit(0 if success else 1)
