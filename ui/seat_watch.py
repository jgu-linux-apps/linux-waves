"""Asks the few receivers behind the cards of the start page whether they have a free place (v0.0.12).

Each is asked with one short visit, a few at a time, when the page is opened and again every few minutes while it can
be seen. After "Play when a place is free" the full ones are asked once a minute, until one is free or the user does
something else."""
from __future__ import annotations

import logging
import time
from collections.abc import Callable
from typing import TYPE_CHECKING

from gi.repository import GLib

from core.models import ReceiverStatus
from modules.world_sdr.seats import FREE, NONE, SILENT, Seat, ask

if TYPE_CHECKING:
    from app.context import AppContext

    from .listen_bar import ListenBar

log = logging.getLogger(__name__)
AT_ONCE = 4
NEAR_UNKNOWN = 6            # receivers near the user that nobody has checked by hand
AGAIN_S = 300.0
WAIT_S = 60


class SeatWatch:
    def __init__(self, ctx: "AppContext", listen: "ListenBar", on_change: Callable[[], None],
                 on_free: Callable[[str], None]) -> None:
        self.ctx, self.listen, self._on_change, self._on_free = ctx, listen, on_change, on_free
        self._queue: list = []
        self._asking: set[str] = set()
        self._asked_at: dict[str, float] = {}
        self.waiting = ""                      # the card that plays as soon as a place is free
        self._timer = 0
        self._wait_for: tuple = ()

    @property
    def busy(self) -> bool:
        return bool(self._queue or self._asking)

    # ---------------------------------------------------------------- whom to ask
    def receivers(self) -> list:
        """Those checked by hand that are on the list, then the nearest others."""
        d = self.ctx.directory
        if d is None:
            return []
        lists = self.listen.lists.values()
        out = {r.address: r for r in d.receivers if any(s._hinted(r) for s in lists)}
        others: dict[str, object] = {}
        for s in lists:
            for _km, f in s.fields():
                if f.channels and not f.note:
                    others.update((r.address, r) for r in s._receivers(f) if r.address not in out)
        return [*out.values(), *list(others.values())[:NEAR_UNKNOWN]]

    def look(self) -> None:
        """Ask everybody whose answer is missing or old."""
        now = time.monotonic()
        self._put([r for r in self.receivers() if now - self._asked_at.get(r.address, -AGAIN_S) >= AGAIN_S])

    def _put(self, receivers: list) -> None:
        if self.ctx.runner is None:
            return
        st = self.ctx.receiver_state
        waiting = {r.address for r in self._queue} | self._asking
        for r in receivers:
            mine = st.address == self.listen.air._key(r.address) and st.status in (
                ReceiverStatus.CHECKING, ReceiverStatus.CONNECTING, ReceiverStatus.CONNECTED)
            if r.address not in waiting and not mine:           # a second visit would take a second place
                self._queue.append(r)
        self._next()

    def _next(self) -> None:
        wanted = tuple((s.service.lo, s.service.hi) for s in self.listen.lists.values())
        while self._queue and len(self._asking) < AT_ONCE:
            r = self._queue.pop(0)
            self._asking.add(r.address)
            self._asked_at[r.address] = time.monotonic()
            self.ctx.runner.submit(ask(r.address, wanted), on_done=lambda seat, rx=r: self._answered(rx, seat),
                                   on_error=lambda _e, rx=r: self._answered(rx, Seat(SILENT)))

    def _answered(self, r, seat: Seat) -> None:
        self._asking.discard(r.address)
        if seat.info is not None and r.address not in self.listen._checked:
            self.listen._checked[r.address] = (seat.info, "")
        key = self.listen.air._key(r.address)
        if self.ctx.receiver_state.address != key or self.ctx.receiver_state.status is not ReceiverStatus.CONNECTED:
            self.listen.seats[key] = (seat.state, time.monotonic())
        log.info("%s: %s", r.address, seat.state)
        self._next()
        self._on_change()
        if self.waiting and seat.state not in (NONE, SILENT) and self.listen.lists[self.waiting].offer().state == FREE:
            cat = self.waiting
            self.stop_waiting()
            self._on_free(cat)

    # ---------------------------------------------------------------- wait for a free place
    def wait(self, cat_id: str) -> None:
        self.stop_waiting()
        self.waiting = cat_id
        self._wait_for = self.listen.lists[cat_id].offer().waiting_for
        self._timer = GLib.timeout_add_seconds(WAIT_S, self._ask_again)
        self._on_change()

    def _ask_again(self) -> bool:
        self._put(list(self._wait_for))
        return GLib.SOURCE_CONTINUE

    def stop_waiting(self) -> None:
        if self._timer:
            GLib.source_remove(self._timer)
            self._timer = 0
        self.waiting = ""
