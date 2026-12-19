"""
CAREKIOSK — Touchless AI Hospital Services
Premium PIL-rendered UI screens.
"""

import cv2
import math
import time
import numpy as np
from PIL import Image, ImageDraw

from kiosk.theme import (
    C_BG, C_HEADER_BG, C_CARD, C_CARD_HOVER,
    C_TEAL, C_TEXT, C_TEXT_DIM, C_TEXT_BRIGHT, C_TEXT_MUTED,
    C_BORDER, C_BORDER_HOVER, C_CURSOR, C_CURSOR_INNER,
    C_SUCCESS, C_GREEN, C_AMBER, C_BLUE, C_RED, C_DEPT,
    Layout,
)
from kiosk.components import (
    draw_rounded_rect, draw_card_pil,
    icon_medical, icon_ticket, icon_search, icon_help,
    icon_hand, icon_location, icon_calendar, icon_clock, icon_qr,
    draw_header_pil, draw_footer_pil, draw_cursor_pil,
    draw_camera_status_pil, check_hover,
)
from kiosk.text import (
    draw_text_pil, draw_text_left, draw_text_center,
    draw_text_right, get_font, text_size,
)
from kiosk.qr_generator import generate_qr, build_appointment_payload

QUOTES = [
    "Your health is your greatest wealth.",
    "Small steps today lead to a healthier tomorrow.",
    "Your well-being matters.",
    "Take care of yourself today.",
    "Prevention is better than cure.",
]

DEPARTMENTS = [
    ("Cardiology", "Heart & cardiovascular care"),
    ("Neurology", "Brain & nervous system"),
    ("Orthopedics", "Bones, joints & muscles"),
    ("Pediatrics", "Children's healthcare"),
    ("Ophthalmology", "Eye care & vision"),
    ("General Medicine", "Primary health services"),
]

SERVICES = [
    ("OPD", "opd", "Outpatient consultation"),
    ("Laboratory", "laboratory", "Diagnostic tests"),
    ("Pharmacy", "pharmacy", "Medicines & prescriptions"),
    ("Emergency", "emergency", "24/7 emergency care"),
    ("Radiology", "radiology", "X-ray, MRI, CT scan"),
    ("Reception", "reception", "Information & registration"),
]

SERVICE_INFO = {
    "OPD": {"floor": "1st Floor", "block": "Block A", "walk": "1 min"},
    "Laboratory": {"floor": "1st Floor", "block": "Block B", "walk": "2 min"},
    "Pharmacy": {"floor": "Ground Floor", "block": "Block A", "walk": "1 min"},
    "Emergency": {"floor": "Ground Floor", "block": "Block C", "walk": "30 sec"},
    "Radiology": {"floor": "2nd Floor", "block": "Block B", "walk": "3 min"},
    "Reception": {"floor": "Ground Floor", "block": "Block A", "walk": "30 sec"},
}


def _get_time_greeting():
    hour = time.localtime().tm_hour
    if hour < 12:
        return "Good Morning"
    elif hour < 17:
        return "Good Afternoon"
    else:
        return "Good Evening"


def _get_quote():
    idx = int(time.time() / 8) % len(QUOTES)
    return QUOTES[idx]


def _s(session, key, default=""):
    return session.get(key, default) if session else default


def _to_pil(img):
    if isinstance(img, Image.Image):
        return img, False
    return Image.fromarray(cv2.cvtColor(img, cv2.COLOR_BGR2RGB)), True


def _from_pil(pil_img, was_cv2):
    if was_cv2:
        return cv2.cvtColor(np.array(pil_img), cv2.COLOR_RGB2BGR)
    return pil_img


def _draw_instruction_panel(draw, layout, session):
    pw = int(layout.content_w * 0.55)
    ph = int(layout.content_h * 0.12)
    px = (layout.w - pw) // 2
    py = layout.content_bottom - ph - int(layout.content_h * 0.01)

    draw.rounded_rectangle((px, py, px + pw, py + ph),
                           radius=12, fill=C_CARD, outline=C_BORDER)

    icon_hand(draw, px + int(pw * 0.08), py + ph // 2,
              int(ph * 0.45), C_TEAL)

    ts = max(12, min(16, int(layout.w * 0.012)))
    fs = max(11, min(14, int(layout.w * 0.010)))

    draw_text_left(draw, "TOUCHLESS INTERACTION",
                   px + int(pw * 0.16), py + int(ph * 0.18),
                   ts, C_TEAL, bold=True)

    hs = session.get("two_hand_state", {}) if session else {}
    active = hs.get("active_label", "NONE")
    if active == "NONE":
        status = "Move your hand into view"
        sc = C_TEXT_DIM
    elif active == "LEFT":
        status = "Left hand active"
        sc = C_CURSOR
    elif active == "RIGHT":
        status = "Right hand active"
        sc = C_CURSOR
    else:
        status = ""
        sc = C_TEXT_DIM

    if status:
        draw_text_left(draw, status, px + int(pw * 0.16),
                       py + int(ph * 0.55), fs, sc)
    else:
        draw_text_left(draw, "Move your hand to navigate  |  Pinch to select",
                       px + int(pw * 0.16), py + int(ph * 0.55), fs, C_TEXT_DIM)


def _draw_status_bar(draw, layout, session=None):
    items = [
        ("System Ready", True),
        ("Gesture Active", True),
        ("Voice Ready", True),
    ]
    if session:
        gs = session.get("gesture_state", "IDLE")
        items[1] = ("Gesture Active", gs != "IDLE")
        vs = session.get("voice_status", "READY")
        items[2] = ("Voice Ready", vs in ("READY", "LISTENING..."))
        if session.get("accessibility_mode", False):
            items.append(("Accessibility", True))
    draw_footer_pil(draw, layout, items)


def _render_frame(pil_img, layout, session):
    draw = ImageDraw.Draw(pil_img)

    draw_camera_status_pil(draw, layout, session, pil_img=pil_img)

    if session:
        hx = session.get("gesture_cursor_x", 0.5) * layout.w
        hy = session.get("gesture_cursor_y", 0.5) * layout.h
        gs = session.get("gesture_state", "IDLE")
        hs = session.get("two_hand_state", {})
        hand_active = hs.get("active_label", "NONE") != "NONE"
        draw_cursor_pil(draw, int(hx), int(hy), gs, visible=hand_active)

    return pil_img


# === WELCOME SCREEN ===

def draw_welcome(img, session=None, tr=None):
    pil, was_cv2 = _to_pil(img)
    w, h = pil.size
    layout = Layout(w, h)
    draw = ImageDraw.Draw(pil)

    draw_header_pil(draw, layout)

    greeting = _get_time_greeting()
    name = _s(session, "patient_name", "")
    if name and len(name) > 14:
        name = name[:13] + ".."
    greeting_text = f"{greeting}, {name}" if name else greeting

    gs = max(24, min(38, int(w * 0.028)))
    gy = layout.header_h + int(layout.content_h * 0.06)
    draw_text_center(draw, greeting_text, layout.cx, gy, gs,
                     C_TEXT_BRIGHT, bold=True)

    how = "How can we help you today?"
    hs = max(13, min(18, int(w * 0.013)))
    draw_text_center(draw, how, layout.cx, gy + gs + int(h * 0.015),
                     hs, C_TEXT_DIM)

    quote = _get_quote()
    qs = max(11, min(15, int(w * 0.010)))
    qy = gy + gs + int(h * 0.045)
    draw_text_center(draw, f'"{quote}"', layout.cx, qy, qs, C_TEXT_MUTED)

    positions = layout.grid_2x2(0.42, 0.28)
    menu_items = [
        ("Book Appointment", "Schedule a visit with a department",
         icon_medical, C_TEAL),
        ("Queue Token", "Get your place in the queue",
         icon_ticket, C_GREEN),
        ("Find a Service", "Locate departments & facilities",
         icon_search, C_AMBER),
        ("Need Assistance", "Get help using the kiosk",
         icon_help, C_BLUE),
    ]

    hx = _s(session, "gesture_cursor_x", 0.5) * w
    hy = _s(session, "gesture_cursor_y", 0.5) * h

    for i, (x, y, cw, ch) in enumerate(positions):
        if i >= len(menu_items):
            break
        title, subtitle, icon_fn, color = menu_items[i]
        is_hov = check_hover(hx, hy, x, y, cw, ch)
        draw_card_pil(draw, x, y, cw, ch, title, subtitle,
                      icon_func=icon_fn, hovered=is_hov, accent=color)

    _draw_instruction_panel(draw, layout, session)
    _draw_status_bar(draw, layout, session)
    _render_frame(pil, layout, session)

    result = _from_pil(pil, was_cv2)
    if was_cv2:
        img[:] = result
    return pil


# === DEPARTMENT SELECTION ===

def draw_department(img, session=None, tr=None):
    pil, was_cv2 = _to_pil(img)
    w, h = pil.size
    layout = Layout(w, h)
    draw = ImageDraw.Draw(pil)

    draw_header_pil(draw, layout)

    ts = max(20, min(30, int(w * 0.022)))
    ty = layout.header_h + int(layout.content_h * 0.04)
    draw_text_center(draw, "SELECT DEPARTMENT", layout.cx, ty, ts,
                     C_TEAL, bold=True)
    ps = max(12, min(16, int(w * 0.012)))
    draw_text_center(draw, "Choose the service you need today",
                     layout.cx, ty + ts + int(h * 0.01), ps, C_TEXT_DIM)

    dept_icons = [icon_medical, icon_medical, icon_medical,
                  icon_medical, icon_medical, icon_medical]

    positions = layout.grid_2x3(0.27, 0.30)
    hx = _s(session, "gesture_cursor_x", 0.5) * w
    hy = _s(session, "gesture_cursor_y", 0.5) * h

    for i, (x, y, cw, ch) in enumerate(positions):
        if i >= len(DEPARTMENTS):
            break
        dept, desc = DEPARTMENTS[i]
        is_hov = check_hover(hx, hy, x, y, cw, ch)
        color = C_DEPT.get(dept, C_TEAL)
        draw_card_pil(draw, x, y, cw, ch, dept, desc,
                      icon_func=dept_icons[i], hovered=is_hov,
                      accent=color)

    draw_text_center(draw, "Back to Main Menu", layout.cx,
                     layout.content_bottom - int(layout.content_h * 0.02),
                     max(11, int(w * 0.009)), C_TEXT_DIM)

    _draw_status_bar(draw, layout, session)
    _render_frame(pil, layout, session)

    result = _from_pil(pil, was_cv2)
    if was_cv2:
        img[:] = result
    return pil


# === APPOINTMENT DETAILS ===

def draw_appointment_details(img, session=None, tr=None):
    pil, was_cv2 = _to_pil(img)
    w, h = pil.size
    layout = Layout(w, h)
    draw = ImageDraw.Draw(pil)

    draw_header_pil(draw, layout)

    ts = max(18, min(28, int(w * 0.020)))
    ty = layout.header_h + int(layout.content_h * 0.04)
    draw_text_center(draw, "APPOINTMENT DETAILS", layout.cx, ty, ts,
                     C_TEAL, bold=True)

    cx, cy, cw, ch = layout.centered_card(0.44, 0.55)
    draw.rounded_rectangle((cx, cy, cx + cw, cy + ch),
                           radius=16, fill=C_CARD, outline=C_BORDER)

    dept = _s(session, "department", "")
    patient = _s(session, "patient_name", "Demo User")
    apt_date = _s(session, "apt_date", "25 September 2026")
    apt_time = _s(session, "apt_time", "10:30 AM")

    fields = [
        ("Patient Name", patient, icon_medical),
        ("Department", dept, icon_medical),
        ("Preferred Date", apt_date, icon_calendar),
        ("Preferred Time", apt_time, icon_clock),
    ]

    fy = cy + int(ch * 0.06)
    row_h = int(ch * 0.18)
    ls = max(11, min(14, int(w * 0.009)))
    vs = max(14, min(18, int(w * 0.013)))

    for label, value, icon_fn in fields:
        icon_fn(draw, cx + int(cw * 0.06), fy + row_h // 2,
                int(min(cw, row_h) * 0.25), C_TEAL)
        draw_text_left(draw, label, cx + int(cw * 0.12), fy + int(row_h * 0.15),
                       ls, C_TEXT_DIM)
        draw_text_left(draw, value, cx + int(cw * 0.12), fy + int(row_h * 0.50),
                       vs, C_TEXT_BRIGHT, bold=True)
        fy += row_h

    btn_y = cy + ch - int(ch * 0.14)
    btn_w = int(cw * 0.55)
    btn_h = int(ch * 0.10)
    btn_x = cx + (cw - btn_w) // 2

    hx = _s(session, "gesture_cursor_x", 0.5) * w
    hy = _s(session, "gesture_cursor_y", 0.5) * h
    is_hov = check_hover(hx, hy, btn_x, btn_y, btn_w, btn_h)

    bg = C_CARD_HOVER if is_hov else C_CARD
    draw.rounded_rectangle((btn_x, btn_y, btn_x + btn_w, btn_y + btn_h),
                           radius=10, fill=bg,
                           outline=C_GREEN if is_hov else C_BORDER,
                           width=2 if is_hov else 1)
    bs = max(13, min(17, int(w * 0.012)))
    draw_text_center(draw, "CONFIRM APPOINTMENT",
                     btn_x + btn_w // 2, btn_y + int(btn_h * 0.25),
                     bs, C_TEXT_BRIGHT if is_hov else C_TEXT, bold=is_hov)

    draw_text_center(draw, "Back to Department Selection", layout.cx,
                     layout.content_bottom - int(layout.content_h * 0.02),
                     max(11, int(w * 0.009)), C_TEXT_DIM)

    _draw_status_bar(draw, layout, session)
    _render_frame(pil, layout, session)

    result = _from_pil(pil, was_cv2)
    if was_cv2:
        img[:] = result
    return pil


# === CONFIRM SCREEN ===

def draw_confirm(img, session=None, tr=None):
    pil, was_cv2 = _to_pil(img)
    w, h = pil.size
    layout = Layout(w, h)
    draw = ImageDraw.Draw(pil)

    draw_header_pil(draw, layout)

    ts = max(18, min(28, int(w * 0.020)))
    ty = layout.header_h + int(layout.content_h * 0.04)
    draw_text_center(draw, "CONFIRM APPOINTMENT", layout.cx, ty, ts,
                     C_TEAL, bold=True)

    cx, cy, cw, ch = layout.centered_card(0.44, 0.50)
    draw.rounded_rectangle((cx, cy, cx + cw, cy + ch),
                           radius=16, fill=C_CARD, outline=C_BORDER)

    dept = _s(session, "department", "")
    patient = _s(session, "patient_name", "Demo User")
    apt_date = _s(session, "apt_date", "25 September 2026")
    apt_time = _s(session, "apt_time", "10:30 AM")

    info = [
        ("Patient", patient),
        ("Department", dept),
        ("Date", apt_date),
        ("Time", apt_time),
    ]

    fy = cy + int(ch * 0.08)
    row_h = int(ch * 0.18)
    ls = max(12, int(w * 0.010))
    vs = max(15, int(w * 0.013))

    for label, value in info:
        draw_text_left(draw, f"{label}:", cx + int(cw * 0.08), fy,
                       ls, C_TEXT_DIM)
        draw_text_left(draw, value, cx + int(cw * 0.08), fy + ls + 4,
                       vs, C_TEXT_BRIGHT, bold=True)
        fy += row_h

    btn_y = cy + ch - int(ch * 0.14)
    btn_w = int(cw * 0.45)
    btn_h = int(ch * 0.11)
    btn_x = cx + (cw - btn_w) // 2

    hx = _s(session, "gesture_cursor_x", 0.5) * w
    hy = _s(session, "gesture_cursor_y", 0.5) * h
    is_hov = check_hover(hx, hy, btn_x, btn_y, btn_w, btn_h)

    bg = C_CARD_HOVER if is_hov else C_CARD
    draw.rounded_rectangle((btn_x, btn_y, btn_x + btn_w, btn_y + btn_h),
                           radius=10, fill=bg,
                           outline=C_GREEN if is_hov else C_BORDER,
                           width=2 if is_hov else 1)
    bs = max(14, int(w * 0.013))
    draw_text_center(draw, "CONFIRM",
                     btn_x + btn_w // 2, btn_y + int(btn_h * 0.25),
                     bs, C_TEXT_BRIGHT if is_hov else C_TEXT, bold=is_hov)

    draw_text_center(draw, "Back to Edit Details", layout.cx,
                     layout.content_bottom - int(layout.content_h * 0.02),
                     max(11, int(w * 0.009)), C_TEXT_DIM)

    _draw_status_bar(draw, layout, session)
    _render_frame(pil, layout, session)

    result = _from_pil(pil, was_cv2)
    if was_cv2:
        img[:] = result
    return pil


# === TOKEN SCREEN ===

def draw_token(img, session=None, tr=None):
    pil, was_cv2 = _to_pil(img)
    w, h = pil.size
    layout = Layout(w, h)
    draw = ImageDraw.Draw(pil)

    draw_header_pil(draw, layout)

    ts = max(18, min(26, int(w * 0.018)))
    ty = layout.header_h + int(layout.content_h * 0.04)
    draw_text_center(draw, "APPOINTMENT CONFIRMED", layout.cx, ty, ts,
                     C_SUCCESS, bold=True)
    ss = max(13, int(w * 0.011))
    draw_text_center(draw, "You're all set!", layout.cx,
                     ty + ts + int(h * 0.008), ss, C_TEXT)

    token_data = _s(session, "token_data", None) or {}
    token = token_data.get("token", "A-127")
    dept = token_data.get("department", _s(session, "department", ""))
    people = token_data.get("people_ahead", 6)
    wait = token_data.get("estimated_wait_min", 18)
    counter = token_data.get("counter", 3)
    apt_id = token_data.get("appointment_id", "APT-48271")
    apt_date = _s(session, "apt_date_short", "25-09-2026")
    apt_time = _s(session, "apt_time_short", "10:30")
    patient = _s(session, "patient_name", "Demo User")

    tok_label_y = ty + ts + int(h * 0.05)
    draw_text_center(draw, "YOUR TOKEN", layout.cx, tok_label_y,
                     max(12, int(w * 0.010)), C_TEXT_DIM, bold=True)

    tok_y = tok_label_y + int(h * 0.04)
    tok_s = max(28, min(48, int(w * 0.040)))
    draw_text_center(draw, token, layout.cx, tok_y, tok_s, C_TEAL, bold=True)

    dept_label = dept.upper() if dept else ""
    if dept_label:
        dl_y = tok_y + tok_s + int(h * 0.008)
        draw_text_center(draw, dept_label, layout.cx, dl_y,
                         max(12, int(w * 0.010)), C_TEXT_DIM)

    info_y = dl_y + int(h * 0.04) if dept_label else tok_y + tok_s + int(h * 0.03)
    info_fs = max(13, int(w * 0.011))
    gap = int(h * 0.032)

    draw_text_center(draw, f"People ahead:  {people}", layout.cx, info_y,
                     info_fs, C_TEXT)
    draw_text_center(draw, f"Estimated wait:  {wait} min", layout.cx,
                     info_y + gap, info_fs, C_TEXT)
    draw_text_center(draw, f"Counter {counter}", layout.cx,
                     info_y + 2 * gap, info_fs + 2, C_TEAL, bold=True)

    qr_size = min(int(layout.content_w * 0.20), int(layout.content_h * 0.25), 180)
    qr_x = layout.cx - qr_size // 2
    qr_y = info_y + 3 * gap + int(h * 0.015)

    payload = build_appointment_payload(apt_id, token, dept, apt_date, apt_time)
    qr_img = generate_qr(payload, qr_size)

    if qr_img is not None:
        qr_rgb = cv2.cvtColor(qr_img, cv2.COLOR_BGR2RGB)
        pil_qr = Image.fromarray(qr_rgb).resize((qr_size, qr_size))
        draw.rounded_rectangle((qr_x - 6, qr_y - 6,
                                qr_x + qr_size + 6, qr_y + qr_size + 6),
                               radius=8, fill=(255, 255, 255), outline=C_BORDER)
        pil.paste(pil_qr, (qr_x, qr_y))
    else:
        draw.rounded_rectangle((qr_x, qr_y, qr_x + qr_size, qr_y + qr_size),
                               radius=8, fill=(255, 255, 255), outline=C_BORDER)
        draw_text_center(draw, "QR", layout.cx, qr_y + qr_size // 2 - 8,
                         24, C_BG, bold=True)

    proceed_y = qr_y + qr_size + int(h * 0.015)
    ps = max(12, int(w * 0.011))
    draw_text_center(draw, f"Please proceed to Counter {counter}",
                     layout.cx, proceed_y, ps, C_TEAL, bold=True)

    thank_y = proceed_y + ps + int(h * 0.008)
    draw_text_center(draw, f"Thank you, {patient}. Take care and stay well.",
                     layout.cx, thank_y, max(11, int(w * 0.009)), C_TEXT_DIM)

    btn_y = thank_y + int(h * 0.03)
    btn_w = int(layout.content_w * 0.17)
    btn_h = int(layout.content_h * 0.065)
    gap_btn = int(w * 0.015)
    btn1_x = layout.cx - btn_w - gap_btn // 2
    btn2_x = layout.cx + gap_btn // 2

    hx = _s(session, "gesture_cursor_x", 0.5) * w
    hy = _s(session, "gesture_cursor_y", 0.5) * h

    for bx, label in [(btn1_x, "DONE"), (btn2_x, "NEW APPOINTMENT")]:
        is_hov = check_hover(hx, hy, bx, btn_y, btn_w, btn_h)
        bg = C_CARD_HOVER if is_hov else C_CARD
        draw.rounded_rectangle((bx, btn_y, bx + btn_w, btn_y + btn_h),
                               radius=10, fill=bg,
                               outline=C_BORDER_HOVER if is_hov else C_BORDER,
                               width=2 if is_hov else 1)
        bs = max(11, int(w * 0.009))
        draw_text_center(draw, label, bx + btn_w // 2,
                         btn_y + int(btn_h * 0.25), bs,
                         C_TEXT_BRIGHT if is_hov else C_TEXT, bold=is_hov)

    _draw_status_bar(draw, layout, session)
    _render_frame(pil, layout, session)

    result = _from_pil(pil, was_cv2)
    if was_cv2:
        img[:] = result
    return pil


# === SERVICE FINDER ===

def draw_service_finder(img, session=None, tr=None):
    pil, was_cv2 = _to_pil(img)
    w, h = pil.size
    layout = Layout(w, h)
    draw = ImageDraw.Draw(pil)

    draw_header_pil(draw, layout)

    ts = max(20, min(30, int(w * 0.022)))
    ty = layout.header_h + int(layout.content_h * 0.04)
    draw_text_center(draw, "FIND A SERVICE", layout.cx, ty, ts,
                     C_TEAL, bold=True)

    svc_icons = [icon_medical, icon_medical, icon_medical,
                 icon_medical, icon_medical, icon_location]

    positions = layout.grid_2x3(0.27, 0.30)
    hx = _s(session, "gesture_cursor_x", 0.5) * w
    hy = _s(session, "gesture_cursor_y", 0.5) * h

    for i, (x, y, cw, ch) in enumerate(positions):
        if i >= len(SERVICES):
            break
        label, key, desc = SERVICES[i]
        is_hov = check_hover(hx, hy, x, y, cw, ch)
        draw_card_pil(draw, x, y, cw, ch, label, desc,
                      icon_func=svc_icons[i], hovered=is_hov,
                      accent=C_AMBER)

    draw_text_center(draw, "Back to Main Menu", layout.cx,
                     layout.content_bottom - int(layout.content_h * 0.02),
                     max(11, int(w * 0.009)), C_TEXT_DIM)

    _draw_status_bar(draw, layout, session)
    _render_frame(pil, layout, session)

    result = _from_pil(pil, was_cv2)
    if was_cv2:
        img[:] = result
    return pil


# === SERVICE DETAILS ===

def draw_service_details(img, session=None, tr=None):
    pil, was_cv2 = _to_pil(img)
    w, h = pil.size
    layout = Layout(w, h)
    draw = ImageDraw.Draw(pil)

    draw_header_pil(draw, layout)

    svc_name = _s(session, "selected_service", "")
    ts = max(20, min(28, int(w * 0.020)))
    ty = layout.header_h + int(layout.content_h * 0.04)
    draw_text_center(draw, svc_name.upper(), layout.cx, ty, ts,
                     C_TEAL, bold=True)

    info = SERVICE_INFO.get(svc_name, {})
    floor = info.get("floor", "Ground Floor")
    block = info.get("block", "Block A")
    walk = info.get("walk", "1 min")

    cx, cy, cw, ch = layout.centered_card(0.40, 0.45)
    draw.rounded_rectangle((cx, cy, cx + cw, cy + ch),
                           radius=16, fill=C_CARD, outline=C_BORDER)

    fields = [
        ("Location", f"{floor}, {block}"),
        ("Walk Time", f"Approx. {walk} walk"),
        ("Direction", "Follow signs or ask at Reception"),
    ]

    fy = cy + int(ch * 0.10)
    row_h = int(ch * 0.22)
    ls = max(12, int(w * 0.010))
    vs = max(15, int(w * 0.013))

    for label, value in fields:
        draw_text_left(draw, label, cx + int(cw * 0.08), fy,
                       ls, C_TEXT_DIM)
        draw_text_left(draw, value, cx + int(cw * 0.08), fy + ls + 4,
                       vs, C_TEXT_BRIGHT, bold=True)
        fy += row_h

    draw_text_center(draw, "Back to Service Finder", layout.cx,
                     layout.content_bottom - int(layout.content_h * 0.02),
                     max(11, int(w * 0.009)), C_TEXT_DIM)

    _draw_status_bar(draw, layout, session)
    _render_frame(pil, layout, session)

    result = _from_pil(pil, was_cv2)
    if was_cv2:
        img[:] = result
    return pil


# === ASSISTANCE ===

def draw_assistance(img, session=None, tr=None):
    pil, was_cv2 = _to_pil(img)
    w, h = pil.size
    layout = Layout(w, h)
    draw = ImageDraw.Draw(pil)

    draw_header_pil(draw, layout)

    ts = max(20, min(30, int(w * 0.022)))
    ty = layout.header_h + int(layout.content_h * 0.04)
    draw_text_center(draw, "HOW CAN WE HELP?", layout.cx, ty, ts,
                     C_TEAL, bold=True)
    ps = max(12, int(w * 0.011))
    draw_text_center(draw, "I can help you with:", layout.cx,
                     ty + ts + int(h * 0.01), ps, C_TEXT_DIM)

    assists = [
        ("Book an appointment", icon_medical),
        ("Get a queue token", icon_ticket),
        ("Find a service", icon_search),
        ("Change language", icon_help),
        ("Accessibility", icon_hand),
    ]

    cx, cy, cw, ch = layout.centered_card(0.42, 0.50)
    draw.rounded_rectangle((cx, cy, cx + cw, cy + ch),
                           radius=16, fill=C_CARD, outline=C_BORDER)

    item_y = cy + int(ch * 0.06)
    item_h = int(ch * 0.16)
    fs = max(14, int(w * 0.012))

    for text, icon_fn in assists:
        icon_fn(draw, cx + int(cw * 0.06), item_y + item_h // 2,
                int(item_h * 0.35), C_TEAL)
        draw_text_left(draw, text, cx + int(cw * 0.14),
                       item_y + int(item_h * 0.25), fs, C_TEXT)
        item_y += item_h

    draw_text_center(draw, "Back to Main Menu", layout.cx,
                     layout.content_bottom - int(layout.content_h * 0.02),
                     max(11, int(w * 0.009)), C_TEXT_DIM)

    _draw_status_bar(draw, layout, session)
    _render_frame(pil, layout, session)

    result = _from_pil(pil, was_cv2)
    if was_cv2:
        img[:] = result
    return pil


# === ACCESSIBILITY ===

def draw_accessibility(img, session=None, tr=None):
    pil, was_cv2 = _to_pil(img)
    w, h = pil.size
    layout = Layout(w, h)
    draw = ImageDraw.Draw(pil)

    draw_header_pil(draw, layout)

    ts = max(20, min(30, int(w * 0.022)))
    ty = layout.header_h + int(layout.content_h * 0.04)
    draw_text_center(draw, "ACCESSIBILITY MODE", layout.cx, ty, ts,
                     C_TEAL, bold=True)

    toggles = [
        ("Voice Guidance", "voice_guidance"),
        ("Large Text", "large_text"),
        ("High Contrast", "high_contrast"),
        ("Slow Interaction", "slow_interaction"),
    ]

    acc_state = {}
    if session:
        acc_state = session.get("accessibility_state", {})

    cx, cy, cw, ch = layout.centered_card(0.42, 0.35)
    draw.rounded_rectangle((cx, cy, cx + cw, cy + ch),
                           radius=16, fill=C_CARD, outline=C_BORDER)

    toggle_y = cy + int(ch * 0.08)
    toggle_h = int(ch * 0.20)
    ts2 = max(14, int(w * 0.012))

    for label, key in toggles:
        is_on = acc_state.get(key, False)
        draw_text_left(draw, label, cx + int(cw * 0.08),
                       toggle_y + int(toggle_h * 0.25), ts2, C_TEXT)
        indicator = "ON" if is_on else "OFF"
        color = C_GREEN if is_on else C_TEXT_DIM
        tw = draw.textbbox((0, 0), indicator,
                           font=get_font(ts2, True))[2]
        draw_text_left(draw, indicator,
                       cx + cw - int(cw * 0.08) - tw,
                       toggle_y + int(toggle_h * 0.25), ts2, color, bold=True)
        toggle_y += toggle_h

    action_y = cy + ch + int(layout.content_h * 0.03)
    action_items = [
        ("BOOK APPOINTMENT", icon_medical, C_TEAL),
        ("QUEUE TOKEN", icon_ticket, C_GREEN),
        ("FIND SERVICE", icon_search, C_AMBER),
        ("HELP", icon_help, C_BLUE),
    ]
    action_w = int(layout.content_w * 0.20)
    action_h = int(layout.content_h * 0.07)
    action_gap = int(w * 0.012)
    total_aw = len(action_items) * action_w + (len(action_items) - 1) * action_gap
    action_sx = (layout.w - total_aw) // 2

    hx = _s(session, "gesture_cursor_x", 0.5) * w
    hy = _s(session, "gesture_cursor_y", 0.5) * h

    for i, (label, icon_fn, color) in enumerate(action_items):
        ax = action_sx + i * (action_w + action_gap)
        is_hov = check_hover(hx, hy, ax, action_y, action_w, action_h)
        bg = C_CARD_HOVER if is_hov else C_CARD
        draw.rounded_rectangle((ax, action_y, ax + action_w, action_y + action_h),
                               radius=10, fill=bg,
                               outline=C_BORDER_HOVER if is_hov else C_BORDER,
                               width=2 if is_hov else 1)
        bs = max(10, int(w * 0.008))
        draw_text_center(draw, label, ax + action_w // 2,
                         action_y + int(action_h * 0.30), bs,
                         C_TEXT_BRIGHT if is_hov else C_TEXT, bold=is_hov)

    draw_text_center(draw, "Back to Main Menu", layout.cx,
                     layout.content_bottom - int(layout.content_h * 0.02),
                     max(11, int(w * 0.009)), C_TEXT_DIM)

    _draw_status_bar(draw, layout, session)
    _render_frame(pil, layout, session)

    result = _from_pil(pil, was_cv2)
    if was_cv2:
        img[:] = result
    return pil


SCREEN_DRAWERS = {
    "WELCOME": draw_welcome,
    "DEPARTMENT": draw_department,
    "APPOINTMENT_DETAILS": draw_appointment_details,
    "CONFIRM": draw_confirm,
    "TOKEN": draw_token,
    "SERVICE_FINDER": draw_service_finder,
    "SERVICE_DETAILS": draw_service_details,
    "ASSISTANCE": draw_assistance,
    "ACCESSIBILITY": draw_accessibility,
}
