"""
Voice recognizer — listens from microphone and returns text.

Uses the SpeechRecognition library with Google Web Speech API
(free, no API key required, needs internet).

If speech_recognition or pyaudio is not installed,
the recognizer degrades gracefully and never crashes the kiosk.
"""

try:
    import speech_recognition as sr
    _SR_AVAILABLE = True
except ImportError:
    _SR_AVAILABLE = False


class VoiceRecognizer:

    def __init__(self):
        self._available = _SR_AVAILABLE
        self._recognizer = None
        self._microphone = None
        self._last_status = "READY"

        if self._available:
            self._recognizer = sr.Recognizer()
            try:
                self._microphone = sr.Microphone()
                self._adjust_for_ambient_noise()
            except Exception:
                self._available = False
                self._last_status = "MICROPHONE UNAVAILABLE"

    def _adjust_for_ambient_noise(self):
        if self._recognizer and self._microphone:
            try:
                with self._microphone as source:
                    self._recognizer.adjust_for_ambient_noise(
                        source, duration=0.5
                    )
            except Exception:
                pass

    @property
    def available(self):
        return self._available

    @property
    def last_status(self):
        return self._last_status

    def listen_once(self, timeout=5, phrase_limit=5):
        """
        Listen for a single utterance.

        Returns:
            (text: str or None, status: str)

        status is one of:
            "OK"
            "TIMEOUT"
            "NOT_UNDERSTOOD"
            "MICROPHONE UNAVAILABLE"
            "RECOGNITION FAILED"
            "NOT_AVAILABLE"
        """
        if not self._available:
            self._last_status = "NOT_AVAILABLE"
            return None, self._last_status

        if not self._microphone:
            self._last_status = "MICROPHONE UNAVAILABLE"
            return None, self._last_status

        try:
            with self._microphone as source:
                self._last_status = "LISTENING"
                audio = self._recognizer.listen(
                    source,
                    timeout=timeout,
                    phrase_time_limit=phrase_limit
                )
        except sr.WaitTimeoutError:
            self._last_status = "TIMEOUT"
            return None, self._last_status
        except Exception:
            self._last_status = "MICROPHONE UNAVAILABLE"
            return None, self._last_status

        try:
            text = self._recognizer.recognize_google(audio)
            self._last_status = "OK"
            return text, self._last_status
        except sr.UnknownValueError:
            self._last_status = "NOT_UNDERSTOOD"
            return None, self._last_status
        except sr.RequestError:
            self._last_status = "RECOGNITION FAILED"
            return None, self._last_status
        except Exception:
            self._last_status = "RECOGNITION FAILED"
            return None, self._last_status
