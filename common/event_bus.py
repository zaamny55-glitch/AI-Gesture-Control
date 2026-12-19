"""
Simple synchronous EventBus.

Input sources publish events.
The kiosk application subscribes to events.
"""


class EventBus:

    def __init__(self):
        self._subscribers = {}
        self._event_log = []

    def subscribe(self, event_type, callback):
        """Register callback for an event type."""
        if event_type not in self._subscribers:
            self._subscribers[event_type] = []
        if callback not in self._subscribers[event_type]:
            self._subscribers[event_type].append(callback)

    def unsubscribe(self, event_type, callback):
        """Remove a callback for an event type."""
        if event_type in self._subscribers:
            if callback in self._subscribers[event_type]:
                self._subscribers[event_type].remove(callback)

    def publish(self, event_type, data=None):
        """Emit an event. All subscribers are notified."""
        import time
        self._event_log.append((time.time(), event_type, data))
        for cb in self._subscribers.get(event_type, []):
            cb(data)

    def get_event_log(self):
        """Return the full event log."""
        return list(self._event_log)

    def clear_log(self):
        """Clear the event log."""
        self._event_log.clear()
