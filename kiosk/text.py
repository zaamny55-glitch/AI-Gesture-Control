"""
CAREKIOSK PIL text rendering helper.

Provides anti-aliased text using Windows system fonts.
Falls back to OpenCV Hershey if PIL fonts unavailable.
"""

import os
from PIL import Image, ImageDraw, ImageFont

_FONT_SEARCH = [
    (r"C:\Windows\Fonts\segoeui.ttf", "regular"),
    (r"C:\Windows\Fonts\segoeuib.ttf", "bold"),
    (r"C:\Windows\Fonts\arial.ttf", "regular"),
    (r"C:\Windows\Fonts\arialbd.ttf", "bold"),
]

_FONT_CACHE = {}


def _find_font(bold=False):
    key = "bold" if bold else "regular"
    if key in _FONT_CACHE:
        return _FONT_CACHE[key]
    for path, weight in _FONT_SEARCH:
        if weight == key and os.path.exists(path):
            _FONT_CACHE[key] = path
            return path
    for path, _ in _FONT_SEARCH:
        if os.path.exists(path):
            _FONT_CACHE[key] = path
            return path
    return None


def get_font(size, bold=False):
    path = _find_font(bold)
    if path:
        try:
            return ImageFont.truetype(path, size)
        except Exception:
            pass
    return ImageFont.load_default()


def text_size(draw, txt, font):
    bbox = draw.textbbox((0, 0), txt, font=font)
    return bbox[2] - bbox[0], bbox[3] - bbox[1]


def draw_text_pil(draw, txt, pos, size=16, color=(220, 225, 232),
                  bold=False, center=False, anchor=None):
    font = get_font(size, bold)
    x, y = int(pos[0]), int(pos[1])
    if center:
        tw, th = text_size(draw, txt, font)
        x = x - tw // 2
        y = y - th // 2
    draw.text((x, y), txt, fill=color, font=font)


def draw_text_left(draw, txt, x, y, size=16, color=(220, 225, 232),
                   bold=False):
    draw_text_pil(draw, txt, (x, y), size, color, bold)


def draw_text_center(draw, txt, cx, y, size=16, color=(220, 225, 232),
                     bold=False):
    draw_text_pil(draw, txt, (cx, y), size, color, bold, center=True)


def draw_text_right(draw, txt, right_x, y, size=16, color=(220, 225, 232),
                    bold=False):
    font = get_font(size, bold)
    tw = draw.textbbox((0, 0), txt, font=font)[2]
    draw.text((right_x - tw, y), txt, fill=color, font=font)


def draw_multiline(draw, lines, x, y, size=14, color=(220, 225, 232),
                   bold=False, spacing=4, center=False, max_width=None):
    font = get_font(size, bold)
    cy = y
    for line in lines:
        if center:
            tw = draw.textbbox((0, 0), line, font=font)[2]
            draw.text((x - tw // 2, cy), line, fill=color, font=font)
        else:
            draw.text((x, cy), line, fill=color, font=font)
        th = draw.textbbox((0, 0), line, font=font)[3]
        cy += th + spacing
    return cy
