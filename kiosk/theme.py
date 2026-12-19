"""
CAREKIOSK Design System.

Colors, fonts, layout computation.
"""

import cv2
from PIL import Image, ImageDraw

FONT = cv2.FONT_HERSHEY_SIMPLEX

# === COLOR PALETTE ===
C_BG = (22, 24, 30)
C_HEADER_BG = (16, 18, 24)
C_CARD = (32, 36, 48)
C_CARD_HOVER = (44, 52, 70)
C_CARD_SHADOW = (14, 16, 22)

C_TEAL = (100, 180, 160)
C_TEAL_SOFT = (80, 140, 130)
C_BLUE = (100, 130, 200)
C_GREEN = (80, 170, 110)
C_AMBER = (80, 160, 220)
C_RED = (80, 90, 210)

C_TEXT = (220, 225, 232)
C_TEXT_DIM = (100, 108, 120)
C_TEXT_BRIGHT = (245, 248, 252)
C_TEXT_MUTED = (70, 76, 88)

C_BORDER = (44, 48, 60)
C_BORDER_HOVER = (90, 150, 130)

C_CURSOR = (0, 190, 160)
C_CURSOR_INNER = (0, 220, 190)
C_CURSOR_HOVER = (0, 170, 240)

C_SUCCESS = (80, 175, 105)
C_STATUS_DOT = (70, 165, 95)

C_DEPT = {
    "Cardiology": (90, 90, 200),
    "Neurology": (170, 130, 55),
    "Orthopedics": (65, 145, 165),
    "Pediatrics": (80, 185, 185),
    "Ophthalmology": (130, 130, 165),
    "General Medicine": (130, 135, 145),
}


class Layout:
    def __init__(self, w, h):
        self.w = w
        self.h = h
        self.mx = int(w * 0.055)
        self.my = int(h * 0.018)
        self.gap = int(min(w, h) * 0.022)
        self.header_h = int(h * 0.09)
        self.footer_h = int(h * 0.055)
        self.content_top = self.header_h + self.my
        self.content_bottom = h - self.footer_h - self.my
        self.content_h = self.content_bottom - self.content_top
        self.content_w = w - 2 * self.mx
        self.cx = w // 2

    def header(self):
        return (0, 0, self.w, self.header_h)

    def footer(self):
        y = self.h - self.footer_h
        return (0, y, self.w, self.h)

    def content_area(self):
        return (self.mx, self.content_top,
                self.w - self.mx, self.content_bottom)

    def grid_2x2(self, card_w_pct=0.42, card_h_pct=0.28):
        cw = int(self.content_w * card_w_pct)
        ch = int(self.content_h * card_h_pct)
        gap = self.gap
        total_w = 2 * cw + gap
        sx = (self.w - total_w) // 2
        total_h = 2 * ch + gap
        sy = self.content_top + int(self.content_h * 0.02) + (self.content_h - total_h) // 2
        positions = []
        for row in range(2):
            for col in range(2):
                x = sx + col * (cw + gap)
                y = sy + row * (ch + gap)
                positions.append((x, y, cw, ch))
        return positions

    def grid_2x3(self, card_w_pct=0.27, card_h_pct=0.30):
        cw = int(self.content_w * card_w_pct)
        ch = int(self.content_h * card_h_pct)
        gap = self.gap
        total_w = 3 * cw + 2 * gap
        sx = (self.w - total_w) // 2
        total_h = 2 * ch + gap
        sy = self.content_top + int(self.content_h * 0.08) + (self.content_h - total_h) // 2
        positions = []
        for row in range(2):
            for col in range(3):
                x = sx + col * (cw + gap)
                y = sy + row * (ch + gap)
                positions.append((x, y, cw, ch))
        return positions

    def centered_card(self, w_pct=0.44, h_pct=0.55):
        cw = int(self.content_w * w_pct)
        ch = int(self.content_h * h_pct)
        x = (self.w - cw) // 2
        y = self.content_top + (self.content_h - ch) // 2
        return (x, y, cw, ch)


def cv2_to_pil(img):
    return Image.fromarray(cv2.cvtColor(img, cv2.COLOR_BGR2RGB))


def pil_to_cv2(pil_img):
    import numpy as np
    return cv2.cvtColor(np.array(pil_img), cv2.COLOR_RGB2BGR)
