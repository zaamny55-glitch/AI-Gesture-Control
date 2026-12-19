"""
CAREKIOSK Premium UI Components.

PIL-based rendering for anti-aliased text and clean shapes.
"""

import cv2
import math
import time
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from kiosk.theme import (
    FONT, C_BG, C_HEADER_BG, C_CARD, C_CARD_HOVER, C_CARD_SHADOW,
    C_TEAL, C_TEXT, C_TEXT_DIM, C_TEXT_BRIGHT, C_TEXT_MUTED,
    C_BORDER, C_BORDER_HOVER, C_CURSOR, C_CURSOR_INNER, C_CURSOR_HOVER,
    C_SUCCESS, C_STATUS_DOT, C_GREEN, Layout,
)
from kiosk.text import (
    draw_text_pil, draw_text_left, draw_text_center,
    draw_text_right, get_font, text_size,
)


# === SHAPES ===

def draw_rounded_rect(draw, xy, color, radius=10, width=0):
    x1, y1, x2, y2 = xy
    r = min(radius, (x2 - x1) // 2, (y2 - y1) // 2)
    if width > 0:
        draw.rounded_rectangle(xy, radius=r, outline=color, width=width)
    else:
        draw.rounded_rectangle(xy, radius=r, fill=color)


def draw_shadow(pil_img, xy, radius=10, blur=6):
    overlay = Image.new("RGBA", pil_img.size, (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    x1, y1, x2, y2 = xy
    r = min(radius, (x2 - x1) // 2, (y2 - y1) // 2)
    od.rounded_rectangle(xy, radius=r, fill=(0, 0, 0, 30))
    overlay = overlay.filter(ImageFilter.GaussianBlur(blur))
    pil_img.paste(Image.alpha_composite(
        pil_img.convert("RGBA"), overlay
    ).convert("RGB"), (0, 0))


def draw_card_pil(draw, x, y, w, h, title, subtitle="",
                  icon_func=None, hovered=False, accent=None):
    bg = C_CARD_HOVER if hovered else C_CARD
    draw_rounded_rect(draw, (x, y, x + w, y + h), bg, radius=12)

    border = C_BORDER_HOVER if hovered else C_BORDER
    if hovered and accent:
        border = accent
    draw_rounded_rect(draw, (x, y, x + w, y + h), border,
                      radius=12, width=2 if hovered else 1)

    if hovered:
        draw_rounded_rect(draw, (x + 12, y, x + w - 12, y + 3),
                          accent or C_TEAL, radius=2)

    pad = int(w * 0.08)
    icon_size = int(min(w, h) * 0.22)

    if icon_func:
        icon_cx = x + pad + icon_size // 2
        icon_cy = y + int(h * 0.32)
        icon_func(draw, icon_cx, icon_cy, icon_size,
                  accent or C_TEAL)

    text_x = x + pad + (icon_size + 8 if icon_func else 0)
    title_y = y + int(h * 0.30)
    fs_title = max(14, min(22, int(w * 0.10)))
    draw_text_left(draw, title, text_x, title_y, fs_title,
                   C_TEXT_BRIGHT if hovered else C_TEXT, bold=True)

    if subtitle:
        sub_y = y + int(h * 0.58)
        fs_sub = max(10, min(14, int(w * 0.065)))
        draw_text_left(draw, subtitle, text_x, sub_y, fs_sub,
                       C_TEXT_DIM)

    if hovered:
        hint_y = y + h - int(h * 0.14)
        draw_text_center(draw, "SELECT", x + w // 2, hint_y,
                         max(10, int(w * 0.055)),
                         accent or C_TEAL, bold=True)


# === ICONS (vector-style using PIL) ===

def icon_medical(draw, cx, cy, size, color):
    s = size // 2
    t = max(2, size // 6)
    draw.rounded_rectangle((cx - t, cy - s, cx + t, cy + s),
                           radius=t // 2, fill=color)
    draw.rounded_rectangle((cx - s, cy - t, cx + s, cy + t),
                           radius=t // 2, fill=color)


def icon_ticket(draw, cx, cy, size, color):
    s = size // 2
    t = max(2, size // 8)
    draw.rounded_rectangle((cx - s, cy - s, cx + s, cy + s),
                           radius=t * 2, outline=color, width=t)
    mid = cy
    draw.line([(cx - s, mid), (cx + s, mid)], fill=color, width=max(1, t // 2))


def icon_search(draw, cx, cy, size, color):
    s = size // 2
    t = max(2, size // 8)
    r = int(s * 0.55)
    draw.ellipse((cx - r, cy - r, cx + r, cy + r),
                 outline=color, width=t)
    lx = cx + int(r * 0.7)
    ly = cy + int(r * 0.7)
    draw.line([(lx, ly), (lx + s // 2, ly + s // 2)],
              fill=color, width=t)


def icon_help(draw, cx, cy, size, color):
    s = size // 2
    t = max(2, size // 8)
    r = int(s * 0.65)
    draw.ellipse((cx - r, cy - r, cx + r, cy + r),
                 outline=color, width=t)
    draw_text_center(draw, "?", cx, cy - int(r * 0.25),
                     max(10, size // 2), color, bold=True)


def icon_hand(draw, cx, cy, size, color):
    s = size // 2
    t = max(2, size // 8)
    for i in range(3):
        offset = (i - 1) * (s // 3)
        draw.line([(cx + offset, cy - s), (cx + offset, cy)],
                  fill=color, width=t)
    draw.line([(cx - s // 3, cy), (cx + s // 3, cy)],
              fill=color, width=t)


def icon_location(draw, cx, cy, size, color):
    s = size // 2
    t = max(2, size // 8)
    r = int(s * 0.35)
    draw.ellipse((cx - r, cy - r - s // 4, cx + r, cy + r - s // 4),
                 outline=color, width=t)
    draw.polygon([(cx, cy + s // 2), (cx - r - 1, cy - s // 6),
                  (cx + r + 1, cy - s // 6)], outline=color)


def icon_calendar(draw, cx, cy, size, color):
    s = size // 2
    t = max(2, size // 8)
    draw.rounded_rectangle((cx - s, cy - int(s * 0.7), cx + s, cy + s),
                           radius=t, outline=color, width=t)
    draw.line([(cx - s, cy - int(s * 0.3)),
               (cx + s, cy - int(s * 0.3))], fill=color, width=t)
    for dx in [-s // 3, 0, s // 3]:
        draw.ellipse((cx + dx - 2, cy + int(s * 0.05),
                      cx + dx + 2, cy + int(s * 0.05) + 4), fill=color)


def icon_clock(draw, cx, cy, size, color):
    s = size // 2
    t = max(2, size // 8)
    r = int(s * 0.65)
    draw.ellipse((cx - r, cy - r, cx + r, cy + r),
                 outline=color, width=t)
    draw.line([(cx, cy), (cx, cy - r + 4)], fill=color, width=t)
    draw.line([(cx, cy), (cx + r - 6, cy)], fill=color, width=t)


def icon_qr(draw, cx, cy, size, color):
    s = size // 2
    t = max(2, size // 8)
    draw.rounded_rectangle((cx - s, cy - s, cx + s, cy + s),
                           radius=t, outline=color, width=t)
    hs = s // 3
    for dx, dy in [(-hs, -hs), (hs, -hs), (-hs, hs)]:
        draw.rounded_rectangle((cx + dx - hs // 2, cy + dy - hs // 2,
                                cx + dx + hs // 2, cy + dy + hs // 2),
                               radius=1, fill=color)


# === COMPONENTS ===

def draw_header_pil(draw, layout, title="CAREKIOSK",
                    subtitle="Touchless AI Hospital Services"):
    h = layout.header_h
    draw.rounded_rectangle((0, 0, layout.w, h), radius=0,
                           fill=C_HEADER_BG)
    draw.line([(0, h), (layout.w, h)], fill=C_BORDER, width=1)

    ts = max(18, min(28, int(layout.w * 0.020)))
    draw_text_left(draw, title, layout.mx, int(h * 0.22), ts,
                   C_TEAL, bold=True)
    tw = draw.textbbox((0, 0), title,
                        font=get_font(ts, True))[2]
    ss = max(10, min(14, int(layout.w * 0.010)))
    draw_text_left(draw, subtitle,
                   layout.mx + tw + int(layout.w * 0.012),
                   int(h * 0.28), ss, C_TEXT_DIM)


def draw_footer_pil(draw, layout, items=None):
    fy = layout.h - layout.footer_h
    draw.line([(layout.mx, fy), (layout.w - layout.mx, fy)],
              fill=C_BORDER, width=1)

    if items:
        x = layout.mx
        fs = max(10, min(13, int(layout.w * 0.009)))
        for label, active in items:
            color = C_STATUS_DOT if active else C_TEXT_MUTED
            draw.ellipse((x + 4, fy + int(layout.footer_h * 0.35),
                          x + 10, fy + int(layout.footer_h * 0.35) + 6),
                         fill=color)
            draw_text_left(draw, label, x + 16,
                           fy + int(layout.footer_h * 0.30), fs, color)
            tw = draw.textbbox((0, 0), label, font=get_font(fs))[2]
            x += tw + int(layout.w * 0.025)


def draw_cursor_pil(draw, cx, cy, state="IDLE", visible=True):
    if not visible:
        return
    r = 6
    color = C_CURSOR
    if state == "CLICK_LEFT":
        color = C_CURSOR_HOVER
        r = 10
    elif state == "SCROLL":
        color = (160, 110, 180)
        r = 8
    elif state == "FIST":
        color = C_CURSOR_HOVER
        r = 8

    draw.ellipse((cx - r, cy - r, cx + r, cy + r),
                 outline=color, width=2)
    draw.ellipse((cx - 3, cy - 3, cx + 3, cy + 3), fill=C_CURSOR_INNER)


def draw_camera_status_pil(draw, layout, session=None, pil_img=None):
    if session is None:
        return

    fs = max(10, min(13, int(layout.w * 0.009)))
    x = layout.w - layout.mx - int(layout.w * 0.18)
    y = layout.header_h + int(layout.h * 0.015)

    hs = session.get("two_hand_state", {})
    active = hs.get("active_label", "NONE")
    cam = session.get("camera_frame")

    if cam is not None:
        ch, cw = cam.shape[:2]
        pw = int(layout.w * 0.14)
        ph = int(pw * ch / cw)
        preview_rgb = cv2.cvtColor(cam, cv2.COLOR_BGR2RGB)
        pil_preview = Image.fromarray(preview_rgb).resize((pw, ph))
        draw.rounded_rectangle((x - 2, y - 2, x + pw + 2, y + ph + 2),
                               radius=8, outline=C_BORDER, width=1)
        draw.rectangle((x, y, x + pw, y + ph), fill=C_CARD)
        if pil_img is not None:
            pil_img.paste(pil_preview, (x, y))
        status_y = y + ph + 10
    else:
        pw = int(layout.w * 0.14)
        ph = int(pw * 0.5)
        draw.rounded_rectangle((x, y, x + pw, y + ph),
                               radius=8, fill=C_CARD, outline=C_BORDER)
        draw_text_center(draw, "CAM", x + pw // 2, y + ph // 2 - 6,
                         max(10, int(fs * 0.9)), C_TEXT_DIM, bold=True)
        status_y = y + ph + 10

    if active == "NONE":
        status = "No hand detected"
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
        draw_text_left(draw, status, x, status_y, fs, sc)


def check_hover(cx, cy, x, y, w, h):
    return x <= cx <= x + w and y <= cy <= y + h
