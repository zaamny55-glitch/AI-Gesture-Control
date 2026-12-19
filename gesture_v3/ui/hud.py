
import cv2
import numpy as np
from collections import deque
from gesture_v3 import config

class CinematicHUD:
    """
    UI Layer.
    Renders "Iron Man" style overlay.
    """
    def __init__(self):
        # Trail history
        self.trail = deque(maxlen=20)
        self.pulse_phase = 0.0

    def draw(self, img, hand_landmarks, state, confidence,
             two_hand_state=None):
        """
        Draw the HUD.
        :param img: Canvas
        :param hand_landmarks: MediaPipe landmarks (active hand)
        :param state: Current Intent State
        :param confidence: Gesture Confidence (0-1)
        :param two_hand_state: Optional two-hand state dict
        """
        if not hand_landmarks:
            self.trail.clear()
            return
            
        h, w, _ = img.shape
        
        # Center of palm (approx)
        idx_base = hand_landmarks[5] # Index MCP
        pinky_base = hand_landmarks[17] # Pinky MCP
        wrist = hand_landmarks[0]
        
        cx = int((idx_base.x + pinky_base.x + wrist.x) / 3 * w)
        cy = int((idx_base.y + pinky_base.y + wrist.y) / 3 * h)
        
        # Update Trail
        self.trail.appendleft((cx, cy))
        
        # 1. Draw Trail (Light Writer Effect)
        for i in range(1, len(self.trail)):
            thickness = int(np.sqrt(20 / i) * 2)
            cv2.line(img, self.trail[i-1], self.trail[i], config.COLOR_IDLE, thickness)

        # 2. Draw Reticle (Rotating Circles)
        self.pulse_phase += 0.1
        radius = int(40 + np.sin(self.pulse_phase) * 5)
        
        color = config.COLOR_IDLE
        if state == "MOVE":
             color = config.COLOR_MOVE
             radius = 20
        elif state == "CLICK_LEFT":
             color = config.COLOR_CLICK
             radius = 35
             cv2.circle(img, (cx, cy), radius, color, 3)
        elif state == "CLICK_RIGHT":
             color = config.COLOR_RIGHT_CLICK
             radius = 35
             cv2.putText(img, "R", (cx-10, cy+10), cv2.FONT_HERSHEY_SIMPLEX, 1, color, 2)
        elif state == "DRAG_ACTIVE":
             color = config.COLOR_DRAG_ACTIVE
             radius = 35
             cv2.circle(img, (cx, cy), radius, color, 4) 
             # Lock ico
             cv2.rectangle(img, (cx-10, cy-10), (cx+10, cy+10), color, -1)
        elif state == "FIST":
             color = (0, 165, 255) # Orange
             radius = 30
             cv2.putText(img, "TOGGLE", (cx-25, cy-40), cv2.FONT_HERSHEY_PLAIN, 1, color, 1)

        elif state == "SCROLL":
             color = config.COLOR_SCROLL
             radius = 45
             # Draw arrows
             cv2.arrowedLine(img, (cx, cy - 20), (cx, cy - 60), color, 2)
             cv2.arrowedLine(img, (cx, cy + 20), (cx, cy + 60), color, 2)

        # Main Arc
        cv2.ellipse(img, (cx, cy), (radius, radius), 
                    self.pulse_phase * 50, 0, 270, color, 2)
        
        # Inner Tech Geometry (Decorations)
        if state == "CLICK_PENDING":
             # Draw bar indicating confidence
             bar_len = int(confidence * 100)
             cv2.line(img, (cx - 50, cy + 60), (cx - 50 + bar_len, cy + 60), color, 4)

        # 3. Text Label
        cv2.putText(img, f"STATUS: {state}", (cx + 50, cy - 50), 
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, (200, 200, 200), 1)

        # 4. Two-hand debug info
        if two_hand_state:
            active_label = two_hand_state.get("active_label", "NONE")
            left_info = two_hand_state.get("left", {})
            right_info = two_hand_state.get("right", {})

            y_off = 30
            cv2.putText(
                img, f"HANDS: {int(left_info.get('visible', False)) + int(right_info.get('visible', False))}",
                (10, y_off), cv2.FONT_HERSHEY_SIMPLEX,
                0.45, (180, 180, 180), 1
            )
            y_off += 22

            left_vis = "ON" if left_info.get("visible") else "OFF"
            left_g = left_info.get("gesture", "IDLE")
            left_c = left_info.get("confidence", 0.0)
            cv2.putText(
                img, f"LEFT:  {left_vis} {left_g} {left_c:.2f}",
                (10, y_off), cv2.FONT_HERSHEY_SIMPLEX,
                0.4, (100, 200, 255) if left_vis == "ON" else (80, 80, 80), 1
            )
            y_off += 20

            right_vis = "ON" if right_info.get("visible") else "OFF"
            right_g = right_info.get("gesture", "IDLE")
            right_c = right_info.get("confidence", 0.0)
            cv2.putText(
                img, f"RIGHT: {right_vis} {right_g} {right_c:.2f}",
                (10, y_off), cv2.FONT_HERSHEY_SIMPLEX,
                0.4, (100, 255, 200) if right_vis == "ON" else (80, 80, 80), 1
            )
            y_off += 22

            active_color = (0, 255, 0) if active_label != "NONE" else (100, 100, 100)
            cv2.putText(
                img, f"ACTIVE: {active_label}",
                (10, y_off), cv2.FONT_HERSHEY_SIMPLEX,
                0.5, active_color, 1
            )
