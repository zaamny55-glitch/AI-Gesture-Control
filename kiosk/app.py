"""
CAREKIOSK — Touchless AI Hospital Services
Main kiosk application orchestrator.
"""

import time
import random

from common.event_bus import EventBus
from common import events as evt
from common import commands as cmd
from kiosk.state_machine import StateMachine
from kiosk.ui_screens import SCREEN_DRAWERS
from kiosk.queue_manager import QueueManager
from i18n.translations import TranslationManager
from storage.transaction_store import (
    store_transaction,
    get_stats,
)

DEPARTMENTS = [
    "Cardiology", "Neurology", "Orthopedics",
    "Pediatrics", "Ophthalmology", "General Medicine",
]

SERVICES = [
    "OPD", "Laboratory", "Pharmacy",
    "Emergency", "Radiology", "Reception",
]

MONTHS = [
    "", "January", "February", "March", "April",
    "May", "June", "July", "August", "September",
    "October", "November", "December",
]


def _format_date(d):
    day = d.day
    month = MONTHS[d.month]
    year = d.year
    return f"{day} {month} {year}"


def _format_date_short(d):
    return f"{d.day:02d}-{d.month:02d}-{d.year}"


def _format_time(h, m):
    period = "AM" if h < 12 else "PM"
    h12 = h % 12
    if h12 == 0:
        h12 = 12
    return f"{h12}:{m:02d} {period}"


class KioskApplication:

    def __init__(self, event_bus=None):
        self.event_bus = event_bus or EventBus()
        self.state_machine = StateMachine()
        self.session = self._new_session()
        self.translator = TranslationManager()
        self.queue_manager = QueueManager()

        self._menu_selected = 0
        self._dept_selected = 0
        self._svc_selected = 0
        self._lang_selected = 0
        self._back_target = "MENU"

        self._subscribe_events()

    def _new_session(self):
        now = time.localtime()
        today = time.localtime()
        import datetime
        td = datetime.date.today()
        apt_time_h = 10
        apt_time_m = 30

        return {
            "language": "English",
            "patient_name": "Maaz Khan",
            "department": "",
            "selected_service": "",
            "apt_date": _format_date(td),
            "apt_date_short": _format_date_short(td),
            "apt_time": _format_time(apt_time_h, apt_time_m),
            "apt_time_short": f"{apt_time_h}:{apt_time_m:02d}",
            "token_data": None,
            "transaction_id": None,
            "voice_status": "READY",
            "voice_text": "",
            "gesture_cursor_x": 0.5,
            "gesture_cursor_y": 0.5,
            "gesture_state": "IDLE",
            "gesture_confidence": 0.0,
            "two_hand_state": {},
            "camera_frame": None,
            "accessibility_mode": False,
            "accessibility_state": {
                "voice_guidance": True,
                "large_text": True,
                "high_contrast": True,
                "slow_interaction": True,
            },
            "interaction_mode": "GESTURE",
        }

    def _subscribe_events(self):
        self.event_bus.subscribe(
            evt.GESTURE_CLICK, self._on_gesture_click
        )
        self.event_bus.subscribe(
            evt.GESTURE_RIGHT_CLICK, self._on_gesture_right_click
        )
        self.event_bus.subscribe(
            evt.GESTURE_SCROLL, self._on_gesture_scroll
        )
        self.event_bus.subscribe(
            evt.VOICE_COMMAND, self._on_voice_command
        )
        self.event_bus.subscribe(
            evt.VOICE_TEXT, self._on_voice_text
        )

    def _on_gesture_click(self, data):
        state = self.state_machine.current_state
        if state == "WELCOME":
            self.state_machine.transition_to("MENU")
        elif state == "MENU":
            self._select_menu_item(
                self._menu_selected
                + self.state_machine.scroll_offset
            )
        elif state == "DEPARTMENT":
            self._select_department(self._dept_selected)
        elif state == "APPOINTMENT_DETAILS":
            self.state_machine.transition_to("CONFIRM")
        elif state == "CONFIRM":
            self._confirm_appointment()
        elif state in ("TOKEN", "COMPLETE"):
            self.state_machine.transition_to("MENU")
            self.session = self._new_session()
        elif state == "SERVICE_FINDER":
            self._select_service(self._svc_selected)
        elif state == "SERVICE_DETAILS":
            self.state_machine.transition_to("SERVICE_FINDER")
        elif state == "ASSISTANCE":
            self.state_machine.transition_to("MENU")
        elif state == "ACCESSIBILITY":
            self.state_machine.transition_to("MENU")

    def _on_gesture_right_click(self, data):
        state = self.state_machine.current_state
        if state == "WELCOME":
            pass
        elif state == "MENU":
            self.state_machine.transition_to("WELCOME")
        elif state in ("DEPARTMENT", "SERVICE_FINDER",
                       "ASSISTANCE", "ACCESSIBILITY"):
            self.state_machine.transition_to("MENU")
        elif state == "APPOINTMENT_DETAILS":
            self.state_machine.transition_to("DEPARTMENT")
        elif state == "CONFIRM":
            self.state_machine.transition_to("APPOINTMENT_DETAILS")
        elif state == "SERVICE_DETAILS":
            self.state_machine.transition_to("SERVICE_FINDER")
        elif state in ("TOKEN", "COMPLETE"):
            self.state_machine.transition_to("MENU")
            self.session = self._new_session()

    def _on_gesture_scroll(self, data):
        if not data:
            return
        direction = data.get("direction", "NONE")
        state = self.state_machine.current_state
        if state == "MENU":
            max_items = 4
            self.state_machine.scroll(direction, max_items)
        elif state == "DEPARTMENT":
            max_items = 6
            self.state_machine.scroll(direction, max_items)
            self._dept_selected = self.state_machine.scroll_offset
        elif state == "SERVICE_FINDER":
            max_items = 6
            self.state_machine.scroll(direction, max_items)
            self._svc_selected = self.state_machine.scroll_offset

    def _on_voice_text(self, data):
        text = data.get("text", "") if data else ""
        self.session["voice_text"] = text
        self.session["voice_status"] = f'"{text}"'

    def _on_voice_command(self, data):
        if not data:
            return
        command = data.get("command")
        text = data.get("text", "")
        self.session["voice_text"] = text
        if command:
            self.session["voice_status"] = f"CMD: {command}"
            self.session["interaction_mode"] = "VOICE"
            self.handle_command(command)
        else:
            self.session["voice_status"] = "NOT RECOGNIZED"

    def handle_command(self, command, data=None):
        state = self.state_machine.current_state

        if command == cmd.SELECT:
            if state == "WELCOME":
                self.state_machine.transition_to("MENU")
            elif state == "MENU":
                self._select_menu_item(
                    self._menu_selected
                    + self.state_machine.scroll_offset
                )
            elif state == "DEPARTMENT":
                self._select_department(self._dept_selected)
            elif state == "SERVICE_FINDER":
                self._select_service(self._svc_selected)

        elif command == cmd.CONFIRM:
            if state == "APPOINTMENT_DETAILS":
                self.state_machine.transition_to("CONFIRM")
            elif state == "CONFIRM":
                self._confirm_appointment()
            elif state in ("TOKEN", "COMPLETE"):
                self.state_machine.transition_to("MENU")
                self.session = self._new_session()

        elif command == cmd.BACK:
            if state == "DEPARTMENT":
                self.state_machine.transition_to("MENU")
            elif state == "APPOINTMENT_DETAILS":
                self.state_machine.transition_to("DEPARTMENT")
            elif state == "CONFIRM":
                self.state_machine.transition_to("APPOINTMENT_DETAILS")
            elif state == "SERVICE_DETAILS":
                self.state_machine.transition_to("SERVICE_FINDER")
            elif state in ("SERVICE_FINDER", "ASSISTANCE",
                           "ACCESSIBILITY", "GET_TOKEN"):
                self.state_machine.transition_to("MENU")
            elif state in ("TOKEN", "COMPLETE"):
                self.state_machine.transition_to("MENU")
                self.session = self._new_session()

        elif command == cmd.BOOK_TICKET:
            self.session["service"] = "Book Appointment"
            self.state_machine.transition_to("DEPARTMENT")

        elif command == cmd.CHECK_STATUS:
            self.state_machine.transition_to("GET_TOKEN")

        elif command == cmd.HELP:
            if state in ("MENU", "WELCOME"):
                self.state_machine.transition_to("ASSISTANCE")

        elif command == cmd.EXIT:
            pass

        self.event_bus.publish(
            evt.KIOSK_STATE_CHANGE,
            {"state": self.state_machine.current_state}
        )

    def _select_menu_item(self, index):
        menu_commands = [
            cmd.BOOK_TICKET,
            cmd.CHECK_STATUS,
            cmd.HELP,
            cmd.HELP,
        ]
        idx = index % len(menu_commands)
        if idx == 0:
            self.handle_command(cmd.BOOK_TICKET)
        elif idx == 1:
            self.handle_command(cmd.CHECK_STATUS)
        elif idx == 2:
            self.session["selected_service"] = "FINDER"
            self.state_machine.transition_to("SERVICE_FINDER")
        elif idx == 3:
            self.handle_command(cmd.HELP)

    def _select_department(self, index):
        idx = index % len(DEPARTMENTS)
        dept = DEPARTMENTS[idx]
        self.session["department"] = dept
        self.state_machine.transition_to("APPOINTMENT_DETAILS")

    def _select_service(self, index):
        idx = index % len(SERVICES)
        svc = SERVICES[idx]
        self.session["selected_service"] = svc
        self.state_machine.transition_to("SERVICE_DETAILS")

    def _confirm_appointment(self):
        token_data = self.queue_manager.generate_token(
            self.session.get("department", "General Medicine")
        )
        self.session["token_data"] = token_data
        apt_id = token_data.get("appointment_id", "APT-00000")
        self.session["transaction_id"] = apt_id
        store_transaction(
            txn_id=apt_id,
            service=self.session.get("department", "Unknown"),
            authenticated=False,
            interaction_mode=self.session.get(
                "interaction_mode", "GESTURE"
            ),
        )
        self.state_machine.transition_to("TOKEN")

    def render(self, img):
        state = self.state_machine.current_state
        drawer = SCREEN_DRAWERS.get(state)
        if drawer:
            drawer(img, session=self.session, tr=self.translator)

    def render_pil(self, w, h):
        from PIL import Image
        state = self.state_machine.current_state
        drawer = SCREEN_DRAWERS.get(state)
        pil_img = Image.new("RGB", (w, h), (22, 24, 30))
        if drawer:
            drawer(pil_img, session=self.session, tr=self.translator)
        return pil_img

    @property
    def running(self):
        return True

    def stop(self):
        pass

    def reset(self):
        self.state_machine.reset()
        self.session = self._new_session()
        self._menu_selected = 0
        self._dept_selected = 0
        self._svc_selected = 0
