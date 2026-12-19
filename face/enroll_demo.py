"""
Demo enrollment script for face authentication.

Usage: python -m face.enroll_demo

Opens webcam, captures face, enrolls as 'demo_user'.
Press SPACE to capture, Q to quit.
"""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import cv2
from face.authenticator import FaceAuthenticator


def main():
    auth = FaceAuthenticator()
    if not auth.ready:
        print("ERROR: Face detector not ready.")
        print("Check that OpenCV Haar cascade is available.")
        return

    cap = cv2.VideoCapture(0)
    if not cap.isOpened():
        print("ERROR: Cannot open webcam.")
        return

    print("=== Face Enrollment Demo ===")
    print("Look at the camera.")
    print("Press [SPACE] to capture and enroll.")
    print("Press [Q] to quit.")
    print()

    user_id = "demo_user"

    while True:
        ret, frame = cap.read()
        if not ret:
            continue

        frame = cv2.flip(frame, 1)
        display = frame.copy()

        bbox = auth._detector.detect_largest(frame)
        if bbox:
            x, y, w, h = bbox
            cv2.rectangle(display, (x, y), (x+w, y+h), (0, 255, 0), 2)
            cv2.putText(display, "Face detected", (x, y-10),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)
        else:
            cv2.putText(display, "No face detected", (20, 30),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2)

        cv2.putText(display, "SPACE=enroll  Q=quit", (20, 460),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, (200, 200, 200), 1)

        cv2.imshow("Face Enrollment", display)

        key = cv2.waitKey(1) & 0xFF
        if key == ord(' '):
            if bbox:
                result = auth.enroll(user_id, frame)
                if result["success"]:
                    print(f"SUCCESS: {result['message']}")
                    print(f"Template saved to data/faces/{user_id}.npy")
                    break
                else:
                    print(f"FAILED: {result['message']}")
            else:
                print("No face detected. Try again.")
        elif key == ord('q'):
            print("Enrollment cancelled.")
            break

    cap.release()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
