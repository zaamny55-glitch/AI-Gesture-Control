"""
Smart Queue Token Generator for CAREKIOSK.

Simulates realistic queue data for the prototype.
"""

import random
import time


_DEPT_counters = {
    "Cardiology": [1, 2, 3],
    "Neurology": [4, 5],
    "Orthopedics": [6, 7],
    "Pediatrics": [8],
    "Ophthalmology": [9],
    "General Medicine": [10, 11, 12],
}


class QueueManager:

    def __init__(self):
        self._counters = dict(_DEPT_counters)

    def generate_token(self, department):
        prefix = self._dept_prefix(department)
        number = random.randint(100, 999)
        token = f"{prefix}-{number}"
        people_ahead = random.randint(2, 12)
        wait_min = people_ahead * random.randint(2, 4)
        counters = self._counters.get(department, [1])
        counter = random.choice(counters)
        apt_id = f"APT-{random.randint(10000, 99999)}"
        return {
            "token": token,
            "department": department,
            "people_ahead": people_ahead,
            "estimated_wait_min": wait_min,
            "counter": counter,
            "appointment_id": apt_id,
            "timestamp": time.time(),
        }

    def _dept_prefix(self, department):
        mapping = {
            "Cardiology": "C",
            "Neurology": "N",
            "Orthopedics": "O",
            "Pediatrics": "P",
            "Ophthalmology": "E",
            "General Medicine": "G",
        }
        return mapping.get(department, "A")
