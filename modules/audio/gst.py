"""GStreamer implementations of AudioSink (playback), AudioBackend (microphone level monitor) and the
push-to-talk microphone capture (only while the PTT key is held)."""
from __future__ import annotations

import logging
import math
import threading
from collections.abc import Callable

import gi

gi.require_version("Gst", "1.0")
from gi.repository import Gst  # noqa: E402

from core.contracts import AudioBackend, AudioSink  # noqa: E402
from core.models import AudioSettings  # noqa: E402

log = logging.getLogger(__name__)

LevelCallback = Callable[[float], None]
_init_lock = threading.Lock()


def ensure_gst() -> None:
    with _init_lock:
        if not Gst.is_initialized():
            Gst.init(None)


def db_to_meter(db: float) -> float:
    """-60 dBFS .. 0 dBFS -> 0..1 (meters read like a radio's audio LED bar)."""
    if db is None or math.isnan(db) or db <= -60:
        return 0.0
    return max(0.0, min(1.0, (db + 60) / 60))


def _level_from_message(msg: Gst.Message) -> float | None:
    s = msg.get_structure()
    if s is None or s.get_name() != "level":
        return None
    try:
        vals = s.get_value("rms")
    except (TypeError, ValueError):
        return None
    if not vals:
        return None
    return max(db_to_meter(v) for v in vals)


class GstPlayback(AudioSink):
    """appsrc -> jitter queue -> convert/resample -> level -> volume -> autoaudiosink."""

    def __init__(self, on_level: LevelCallback | None = None, sink: str = "autoaudiosink",
                 echo_probe: str = "") -> None:
        ensure_gst()
        self._on_level = on_level
        self._sink_name = sink
        self._echo_probe = echo_probe          # name of a webrtcechoprobe the PTT microphone can cancel
        self._pipeline: Gst.Pipeline | None = None
        self._src: Gst.Element | None = None
        self._vol: Gst.Element | None = None
        self._volume = 0.8
        self._lock = threading.Lock()
        self._bus_watch = False
        self.bytes_written = 0

    def start(self, rate: int, fmt: str = "S16BE") -> None:
        with self._lock:
            self._stop_locked()
            desc = (f"appsrc name=src is-live=true format=time do-timestamp=true block=false "
                    f"caps=audio/x-raw,format={fmt},rate={int(rate)},channels=1,layout=interleaved ! "
                    "queue max-size-time=2000000000 min-threshold-time=150000000 ! "
                    "audioconvert ! audioresample ! "
                    "level name=lvl interval=80000000 post-messages=true ! "
                    f"volume name=vol volume={self._volume:.3f} ! {self._probe_desc()}{self._sink_name} sync=true")
            pipe = Gst.parse_launch(desc)
            self._src = pipe.get_by_name("src")
            self._vol = pipe.get_by_name("vol")
            bus = pipe.get_bus()
            bus.add_signal_watch()          # delivered on the GLib main loop (GTK thread)
            bus.connect("message", self._on_message)
            self._bus_watch = True
            if pipe.set_state(Gst.State.PLAYING) == Gst.StateChangeReturn.FAILURE:
                bus.remove_signal_watch()
                pipe.set_state(Gst.State.NULL)
                self._src = self._vol = None
                raise RuntimeError("no audio output available")
            self._pipeline = pipe
            self.bytes_written = 0

    def _probe_desc(self) -> str:
        if self._echo_probe and Gst.ElementFactory.find("webrtcechoprobe") is not None:
            return f"audioconvert ! audioresample ! webrtcechoprobe name={self._echo_probe} ! "
        return ""

    def write(self, pcm: bytes) -> None:
        src = self._src
        if src is None or not pcm:
            return
        src.emit("push-buffer", Gst.Buffer.new_wrapped(bytes(pcm)))
        self.bytes_written += len(pcm)

    def stop(self) -> None:
        with self._lock:
            self._stop_locked()

    def _stop_locked(self) -> None:
        pipe, self._pipeline = self._pipeline, None
        self._src = self._vol = None
        if pipe is not None:
            if self._bus_watch:
                pipe.get_bus().remove_signal_watch()
                self._bus_watch = False
            pipe.set_state(Gst.State.NULL)
        if self._on_level:
            self._on_level(0.0)

    def set_volume(self, volume: float) -> None:
        self._volume = max(0.0, min(1.0, volume))
        vol = self._vol
        if vol is not None:
            vol.set_property("volume", self._volume)

    @property
    def playing(self) -> bool:
        return self._pipeline is not None

    def _on_message(self, _bus: Gst.Bus, msg: Gst.Message) -> None:
        if msg.type == Gst.MessageType.ELEMENT and self._on_level:
            level = _level_from_message(msg)
            if level is not None:
                self._on_level(level)
        elif msg.type == Gst.MessageType.ERROR:
            err, _dbg = msg.parse_error()
            log.error("playback error: %s", err.message)


class GstMicMonitor(AudioBackend):
    """Measures the default microphone's level. No samples leave the pipeline (fakesink)."""

    def __init__(self, on_level: LevelCallback | None = None, source: str = "autoaudiosrc") -> None:
        ensure_gst()
        self._on_level = on_level
        self._source = source
        self._pipeline: Gst.Pipeline | None = None
        self._level = 0.0
        self.error = ""

    async def start(self) -> None:
        self.start_sync()

    async def stop(self) -> None:
        self.stop_sync()

    async def apply(self, settings: AudioSettings) -> None:
        return None              # levels are preferences only; the system mixer is never changed

    def input_level(self) -> float:
        return self._level

    def start_sync(self) -> bool:
        if self._pipeline is not None:
            return True
        self.error = ""
        try:
            pipe = Gst.parse_launch(f"{self._source} ! audioconvert ! "
                                    "level name=lvl interval=80000000 post-messages=true ! fakesink sync=false")
        except GLib_Error as exc:            # noqa: F821 - defined below
            self.error = str(exc)
            return False
        bus = pipe.get_bus()
        bus.add_signal_watch()
        bus.connect("message", self._on_message)
        if pipe.set_state(Gst.State.PLAYING) == Gst.StateChangeReturn.FAILURE:
            bus.remove_signal_watch()
            pipe.set_state(Gst.State.NULL)
            self.error = "no microphone available"
            return False
        self._pipeline = pipe
        return True

    def stop_sync(self) -> None:
        pipe, self._pipeline = self._pipeline, None
        if pipe is not None:
            pipe.get_bus().remove_signal_watch()
            pipe.set_state(Gst.State.NULL)
        self._level = 0.0
        if self._on_level:
            self._on_level(0.0)

    @property
    def running(self) -> bool:
        return self._pipeline is not None

    def _on_message(self, _bus: Gst.Bus, msg: Gst.Message) -> None:
        if msg.type == Gst.MessageType.ELEMENT:
            level = _level_from_message(msg)
            if level is not None:
                self._level = level
                if self._on_level:
                    self._on_level(level)
        elif msg.type == Gst.MessageType.ERROR:
            err, _dbg = msg.parse_error()
            self.error = err.message
            log.warning("microphone monitor error: %s", err.message)
            self.stop_sync()


FrameCallback = Callable[[bytes], None]


class GstMicCapture:
    """Microphone -> 48 kHz mono S16LE frames of a fixed size, for push-to-talk.

    Runs only between start() and stop(): the PTT press starts it and the release stops it, so the
    microphone is open only while the user is talking. Optional noise suppression / echo cancelling use
    the webrtcdsp element when it is installed (gstreamer1.0-plugins-bad); without it audio passes as is.
    on_frame runs on a GStreamer streaming thread."""

    def __init__(self, on_frame: FrameCallback, frame_bytes: int, on_level: LevelCallback | None = None,
                 source: str = "autoaudiosrc") -> None:
        ensure_gst()
        self._on_frame = on_frame
        self._frame_bytes = frame_bytes
        self._on_level = on_level
        self._source = source
        self._pipeline: Gst.Pipeline | None = None
        self._buf = bytearray()
        self._gain = 1.0
        self.error = ""
        self.frames = 0

    @staticmethod
    def dsp_available() -> bool:
        ensure_gst()
        return Gst.ElementFactory.find("webrtcdsp") is not None

    def start(self, *, noise_suppression: bool = False, echo_probe: str = "", gain: float = 1.0) -> bool:
        if self._pipeline is not None:
            return True
        self.error = ""
        self._buf.clear()
        self._gain = max(0.0, min(2.0, gain))
        dsp = ""
        if (noise_suppression or echo_probe) and self.dsp_available():
            parts = ["webrtcdsp name=dsp gain-control=false",
                     f"noise-suppression={'true' if noise_suppression else 'false'}"]
            parts.append(f"echo-cancel=true probe={echo_probe}" if echo_probe else "echo-cancel=false")
            dsp = " ".join(parts) + " ! audioconvert ! "
        caps = "audio/x-raw,format=S16LE,rate=48000,channels=1,layout=interleaved"
        desc = (f"{self._source} ! queue ! audioconvert ! audioresample ! {caps} ! {dsp}"
                f"volume volume={self._gain:.3f} ! audioconvert ! {caps} ! "
                "level name=lvl interval=80000000 post-messages=true ! "
                "appsink name=sink emit-signals=true sync=false max-buffers=50 drop=true")
        try:
            pipe = Gst.parse_launch(desc)
        except GLib_Error as exc:            # noqa: F821 - defined below
            self.error = str(exc)
            return False
        pipe.get_by_name("sink").connect("new-sample", self._on_sample)
        bus = pipe.get_bus()
        bus.add_signal_watch()
        bus.connect("message", self._on_message)
        if pipe.set_state(Gst.State.PLAYING) == Gst.StateChangeReturn.FAILURE:
            bus.remove_signal_watch()
            pipe.set_state(Gst.State.NULL)
            self.error = "no microphone available"
            return False
        self._pipeline = pipe
        return True

    def stop(self) -> None:
        pipe, self._pipeline = self._pipeline, None
        if pipe is not None:
            pipe.get_bus().remove_signal_watch()
            pipe.set_state(Gst.State.NULL)
        self._buf.clear()
        if self._on_level:
            self._on_level(0.0)

    @property
    def running(self) -> bool:
        return self._pipeline is not None

    def _on_sample(self, sink: Gst.Element) -> Gst.FlowReturn:
        sample = sink.emit("pull-sample")
        if sample is None:
            return Gst.FlowReturn.OK
        buf = sample.get_buffer()
        ok, info = buf.map(Gst.MapFlags.READ)
        if not ok:
            return Gst.FlowReturn.OK
        try:
            self._buf += info.data
        finally:
            buf.unmap(info)
        n = self._frame_bytes
        while len(self._buf) >= n:
            chunk = bytes(self._buf[:n])
            del self._buf[:n]
            self.frames += 1
            try:
                self._on_frame(chunk)
            except Exception:
                log.exception("PTT frame handler failed")
        return Gst.FlowReturn.OK

    def _on_message(self, _bus: Gst.Bus, msg: Gst.Message) -> None:
        if msg.type == Gst.MessageType.ELEMENT:
            level = _level_from_message(msg)
            if level is not None and self._on_level:
                self._on_level(level)
        elif msg.type == Gst.MessageType.ERROR:
            err, _dbg = msg.parse_error()
            self.error = err.message
            log.warning("PTT microphone error: %s", err.message)
            self.stop()


from gi.repository import GLib  # noqa: E402

GLib_Error = GLib.Error
