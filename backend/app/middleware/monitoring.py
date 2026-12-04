"""Bounded admission for visitor-log writes (per application worker)."""
from collections import OrderedDict, deque
from time import monotonic


class LogBudget:
    def __init__(self, limit=120, window=60, sample_interval=5):
        self.limit = limit
        self.window = window
        self.sample_interval = sample_interval
        self.writes = deque()
        self.clients = OrderedDict()

    def admit(self, ip: str) -> bool:
        # Called synchronously on the middleware's event loop, before scheduling
        # a write. Reserve capacity here so concurrent responses share the cap.
        now = monotonic()
        while self.writes and now - self.writes[0] >= self.window:
            self.writes.popleft()
        last = self.clients.get(ip)
        if last is not None and now - last < self.sample_interval:
            return False
        if len(self.writes) >= self.limit:
            return False
        self.writes.append(now)
        self.clients[ip] = now
        self.clients.move_to_end(ip)
        if len(self.clients) > 1024:
            self.clients.popitem(last=False)
        return True
