import json
import math
import os


class GestureLearning:

    def __init__(self):
        self.file_path = "gestures.json"
        self.saved_gestures = self.load_gestures()


    def load_gestures(self):

        if not os.path.exists(self.file_path):
            return {}

        try:
            with open(self.file_path, "r") as file:
                content = file.read().strip()

                if not content:
                    return {}

                return json.loads(content)

        except json.JSONDecodeError:
            print("⚠️ gestures.json corrupted. Resetting.")
            return {}

  
    def save_gesture(self, gesture_name, action_key, hand_landmarks):

        landmark_data = []

        for landmark in hand_landmarks:
            landmark_data.append([
                landmark.x,
                landmark.y,
                landmark.z
            ])

        self.saved_gestures[gesture_name] = {
            "action": action_key,
            "landmarks": landmark_data
        }

        with open(self.file_path, "w") as file:
            json.dump(self.saved_gestures, file, indent=4)

        print(f"Saved '{gesture_name}' -> '{action_key}'")

 
    def compare_gesture(self, current_landmarks):

        if not self.saved_gestures:
            return None

        current_data = []

        for landmark in current_landmarks:
            current_data.append([
                landmark.x,
                landmark.y,
                landmark.z
            ])

        best_match = None
        best_score = float("inf")

        for gesture_name, data in self.saved_gestures.items():

            saved_data = data["landmarks"]

            if len(saved_data) != len(current_data):
                continue

            distance = 0

            for i in range(len(current_data)):

                x1, y1, z1 = current_data[i]
                x2, y2, z2 = saved_data[i]

                distance += math.sqrt(
                    (x1 - x2) ** 2 +
                    (y1 - y2) ** 2 +
                    (z1 - z2) ** 2
                )

            avg_distance = distance / len(current_data)

            if avg_distance < best_score:
                best_score = avg_distance
                best_match = gesture_name

        if best_match:
            return {
                "name": best_match,
                "action": self.saved_gestures[best_match]["action"]
            }

        return None