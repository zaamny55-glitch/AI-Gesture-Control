"""
Local face authenticator for demo enrollment and verification.

Stores face templates as numpy arrays in data/faces/.
Compares using histogram correlation + pixel MSE.
No cloud, no external APIs.
"""

import os
import json
import cv2
import numpy as np

from face.detector import FaceDetector

FACE_SIZE = (100, 100)
DATA_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "data", "faces"
)
ENROLLMENTS_FILE = os.path.join(DATA_DIR, "_enrollments.json")

HIST_WEIGHT = 0.5
MSE_WEIGHT = 0.5
MATCH_THRESHOLD = 0.55


class FaceAuthenticator:

    def __init__(self, data_dir=None):
        self._data_dir = data_dir or DATA_DIR
        self._enrollments_file = os.path.join(
            self._data_dir, "_enrollments.json"
        )
        self._detector = FaceDetector()
        self._templates = {}
        self._load_enrollments()

    @property
    def ready(self):
        return self._detector.ready

    def is_enrolled(self):
        return len(self._templates) > 0

    def enrolled_users(self):
        return list(self._templates.keys())

    def _load_enrollments(self):
        if not os.path.exists(self._enrollments_file):
            return
        try:
            with open(self._enrollments_file, "r") as f:
                meta = json.load(f)
            for user_id, info in meta.items():
                path = info.get("template_path", "")
                if os.path.exists(path):
                    template = np.load(path)
                    self._templates[user_id] = {
                        "template": template,
                        "path": path,
                    }
        except Exception:
            pass

    def _save_enrollments(self):
        os.makedirs(self._data_dir, exist_ok=True)
        meta = {}
        for user_id, info in self._templates.items():
            meta[user_id] = {"template_path": info["path"]}
        with open(self._enrollments_file, "w") as f:
            json.dump(meta, f, indent=2)

    def _preprocess(self, face_gray):
        """Resize face to standard size, normalize."""
        if face_gray is None or face_gray.size == 0:
            return None
        resized = cv2.resize(face_gray, FACE_SIZE)
        return resized

    def _compare(self, face_a, face_b):
        """
        Compare two grayscale face images.

        Returns:
            similarity score 0.0 (no match) to 1.0 (perfect match)
        """
        if face_a is None or face_b is None:
            return 0.0

        a = self._preprocess(face_a)
        b = self._preprocess(face_b)

        if a is None or b is None:
            return 0.0

        hist_a = cv2.calcHist([a], [0], None, [256], [0, 256])
        hist_b = cv2.calcHist([b], [0], None, [256], [0, 256])
        cv2.normalize(hist_a, hist_a)
        cv2.normalize(hist_b, hist_b)
        hist_score = cv2.compareHist(
            hist_a, hist_b, cv2.HISTCMP_CORREL
        )

        mse = np.mean((a.astype(float) - b.astype(float)) ** 2)
        mse_score = max(0.0, 1.0 - mse / 5000.0)

        combined = HIST_WEIGHT * hist_score + MSE_WEIGHT * mse_score
        return float(combined)

    def enroll(self, user_id, frame):
        """
        Enroll a user from a BGR camera frame.

        Returns:
            {"success": bool, "message": str}
        """
        if not self.ready:
            return {"success": False, "message": "Detector not ready"}

        bbox = self._detector.detect_largest(frame)
        if bbox is None:
            return {"success": False, "message": "No face detected"}

        face_gray = self._detector.crop_face(frame, bbox)
        if face_gray is None:
            return {"success": False, "message": "Could not crop face"}

        template = self._preprocess(face_gray)
        if template is None:
            return {"success": False, "message": "Invalid face image"}

        os.makedirs(self._data_dir, exist_ok=True)
        path = os.path.join(
            self._data_dir, f"{user_id}.npy"
        )
        np.save(path, template)

        self._templates[user_id] = {
            "template": template,
            "path": path,
        }
        self._save_enrollments()

        return {
            "success": True,
            "message": f"Enrolled '{user_id}'"
        }

    def authenticate(self, frame):
        """
        Authenticate a frame against enrolled templates.

        Returns:
            {
                "success": bool,
                "user_id": str or None,
                "confidence": float,
                "message": str
            }
        """
        if not self.ready:
            return {
                "success": False,
                "user_id": None,
                "confidence": 0.0,
                "message": "Detector not ready"
            }

        if not self.is_enrolled():
            return {
                "success": False,
                "user_id": None,
                "confidence": 0.0,
                "message": "No enrolled users"
            }

        bbox = self._detector.detect_largest(frame)
        if bbox is None:
            return {
                "success": False,
                "user_id": None,
                "confidence": 0.0,
                "message": "No face detected"
            }

        all_faces = self._detector.detect_faces(frame)
        if len(all_faces) > 1:
            return {
                "success": False,
                "user_id": None,
                "confidence": 0.0,
                "message": "Multiple faces detected"
            }

        face_gray = self._detector.crop_face(frame, bbox)
        if face_gray is None:
            return {
                "success": False,
                "user_id": None,
                "confidence": 0.0,
                "message": "Could not process face"
            }

        best_user = None
        best_score = 0.0

        for user_id, info in self._templates.items():
            score = self._compare(face_gray, info["template"])
            if score > best_score:
                best_score = score
                best_user = user_id

        if best_score >= MATCH_THRESHOLD:
            return {
                "success": True,
                "user_id": best_user,
                "confidence": round(best_score, 3),
                "message": f"Authenticated as '{best_user}'"
            }
        else:
            return {
                "success": False,
                "user_id": None,
                "confidence": round(best_score, 3),
                "message": "Face not recognized"
            }

    def delete_user(self, user_id):
        """Remove an enrolled user."""
        if user_id in self._templates:
            path = self._templates[user_id]["path"]
            if os.path.exists(path):
                os.remove(path)
            del self._templates[user_id]
            self._save_enrollments()
            return True
        return False
