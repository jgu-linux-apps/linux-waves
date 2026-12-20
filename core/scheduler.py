"""Timer abstraction so state machines can be tested without a GLib main loop."""
from __future__ import annotations

from collections.abc import Callable
from typing import Protocol


class Scheduler(Protocol):
    def call_later(self, seconds: float, callback: Callable[[], None]) -> object: ...
    def cancel(self, handle: object) -> None: ...


class ManualScheduler:
    """Deterministic scheduler for tests: time moves only with ``advance``."""

    def __init__(self) -> None:
        self.now = 0.0
        self._timers: dict[int, tuple[float, Callable[[], None]]] = {}
        self._next = 1

    def call_later(self, seconds: float, callback: Callable[[], None]) -> object:
        handle = self._next
        self._next += 1
        self._timers[handle] = (self.now + seconds, callback)
        return handle

    def cancel(self, handle: object) -> None:
        self._timers.pop(handle, None)  # type: ignore[arg-type]

    def advance(self, seconds: float) -> None:
        target = self.now + seconds
        while True:
            due = [(t, h) for h, (t, _) in self._timers.items() if t <= target]
            if not due:
                break
            t, h = min(due)
            self.now = t
            _, cb = self._timers.pop(h)
            cb()
        self.now = target

    @property
    def pending(self) -> int:
        return len(self._timers)
