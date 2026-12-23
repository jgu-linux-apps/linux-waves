"""A small synchronous event bus.

Modules talk to each other and to the UI only through topics, so World PTT and World SDR never import each
other. Publishing from a worker thread is safe: the bus hands the delivery to an injected ``dispatcher``
(in the GTK app: ``GLib.idle_add``), so handlers always run on the main thread. Without a dispatcher
(tests, CLI) handlers run immediately in the publisher's thread."""
from __future__ import annotations

import logging
import threading
from collections import defaultdict
from collections.abc import Callable
from typing import Any

log = logging.getLogger(__name__)

Handler = Callable[[Any], None]
Dispatcher = Callable[[Callable[[], None]], None]


class Topic:
    """Well-known topic names. Payload types are documented next to each name."""
    THEME_CHANGED = "theme.changed"            # str: "dark" | "light"
    CHANNEL_SELECTED = "ptt.channel.selected"  # Channel
    RADIO_STATE = "ptt.radio.state"            # RadioState
    STATION_SELECTED = "map.station.selected"  # Station | None
    SPECTRUM_FRAME = "sdr.spectrum.frame"      # SpectrumFrame
    UPDATE = "app.update"                      # str: number of the latest release on GitHub
    SPECTRUM_SOURCE = "sdr.spectrum.source"    # SpectrumSource: real/demo/off and why
    SDR_MODE = "sdr.mode"                      # str: AM/FM/USB/LSB/CW
    AUDIO_SETTINGS = "audio.settings"          # AudioSettings (demo only)
    NAVIGATE = "ui.navigate"                   # str: module id
    FAVORITES_CHANGED = "ptt.favorites"        # list[str]: favourite channel ids
    RECEIVER_STATE = "sdr.receiver.state"      # ReceiverState (real KiwiSDR connection)
    AUDIO_LEVEL = "audio.level"                # AudioLevel: playback / microphone meters
    USB_DEVICES = "sdr.usb"                    # tuple[UsbDevice, ...]: the user's own USB receivers plugged in now
    DIRECTORY_LOADED = "sdr.directory"         # Directory: public KiwiSDR list (after a user request)
    PTT_STATE = "ptt.link.state"               # PttState: Mumble connection (or demo)
    CHANNELS_CHANGED = "ptt.channels"          # None: channel list / users replaced (server roster)
    SERVERS_STATUS = "ptt.servers.status"      # dict[address, ServerStatus]: voice server ping results
    RF_BRIDGE_WARNING = "ptt.rf_bridge_warning"  # VoiceServer: first talk on a radio-linked server, ask first
    PTT_NOTICE = "ptt.notice"                  # str: short problem code to show (no_microphone, ...)


class Subscription:
    def __init__(self, bus: "EventBus", topic: str, handler: Handler) -> None:
        self._bus, self.topic, self.handler = bus, topic, handler

    def cancel(self) -> None:
        self._bus.unsubscribe(self.topic, self.handler)


class EventBus:
    def __init__(self, dispatcher: Dispatcher | None = None) -> None:
        self._handlers: dict[str, list[Handler]] = defaultdict(list)
        self._lock = threading.Lock()
        self._dispatcher = dispatcher
        self._main_thread = threading.main_thread()

    def subscribe(self, topic: str, handler: Handler) -> Subscription:
        with self._lock:
            if handler not in self._handlers[topic]:
                self._handlers[topic].append(handler)
        return Subscription(self, topic, handler)

    def unsubscribe(self, topic: str, handler: Handler) -> None:
        with self._lock:
            if handler in self._handlers.get(topic, []):
                self._handlers[topic].remove(handler)

    def handler_count(self, topic: str) -> int:
        with self._lock:
            return len(self._handlers.get(topic, []))

    def publish(self, topic: str, payload: Any = None) -> None:
        if self._dispatcher is not None and threading.current_thread() is not self._main_thread:
            self._dispatcher(lambda: self._deliver(topic, payload))
        else:
            self._deliver(topic, payload)

    def _deliver(self, topic: str, payload: Any) -> None:
        with self._lock:
            handlers = list(self._handlers.get(topic, []))
        for handler in handlers:
            try:
                handler(payload)
            except Exception:  # one broken subscriber must not stop the others
                log.exception("Event handler failed for topic %s", topic)
