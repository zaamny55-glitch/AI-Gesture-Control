"""
QWERTY keyboard layout for the air keyboard.

Keys are defined in normalized screen coordinates (0.0 to 1.0).
The layout is centered horizontally and placed in the lower portion
of the kiosk UI (y: 0.45 to 0.92).
"""

KEY_WIDTH = 0.052
KEY_HEIGHT = 0.065
KEY_GAP = 0.008
KEY_PADDING = 0.006

ROWS = [
    ["Q", "W", "E", "R", "T", "Y", "U", "I", "O", "P"],
    ["A", "S", "D", "F", "G", "H", "J", "K", "L"],
    ["Z", "X", "C", "V", "B", "N", "M"],
]

SPECIAL_KEYS = [
    {"label": "SPACE", "width": 3},
    {"label": "BACK", "width": 2},
    {"label": "ENTER", "width": 2},
]


def _build_keys():
    """Build the list of key rectangles in normalized coords."""
    keys = []
    total_w = 10 * KEY_WIDTH + 9 * KEY_GAP
    start_x = (1.0 - total_w) / 2.0
    y = 0.48

    for row_idx, row in enumerate(ROWS):
        row_count = len(row)
        row_w = row_count * KEY_WIDTH + (row_count - 1) * KEY_GAP
        x = (1.0 - row_w) / 2.0

        for label in row:
            keys.append({
                "label": label,
                "x1": x,
                "y1": y,
                "x2": x + KEY_WIDTH,
                "y2": y + KEY_HEIGHT,
                "is_special": False,
            })
            x += KEY_WIDTH + KEY_GAP

        y += KEY_HEIGHT + KEY_GAP

    # Special keys row
    special_w = 3 * KEY_WIDTH + 2 * KEY_GAP
    total_special = (
        3 * KEY_WIDTH + 2 * KEY_GAP
        + 2 * (2 * KEY_WIDTH + KEY_GAP)
        + 2 * KEY_GAP
    )
    x = (1.0 - total_special) / 2.0

    for spec in SPECIAL_KEYS:
        sw = spec["width"] * KEY_WIDTH + (spec["width"] - 1) * KEY_GAP
        keys.append({
            "label": spec["label"],
            "x1": x,
            "y1": y,
            "x2": x + sw,
            "y2": y + KEY_HEIGHT,
            "is_special": True,
        })
        x += sw + KEY_GAP

    return keys


KEYS = _build_keys()


def find_key(nx, ny):
    """
    Find which key the normalized cursor (nx, ny) is over.

    Returns:
        key dict or None
    """
    for key in KEYS:
        if (key["x1"] <= nx <= key["x2"]
                and key["y1"] <= ny <= key["y2"]):
            return key
    return None
