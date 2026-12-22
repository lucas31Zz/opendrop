import collections
import threading
import time


class RateLimiter:
    # Hard cap on the number of tracked IPs. Behind a trusted proxy (or a
    # long-lived instance seeing many addresses) the map used to grow
    # forever: a new entry is now only created after stale ones are
    # pruned, so memory stays bounded.
    MAX_IPS = 4096

    def __init__(self, max_requests: int = 60, window: int = 60):
        self._max = max_requests
        self._window = window
        self._requests: dict[str, collections.deque] = {}
        self._lock = threading.Lock()

    def _prune_locked(self, now: float) -> None:
        stale = [ip for ip, q in self._requests.items()
                 if not q or now - q[-1] > self._window]
        for ip in stale:
            del self._requests[ip]

    def allow(self, ip: str) -> bool:
        now = time.monotonic()
        with self._lock:
            if ip not in self._requests:
                if len(self._requests) >= self.MAX_IPS:
                    self._prune_locked(now)
                    if len(self._requests) >= self.MAX_IPS:
                        return False
                self._requests[ip] = collections.deque()
            q = self._requests[ip]
            while q and now - q[0] > self._window:
                q.popleft()
            if len(q) >= self._max:
                return False
            q.append(now)
            return True

    def reset(self) -> None:
        with self._lock:
            self._requests.clear()


limiter_general = RateLimiter(max_requests=120, window=60)
limiter_upload = RateLimiter(max_requests=10, window=60)
limiter_download = RateLimiter(max_requests=30, window=60)
# Slices of a chunked upload (offset>0): the per-minute budget is much
# higher than a new upload (128 MiB per slice at LAN speed can exceed
# limiter_upload's 10/min for a multi-gigabyte send), but still bounds
# token guessing on this path (applied before _check_token in do_POST).
limiter_part = RateLimiter(max_requests=240, window=60)
# Brute-force protection for the session code (6 characters).
limiter_session = RateLimiter(max_requests=5, window=60)
# Remote access code (8 characters, grouped): same brute-force class as
# the session code, and a phone that unlocked gets its own token.
limiter_remote = RateLimiter(max_requests=5, window=60)
# Screenshot requests: each one spawns an OS capture call, so the phone
# gets a budget instead of being able to pin the CPU.
limiter_screenshot = RateLimiter(max_requests=20, window=60)
# Live-screen streams: long-lived capture loops, so the number of opens
# is bounded per minute (not the frame count, which the loop paces).
limiter_stream = RateLimiter(max_requests=12, window=60)
