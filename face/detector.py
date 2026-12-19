"""
Face detector using OpenCV Haar Cascade.

Detects faces in camera frames.
Local, no cloud, no external dependencies beyond OpenCV.
"""

import os
import cv2


class FaceDetector:

    def __init__(self, cascade_path=None):
        if cascade_path is None:
            cascade_path = os.path.join(
                cv2.data.haarcascades,
                "haarcascade_frontalface_default.xml"
            )
        self._cascade = cv2.CascadeClassifier(cascade_path)
        self._ready = not self._cascade.empty()

    @property
    def ready(self):
        return self._ready

    def detect_faces(self, frame):
        """
        Detect all faces in a BGR frame.

        Returns:
            list of (x, y, w, h) bounding boxes, sorted by area
                largest first. Empty list if no faces found.
        """
        if not self._ready:
            return []

        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)

        faces = self._cascade.detectMultiScale(
            gray,
            scaleFactor=1.1,
            minNeighbors=5,
            minSize=(60, 60),
            flags=cv2.CASCADE_SCALE_IMAGE
        )

        if len(faces) == 0:
            return []

        faces = sorted(
            faces,
            key=lambda f: f[2] * f[3],
            reverse=True
        )

        return [tuple(map(int, f)) for f in faces]

    def detect_largest(self, frame):
        """
        Return the largest face bounding box, or None.
        """
        faces = self.detect_faces(frame)
        return faces[0] if faces else None

    def crop_face(self, frame, bbox, padding=0.2):
        """
        Crop face region from frame with padding.

        Returns:
            cropped grayscale face image, or None
        """
        if bbox is None:
            return None

        h, w = frame.shape[:2]
        x, y, bw, bh = bbox

        pad_x = int(bw * padding)
        pad_y = int(bh * padding)

        x1 = max(0, x - pad_x)
        y1 = max(0, y - pad_y)
        x2 = min(w, x + bw + pad_x)
        y2 = min(h, y + bh + pad_y)

        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        return gray[y1:y2, x1:x2]
