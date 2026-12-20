"""Push-to-talk state machine: IDLE -> TX -> (demo reply) RX -> IDLE.

Safety rules, all enforced here rather than in the widget:
* ``release()`` always ends TX, whatever state the widget thinks it is in;
* ``force_release()`` (window lost focus, app closing, channel change) ends TX too;
* a transmit time-out (TOT, like a real handheld) ends TX after ``max_tx_seconds``;
* while OFFLINE nothing can key up.
"""
from __future__ import annotations

import logging
from collections.abc import Callable

from .events import EventBus, Topic
from .models import RadioState
from .scheduler import Scheduler

log = logging.getLogger(__name__)


class RadioController:
    def __init__(self, bus: EventBus, scheduler: Scheduler, *, max_tx_seconds: float = 60.0,
                 demo_reply_after: float = 0.6, demo_reply_seconds: float = 2.2,
                 on_tx_start: Callable[[], None] | None = None,
                 on_tx_stop: Callable[[], None] | None = None) -> None:
        self._bus = bus
        self._sched = scheduler
        self.max_tx_seconds = max_tx_seconds
        self.demo_reply_after = demo_reply_after
        self.demo_reply_seconds = demo_reply_seconds
        self.demo = True              # False while connected to a real voice server: no simulated replies
        self._on_tx_start = on_tx_start
        self._on_tx_stop = on_tx_stop
        self._state = RadioState.IDLE
        self._tot_timer: object | None = None
        self._rx_timers: list[object] = []
        self.timeouts = 0

    @property
    def state(self) -> RadioState:
        return self._state

    @property
    def transmitting(self) -> bool:
        return self._state is RadioState.TX

    def _set(self, state: RadioState) -> None:
        if state is not self._state:
            log.debug("radio %s -> %s", self._state.value, state.value)
            self._state = state
            self._bus.publish(Topic.RADIO_STATE, state)

    def _cancel_rx(self) -> None:
        for t in self._rx_timers:
            self._sched.cancel(t)
        self._rx_timers.clear()

    def press(self) -> bool:
        """PTT pressed. Returns True if TX started. Talking over a demo RX is allowed (it interrupts it)."""
        if self._state in (RadioState.OFFLINE, RadioState.TX):
            return False
        self._cancel_rx()
        self._set(RadioState.TX)
        self._tot_timer = self._sched.call_later(self.max_tx_seconds, self._timeout)
        if self._on_tx_start:
            self._on_tx_start()
        return True

    def release(self, *, demo_reply: bool = True) -> None:
        """PTT released: always ends TX. Then a simulated station answers (demo only)."""
        if self._state is not RadioState.TX:
            return
        self._end_tx()
        self._set(RadioState.IDLE)
        if demo_reply and self.demo:
            self._rx_timers.append(self._sched.call_later(self.demo_reply_after, self._demo_rx_start))

    def force_release(self) -> None:
        """Focus lost, closing, switching channel: end TX and any simulated RX, no reply."""
        self._cancel_rx()
        if self._state is RadioState.TX:
            self._end_tx()
        if self._state is not RadioState.OFFLINE:
            self._set(RadioState.IDLE)

    def set_online(self, online: bool) -> None:
        if not online:
            self.force_release()
            self._set(RadioState.OFFLINE)
        elif self._state is RadioState.OFFLINE:
            self._set(RadioState.IDLE)

    def remote_rx(self, active: bool) -> None:
        """Someone on the real voice channel is talking (or stopped). Never interrupts our own TX."""
        if active and self._state is RadioState.IDLE:
            self._cancel_rx()
            self._set(RadioState.RX)
        elif not active and self._state is RadioState.RX:
            self._cancel_rx()
            self._set(RadioState.IDLE)

    def set_demo(self, demo: bool) -> None:
        self.demo = demo
        if not demo:
            self._cancel_rx()
            if self._state is RadioState.RX:
                self._set(RadioState.IDLE)

    def _end_tx(self) -> None:
        if self._tot_timer is not None:
            self._sched.cancel(self._tot_timer)
            self._tot_timer = None
        if self._on_tx_stop:
            try:
                self._on_tx_stop()
            except Exception:
                log.exception("on_tx_stop failed")

    def _timeout(self) -> None:
        self._tot_timer = None
        if self._state is RadioState.TX:
            log.info("TX time-out after %.0f s", self.max_tx_seconds)
            self.timeouts += 1
            self._end_tx()
            self._set(RadioState.IDLE)

    def _demo_rx_start(self) -> None:
        self._rx_timers.clear()
        if self._state is RadioState.IDLE:
            self._set(RadioState.RX)
            self._rx_timers.append(self._sched.call_later(self.demo_reply_seconds, self._demo_rx_end))

    def _demo_rx_end(self) -> None:
        self._rx_timers.clear()
        if self._state is RadioState.RX:
            self._set(RadioState.IDLE)
