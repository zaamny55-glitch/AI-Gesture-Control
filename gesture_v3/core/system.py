"""
CAREKIOSK — Touchless AI Hospital Services
Main system controller. Camera + gesture + kiosk rendering.
"""
import cv2
import os
import time
import numpy as np
from PIL import Image

import pyautogui
import pygetwindow as gw

pyautogui.FAILSAFE = False
pyautogui.PAUSE = 0.1

from gesture_v3 import config
from gesture_v3.perception.tracker import HandTracker
from gesture_v3.perception.hand_manager import HandManager
from gesture_v3.gesture_learning import GestureLearning

from common.event_bus import EventBus
from common import events as evt
from common import commands as cmd
from kiosk.app import KioskApplication
from voice.recognizer import VoiceRecognizer
from voice.command_parser import VoiceCommandParser


class SystemController:

    def __init__(self):
        self.running = True

        self.cap = cv2.VideoCapture(0)
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
        self.cap.set(cv2.CAP_PROP_FPS, config.TARGET_FPS)
        self.cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)

        self.tracker = HandTracker()
        self.hand_manager = HandManager()
        self.gesture_learning = GestureLearning()

        self.start_time = time.time()
        self.last_custom_gesture_time = 0
        self.last_emergency_time = 0
        self.drag_active = False
        self.last_toggle_time = 0
        self.last_click_time = 0
        self.system_active = True
        self.prev_state = "IDLE"

        self.event_bus = EventBus()
        self.kiosk_app = KioskApplication(self.event_bus)
        self.voice_recognizer = VoiceRecognizer()
        self.voice_parser = VoiceCommandParser()

    def run(self):
        print("[CAREKIOSK] Touchless AI Hospital Services")
        print("[CAREKIOSK] System Initialized.")
        print("[CAREKIOSK] Press 'Q' to Quit")

        last_time = time.time()
        win_name = "CAREKIOSK"

        self.kiosk_w = 1280
        self.kiosk_h = 720

        cv2.namedWindow(win_name, cv2.WINDOW_NORMAL)
        try:
            cv2.setWindowProperty(
                win_name, cv2.WND_PROP_FULLSCREEN,
                cv2.WINDOW_FULLSCREEN
            )
        except Exception:
            pass

        try:
            screen = gw.getWindowsWithTitle(win_name)
            if screen:
                screen[0].maximize()
        except Exception:
            pass

        try:
            rect = cv2.getWindowImageRect(win_name)
            if rect and rect[2] > 0 and rect[3] > 0:
                self.kiosk_w = rect[2]
                self.kiosk_h = rect[3]
        except Exception:
            pass

        while self.running:
            current_time = time.time()
            dt = current_time - last_time
            last_time = current_time

            success, img = self.cap.read()
            if not success:
                pil_frame = self.kiosk_app.render_pil(
                    self.kiosk_w, self.kiosk_h
                )
                kiosk_frame = cv2.cvtColor(np.array(pil_frame),
                                           cv2.COLOR_RGB2BGR)
                cv2.imshow(win_name, kiosk_frame)
                key = cv2.waitKey(1)
                if key == ord('q'):
                    self.running = False
                continue

            img = cv2.resize(img, (640, 480))
            img_rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)

            self.kiosk_app.session["camera_frame"] = img.copy()

            frame_timestamp_ms = (current_time - self.start_time) * 1000

            detection_result = self.tracker.process(
                img_rgb, frame_timestamp_ms
            )

            hand_landmarks = None
            delta_x = 0.0
            delta_y = 0.0
            state = "IDLE"
            confidence = 0.0
            cursor_kx = 0.5
            cursor_ky = 0.5

            hand_state = self.hand_manager.update(
                detection_result, current_time
            )

            active_hand = self.hand_manager.get_active_hand()

            if active_hand and self.system_active:
                hand_landmarks = active_hand.landmarks

                cursor_kx = active_hand.smoothed_x
                cursor_ky = active_hand.smoothed_y

                state = active_hand.gesture
                confidence = active_hand.gesture_confidence

                delta_x, delta_y = active_hand.get_delta()
                active_hand.store_prev_position()

                current_time_loop = time.time()

                recognized = self.gesture_learning.compare_gesture(
                    hand_landmarks
                )

                if recognized and confidence > 0.75:
                    gesture_name = recognized["name"].lower()
                    action_key = recognized["action"].lower()
                    current_gesture_time = time.time()

                    if gesture_name == "emergency":
                        if (current_gesture_time
                                - self.last_emergency_time) > 5:
                            self.last_emergency_time = current_gesture_time
                            continue

                    if (current_gesture_time
                            - self.last_custom_gesture_time) > 2:
                        try:
                            import pyautogui as _pag
                            if action_key == "playpause":
                                _pag.press("space")
                            elif action_key not in (
                                "brightnessup", "brightnessdown",
                            ):
                                _pag.press(action_key)
                        except Exception:
                            pass
                        self.last_custom_gesture_time = current_gesture_time

                if self.prev_state != "FIST" and state == "FIST":
                    self.drag_active = True
                    self.event_bus.publish(evt.GESTURE_DRAG_START)
                elif self.prev_state == "FIST" and state != "FIST":
                    self.drag_active = False
                    self.event_bus.publish(evt.GESTURE_DRAG_END)

                if self.drag_active:
                    pass
                elif state == "SCROLL":
                    scroll_dir = active_hand.gesture_meta.get(
                        "scroll_direction", "NONE"
                    )
                    if scroll_dir in ("UP", "DOWN"):
                        self.event_bus.publish(
                            evt.GESTURE_SCROLL,
                            {"direction": scroll_dir}
                        )
                else:
                    if state == "MOVE":
                        self.event_bus.publish(
                            evt.GESTURE_MOVE,
                            {"x": delta_x, "y": delta_y}
                        )
                    elif state == "CLICK_LEFT":
                        if (current_time_loop
                                - self.last_click_time) > config.CLICK_COOLDOWN:
                            self.event_bus.publish(evt.GESTURE_CLICK)
                            self.last_click_time = current_time_loop
                    elif state == "CLICK_RIGHT":
                        if (current_time_loop
                                - self.last_click_time) > config.CLICK_COOLDOWN:
                            self.event_bus.publish(evt.GESTURE_RIGHT_CLICK)
                            self.last_click_time = current_time_loop
            else:
                if self.drag_active:
                    self.drag_active = False
                self.hand_manager.left_hand.classifier.process(None)
                self.hand_manager.right_hand.classifier.process(None)

            self.kiosk_app.session["gesture_cursor_x"] = cursor_kx
            self.kiosk_app.session["gesture_cursor_y"] = cursor_ky
            self.kiosk_app.session["gesture_state"] = state
            self.kiosk_app.session["gesture_confidence"] = confidence
            self.kiosk_app.session["two_hand_state"] = hand_state

            self.prev_state = state

            key = cv2.waitKey(1)

            if key == ord('q'):
                self.running = False
            elif key == ord('w'):
                self.kiosk_app.handle_command(cmd.SELECT)
            elif key == ord('b'):
                self.kiosk_app.handle_command(cmd.BACK)
            elif key == ord('m'):
                self.kiosk_app.state_machine.reset()
                self.kiosk_app.session = self.kiosk_app._new_session()
            elif key == ord('c'):
                self.kiosk_app.handle_command(cmd.CONFIRM)
            elif key == ord('v'):
                self.kiosk_app.session["voice_status"] = "LISTENING..."
                try:
                    text, status = self.voice_recognizer.listen_once()
                except Exception as e:
                    text = None
                    status = f"Error: {str(e)[:30]}"

                if text:
                    command = self.voice_parser.parse(text)
                    self.event_bus.publish(evt.VOICE_TEXT, {"text": text})
                    if command:
                        self.event_bus.publish(
                            evt.VOICE_COMMAND,
                            {"text": text, "command": command}
                        )
                    else:
                        self.kiosk_app.session["voice_status"] = "NOT RECOGNIZED"
                else:
                    self.kiosk_app.session["voice_status"] = status or "ERROR"
            elif key == ord('l'):
                langs = self.kiosk_app.translator.available_languages
                cur = self.kiosk_app.translator.current_language
                idx = langs.index(cur) if cur in langs else 0
                next_idx = (idx + 1) % len(langs)
                self.kiosk_app.translator.set_language(langs[next_idx])
                self.kiosk_app.session["language"] = langs[next_idx]
            elif key == ord('a'):
                cur = self.kiosk_app.session.get("accessibility_mode", False)
                self.kiosk_app.session["accessibility_mode"] = not cur
                if not cur:
                    self.kiosk_app.state_machine.transition_to("ACCESSIBILITY") \
                        if self.kiosk_app.state_machine.can_transition("ACCESSIBILITY") \
                        else None
                else:
                    self.kiosk_app.state_machine.transition_to("MENU") \
                        if self.kiosk_app.state_machine.can_transition("MENU") \
                        else None
            elif key == ord('r'):
                self.kiosk_app.reset()

            kiosk_frame = img.copy()
            if hand_landmarks:
                from gesture_v3.ui.hud import CinematicHUD
                if not hasattr(self, '_hud'):
                    self._hud = CinematicHUD()
                self._hud.draw(
                    kiosk_frame, hand_landmarks,
                    state, confidence, hand_state
                )

            pil_frame = self.kiosk_app.render_pil(
                self.kiosk_w, self.kiosk_h
            )
            kiosk_frame = cv2.cvtColor(np.array(pil_frame),
                                       cv2.COLOR_RGB2BGR)
            cv2.imshow(win_name, kiosk_frame)

        self.cap.release()
        cv2.destroyAllWindows()
