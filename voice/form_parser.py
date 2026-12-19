"""
Voice form parser — extracts structured form fields from natural speech.

Deterministic rule-based entity extraction for hospital appointment
booking. No ML, no external APIs.

Fields supported:
    - name: person name
    - mobile: 10-digit Indian mobile number
    - department: hospital department
    - date: appointment date
    - time: appointment time
"""

import re


_DEPARTMENT_ALIASES = {
    "cardiology": ["heart", "cardiac", "cardiology"],
    "neurology": ["brain", "neuro", "neurology", "neurological"],
    "orthopedics": ["bone", "ortho", "orthopedic", "orthopedics"],
    "pediatrics": ["child", "kids", "pediatric", "pediatrics"],
    "dermatology": ["skin", "derma", "dermatology"],
    "ophthalmology": ["eye", "optical", "ophthalmology"],
    "general": ["general", "gp"],
    "dental": ["dental", "teeth", "tooth"],
    "ent": ["ent"],
    "emergency": ["emergency", "urgent", "accident"],
}

_MONTH_MAP = {
    "january": "01", "february": "02", "march": "03",
    "april": "04", "may": "05", "june": "06",
    "july": "07", "august": "08", "september": "09",
    "october": "10", "november": "11", "december": "12",
}

_TIME_PERIODS = {
    "morning": "09:00",
    "afternoon": "14:00",
    "evening": "17:00",
    "night": "20:00",
}


class VoiceFormParser:
    """Extracts structured form entities from voice text."""

    def __init__(self):
        pass

    def parse(self, text, current_fields=None):
        """
        Extract form fields from speech text.

        Args:
            text: raw speech-to-text string
            current_fields: dict of already-filled fields
                            (to skip re-extraction)

        Returns:
            dict of extracted fields, e.g.:
                {"name": "Rahul", "mobile": "9876543210",
                 "department": "Cardiology"}
            Empty dict if nothing extractable found.
        """
        if not text:
            return {}

        if current_fields is None:
            current_fields = {}

        normalized = text.lower().strip()
        result = {}

        if "name" not in current_fields:
            name = self._extract_name(normalized, text)
            if name:
                result["name"] = name

        if "mobile" not in current_fields:
            mobile = self._extract_mobile(normalized)
            if mobile:
                result["mobile"] = mobile

        if "department" not in current_fields:
            dept = self._extract_department(normalized)
            if dept:
                result["department"] = dept

        if "date" not in current_fields:
            date = self._extract_date(normalized)
            if date:
                result["date"] = date

        if "time" not in current_fields:
            time_val = self._extract_time(normalized)
            if time_val:
                result["time"] = time_val

        return result

    def get_next_field(self, filled_fields):
        """
        Determine which field to ask for next.

        Args:
            filled_fields: dict of currently filled fields

        Returns:
            str field name or None if all filled
        """
        all_fields = ["name", "mobile", "department",
                      "date", "time"]
        for f in all_fields:
            if f not in filled_fields or not filled_fields[f]:
                return f
        return None

    def get_prompt(self, field):
        """
        Return a user-friendly prompt for a field.

        Args:
            field: field name string

        Returns:
            prompt string
        """
        prompts = {
            "name": "Please say your full name.",
            "mobile": "Please say your 10-digit mobile number.",
            "department": (
                "Which department? e.g. cardiology, "
                "neurology, orthopedics, pediatrics, "
                "dermatology, ophthalmology, general, "
                "dental, ent, or emergency."
            ),
            "date": (
                "What date? e.g. 'tomorrow', 'next monday', "
                "or '15th september'."
            ),
            "time": (
                "What time? e.g. 'morning', 'afternoon', "
                "'10 am', or '3 pm'."
            ),
        }
        return prompts.get(field, f"Please provide your {field}.")

    def _extract_name(self, normalized, original):
        """
        Extract person name from text.

        Heuristic: look for "my name is", "i am", "call me",
        or treat the whole text as a name if short and no
        other entities found.
        """
        patterns = [
            r"(?:my\s+name\s+is|i\s+am|call\s+me|"
            r"this\s+is|i(?:'m|\s+am))\s+"
            r"([a-zA-Z]+(?:\s+[a-zA-Z]+)?)",
        ]
        for pat in patterns:
            m = re.search(pat, normalized)
            if m:
                name = m.group(1).strip()
                name = self._clean_name(name)
                if name:
                    return name.title()

        words = original.strip().split()
        if 1 <= len(words) <= 4:
            if not self._contains_other_entities(normalized):
                name = self._clean_name(original.strip())
                if name and len(name) >= 2:
                    return name.title()

        return None

    def _clean_name(self, name):
        """Remove filler words from a name string."""
        fillers = [
            "please", "my", "name", "is", "i", "am",
            "call", "me", "the", "a", "an", "hello",
            "hi", "hey",
        ]
        words = name.split()
        cleaned = [w for w in words if w.lower() not in fillers]
        result = " ".join(cleaned).strip()
        if not result:
            return None
        result = re.sub(r"[^a-zA-Z\s]", "", result).strip()
        return result if result else None

    def _contains_other_entities(self, normalized):
        """Check if text contains non-name entities."""
        if self._extract_mobile(normalized):
            return True
        if self._extract_department(normalized):
            return True
        if self._extract_date(normalized):
            return True
        if self._extract_time(normalized):
            return True
        return False

    def _extract_mobile(self, normalized):
        """
        Extract a 10-digit Indian mobile number.

        Handles spoken formats like:
            "nine eight seven six five four three two one zero"
            "9876543210"
            "nine eight seven six five four three two one oh"
        """
        digit_words = {
            "zero": "0", "oh": "0", "o": "0",
            "one": "1", "two": "2", "three": "3",
            "four": "4", "five": "5", "six": "6",
            "seven": "7", "eight": "8", "nine": "9",
        }

        digits_found = []
        words = normalized.split()
        for word in words:
            clean = re.sub(r"[^a-z]", "", word)
            if clean in digit_words:
                digits_found.append(digit_words[clean])
            elif clean.isdigit() and len(clean) == 1:
                digits_found.append(clean)

        if len(digits_found) >= 10:
            mobile = "".join(digits_found[:10])
            if self._is_valid_indian_mobile(mobile):
                return mobile

        direct = re.findall(r"\b(\d{10})\b", normalized)
        for d in direct:
            if self._is_valid_indian_mobile(d):
                return d

        return None

    def _is_valid_indian_mobile(self, number):
        """Check if a 10-digit number looks like Indian mobile."""
        if len(number) != 10:
            return False
        if number[0] in ("6", "7", "8", "9"):
            return True
        return False

    def _extract_department(self, normalized):
        """
        Extract hospital department from text.

        Matches against known department names and aliases.
        """
        for dept, aliases in _DEPARTMENT_ALIASES.items():
            for alias in aliases:
                if re.search(
                    r"\b" + re.escape(alias) + r"\b",
                    normalized,
                ):
                    return dept.title()

        return None

    def _extract_date(self, normalized):
        """
        Extract appointment date from text.

        Handles:
            - relative: "tomorrow", "day after tomorrow"
            - day names: "next monday", "monday"
            - explicit: "15th september", "15 september"
              "september 15", "15/09", "15-09"
        """
        if "tomorrow" in normalized:
            return "Tomorrow"
        if "day after tomorrow" in normalized:
            return "Day After Tomorrow"

        day_pattern = (
            r"(?:next\s+)?(monday|tuesday|wednesday|"
            r"thursday|friday|saturday|sunday)"
        )
        m = re.search(day_pattern, normalized)
        if m:
            prefix = "Next " if "next" in normalized else ""
            return prefix + m.group(1).title()

        explicit = re.search(
            r"(\d{1,2})(?:st|nd|rd|th)?\s*"
            r"(january|february|march|april|may|june|"
            r"july|august|september|october|"
            r"november|december)",
            normalized,
        )
        if explicit:
            day = explicit.group(1).zfill(2)
            month = _MONTH_MAP.get(explicit.group(2), "")
            if month:
                return f"{day}/{month}"

        explicit2 = re.search(
            r"(january|february|march|april|may|june|"
            r"july|august|september|october|"
            r"november|december)\s*(\d{1,2})(?:st|nd|rd|th)?",
            normalized,
        )
        if explicit2:
            month = _MONTH_MAP.get(explicit2.group(1), "")
            day = explicit2.group(2).zfill(2)
            if month:
                return f"{day}/{month}"

        slash = re.search(r"(\d{1,2})\s*[/\-]\s*(\d{1,2})", normalized)
        if slash:
            d = slash.group(1).zfill(2)
            m_val = slash.group(2).zfill(2)
            return f"{d}/{m_val}"

        return None

    def _extract_time(self, normalized):
        """
        Extract appointment time from text.

        Handles:
            - "morning", "afternoon", "evening", "night"
            - "10 am", "3 pm", "14:30", "2:30 pm"
        """
        for period, time_val in _TIME_PERIODS.items():
            if re.search(r"\b" + period + r"\b", normalized):
                return time_val

        m = re.search(
            r"(\d{1,2})(?::(\d{2}))?\s*(am|pm|a\.m\.|p\.m\.)?",
            normalized,
        )
        if m:
            hour = int(m.group(1))
            minute = int(m.group(2) or 0)
            period = m.group(3)
            if period and period.replace(".", "") in ("pm", "p m"):
                if hour < 12:
                    hour += 12
            elif period and period.replace(".", "") in ("am", "a m"):
                if hour == 12:
                    hour = 0
            if 0 <= hour <= 23 and 0 <= minute <= 59:
                return f"{hour:02d}:{minute:02d}"

        return None
