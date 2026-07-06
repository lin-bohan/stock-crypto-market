import os
import threading
import time
from dataclasses import dataclass, field
from typing import Optional

PING_INTERVAL = 3.0
MISSED_PING_TIMEOUT = 12.0
CLOSING_GRACE_PERIOD = 5.0
WATCHDOG_POLL_INTERVAL = 1.0


@dataclass
class HeartbeatState:
    last_heartbeat: float = field(default_factory=time.monotonic)
    closing_signal_at: Optional[float] = None
    _lock: threading.Lock = field(default_factory=threading.Lock)

    def ping(self) -> None:
        with self._lock:
            self.last_heartbeat = time.monotonic()
            self.closing_signal_at = None

    def signal_closing(self) -> None:
        with self._lock:
            self.closing_signal_at = time.monotonic()

    def should_shut_down(self) -> bool:
        with self._lock:
            now = time.monotonic()
            if self.closing_signal_at is not None:
                return now - self.closing_signal_at > CLOSING_GRACE_PERIOD
            return now - self.last_heartbeat > MISSED_PING_TIMEOUT


state = HeartbeatState()


def _watch(poll_interval: float) -> None:
    while True:
        time.sleep(poll_interval)
        if state.should_shut_down():
            os._exit(0)


def start_watchdog(poll_interval: float = WATCHDOG_POLL_INTERVAL) -> None:
    threading.Thread(target=_watch, args=(poll_interval,), daemon=True).start()
