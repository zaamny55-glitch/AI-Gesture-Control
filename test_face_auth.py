"""
Tests for face authentication.
No camera or real face data required.
Run: python test_face_auth.py
"""

import sys
import os
import tempfile
import shutil

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np
import cv2


def _make_fake_frame():
    """Create a simple BGR frame."""
    frame = np.zeros((480, 640, 3), dtype=np.uint8)
    frame[:] = (80, 80, 80)
    return frame


def _make_fake_template():
    """Create a 100x100 grayscale face template."""
    t = np.random.randint(100, 200, (100, 100), dtype=np.uint8)
    return t


def test_detector_import():
    from face.detector import FaceDetector
    d = FaceDetector()
    assert d.ready, "Detector should be ready"
    print("  [PASS] FaceDetector imports and initializes")


def test_detector_no_face():
    from face.detector import FaceDetector
    d = FaceDetector()
    frame = np.zeros((480, 640, 3), dtype=np.uint8)
    faces = d.detect_faces(frame)
    assert isinstance(faces, list)
    print("  [PASS] FaceDetector: detect_faces returns list")


def test_authenticator_import():
    from face.authenticator import FaceAuthenticator
    tmp_dir = tempfile.mkdtemp()
    try:
        a = FaceAuthenticator(data_dir=tmp_dir)
        assert a.ready
        assert not a.is_enrolled()
        assert a.enrolled_users() == []
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)
    print("  [PASS] FaceAuthenticator imports and is empty")


def test_authenticator_no_enroll():
    from face.authenticator import FaceAuthenticator
    tmp_dir = tempfile.mkdtemp()
    try:
        a = FaceAuthenticator(data_dir=tmp_dir)
        frame = _make_fake_frame()
        result = a.authenticate(frame)
        assert result["success"] is False
        assert "No enrolled" in result["message"]
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)
    print("  [PASS] FaceAuthenticator: no enrollment -> fail")


def test_enroll_no_face():
    from face.authenticator import FaceAuthenticator
    tmp_dir = tempfile.mkdtemp()
    try:
        a = FaceAuthenticator(data_dir=tmp_dir)
        frame = np.zeros((480, 640, 3), dtype=np.uint8)
        result = a.enroll("user", frame)
        assert result["success"] is False
        assert "No face" in result["message"]
        print("  [PASS] FaceAuthenticator: enroll with no face -> fail")
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def test_enroll_and_authenticate_mocked():
    """Test enroll + authenticate using direct template injection."""
    from face.authenticator import FaceAuthenticator
    tmp_dir = tempfile.mkdtemp()
    try:
        a = FaceAuthenticator(data_dir=tmp_dir)

        # Manually inject a template (bypass detection)
        template = _make_fake_template()
        path = os.path.join(tmp_dir, "test_user.npy")
        np.save(path, template)
        a._templates["test_user"] = {"template": template, "path": path}
        a._save_enrollments()

        assert a.is_enrolled()
        assert "test_user" in a.enrolled_users()

        # Test compare with same template
        score = a._compare(template, template)
        assert score > 0.9, f"Self-compare score too low: {score}"

        # Test compare with different template
        other = np.random.randint(0, 255, (100, 100), dtype=np.uint8)
        score2 = a._compare(template, other)
        assert score2 < score, "Different face should score lower"

        print("  [PASS] FaceAuthenticator: enroll/inject + compare")
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def test_delete_user():
    from face.authenticator import FaceAuthenticator
    tmp_dir = tempfile.mkdtemp()
    try:
        a = FaceAuthenticator(data_dir=tmp_dir)

        template = _make_fake_template()
        path = os.path.join(tmp_dir, "del_user.npy")
        np.save(path, template)
        a._templates["del_user"] = {"template": template, "path": path}

        assert a.is_enrolled()
        deleted = a.delete_user("del_user")
        assert deleted is True
        assert not a.is_enrolled()

        deleted2 = a.delete_user("nonexistent")
        assert deleted2 is False

        print("  [PASS] FaceAuthenticator: delete user")
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def test_face_success_event():
    from common.event_bus import EventBus
    from common import events as evt
    from kiosk.app import KioskApplication

    bus = EventBus()
    kiosk = KioskApplication(bus)

    # Navigate to AUTHENTICATE
    kiosk.handle_command("SELECT")
    kiosk.handle_command("BOOK_TICKET")
    kiosk.handle_command("CONFIRM")
    kiosk.handle_command("CONFIRM")
    assert kiosk.state_machine.current_state == "AUTHENTICATE"

    bus.publish(evt.FACE_AUTH_SUCCESS, {
        "user_id": "demo_user",
        "confidence": 0.85
    })
    assert kiosk.state_machine.current_state == "COMPLETE"
    assert kiosk.session["authenticated"] is True
    assert kiosk.session["face_user"] == "demo_user"
    assert kiosk.session["face_confidence"] == 0.85

    print("  [PASS] FACE_AUTH_SUCCESS: AUTHENTICATE -> COMPLETE")


def test_face_fail_event():
    from common.event_bus import EventBus
    from common import events as evt
    from kiosk.app import KioskApplication

    bus = EventBus()
    kiosk = KioskApplication(bus)

    # Navigate to AUTHENTICATE
    kiosk.handle_command("SELECT")
    kiosk.handle_command("BOOK_TICKET")
    kiosk.handle_command("CONFIRM")
    kiosk.handle_command("CONFIRM")
    assert kiosk.state_machine.current_state == "AUTHENTICATE"

    bus.publish(evt.FACE_AUTH_FAIL, {
        "message": "Face not recognized"
    })
    assert kiosk.state_machine.current_state == "AUTHENTICATE"
    assert kiosk.session["authenticated"] is False
    assert kiosk.session["face_auth_status"] == "Face not recognized"

    print("  [PASS] FACE_AUTH_FAIL: stays in AUTHENTICATE")


def test_face_fail_no_face_event():
    from common.event_bus import EventBus
    from common import events as evt
    from kiosk.app import KioskApplication

    bus = EventBus()
    kiosk = KioskApplication(bus)

    kiosk.handle_command("SELECT")
    kiosk.handle_command("BOOK_TICKET")
    kiosk.handle_command("CONFIRM")
    kiosk.handle_command("CONFIRM")

    bus.publish(evt.FACE_AUTH_FAIL, {"message": "No face detected"})
    assert kiosk.state_machine.current_state == "AUTHENTICATE"
    assert kiosk.session["face_auth_status"] == "No face detected"

    print("  [PASS] FACE_AUTH_FAIL (no face): stays in AUTHENTICATE")


def main():
    print("\n=== Face Authentication Tests ===\n")

    tests = [
        test_detector_import,
        test_detector_no_face,
        test_authenticator_import,
        test_authenticator_no_enroll,
        test_enroll_no_face,
        test_enroll_and_authenticate_mocked,
        test_delete_user,
        test_face_success_event,
        test_face_fail_event,
        test_face_fail_no_face_event,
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
