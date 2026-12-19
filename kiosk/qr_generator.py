"""
QR Code Generator for CAREKIOSK.

Generates QR codes locally using the qrcode package.
Falls back gracefully if qrcode is not installed.
"""

try:
    import qrcode as _qrcode
    _QR_AVAILABLE = True
except ImportError:
    _QR_AVAILABLE = False

import numpy as np
import cv2


def generate_qr(payload, size=200):
    if not _QR_AVAILABLE:
        return None

    try:
        qr = _qrcode.QRCode(
            version=1,
            error_correction=_qrcode.constants.ERROR_CORRECT_M,
            box_size=10,
            border=2,
        )
        qr.add_data(payload)
        qr.make(fit=True)
        img = qr.make_image(fill_color="black",
                            back_color="white")
        img = img.convert("RGB")
        arr = np.array(img)
        arr = cv2.cvtColor(arr, cv2.COLOR_RGB2BGR)
        arr = cv2.resize(arr, (size, size))
        return arr
    except Exception:
        return None


def build_appointment_payload(apt_id, token, department,
                               date, time_str):
    lines = [
        "CAREKIOSK",
        f"APT={apt_id}",
        f"TOKEN={token}",
        f"DEPT={department}",
        f"DATE={date}",
        f"TIME={time_str}",
    ]
    return "\n".join(lines)
