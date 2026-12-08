"""A tiny publish/subscribe bus that feeds live events to the browser."""
import json
import queue
import threading
import time


class EventBus:
    def __init__(self):
        self._subscribers = set()
        self._lock = threading.Lock()

    def subscribe(self):
        q = queue.Queue(maxsize=500)
        with self._lock:
            self._subscribers.add(q)
        return q

    def unsubscribe(self, q):
        with self._lock:
            self._subscribers.discard(q)

    def publish(self, event_type, **data):
        message = json.dumps({"type": event_type, "time": time.time(), **data})
        with self._lock:
            subscribers = list(self._subscribers)
        for q in subscribers:
            try:
                q.put_nowait(message)
            except queue.Full:
                pass  # a slow browser tab misses events rather than blocking the robot
